"""Compare typed title pages and score returns with their original DOS sessions."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile


# Language, title key and page. Each stream ends in a separate blocking ReadKey.
EXPECTED = {
    "0-i-0.rgb": (357, "21883a7c1c884b30fe3eaa387625200739628c009f7ff5823505ce76b807de0a"),
    "0-i-1.rgb": (325, "99721404aa9cef79fda8a7d0123c7199ca891d5ebbf2736904d684ad1c168a49"),
    "0-z-0.rgb": (499, "84027d254f230a528d463cefb5a6f641bf3bba7f16b8a7eddbc512e46f2a97b3"),
    "0-z-1.rgb": (567, "354d665d5260c87a34b591a964cd7b956fef82094454f9aeb32fbf9ae86a3642"),
    "1-i-0.rgb": (349, "7f0e8728e1576d792507da3b92c8b7061b21b3137431fb5aaf6a9a0ae2a3040d"),
    "1-i-1.rgb": (277, "7d10bc501c242f7416580665842a65427be68d9614383708235fc3c5b2b1eab8"),
    "1-z-0.rgb": (486, "656849128fe117b0c56dad45d2d298f38640efe74e57f4e3d93bc58db0bc4617"),
    "1-z-1.rgb": (508, "7b05e86df2b4660b6589190dd95e137538c23f430f1bccccf118619a7e764c68"),
}

# R, the title fade and the title text. Omit only the 34 zero-delay writes.
RECORDS = {
    "it-records.rgb": (184, "281e2d2d70391ba35086c7fb3f3a92d7062d0992b06444e7ae556feffca48597"),
    "it-fade.rgb": (64, "0d62ce194fbec9515b347f7ba868988c7a0e84e2ec236cec684ea58abeb8e2ec"),
    "it-title.rgb": (159, "148f99fd3d4775661e63eae908ec1f8481ed14f9e53661bbd2ba3f803b319e5f"),
    "en-records.rgb": (184, "091d8d2b6cc7f1b27bbf9711d8753687cf2bdbb2e9a504ec07aa06c53c96ad28"),
    "en-fade.rgb": (64, "0d62ce194fbec9515b347f7ba868988c7a0e84e2ec236cec684ea58abeb8e2ec"),
    "en-title.rgb": (156, "d63c0da438a916bbe15eb4d594f5230944bd37d3983c2cb39e2f4da2e1efd644"),
    "skip-records.rgb": (150, "1e134732174f1804d84e294e261b1951c4057a97fa4a779f89b4d569b9b2d4e8"),
    "skip-fade.rgb": (64, "0d62ce194fbec9515b347f7ba868988c7a0e84e2ec236cec684ea58abeb8e2ec"),
    "skip-title.rgb": (156, "d63c0da438a916bbe15eb4d594f5230944bd37d3983c2cb39e2f4da2e1efd644"),
}

# Intro, Game Over and the next title in one original session. The third
# ending suppresses nine and ten delays; keep the blocking waits.
GAME_OVER = {
    "solo-intro.rgb": (32, "c1ee5d15f6295839d344e286ab5ec287148ca324c6ddc88dd62653caa9566703"),
    "solo-over.rgb": (36, "9979bf9762ad4f43d2c7750a3a4b0dd4d11755f6b277a32c8297f8f88e2c12f8"),
    "solo-fade.rgb": (64, "0d62ce194fbec9515b347f7ba868988c7a0e84e2ec236cec684ea58abeb8e2ec"),
    "solo-title.rgb": (159, "148f99fd3d4775661e63eae908ec1f8481ed14f9e53661bbd2ba3f803b319e5f"),
    "duo-intro.rgb": (26, "817cf512f9428caade10b76abe9e7c9f12f2ecca7e88e1144034b576c873e494"),
    "duo-over.rgb": (31, "3e33ad97c4214242706168e17978613333888b01f29dc1c944a7c78998643229"),
    "duo-fade.rgb": (64, "0d62ce194fbec9515b347f7ba868988c7a0e84e2ec236cec684ea58abeb8e2ec"),
    "duo-title.rgb": (156, "d63c0da438a916bbe15eb4d594f5230944bd37d3983c2cb39e2f4da2e1efd644"),
    "skip-intro.rgb": (26, "9622a81f37f60ea265f03074ff5d5f396db27f39e0f1cead63e52b2d70c6acb6"),
    "skip-over.rgb": (12, "c86c1ed929853140401ac685df8f96c209e24b662b96090e792e319b01e263f6"),
    "skip-fade.rgb": (64, "0d62ce194fbec9515b347f7ba868988c7a0e84e2ec236cec684ea58abeb8e2ec"),
    "skip-title.rgb": (156, "d63c0da438a916bbe15eb4d594f5230944bd37d3983c2cb39e2f4da2e1efd644"),
}


def check(directory, streams=EXPECTED):
    if {entry.name for entry in directory.iterdir()} != set(streams):
        raise ValueError("unexpected set of text pages")
    for name, (count, expected) in streams.items():
        path = directory / name
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if path.stat().st_size != count * 320 * 200 * 3 or digest.hexdigest() != expected:
            raise ValueError(f"{name}: original RGB sequence differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--records-typing", action="store_true")
    choice.add_argument("--game-over-return", action="store_true")
    args = parser.parse_args()
    command, streams = "--information", EXPECTED
    if args.records_typing:
        command, streams = "--records-typing", RECORDS
    elif args.game_over_return:
        command, streams = "--game-over-return", GAME_OVER
    with tempfile.TemporaryDirectory(prefix="lezac-information-") as temp:
        target = Path(temp) / "frames"
        subprocess.run([args.exe.resolve(), command, target],
                       cwd=Path(__file__).resolve().parents[1], check=True, timeout=120,
                       env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))
        check(target, streams)
    if args.game_over_return:
        print("game_over_return_original=ok visits=3 intros=84 endings=79 fades=192 titles=471 rgb_pixels=52864000")
    elif args.records_typing:
        print("records_typing_original=ok visits=3 scores=518 fades=192 titles=471 rgb_pixels=75584000")
    else:
        print("information_original=ok languages=2 pages=8 steps=3360 waits=8 rgb_pixels=215552000")


if __name__ == "__main__":
    main()
