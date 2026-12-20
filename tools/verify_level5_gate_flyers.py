"""Verify the Level 5 exit actor digest from the two pinned DOS recordings."""
import argparse
import hashlib
import io
from pathlib import Path
import zipfile

from level1_fidelity import require
import level5_flyer_motion as flight
import natural_level6_entry as entry


def snapshots(folder, pins, archive):
    require(archive in pins, 'missing gate archive pin')
    for name, pin in pins.items():
        with (folder / name).open('rb') as stream:
            data = stream.read(32 * 1024 * 1024 + 1)
        require(len(data) <= 32 * 1024 * 1024 and hashlib.sha256(data).hexdigest() == pin,
                f'Level 5 gate source differs: {name}')
        if name == archive:
            packed = data
    return zipfile.ZipFile(io.BytesIO(packed))


def verify(threshold, handoff):
    ref = entry.original()
    entry.validate_rows(ref['gate'], entry.GATE_FIRST, entry.GATE_LAST)
    pins = ref['source_hashes']
    digest = hashlib.sha256()
    with snapshots(threshold, pins['threshold'], 'private-level5-entry.zip') as early, \
            snapshots(handoff, pins['handoff'], 'private-level5to6.zip') as late:
        for row in ref['gate']:
            tick = row['tick']
            for phase in ('present', 'post_update'):
                # At the join, compare both independent samples against the same
                # prefix and count the boundary only once. Unmapped DS may differ.
                if tick <= 15573:
                    ds = early.read(f'ds-{tick - entry.previous.FIRST + 1}-{phase}.bin')
                    if tick == 15573:
                        other = digest.copy()
                        flight.original_sample(other, tick, phase, ds, row[phase])
                if tick >= 15573:
                    ds = late.read(f'ds-5-{tick}-{phase}.bin')
                flight.original_sample(digest, tick, phase, ds, row[phase])
                if tick == 15573:
                    require(digest.digest() == other.digest(), f'{tick} {phase}: gate actor overlap differs')
    require(digest.hexdigest() == flight.GATE.actor_sha, 'original gate actor records differ')
    return digest.hexdigest()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('threshold', type=Path)
    parser.add_argument('handoff', type=Path)
    args = parser.parse_args()
    print(verify(args.threshold, args.handoff))
