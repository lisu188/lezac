#!/usr/bin/env python3
"""Run a capture-helper CTest with a private, disposable output directory."""

from pathlib import Path
import re
import subprocess
import sys
import tempfile


def main() -> int:
    interpreter, helper, label, *args = sys.argv[1:]
    if not re.fullmatch(r"lezac-[A-Za-z0-9_-]+", label):
        raise ValueError(f"invalid capture test label: {label}")

    # The capture helpers refuse repository output even for dry runs. A build
    # or TMPDIR can itself be inside the checkout, so check the resolved root.
    repo = Path(__file__).resolve().parents[1]
    for location in (tempfile.gettempdir(), "/tmp", "/var/tmp"):
        parent = Path(location).resolve()
        if parent == repo or repo in parent.parents:
            continue
        try:
            scratch = tempfile.TemporaryDirectory(prefix=label + "-", dir=parent)
        except OSError:
            continue
        with scratch as output:
            return subprocess.run([interpreter, helper, output, *args]).returncode
    raise RuntimeError("no writable temporary directory outside the repository")


if __name__ == "__main__":
    raise SystemExit(main())
