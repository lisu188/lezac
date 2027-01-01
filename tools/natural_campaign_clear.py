"""Exercise the unseeded C++ campaign from startup through the Level 7 results."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from campaign_effect_playback import CampaignEffects
from level7_boss_links import BossLinks
import campaign_actor_backing as backing
from level7_boss_motion import BossMotion, CLEANUP, DEFEAT, DOS_CLOCK, FIRST
import natural_level5_entry as campaign
from level1_fidelity import (ASSETS, fnv1a64, integer, read_ppm, read_route, require, safe_file,
                             sha256, strict_json, validate_state)
from level7_campaign_timers import TimedActors
from natural_level2 import cpp_damage

ROUTE = campaign.ROOT / 'tests/fixtures/natural_campaign_clear.route'
ROUTE_SHA = 'fff85c863be809dcb0e4973f39dcdaa24e45ec5fdb63d55020a5c4e2cb444480'
# Level 7 gameplay: independent DOS observation, see docs/recovery/natural_campaign_clear.md.
DOS_RGB_SHA = 'c325bbdf0c821fc2efc93dabe3573a51832d4074fc095577e9f2db14f78c5264'
DOS_STATE_SHA = '020b98d7e9182b9dd9ca7f25eab860c981c691fe2415629e604e2acdc30efd7a'
DOS_BACKING_SHA = '27666ba461ac22083a6a8ec66e87fb5ea3d608a0c6a173b5b900df81c5dbe63a'
DOS_DAMAGE_SHA = 'b6b5817838d11db9bebd0c657fb7a4a4c84e291f7848dca10a09dec5469992fa'
# Derived from original pre-update object planes, not a sampled mid-frame DS word.
DOS_HIT_CELLS_SHA = 'a23b1b5b62b80e8055a41d05b28a74c262714b1d39d0a8f585db199ba00aff4c'
DOS_HEAD_DEBITS_SHA = '2fec9a3294287e119ba8e352088f687ebdb8c6a046755515fe562e1c03406ffc'
DOS_SCRATCH_SHA = '97929d692046a8ab7c371d6882ba9d6a2b059c7f5d7cad1558ebaebebc4e0fa9'
# Elapsed hundredths have different inputs: observed DOS clock vs. the pinned step.
DOS_ELAPSED_SHA = 'bb49e1c4003af4bc03b465e7a24ac3f530a6d34d1aba2067f56160ef9a242e7d'
CPP_ELAPSED_SHA = 'c9ffa6ebda837f5c8cf8597ac37142402c52e50161ca73184934117b2d9ac409'
# Instruction replay of the captured presentation states, not a third DOS capture.
CPU_HANDOFF_SHA = '0c9dba1ec81f7646fed8ea1aa44e08ff6502c333e5a680f9556cd27f039a65be'
CPU_LIVE_SHA = '45c9e2d74fe9cdd886a4775c3b79c43b18db13a6a4a3831bf31a36d4ecdb3d49'
CPU_CURSOR_SHA = '8d5d49951089dd6c87ef4d115314b0306dba287290f7dac9a2d244708ba741f3'
CPU_INK_SHA = '719b93bcb5caf321b1b472036c8b740dbeceda7cf826ea52bf81d7373c1e6f61'
# C++ result ticks only. natural_final_score.py checks the separate DOS drawing events.
# The final HUD advance is visible under the result text at ticks 23813..23996.
CPP_RESULTS_SHA = '27c57567c649998073d2c9c49435b3e548c8213bc4a7c2fa688b0b6187b3154a'
PICKUP, CLEAR, LAST = 23758, 23812, 24165
RESULTS = ((42, 5690), (34, 17970), (58, 46290), (42, 57640),
           (58, 80010), (66, 125210), (41, 152980))


def check_results(path):
    with path.open(encoding='ascii') as stream:
        require(strict_json(stream.readline()) == dict(kind='header', schema='lezac.level1.result-reels.v1',
                boundary='prepared-score-then-after-delayed-rng', original_fidelity_claim=False),
                'result reel header differs')
        index = 0
        for level, (size, score) in enumerate(RESULTS, 1):
            for i in range(size):
                sample = strict_json(stream.readline())
                state = sample['state']
                validate_state(state)
                player = state['players'][0]
                settled = i == size - 1
                require(sample['kind'] == 'sample' and sample['sample'] == index and sample['player'] == 1
                        and state['level'] == level and player['hud_score'][1] == (2 if settled else 1)
                        and (not settled or player['score'] == score), f'Level {level} result {i} differs')
                index += 1
        require(strict_json(stream.readline()) == dict(kind='complete', samples=index, original_fidelity_claim=False)
                and not stream.read(1), 'result reel footer differs')


def check_update(tick, state, flags):
    player = state['players'][0]
    kinds = [actor['identity'][0] for actor in state['monsters']]
    if tick < DEFEAT:
        require(kinds == [30] + [31] * 6, f'{tick}: expected the live boss and six segments')
    elif tick < CLEANUP:
        require(kinds and all(kind == 14 for kind in kinds) and (tick != DEFEAT or len(kinds) == 7),
                f'{tick}: boss conversion or cleanup differs')
    else:
        require(not kinds, f'{tick}: boss debris survived cleanup')
    require(player['health'][0] == (2 if tick < 22932 else 1), f'{tick}: player health differs')
    require(state['progress'][0] == int(tick >= PICKUP) and state['progress'][2:5] == [1, 10, 330]
            and flags == [int(tick > PICKUP), int(tick >= 22543)], f'{tick}: final objectives differ')
    require(state['flow'][0] == 0 and state['flow'][2:5] == [0, 0, int(tick >= CLEAR)],
            f'{tick}: final level flow differs')
    if tick == CLEAR:
        require(state['progress'][1] == 172 and not state['collapse'] and player['score'] == 151260,
                'final settlement differs')
    if tick == LAST:
        require(state['flow'][5] == 1 and player['score'] == RESULTS[-1][1], 'final score not settled')


def boss_scratch(row):
    pair = row.get('boss_scratch')
    require(isinstance(pair, list) and len(pair) == 2 and
            integer(pair[0], 0, 65535) and integer(pair[1], 0, 255),
            f"{row['tick']} {row['phase']}: invalid boss scratch")
    return pair


def elapsed_sample(tick, cursor):
    return (DOS_CLOCK + tick - FIRST) % 30 == 0 and cursor != 0x9db4


def observe_scratch(shared, elapsed, tick, present, post):
    cursor, ink = present
    # 7903 samples elapsed centiseconds every 30 updates. Dirty HUD digits
    # can replace that word before presentation. Keep both streams exact.
    timed = elapsed_sample(tick, cursor)
    (elapsed if timed else shared).update(struct.pack('<HH', tick, cursor))
    shared.update(struct.pack('<HBHB', tick, ink, *post))


def head_contact(state, raw):
    """The typed y is the collision origin, not the sprite's physical y."""
    head = 2 * 38
    pos = state['monsters'][0]['position']
    require(raw[head + 1] == 6 and raw[head + 14:head + 16] == bytes((5, 4))
            and isinstance(pos, list) and len(pos) == 3 and all(type(n) is int for n in pos),
            'invalid head geometry')
    x, y, hotspot = pos
    visual = struct.unpack_from('<HH', raw, 32 * 38 + 6 * 8)
    require(visual == (x, y + hotspot) and struct.unpack_from('<b', raw, head + 20)[0] == hotspot,
            'head position differs from physical visual')
    tiles = bytes.fromhex(state['tiles_hex'])
    width, height = state['dimensions']
    require((width, height) == (140, 52) and len(tiles) == width * height
            and 0 <= x // 8 <= width - 5 and 0 <= y // 8 <= height - 4,
            'head box outside Level 7')
    base = y // 8 * width + x // 8
    cells = [at for row in range(base, base + width * 4, width)
             for at in (row, row + 2, row + 4) if tiles[at] == 117]
    if not cells:
        return 0, 0, 0, 0
    cell = cells[-1]
    matches = [(slot, f[8]) for slot, f in enumerate(state['flames'], 1) if f[0] == cell]
    require(matches, 'sampled head cell has no flame')
    owner, mass = matches[-1]
    return cell, owner, mass, len(cells) * (2 if mass > 1 else 1)


def head_debit(tick, contact, before, raw, scratch):
    """Bind the physical handoff before the player pass can reuse the scratch."""
    cell, owner, mass, amount = contact
    cursor, debit = scratch
    hp, reserve = before
    left = reserve - int(amount > hp)
    fatal = left < 0
    head = 2 * 38
    after = raw[head + 36], raw[head + 2]
    # The fatal path replaces the winning slot with the defeat sound request.
    require(debit == amount, f'{tick}: head debit differs')
    if amount:
        require(int.from_bytes(raw[-2:], 'little') == cell and cursor == (61 if fatal else owner),
                f'{tick}: final cell or winning slot differs')
    require(fatal == (tick == DEFEAT) and raw[head] == (14 if fatal else 30)
            and after == ((hp - amount) & 255, 60 if fatal else left),
            f'{tick}: head health or conversion differs')
    return struct.pack('<HH7B', tick, cell, owner, mass, debit, hp, reserve, *after)


def check_live_segments(row, raw):
    tick, phase, state = row['tick'], row['phase'], row['state']
    if phase not in backing.PHASES or tick > DEFEAT or (tick == DEFEAT and phase == 'post_update'):
        return
    # Player one and the reserved second player precede the head and six
    # segments. The first presentation still carries the GRAN loader byte.
    clock = DOS_CLOCK + tick - FIRST
    expected = 250 - ((clock - int(phase == 'present')) & 1)
    if tick == FIRST and phase == 'present':
        expected = 6
    offset = 2 * 38
    require(len(state['monsters']) == 7 and raw[offset] == 30 and raw[offset + 21] == 6,
            f'{tick} {phase}: boss group differs')
    head, *segments = state['monsters']
    counters = head['health'][0], head['health'][2]
    require(head['identity'][:2] == [30, 6] and head['order'] == 1 and
            all(type(value) is int for value in counters) and
            counters == (raw[offset + 36], raw[offset + 2]),
            f'{tick} {phase}: live boss counters differ')
    for slot, monster in enumerate(segments, start=3):
        offset = slot * 38
        require(monster['identity'][:2] == [31, 5] and raw[offset] == 31 and raw[offset + 21] == 5,
                f'{tick} {phase}: segment in slot {slot} differs')
        require(monster['health'][2] == raw[offset + 2] == expected,
                f'{tick} {phase}: segment timer in slot {slot} differs')


def campaign_rows(case, *, first, last, level, clear, route_sha):
    """Validate both scout streams in lockstep, including result-only frames."""
    route = case / 'route.txt'
    require(sha256(route) == route_sha, 'campaign input differs')
    settings, events = read_route(route, campaign_start=first)
    run = case / 'run'
    count = 0
    checkpoints = 4 * (clear - first + 1) + 3 * (last - clear)
    with (run / 'trace.jsonl').open(encoding='ascii') as stream, \
            backing.open_storage(case, first, checkpoints) as read_storage:
        h = strict_json(stream.readline())
        require(h['kind'] == 'header' and h['source'] == 'cpp' and h['ticks'] == settings['ticks'] == last
                and h['schema'] == 'lezac.level1.scout.v1' and h['candidate_only'] is True
                and h['phase_model'] == 'cpp-pre-actors-v2' and h['state_scope'] == 'level1-observations-v2'
                and h['hud_completion_source'] == 'live-presentation-state-v1'
                and (h['width'], h['height']) == (320, 200)
                and all(h[k] == v for k, v in settings.items())
                and h['asset_fnv1a64'] == {n: fnv1a64((campaign.ROOT / n).read_bytes()) for n in ASSETS}
                and h['capture_from_tick'] == first and h['route_fnv1a64'] == fnv1a64(route.read_bytes())
                and h['actor_storage_mode'] == 'production-owned' and h['legacy_actor_seed_adapter'] is False
                and h['damage_storage'] == 'retained-damage-v1'
                and h['input_model'] == 'sdl-events-original-intro-wait-v1' and h['original_fidelity_claim'] is False,
                'campaign replay header differs')
        previous = None
        for tick in range(first, last + 1):
            # Result screens continue to draw, but no longer run nonplayer updates.
            phases = (('input', 'present', 'after_nonplayers', 'post_update') if tick <= clear
                      else ('input', 'present', 'post_update'))
            for phase in phases:
                row = strict_json(stream.readline())
                state = row['state']
                require(row['kind'] == 'checkpoint' and (row['tick'], row['phase']) == (tick, phase)
                        and (previous is None or row['seq'] == previous + 1)
                        and row['time_ms'] == (tick - 1) * settings['step_us'] // 1000
                        and ('damage_storage_hex' in row) == (phase in backing.PHASES)
                        and row['events'] == events.get(tick - 1, []) and state['level'] == level
                        and state['player_count'] == 1, f'{tick} {phase}: campaign trace differs')
                previous = row['seq']
                raw, orders = read_storage(row)
                if phase == 'present':
                    require(row['frame'] == f'frame_{tick:06d}.ppm', f'{tick}: frame name differs')
                if phase == 'post_update':
                    validate_state(state)
                yield row, raw, orders
                count += 1
        footer = strict_json(stream.readline())
        require(footer['kind'] == 'complete' and footer['ticks'] == last and footer['frames'] == last - first + 1
                and footer['checkpoints'] == previous + 1 and footer['capture_from_tick'] == first
                and footer['candidate_only'] is True and footer['port_functionally_complete'] is False
                and footer['retained_checkpoints'] == count and footer['events'] == sum(map(len, events.values()))
                and footer['original_fidelity_claim'] is False and not stream.read(1), 'campaign footer differs')


def actor_pass_sample(tick, raw, state):
    # The unmodified program reaches 7EEA before either player call. Match
    # its two map planes in native byte order, including unoccupied cells.
    require(integer(tick, FIRST, CLEAR) and len(raw) == 1612 and
            state['logic_tick'] == DOS_CLOCK + tick - FIRST and state['dimensions'] == [140, 52] and
            integer(state['random_seed'], 0, 0xffffffff), f'{tick}: invalid Level 7 handoff header')
    tiles, words = bytes.fromhex(state['tiles_hex']), bytes.fromhex(state['words_hex'])
    require(len(tiles) == 7280 and len(words) == 14560, f'{tick}: invalid Level 7 handoff planes')
    return struct.pack('<H', tick) + raw + struct.pack('<I', state['random_seed']) + tiles + words


class ActorPass:
    """Compare the pre-player snapshot to the original instructions at 7EEA."""

    def __init__(self):
        self.actors = hashlib.sha256()
        self.damage = hashlib.sha256()
        self.cursor = hashlib.sha256()
        self.ink = hashlib.sha256()

    def observe(self, tick, raw, state, present, scratch):
        self.actors.update(actor_pass_sample(tick, raw, state))
        self.damage.update(json.dumps(cpp_damage(state), sort_keys=True, separators=(',', ':')).encode('ascii'))
        # A clock value carried unchanged is still verified by CPP_ELAPSED_SHA.
        # Include every other word in the common CPU digest, even at a clock poll.
        if not (elapsed_sample(tick, present[0]) and scratch[0] == present[0]):
            self.cursor.update(struct.pack('<HH', tick, scratch[0]))
        self.ink.update(struct.pack('<HB', tick, scratch[1]))

    def finish(self):
        require(self.actors.hexdigest() == CPU_HANDOFF_SHA, 'Level 7 handoff differs from original instruction replay')
        require(self.damage.hexdigest() == CPU_LIVE_SHA, 'Level 7 handoff damage differs')
        require(self.cursor.hexdigest() == CPU_CURSOR_SHA and self.ink.hexdigest() == CPU_INK_SHA,
                'Level 7 handoff scratch differs')


def check_case(case):
    run = case / 'run'
    check_results(run / 'result_reels.jsonl')
    pixels = hashlib.sha256()
    result_pixels = hashlib.sha256()
    gameplay = hashlib.sha256()
    storage = hashlib.sha256()
    actor_pass = ActorPass()
    hit_cells = hashlib.sha256()
    debits, shared, elapsed = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    hp_before = contact = last_cell = present = None
    effects = CampaignEffects((campaign.ROOT / 'PROVA.SPR').read_bytes(), FIRST, DOS_CLOCK, defeat=DEFEAT)
    links = BossLinks(effects.descriptors)
    motion = BossMotion(effects.descriptors)
    timers = TimedActors(effects.descriptors, defeat=DEFEAT)
    count = 0
    for row, raw, orders in campaign_rows(case, first=FIRST, last=LAST, level=7, clear=CLEAR, route_sha=ROUTE_SHA):
        tick, phase, state = row['tick'], row['phase'], row['state']
        check_live_segments(row, raw)
        if phase == 'input':
            require('boss_scratch' not in row, f'{tick}: unexpected input scratch')
        else:
            scratch = boss_scratch(row)
            if phase == 'present':
                present = scratch
            elif phase == 'post_update' and tick <= CLEAR:
                observe_scratch(shared, elapsed, tick, present, scratch)
        if tick <= DEFEAT:
            # Final DS:2072 is reused by later calls. Observe the App at
            # the nonplayer handoff, selecting hits by the two DOS-backed
            # HP samples (actor slot two, byte 36), including the fatal hit.
            if phase == 'present':
                contact = head_contact(state, raw)
                hp_before = raw[2 * 38 + 36], raw[2 * 38 + 2]
            elif phase == 'after_nonplayers':
                last_cell = raw[-2:]
                debits.update(head_debit(tick, contact, hp_before, raw, scratch))
            elif phase == 'post_update' and raw[2 * 38 + 36] != hp_before[0]:
                hit_cells.update(tick.to_bytes(2, 'little') + last_cell)
        if tick <= CLEAR:
            if phase == 'present':
                before, tiles, seed = raw, bytes.fromhex(state['tiles_hex']), state['random_seed']
            elif phase == 'after_nonplayers':
                handoff = raw, state['random_seed']
                links.step(tick, DOS_CLOCK + tick - FIRST, before, raw, live=tick < DEFEAT)
                debit = contact[3] if tick <= DEFEAT else 0
                motion.step(tick, before, raw, tiles, seed, state['random_seed'], debit, actor_pass=True)
            elif phase == 'post_update':
                timers.step(tick, DOS_CLOCK + tick - FIRST, before, raw, tiles, seed,
                            state['random_seed'], handoff=handoff)
        if tick <= CLEAR and phase in backing.PHASES:
            effects.observe(row, raw, orders)
            projection = dict(campaign.projection(state), level=state['level'],
                              width=state['dimensions'][0], height=state['dimensions'][1],
                              collapse=len(state['collapse']), flags=row['hud_completion'])
            # The App serializes whole pixel positions as floats; fractions have separate bytes.
            require(all(type(v) in (int, float) and v == int(v) for v in projection['xy']),
                    f'{tick} {phase}: nonintegral pixel position')
            projection['xy'] = [int(v) for v in projection['xy']]
            gameplay.update(json.dumps(projection, sort_keys=True, separators=(',', ':')).encode('ascii'))
            storage.update(raw)
        if phase == 'after_nonplayers':
            validate_state(state)
            actor_pass.observe(tick, raw, state, present, scratch)
        if phase == 'present':
            digest = pixels if tick <= CLEAR else result_pixels
            digest.update(read_ppm(safe_file(run, row['frame'])))
        if phase == 'post_update':
            check_update(tick, state, row['hud_completion'])
        count += 1
    require(pixels.hexdigest() == DOS_RGB_SHA, 'Level 7 gameplay pixels differ from DOS')
    require(gameplay.hexdigest() == DOS_STATE_SHA, 'Level 7 gameplay or map differs from DOS')
    require(storage.hexdigest() == DOS_BACKING_SHA, 'Level 7 physical actor records differ from DOS')
    actor_pass.finish()
    require(hit_cells.hexdigest() == DOS_HIT_CELLS_SHA, 'Level 7 boss hit cells differ from DOS planes')
    require(debits.hexdigest() == DOS_HEAD_DEBITS_SHA, 'Level 7 head debits differ from DOS')
    require(shared.hexdigest() == DOS_SCRATCH_SHA, 'Level 7 shared scratch differs from DOS')
    require(elapsed.hexdigest() == CPP_ELAPSED_SHA, 'Level 7 fixed-step elapsed words changed')
    require(result_pixels.hexdigest() == CPP_RESULTS_SHA, 'C++ final score frames changed')
    totals = effects.finish(DOS_DAMAGE_SHA, placements=56, boundaries=3386, bombs=5064, markers=58,
                            transients=14029, flames=8896, converted=1298, debris=79479, collapse=9226)
    return dict(levels=len(RESULTS), score=RESULTS[-1][1], frames=LAST - FIRST + 1,
                boss_links=links.finish(), boss_motion=motion.finish(), timed=timers.finish(),
                checkpoints=count, effects=totals, original_fidelity_claim=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = campaign.replay_checked(args.exe, args.out,
            lambda exe, case: campaign.run_pinned_route(exe, case, ROUTE, ROUTE_SHA,
                                                        first=FIRST, campaign=True, damage_storage=True),
            check_case)
    print(json.dumps(result, sort_keys=True))
