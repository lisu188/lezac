"""Exercise Windows DLL selection without needing either SDK on the test host."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main(cmake):
    helper = Path(__file__).with_name("windows_sdl_companion.cmake").resolve()
    with tempfile.TemporaryDirectory(prefix="sdl provider ") as tmp:
        root = Path(tmp)
        bin_dir = root / "selected" / "bin"
        pc_dir = bin_dir.parent / "lib" / "pkgconfig"
        other = root / "other"
        for directory in (bin_dir, pc_dir, other):
            directory.mkdir(parents=True)
        (bin_dir / "SDL2.dll").touch()
        (other / "SDL3.dll").touch()
        script = root / "probe.cmake"
        script.write_text('include("${helper}")\nlezac_windows_sdl_companion(found "${sdl2}")\n'
                          'if(NOT found STREQUAL expected)\nmessage(FATAL_ERROR "unexpected companion: ${found}")\nendif()\n')
        env = dict(os.environ, PATH=str(other) + os.pathsep + os.environ.get("PATH", ""))
        companion = bin_dir / "SDL3.dll"

        def check(expected="", missing=False):
            proc = subprocess.run([cmake, f"-Dhelper={helper.as_posix()}",
                                   f"-Dsdl2={(bin_dir / 'SDL2.dll').as_posix()}",
                                   f"-Dexpected={expected}", "-P", str(script)],
                                  env=env, capture_output=True, text=True, check=False)
            if missing:
                if proc.returncode == 0 or "missing its sibling SDL3.dll" not in proc.stderr:
                    raise RuntimeError(f"expected missing-companion diagnostic: {proc.stderr}")
            elif proc.returncode:
                raise RuntimeError(proc.stderr)

        check()  # A native SDL2 provider does not use SDL3 from PATH.
        companion.touch()
        check()  # An unrelated co-installed SDL3 does not change that.
        (pc_dir / "sdl2-compat.pc").touch()
        check(companion.as_posix())
        companion.unlink()
        check(missing=True)
        companion.mkdir()
        check(missing=True)


if __name__ == "__main__":
    main(sys.argv[1])
