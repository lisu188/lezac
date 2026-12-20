"""Replay the clock-bound N make/break schedule without restoring any player state."""

import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import capture_original_startup_held_fire as capture
import check_held_fire_capture as checker
from level1_fidelity import require, sha256

ROOT = capture.held.ROOT
FIXTURE = ROOT / "tests/fixtures/startup_held_fire_original"
# Separate DOSBox run: controlled initialization and normalized input, not IRQ screenshots.
RGB_SHA256 = "91c1f08fdc0048de190bbfa62b51c74906bda567a4a34e467032fa3c28e8aad8"
CONTEXT = ("frame", "rng", "required", "collected", "remaining", "objective", "gate")


def pinned_trace():
    compressed = (FIXTURE / "hold_through.txt.gz").read_bytes()
    raw = (FIXTURE / "hold_through.json").read_bytes()
    require(hashlib.sha256(compressed).hexdigest() == "809e7bf01622fc97b1ecd313f7ea9ea35bc368cfbd45eba8ff707ee6f494da39",
            "physical IRQ capture changed")
    require(hashlib.sha256(raw).hexdigest() == "37a20b6414f30cf9d031711821940a5625acdc199d2daf2ce3d4f1cd6c440c11",
            "startup clock metadata changed")
    text = gzip.decompress(compressed).decode("ascii")
    require(hashlib.sha256(text.encode("ascii")).hexdigest() == "3df12c8484fc780c0d4c90f9506915d38be00c2ad6cb92f7dbe159010a0452a0",
            "physical IRQ trace changed")
    return json.loads(raw), text


def gameplay_route(seed, rows):
    # Gameplay tick zero is the first update after acknowledging the intro.
    lines = ["LEZAC_LEVEL1_ROUTE_V1", f"seed {seed}", f"ticks {len(rows)}", "step_us 40800"]
    makes = breaks = 0
    for tick, row in enumerate(rows):
        require(int(row["frame"]) == int(row["seq"]) == tick + 1, "discontinuous gameplay samples")
        new_makes, new_breaks = int(row["makes"]), int(row["breaks"])
        require(makes <= new_makes and breaks <= new_breaks and
                (new_makes == makes or (not breaks and new_breaks == breaks)), "ambiguous IRQ order")
        for index in range(makes, new_makes):
            lines.append(f"event {tick} {'repeat' if index else 'down'} n")
        if new_breaks != breaks:
            require(new_breaks == 1 and makes > 0, "unexpected N release")
            lines.append(f"event {tick} up n")
        makes, breaks = new_makes, new_breaks
    require((makes, breaks) == (267, 1), "wrong physical make/break totals")
    return "\n".join([*lines, "end", ""])


def expected_records(rows):
    deaths = 0
    for row in rows:
        # The death hook follows presentation; the next sample retains its exact context.
        if int(row["death_count"]) != deaths:
            deaths += 1
            require(int(row["death_count"]) == deaths and int(row["death_frame"]) == int(row["frame"]) - 1,
                    "death hook did not follow the preceding presentation")
            yield "death", [int(row["death_" + key]) for key in (*CONTEXT, "player")]
        flags = bytes.fromhex(row["flags"])
        bank = bytes.fromhex(row["hardware"])
        values = [int(row[key]) for key in (*CONTEXT, "fallback", "count", "level", "makes", "breaks")]
        values.extend((*flags[1:3], *flags[5:9], bank[3], bank[8]))
        for key in ("ammo", "selected", "p1", "visual"):
            values.extend(bytes.fromhex(row[key]))
        yield "sample", values
    require(deaths == 1, "expected exactly one death")


def check_records(rows, output):
    expected = list(expected_records(rows))
    records = output.splitlines()
    require(len(records) == len(expected), "wrong number of session callbacks")
    for line, (tag, values) in zip(records, expected):
        where = f"{tag} frame {values[0]}"
        fields = line.split()
        require(len(fields) == len(values) + 1 and fields[0] == tag, f"wrong callback or length at {where}")
        for column, (actual, original) in enumerate(zip(fields[1:], values)):
            require(actual == str(original), f"{where} column {column}: C++ {actual} != DOS {original}")


def check_pixels(path):
    require(path.stat().st_size == 290 * 320 * 200 * 3 and sha256(path) == RGB_SHA256,
            "RGB stream differs from the controlled original capture")


def stream_replay(executable, route, rgb):
    env = dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")
    with rgb.open("xb") as frames:
        result = subprocess.run([executable.resolve(), route, "--rgb-stdout"], cwd=ROOT, env=env,
                                stdout=frames, stderr=subprocess.PIPE, timeout=60, encoding="ascii",
                                errors="backslashreplace")
    require(result.returncode == 0, f"held-fire replay exited {result.returncode}: {result.stderr[-400:]}")
    return result.stderr


def replay(executable):
    context, text = pinned_trace()
    summary = capture.validate_context(context, text)
    rows = [row for tag, row in checker.parse(text) if tag == "sample"]
    require((len(rows), summary["dying_seq"], summary["resumed_seq"]) == (290, 206, 266),
            "unexpected original reentry interval")
    with tempfile.TemporaryDirectory(prefix="lezac-startup-held-") as directory:
        route = Path(directory) / "gameplay.route"
        rgb = Path(directory) / "frames.rgb"
        route.write_bytes(gameplay_route(summary["startup_rng"], rows).encode("ascii"))
        check_records(rows, stream_replay(executable, route, rgb))
        check_pixels(rgb)
    print(f"startup_held_replay=ok frames={len(rows)} makes={summary['makes']} breaks={summary['breaks']} "
          f"death={rows[-1]['death_frame']} resumed={summary['resumed_seq']} rgb_pixels={len(rows) * 320 * 200}")


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
