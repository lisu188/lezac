"""Compare the continuous Level 6 campaign, including both joins, with a single DOS run."""
import argparse
import hashlib
import json
from pathlib import Path
from typing import NamedTuple

import campaign_actor_backing as backing
from campaign_actor_pass import ActorHandoff, ActorScratch, ReplayWindow
from campaign_effect_playback import CampaignEffects
from level1_fidelity import read_ppm, require, safe_file, validate_state
from level6_campaign_flight import Motion
from level6_campaign_timers import Handoff
from natural_campaign_clear import campaign_rows
import natural_level5_entry as entry
from natural_level5_storage import player_bytes
import natural_level6_flash as flash


class Span(NamedTuple):
    first: int
    last: int
    route: str


FIRST, LAST = 16501, flash.EXIT.last
SPANS = (
    Span(FIRST, 18100, '322b5dc10633adb3b0e54ddc1ee62f01b9b6f7f004dd7127c2cc9ffb88eb6268'),
    Span(18100, flash.APPROACH.last, flash.APPROACH.route),
    Span(flash.EXIT.first, LAST, flash.EXIT.route),
)

# Derived only from the continuous original recording by audit_level6_storage.py.
DOS = {
    'rgb': 'f2dfd200a93a1ae5ddc8f27eba0dd7ad7c93a910934c5a107bb07e4ab8084f8d',
    'actors': '50dbbab807e6b2ee7df2dce75a2cecbb0e53b3479fe7db651446da4ef436cd5c',
    'typed': 'cc7ec2cbacc9d718c9017c23294a4f4c1800a29ef7928baad42bfd24f6080708',
    'player': 'bf3d14d4d54c85231ea47cc5488943ec00ad03f785d82f130454a1e66ac3e58c',
    'planes': 'a0d5359c540dc1d85a7b98fc072e143dc61741427ce76b59cd9387946b15462b',
    'damage': '2696a749cd678c576bc1fc060cf57d7161333d47a506b7f872b1e1ebc3d2b78f',
}
COUNTS = dict(boundaries=9778, placements=22, bombs=3184, markers=56, transients=12066,
              flames=8168, debris=788516, collapse=68566)
INACTIVE = 9009

# Original instruction replay, distinct from the two observed DOS phases.
REPLAY = ReplayWindow(
    6, FIRST, LAST, FIRST - 3153, 180, 64,
    actors='db1dda2ec9308c4c15fe21e1958f556d3c9618aae9da20d13f8e4d5e62d97008',
    damage='456917e12dbfc54daf97369e9341d0433b568cfc581658e8a500f00bea41fe2f',
    shared='306d5a149399b8930871142eb7e39a3903561bbc8e100c4d6fea115c4dab8ba4',
    dos_elapsed='a8b0ac05b705e98ef655398e923987332e22cd49ea0c2ab20c2a51e3e144aa2b',
    cpp_elapsed='df32331fea7d14ba3b8cd982265d4a016670ec21a7c19eb1c08f069fff983c3b',
    cursor='dc4e841622aad3a99511a3407fd0d398f3f4f33b20bde005147d73b771befa01',
    ink='f4df24f3a81d30f992beb3382c28336eb2c3aba5af74b885379011adb94bd55d',
)


def run(exe, case):
    for span in SPANS:
        part = case / str(span.first)
        part.mkdir()
        flash.run(exe, part, span)


def joined_rows(case):
    reels = entry.entry_reference()['score_reels'] + [flash.entry.original()['fifth_reel']]
    overlap = {}
    next_tick = FIRST
    for first, last, pin in SPANS:
        require(first == next_tick and 0 < last - first < 2048, 'discontinuous Level 6 inputs')
        part = case / str(first)
        folder = part / 'run'
        entry.check_reels(folder / 'result_reels.jsonl', reels, expected_sizes=[42, 34, 58, 42, 58])
        for row, raw, orders in campaign_rows(part, first=first, last=last, level=6, clear=last, route_sha=pin):
            tick, phase = row['tick'], row['phase']
            pixels = read_ppm(safe_file(folder, row['frame'])) if phase == 'present' else None
            # The scout runs from startup each time. Bind all four phases and
            # the physical records at each repeated tick, counting it once.
            if (tick == first and first != FIRST) or (tick == last and last != LAST):
                sample = (json.dumps([row, orders], sort_keys=True, allow_nan=False), raw, pixels)
                if tick == first:
                    require(overlap.pop(phase, None) == sample, f'{first} {phase}: Level 6 join differs')
                    continue
                require(phase not in overlap, 'duplicate or missing Level 6 join phase')
                overlap[phase] = sample
            yield row, raw, orders, pixels
        expected = set() if last == LAST else {'input', 'present', 'after_nonplayers', 'post_update'}
        require(overlap.keys() == expected, 'incomplete Level 6 overlap')
        next_tick = last
    require(not overlap and next_tick == LAST, 'incomplete Level 6 joins')


# Energy after 7F75. The contact byte survives the next presentation;
# the non-player pass has recorded the hit but has not charged it yet.
CONTACT_ENERGY = {19772: 5, 19773: 4, 19774: 3, 20190: 2}


def check_player_contacts(tick, phase, hits, energy):
    updated = tick - int(phase == 'present')
    after = CONTACT_ENERGY.get(updated)
    require(hits == (int(after is not None), 0), f'{tick} {phase}: Level 6 hit counters differ')
    if after is not None:
        require(energy == after + int(phase == 'after_nonplayers'),
                f'{tick} {phase}: Level 6 contact debit differs')


def compare(case):
    sprites = (entry.ROOT / 'BOMOMIMK.SPR').read_bytes()
    effects = CampaignEffects(sprites, FIRST, FIRST - 3153)
    motion = Motion(sprites)
    actor_pass = ActorHandoff(REPLAY)
    scratch = ActorScratch(REPLAY)
    hashes = {key: hashlib.sha256() for key in DOS if key != 'damage'}
    inactive = 0
    handoff = None
    for row, raw, orders, pixels in joined_rows(case):
        scratch.observe(row)
        tick, phase, state = row['tick'], row['phase'], row['state']
        if phase != 'input':
            players = state['players']
            check_player_contacts(tick, phase, tuple(p['health'][4] for p in players), players[0]['health'][0])
        if phase == 'after_nonplayers':
            require(handoff is None and tick == motion.tick and motion.before is not None,
                    f'{tick}: unexpected Level 6 actor-pass map')
            validate_state(state)
            planes = actor_pass.observe(tick, raw, state)
            handoff = Handoff(raw, planes, state['random_seed'])
            continue
        if phase not in backing.PHASES:
            continue
        if phase == 'present':
            validate_state(state)
            hashes['rgb'].update(pixels)
        require(state['flow'][4] == int(tick == LAST and phase == 'post_update'),
                f'{tick} {phase}: Level 6 exit differs')
        ds = effects.observe(row, raw, orders)
        inactive += flash.check_reuse(ds, tick, phase, legacy=False)
        hashes['actors'].update(raw)
        hashes['typed'].update(bytes.fromhex(backing.cpp_typed_digest(state, orders)))
        hashes['player'].update(player_bytes(state, row['hud_completion']))
        planes = REPLAY.planes(state)
        hashes['planes'].update(planes)
        require((handoff is not None) == (phase == 'post_update'), f'{tick}: missing Level 6 actor-pass map')
        motion.observe(tick, phase, raw, planes, state['random_seed'], state['spawners'], handoff=handoff)
        handoff = None
        motion.check_typed(state, tick, phase, raw, orders)
    actor_pass.finish()
    scratch.finish()
    for name, digest in hashes.items():
        require(digest.hexdigest() == DOS[name], f'Level 6 {name} differs from DOS')
    require(inactive == INACTIVE, 'Level 6 debris slot lifetime differs')
    counts = effects.finish(DOS['damage'], **COUNTS)
    return dict(status='match', first=FIRST, last=LAST, frames=LAST - FIRST + 1, inactive=inactive,
                effects=counts, digests=DOS, **motion.report(), original_fidelity_claim=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(entry.replay_checked(args.exe, args.out, run, compare), sort_keys=True))
