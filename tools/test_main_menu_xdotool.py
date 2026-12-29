#!/usr/bin/env python3
"""Check original-backed menu pixels and physical keys through the normal SDL app."""

import argparse
import ctypes
import json
import os
from pathlib import Path
import signal
import subprocess
import time

from check_main_menu_fixture import HEADER, ROOT, load_fixture, require, sha
from intro_frame import is_level1_intro
from test_bios_menu_input_xdotool import acquire_window
from test_buffered_menu_repeat_xdotool import prepare_output


def wait_for_intro(child, pixels, name):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        require(child.poll() is None, "normal app exited during keypad selection: " + name)
        frame = pixels()
        if is_level1_intro(frame):
            return frame
        time.sleep(.01)
    raise RuntimeError("fresh keypad selection did not leave the menu: " + name)


def window_geometry(child, xdo):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        require(child.poll() is None, "normal app exited before window discovery")
        if window := acquire_window(child.pid, xdo):
            return window[1]
        time.sleep(.02)
    raise RuntimeError("normal app window not found")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    require(bool(os.environ.get("DISPLAY")), "private Xvfb display required")
    from PIL import Image, ImageGrab
    _, expected = load_fixture()
    env = dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="x11", SDL_VIDEO_DRIVER="x11", SDL_RENDER_DRIVER="software")
    output = prepare_output(args.out, prefix="lezac-main-menu-live-")
    captures = []
    events = []
    result = dict(status="capturing", exe_sha256=sha(args.exe.read_bytes()),
                  harness_sha256=sha(Path(__file__).read_bytes()), audio="dummy",
                  intro_detector_sha256=sha(Path(__file__).with_name("intro_frame.py").read_bytes()),
                  normal_entry_point=True, gameplay_seeded=False, queued_key_check_gated=True,
                  startup_timing_gated=False, captures=captures, events=events, whole_game_parity=False)
    started = time.monotonic()
    with (output / "process.log").open("w") as log:
        child = subprocess.Popen([str(args.exe.resolve())], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            def xdo(*command):
                return subprocess.check_output(["xdotool", *command], text=True, env=env, timeout=5,
                                               stderr=subprocess.PIPE).strip()

            geometry = window_geometry(child, xdo)
            x, y, w, h = (int(geometry[k]) for k in ("X", "Y", "WIDTH", "HEIGHT"))
            require((w, h) == (960, 600), "normal app window geometry")

            def pixels():
                return ImageGrab.grab(xdisplay=env["DISPLAY"]).crop((x, y, x + w, y + h)).convert("RGB").resize(
                    (320, 200), Image.Resampling.NEAREST).tobytes()

            def capture(name, data):
                (output / (name + ".ppm")).write_bytes(HEADER + data)
                Image.frombytes("RGB", (320, 200), data).resize((960, 600), Image.Resampling.NEAREST).save(
                    output / (name + "-preview.png"))
                captures.append(dict(name=name, pixel_sha256=sha(data), seconds=time.monotonic() - started))

            def wait_frame(names, timeout=18):
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    require(child.poll() is None, "normal app exited during menu observation")
                    data = pixels()
                    for name in names:
                        if data == expected[name][len(HEADER):]:
                            return name, data
                    time.sleep(.01)
                raise RuntimeError("normal app did not show " + ",".join(names))

            def key(*keys):
                events.append(dict(keys=keys, seconds=time.monotonic() - started))
                xdo("key", "--delay", "0", *keys)

            def keypad_one(shift=False):
                mapping = subprocess.check_output(["xmodmap", "-pke"], text=True, env=env, timeout=5)
                matches = [row.split()[1] for row in mapping.splitlines() if "KP_End" in row.split() and
                           "KP_1" in row.split()]
                require(len(matches) == 1, "ambiguous private keypad mapping")
                events.append(dict(kind="physical-keycode", key="KP_1", code=matches[0],
                                   shift=shift, seconds=time.monotonic() - started))
                x11 = ctypes.CDLL("libX11.so.6")
                xtst = ctypes.CDLL("libXtst.so.6")
                x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
                x11.XOpenDisplay.restype = ctypes.c_void_p
                x11.XFlush.argtypes = [ctypes.c_void_p]
                x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
                xtst.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
                display = x11.XOpenDisplay(env["DISPLAY"].encode())
                require(display, "private X display unavailable")
                try:
                    if shift:
                        xdo("keydown", "Shift_L")
                    # xdotool's keysym translation can release Shift for numeric keypad codes.
                    for down in (1, 0):
                        require(xtst.XTestFakeKeyEvent(display, int(matches[0]), down, 0), "raw keypad event failed")
                        x11.XFlush(display)
                        time.sleep(.04)
                finally:
                    if shift:
                        xdo("keyup", "Shift_L")
                    x11.XCloseDisplay(display)

            def ignored_choices(language):
                expected_pixels = expected[language + "-full"][len(HEADER):]
                for value in ("Return", "KP_Enter", "s", "space", "F5", "Prior", "Next",
                              "shift+l", "ctrl+l", "alt+l", "shift+1", "shift+2"):
                    key(value)
                    time.sleep(.1)
                    observed = pixels()
                    if observed != expected_pixels:
                        capture(language + "-unexpected-choice-" + value, observed)
                    require(observed == expected_pixels, "ready menu changed after " + value)
                events.append(dict(kind="keydown", keys=["Return"], seconds=time.monotonic() - started))
                xdo("keydown", "Return")
                try:
                    for _ in range(9):
                        time.sleep(.1)
                        observed = pixels()
                        if observed != expected_pixels:
                            capture(language + "-unexpected-held-return", observed)
                        require(observed == expected_pixels, "held Return changed ready menu")
                finally:
                    xdo("keyup", "Return")
                    events.append(dict(kind="keyup", keys=["Return"], seconds=time.monotonic() - started))
                capture(language + "-unsupported-choices-ignored", observed)

            # Natural startup reaches an original text checkpoint without injected skips.
            name, frame = wait_frame(["italian-line0-step02", "italian-line0-step06", "italian-line0-step30"])
            capture("natural-" + name, frame)
            for modifier in ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
                             "Super_L", "Super_R", "Caps_Lock", "Num_Lock", "Scroll_Lock"):
                key(modifier)
                time.sleep(.12)
                observed = pixels()
                if observed == expected["italian-full"][len(HEADER):]:
                    capture("unexpected-modifier-" + modifier, observed)
                require(observed != expected["italian-full"][len(HEADER):],
                        "standalone modifier skipped menu typing: " + modifier)
            key("Caps_Lock")  # Restore lowercase input after the standalone lock check.
            _, frame = wait_frame(["italian-full"])
            capture("italian-full", frame)
            # Full pixels precede readiness by the final character delay.
            time.sleep(.15)
            ignored_choices("italian")
            key("Caps_Lock")
            key("l")
            time.sleep(.1)
            frame = pixels()
            capture("italian-caps-choice-ignored", frame)
            require(frame == expected["italian-full"][len(HEADER):], "Caps Lock L changed ready menu")
            key("shift+l")
            key("Caps_Lock")
            time.sleep(.12)
            key("1")  # Fade skip, including the final 22 ms delay.
            time.sleep(.12)
            # Stop only this owned child so both physical keys reach one SDL batch.
            os.kill(child.pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 3
                while "State:\tT" not in Path(f"/proc/{child.pid}/status").read_text():
                    require(time.monotonic() < deadline, "owned app did not stop for queued-key check")
                    time.sleep(.001)
                key("1", "2")  # Typing skip plus queued selection must not start a game.
            finally:
                os.kill(child.pid, signal.SIGCONT)
            _, frame = wait_frame(["english-full"], 3)
            capture("english-queued-selection-consumed", frame)
            ignored_choices("english")
            key("alt+F5")
            time.sleep(.12)
            key("Escape")
            time.sleep(.12)
            key("Escape")
            _, frame = wait_frame(["italian-full"], 3)
            capture("italian-escape-skips-consumed", frame)
            key("Num_Lock")
            keypad_one()
            time.sleep(.1)
            frame = pixels()
            capture("italian-keypad-off-ignored", frame)
            require(frame == expected["italian-full"][len(HEADER):], "keypad with Num Lock off selected players")
            num_on = False
            for name, num, shift in (("num", True, False), ("num-shift", True, True),
                                     ("shift", False, True)):
                if num != num_on:
                    key("Num_Lock")
                    num_on = num
                keypad_one(shift)
                capture("fresh-" + name + "-selection-intro", wait_for_intro(child, pixels, name))
                key("Return")
                time.sleep(.15)
                key("Return")
                time.sleep(.15)
                key("Escape")
                time.sleep(.12)
                # Game Over and the score heading each consume a typing skip.
                for _ in range(3):
                    key("Return")
                    time.sleep(.2)
                # 77C2 starts the title again. Observe its typing before skipping it.
                wait_frame(["italian-line0-step02", "italian-line0-step06", "italian-line0-step30"], 5)
                key("space")
                _, frame = wait_frame(["italian-full"], 3)
                capture(name + "-game-return-menu", frame)
                time.sleep(.15)
            key("Escape")
            require(child.wait(timeout=5) == 0, "fresh Escape failed to exit")
            require(len(captures) == 14, "main menu physical capture count")
            result.update(status="observed", modifiers_ignored=11, ignored_choices=25, held_return_cases=2,
                          caps_shift_selected=True, alt_f5_selected=True, keypad_off_ignored=True,
                          keypad_on_selected=True, keypad_num_shift_selected=True, keypad_shift_selected=True)
        except Exception as error:
            result.update(status="failed", error=str(error))
            raise
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=5)
            result["child_exit_code"] = child.returncode
            name = "result.json" if result["status"] == "observed" else "failure.json"
            (output / name).write_text(json.dumps(result, indent=2) + "\n")
    print("main_menu_live=ok original_pixels=1 languages=2 queued_selection_consumed=1 escape_skips_consumed=1 fresh_start=1 fresh_exit=1 frames=14 audio=dummy modifiers_ignored=11 ignored_choices=25 held_return_cases=2 caps_shift_selected=1 alt_f5_selected=1 keypad_off_ignored=1 keypad_on_selected=1 keypad_num_shift_selected=1 keypad_shift_selected=1")


if __name__ == "__main__":
    main()
