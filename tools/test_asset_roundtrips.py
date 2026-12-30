"""Exercise the raw/JSON comparison commands with both asset selectors and neither."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ("BOMPAL.PAL", "SFONLEF.ZBG", "CARO.CAR", "BOMOMIMK.SPR", "PROVA.SPR",
          "FONTS.SPR", "PROEFS.SON", "RECS.DAT", "GRAN.MST", "LIVELS.SCH")
PALETTE = "raw palette data does not match JSON resources"
CASES = (
    ("core-resource", "BOMPAL.PAL", "colors", 765, PALETTE),
    ("core-resource", "SFONLEF.ZBG", "palette", 765, PALETTE),
    ("core-resource", "SFONLEF.ZBG", "pixel_rows_hex", -1, "raw background data does not match JSON resource"),
    ("core-resource", "CARO.CAR", "tiles", -1, "raw tile data does not match JSON resource"),
    *(("sprite", name, "sprites", -1, f"{name} raw/json sprite payload mismatch")
      for name in ("BOMOMIMK.SPR", "PROVA.SPR", "FONTS.SPR")),
    ("son", "PROEFS.SON", "records", -1, "PROEFS.SON raw/json payload mismatch"),
)


def change_json(original, field):
    document = json.loads(original)
    entries = document[field]
    if field in ("colors", "palette"):
        entries[-1]["rgb8"][0] ^= 1
    else:
        if field == "records":
            group, key = entries[-1], "bytes_hex"
        else:
            group, key = (entries if field == "pixel_rows_hex" else entries[-1]["rows_hex"]), -1
        pixels = bytearray.fromhex(group[key])
        pixels[-1] ^= 1
        group[key] = pixels.hex(" ")
    return json.dumps(document, indent=2).encode("ascii")


def check(exe, folder):
    env = dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_AUDIO_DRIVER="dummy",
               SDL_VIDEODRIVER="dummy", SDL_VIDEO_DRIVER="dummy")
    env.pop("LEZAC_LOAD_JSON_ASSETS", None)
    env.pop("LEZAC_LOAD_ORIGINAL_ASSETS", None)
    modes = {"default": env, "raw": dict(env, LEZAC_LOAD_ORIGINAL_ASSETS="1"),
             "json": dict(env, LEZAC_LOAD_JSON_ASSETS="1")}
    failures = []
    output = {}

    def run(command, case, reason=None):
        for mode, environment in modes.items():
            proc = subprocess.run([exe, f"--debug-{command}-raw-roundtrip"],
                                  cwd=folder, env=environment, timeout=30, capture_output=True, text=True)
            if reason is None:
                marker = command.replace("-", "_") + "_raw_roundtrip=ok "
                if (proc.returncode == 0 and proc.stdout.startswith(marker) and not proc.stderr
                        and proc.stdout == output.setdefault(command, proc.stdout)):
                    continue
            elif proc.returncode == 1 and not proc.stdout and proc.stderr.strip() == f"fatal: {reason}":
                continue
            failures.append(f"{case} {mode}: {proc.returncode} {proc.stderr.strip()} {proc.stdout[:55]}")

    for name in ASSETS:
        shutil.copyfile(ROOT / name, folder / name)
        shutil.copyfile(ROOT / "src" / (name + ".json"), folder / (name + ".json"))
    for command in sorted({row[0] for row in CASES}):
        run(command, command)
    for command, name, field, offset, reason in CASES:
        raw = folder / name
        export = folder / (name + ".json")
        before = export.read_bytes()
        export.write_bytes(change_json(before, field))
        run(command, f"{name} JSON {field}", reason)
        export.write_bytes(before)

        # The final ZBG value contributes the last visible pixel, then crosses the screen end.
        original = raw.read_bytes()
        changed = bytearray(original)
        changed[offset] ^= 1
        raw.write_bytes(changed)
        run(command, f"{name} raw {field}", reason)
        raw.write_bytes(original)

    if failures:
        raise RuntimeError(f"{len(failures)} unexpected results:\n" + "\n".join(failures))
    print(f"asset_roundtrips=ok modes={len(modes)} commands={len(output)} mismatches={2 * len(CASES) * len(modes)}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="asset-roundtrips-") as directory:
        check(Path(sys.argv[1]).resolve(strict=True), Path(directory))
