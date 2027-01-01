#!/usr/bin/env bash
set -euo pipefail
export SDL_AUDIODRIVER=dummy
export SDL_VIDEODRIVER=x11 SDL_VIDEO_DRIVER=x11

if [[ $# -ne 1 ]]; then
    echo "usage: $0 /path/to/lezac_cpp" >&2
    exit 64
fi

exe=$1

"$exe" &
pid=$!

cleanup() {
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
}
trap cleanup EXIT

# SDL3 may replace its first visible X11 window while creating the renderer.
# Only send keys once the same child window has kept focus through startup.
visible_window() {
    xdotool search --all --onlyvisible --pid "$pid" --name Larax 2>/dev/null | tail -n 1
}

win=""
saw_window=0
for _ in $(seq 1 50); do
    if ! kill -0 "$pid" 2>/dev/null; then
        echo "app_exited_during_startup" >&2
        exit 1
    fi
    candidate=$(visible_window || true)
    if [[ -n "$candidate" ]]; then
        saw_window=1
        if xdotool windowfocus "$candidate" 2>/dev/null; then
            sleep 0.2
            if [[ "$(visible_window || true)" == "$candidate" &&
                  "$(xdotool getwindowfocus 2>/dev/null || true)" == "$candidate" ]]; then
                win=$candidate
                break
            fi
        fi
    fi
    sleep 0.1
done

if [[ -z "$win" ]]; then
    # A missing PID or lost focus must not turn a visible failure into a skip.
    if (( saw_window )) || ! kill -0 "$pid" 2>/dev/null || xdotool search --name Larax >/dev/null 2>&1; then
        echo "window_focus_failed" >&2
        exit 1
    fi
    # No discoverable SDL window: this environment cannot host the real
    # windowed app (e.g. a headless CI runner whose Xvfb/SDL produces no
    # findable "Larax" window). The xdotool interaction cannot run here, so
    # report a CTest skip (exit 77) rather than a failure -- the test still
    # runs fully in environments that do present a window.
    echo "window_not_found" >&2
    echo "ui_xdotool=skipped_no_window"
    exit 77
fi

# Each typed line consumes a key after the current character delay.
press() {
    xdotool key "$1"
    sleep 0.2
}

skip_menu_animation() {
    press space
    press space
}

enter_level() {
    press Return
    press Return
}

finish_game() {
    press Escape
    # Game Over, score heading, then a separate ReadKey. A player choice
    # used for that last key would never reach the main menu.
    press Return
    press Return
    press Return
    skip_menu_animation
}

skip_menu_animation
for page in i z; do
    press "$page"
    press Escape
    skip_menu_animation
done
press r
# Heading, seven records, then the acknowledgement at 2160.
for _ in {1..8}; do
    press space
done
press Return
skip_menu_animation
press 2
enter_level
press n
press Insert
finish_game
press 1
enter_level
xdotool keydown Right
sleep 0.4
xdotool keyup Right
xdotool keydown Left
sleep 0.2
xdotool keyup Left
xdotool key m
xdotool key n
sleep 0.5
xdotool key space
xdotool key s
xdotool key r
xdotool key e
for choice in Page_Up Page_Down F5; do
    press "$choice"
    enter_level
done
finish_game
kill -0 "$pid"
xdotool key Escape
sleep 0.3

if kill -0 "$pid" 2>/dev/null; then
    echo "app_still_running_after_escape" >&2
    exit 2
fi

trap - EXIT
wait "$pid"
echo "ui_xdotool=ok"
