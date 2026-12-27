"""Verify installed SDL3 bytes without accepting an unrelated SDK on PATH."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main(cmake):
    helper = Path(__file__).with_name("check_sdl3_runtime.cmake").resolve()
    with tempfile.TemporaryDirectory(prefix="sdl3 runtime ") as temp:
        root = Path(temp)
        selected, install, other = (root / name for name in ("selected", "stage", "other"))
        for directory in (selected, install, other):
            directory.mkdir()
        env = dict(os.environ, PATH=str(other) + os.pathsep + os.environ.get("PATH", ""))
        env.pop("DESTDIR", None)
        for windows, name in ((True, "SDL3.dll"), (False, "libSDL3.so.0")):
            source, copy = selected / name, install / name
            source.write_bytes(b"selected provider")
            (other / name).write_bytes(b"unrelated installation")

            def check(error=None, *, staged=False):
                prefix = "/stage" if staged else install.as_posix()
                proc = subprocess.run([cmake, f"-DWIN32={int(windows)}",
                                       f"-DCMAKE_INSTALL_PREFIX={prefix}", f"-DSDL3_RUNTIME_NAME={name}",
                                       f"-DSDL3_RUNTIME={source.as_posix()}", "-P", str(helper)],
                                      env=dict(env, DESTDIR=root.as_posix()) if staged else env,
                                      capture_output=True, text=True, check=False)
                if error is None:
                    proc.check_returncode()
                elif not proc.returncode or error not in proc.stderr:
                    raise RuntimeError(f"expected {error}: {proc.stderr}")

            check("Missing packaged SDL3 runtime")
            check("Missing packaged SDL3 runtime", staged=True)
            copy.mkdir()
            check("Missing packaged SDL3 runtime")
            copy.rmdir()
            copy.write_bytes((other / name).read_bytes())
            check("differs from linked target")
            check("differs from linked target", staged=True)
            copy.write_bytes(source.read_bytes())
            check()
            check(staged=True)
            if windows:
                stale = install / "SDL2.dll"
                stale.touch()
                check("Unexpected SDL2")
                stale.unlink()
            if os.name != "nt":
                copy.unlink()
                copy.symlink_to(source)
                check("Missing packaged SDL3 runtime")


if __name__ == "__main__":
    main(sys.argv[1])
