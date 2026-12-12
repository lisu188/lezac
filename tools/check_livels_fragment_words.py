#!/usr/bin/env python3
"""Check shipped fragment IDs and the initial above-object predicate in LIVELS.SCH.

The static count answers only "how many bomb-object tiles have a qualifying
word directly above them at load time?" It does not predict runtime contacts.
All five Level 1 objects have fragment IDs themselves, but none has a qualifying
word above it. The two-player DOS run still reaches 3D2D on Level 1.

The historical decoder is also a hash-pinned input to the original physics
fixtures. Import its decoding and counting functions, not its old CLI claim.
"""
import argparse
from collections import Counter
from pathlib import Path

from scan_livels_debris_sites import (
    BOMB_OBJECT_HI, BOMB_OBJECT_LO, EXPECTED_BOMB_OBJECTS, EXPECTED_DIMENSIONS,
    EXPECTED_SEEDABLE, EXPECTED_TOTAL_TILES, SEEDABLE_WORD_HI, SEEDABLE_WORD_LO,
    load_levels, scan,
)

FRAGILE_WORD_LO = 0x7FBD
EXPECTED_FRAGILE = [5, 2, 4, 4, 4, 0, 7]


def verify_fragment_words(level: dict, number: int) -> tuple[int, int]:
    """Check the two ID ranges independently of the above-cell scan."""
    next_id = SEEDABLE_WORD_LO
    extras = Counter()
    fragile = []
    for cell, (tile, word) in enumerate(zip(level["tiles"], level["words"], strict=True)):
        bomb = BOMB_OBJECT_LO <= tile <= BOMB_OBJECT_HI
        if SEEDABLE_WORD_LO <= word < FRAGILE_WORD_LO:
            if word != next_id:
                raise RuntimeError(f"level {number} cell {cell}: expected ID {next_id:#x}, got {word:#x}")
            next_id += 1
            if not bomb:
                extras[tile] += 1
        elif bomb:
            raise RuntimeError(f"level {number} cell {cell}: missing object fragment ID")
        elif FRAGILE_WORD_LO <= word <= SEEDABLE_WORD_HI:
            fragile.append(word)

    if next_id != level["field_a"]:
        raise RuntimeError(f"level {number}: field A is not the next fragment ID")
    if extras != ({0x47: 3, 0x48: 8, 0x49: 6} if number == 6 else {}):
        raise RuntimeError(f"level {number}: unexpected non-object fragment tiles {extras}")
    # Fragile IDs are contiguous too, but are not generally in map order.
    if sorted(fragile) != list(range(FRAGILE_WORD_LO, FRAGILE_WORD_LO + EXPECTED_FRAGILE[number - 1])):
        raise RuntimeError(f"level {number}: unexpected fragile IDs")
    return next_id - SEEDABLE_WORD_LO, len(fragile)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check shipped fragment IDs and initial above-object words.")
    parser.add_argument("levels", nargs="?", type=Path,
                        default=Path(__file__).resolve().parent.parent / "LIVELS.SCH")
    args = parser.parse_args()

    levels = load_levels(args.levels)
    if len(levels) != 7:
        raise RuntimeError(f"expected 7 shipped levels, decoded {len(levels)}")

    dims = [(lv["width"], lv["height"]) for lv in levels]
    total_tiles = sum(w * h for w, h in dims)
    if dims != EXPECTED_DIMENSIONS or total_tiles != EXPECTED_TOTAL_TILES:
        raise RuntimeError(
            f"level decode mismatch: dims={dims} total_tiles={total_tiles}")

    objects = []
    seedable = []
    ordinary_ids = fragile_ids = 0
    for number, level in enumerate(levels, 1):
        ordinary, fragile = verify_fragment_words(level, number)
        ordinary_ids += ordinary
        fragile_ids += fragile
        obj, seed = scan(level)
        objects.append(obj)
        seedable.append(seed)

    if objects != EXPECTED_BOMB_OBJECTS or seedable != EXPECTED_SEEDABLE:
        raise RuntimeError(
            f"scan drifted: bomb_objects={objects} seedable={seedable}")

    print(
        "livels_debris_sites=ok "
        f"levels={len(levels)} total_tiles={total_tiles} "
        f"bomb_objects={','.join(str(v) for v in objects)} "
        f"bomb_objects_total={sum(objects)} "
        f"seedable={','.join(str(v) for v in seedable)} "
        f"seedable_total={sum(seedable)} "
        f"level1_seedable={seedable[0]} scope=initial_above_cell "
        f"ordinary_ids={ordinary_ids} fragile_ids={fragile_ids} "
        "visual_claim=0"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
