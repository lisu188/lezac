#!/usr/bin/env python3
"""Run a capture-helper CTest with a private, disposable output directory."""

import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def capture_directory(repo: Path, label: str) -> tempfile.TemporaryDirectory:
    if not re.fullmatch(r"lezac-[A-Za-z0-9_-]+", label):
        raise ValueError(f"invalid capture test label: {label}")

    # The capture helpers refuse repository output even for dry runs. A build
    # or TMPDIR can itself be inside the checkout, so check the resolved root.
    repo = repo.resolve()
    locations = (tempfile.gettempdir(), os.getenv("TEMP"), os.getenv("TMP"), "/tmp", "/var/tmp")
    for location in dict.fromkeys(locations):
        if not location:
            continue
        try:
            parent = Path(location).resolve(strict=True)
            if parent == repo or repo in parent.parents:
                continue
            return tempfile.TemporaryDirectory(prefix=label + "-", dir=parent)
        except OSError:
            continue
    raise RuntimeError("no writable temporary directory outside the repository")


def main() -> int:
    interpreter, helper, label, *args = sys.argv[1:]
    with capture_directory(Path(__file__).resolve().parents[1], label) as output:
        return subprocess.run([interpreter, helper, output, *args]).returncode


if __name__ == "__main__":
    raise SystemExit(main())
