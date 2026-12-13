"""Check the real App against pre-delay DOS frames, not a synthetic renderer."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from intro_frame import is_level1_intro

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/level_intro_trail.json"
FIXTURE_SHA = "c0c45c37cdbaf64ade9c53ae30d275bb89e4e7a8edef85211d43b31f0e774c22"
HEADER = b"P6\n320 200\n255\n"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def replay(exe, root, fixture, language, skip=False):
    expected = fixture["rgb_sha256"][language]
    start = 2 if language == "en" else 0
    ticks = start + len(expected) + 2
    route = root / ("skip" if skip else language)
    lines = ["LEZAC_LEVEL1_ROUTE_V1", f"seed {fixture['seed']}", f"ticks {ticks}",
             f"step_us {fixture['delay_ms'] * 1000}"]
    if start:
        lines.extend(["event 0 down l", "event 1 up l"])
    lines.extend([f"event {start} down 2", f"event {start + 1} up 2"])
    if skip:
        lines.extend(["event 5 down return", "event 6 up return"])
    lines.extend([f"event {ticks - 1} down return", "end"])
    route.write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    output = route.with_suffix(".out")
    result = subprocess.run(
        [exe, "--replay-level1", route, output], cwd=ROOT, timeout=25, check=True,
        stdout=subprocess.PIPE, text=True,
        env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy",
                 LEZAC_LOAD_JSON_ASSETS="0", LEZAC_LOAD_ORIGINAL_ASSETS="1"))
    require(result.stdout.startswith(f"level1_replay=ok ticks={ticks} frames={ticks + 1} "),
            f"{route.name} did not complete the expected replay")
    rows = [json.loads(line) for line in (output / "trace.jsonl").read_text().splitlines()]
    states = [r["state"] for r in rows if r.get("phase") == "post_update"]
    require(len(states) == ticks and rows[-1]["kind"] == "complete", "incomplete replay")
    # Include the blocking ReadKey screen one full delay after the last column.
    for step, digest in enumerate([*expected, expected[-1]], 1):
        tick = start + step
        state = states[tick - 1]
        require(state["flow"][3] == 1 and state["logic_tick"] == 0,
                f"{route.name} left intro during step {step}")
        frame = (output / f"frame_{tick:06d}.ppm").read_bytes()
        require(frame.startswith(HEADER) and len(frame) == len(HEADER) + 192000, "invalid PPM")
        rgb = frame[len(HEADER):]
        if skip and step > 5:
            digest = expected[-1]
        require(hashlib.sha256(rgb).hexdigest() == digest, f"{route.name} RGB mismatch at step {step}")
        if language == "it" and not skip:
            require(is_level1_intro(rgb) == (step != 1), f"scene recognition at step {step}")
            if step == 2:
                # Swap an actual index-27 pixel for the next legal ink.
                mutated = rgb.replace(b"\xa2\xa2\xa2", b"\xb6\xb6\xb6", 1)
                require(mutated != rgb and not is_level1_intro(mutated), "corrupted gray letter accepted")
    require(states[-1]["flow"][3] == 0 and states[-1]["logic_tick"] == 1,
            f"{route.name} failed to accept a fresh key at the waiting screen")


def main():
    fixture = json.loads(FIXTURE.read_text(encoding="ascii"))
    canonical = json.dumps(fixture, sort_keys=True, separators=(",", ":")).encode("ascii")
    require(hashlib.sha256(canonical).hexdigest() == FIXTURE_SHA, "original trail hashes changed")
    raw = (ROOT / "LEZAC.EXE").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == fixture["exe_sha256"], "unexpected original executable")
    for language, offset, text in (("it", 0xBA1A, b"preparati per il livello "),
                                   ("en", 0xC71A, b"now entering level ")):
        require(raw[offset:offset + 1 + len(text)] == bytes([len(text)]) + text, "Pascal caption mismatch")
        require(len(fixture["rgb_sha256"][language]) == len(text) + 1 + 5, "incomplete trail")
    exe = Path(sys.argv[1]).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="lezac-intro-") as work:
        for language in ("it", "en"):
            replay(exe, Path(work), fixture, language)
        replay(exe, Path(work), fixture, "it", skip=True)
    print("level_intro_trail=ok italian=31 english=25 waits=2 skip=5 wrong_ink_rejected=1")


if __name__ == "__main__":
    main()
