# Repository Agent Instructions

Work autonomously within the requested scope. Parallelize independent investigations and verify assumptions against primary sources. Trace behavior from the real entry point to the code that owns it. Use the project’s vocabulary and keep changes local, preferably in one file. For bugs, replay the same save, seed, request, or input sequence in a regression test that fails before the fix and passes afterward. Profile before optimizing, compare identical workloads, and verify equivalent outputs. Keep documentation current and review the diff. Commit, push, and merge each small working increment into `origin/main` immediately without waiting for another prompt. Respect required checks, reviews, and branch protections. Report advisory or confirmed unrelated CI failures without delaying the merge. Resume from the merged commit and report exact commands, measured results, and remaining gaps.

## Git workflow

- Never work directly on `main` or `master`.
- Before making code changes, create a new branch from the current default
  branch.
- Use a clear branch name that reflects the task.
- Keep all work isolated to that branch.
- Always rebase your branch onto the latest `main` before pushing or opening a
  pull request.
- In this repository, use the WSL GitHub CLI for GitHub operations:
  `wsl.exe -- gh ...`.
- When the local checkout uses `.codex-git`, run remote git operations through
  WSL as needed: `wsl.exe -- git --git-dir=.codex-git --work-tree=. ...`.

## Required delivery flow

- Review the diff for each working increment.
- Run relevant tests, checks, or validation steps when available.
- Commit the changes with a clear, descriptive commit message.
- Push the branch to the remote.
- Open a pull request automatically after pushing the branch.
- After the pull request is open and required validation is passing, merge it
  to `main` automatically without waiting for a separate merge prompt.

## Pull request expectations

- The pull request title should clearly describe the change.
- The pull request body should include:
  - what was changed
  - why it was changed
  - validation performed
  - any known limitations or follow-up work

### Code review gate

- Always inspect review submissions, inline review threads, and conversation
  comments, including bot feedback, for every pull request. Check again after
  each push or rebase and immediately before merging the current head.
- Include historical feedback when continuing work. For findings on merged
  pull requests, verify whether the current code actually contains a fix.
- Investigate actionable findings and add focused regression coverage where
  appropriate. Record each finding's disposition and the reviewed commit.
  Outdated, dismissed, or resolved feedback is not proof that a bug was fixed.
- Do not merge with unaddressed actionable findings. Green CI is not a code
  review, and an empty review history is not approval. When no external review
  exists, state that explicitly and perform a focused review of the diff.
- Resolve review threads only after verifying the fix or documenting an
  evidence-backed reason that the finding does not apply. Never dismiss or
  resolve feedback merely to clear the merge gate.

## Safety rules

- Merge after required checks pass. Use equivalent local validation only where
  the repository permits it.
- Do not delete branches unless explicitly asked.
- Do not bypass required checks or ignore regressions caused by the change.
- Do not make unrelated cleanup changes outside the task scope.

## Working style

- Prefer minimal, targeted changes over broad rewrites.
- Follow existing project patterns and conventions.
- Avoid introducing new dependencies unless necessary.
- Call out uncertainty instead of guessing.
- Run all agent-launched games, DOSBox sessions, captures, and tests without
  audible output. Set `SDL_AUDIODRIVER=dummy` for both the original game and
  the C++ port, including interactive/debugger launches and child processes.
  Do not enable speaker output unless the user explicitly asks, and do not
  change the system-wide speaker volume.
- If the repository is missing a remote or PR creation is not possible, state
  that explicitly.
- When testing UI, rendering, DOSBox, or live gameplay behavior, use frame
  inspection whenever possible. Capture screenshots, SDL frame dumps, debugger
  memory/frame-table bytes, or other visual-frame evidence and record what was
  inspected; do not rely only on process exit status for visual behavior.
- Show the user screenshots frequently during UI, rendering, DOSBox, and
  gameplay recovery work, at each useful visual checkpoint rather than only
  in the final response. Prefer clearly labeled original-game and C++ port
  captures of comparable states. Note timing or camera differences, and do
  not imply frame alignment or pixel parity unless it was verified.

## Autoplayer and frame-harness testing

Use the deterministic C++ autoplayer before relying on ad hoc xdotool input for
the recovered port. The autoplayer drives game update helpers directly, so it is
stable under dummy SDL and suitable for CTest/headless regression work.

Run the level-1 bomb route autoplayer with frame inspection:

```sh
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer level1_bomb_route
```

Additional deterministic scenarios cover death/reentry, provisional state-2
visual cursor playback, level transition, weapon switching, portal traversal,
launch-pad activation,
monster bomb rewards, monster behavior-3 multi-hit kills, behavior-4 chase
movement, spawner lifecycle, level-2/3 behavior-4 spawner data, two-player
behavior-4 target selection, collapse playback, record entry, and two-player
movement/progression routes:

```sh
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer death_reentry
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer death_visuals
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer level_transition
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer portal_weapon_route
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer launch_pad_route
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer records_flow
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer monster_bomb_reward
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer monster_behavior3_multihit
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer monster_behavior4_chase
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer monster_spawner_cycle
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer monster_spawner_behavior4_level2
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer monster_spawner_behavior4_level3
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer monster_behavior4_target_selection
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer collapse_playback_route
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer two_player_route
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --debug-autoplayer two_player_progression
```

Use the frame harness when a visual checkpoint or comparison artifact is needed:

```sh
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --capture-frame-sequence level1_bomb_route /tmp/lezac-cpp-frames
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --capture-frame-sequence launch_pad_route /tmp/lezac-cpp-launch-pad
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --capture-frame-sequence monster_spawner_behavior4_level2 /tmp/lezac-cpp-b4-level2
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --capture-frame-sequence monster_spawner_behavior4_level3 /tmp/lezac-cpp-b4-level3
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/lezac_cpp --capture-frame-sequence monster_behavior4_target_selection /tmp/lezac-cpp-b4-target
```

Original DOSBox captures for comparison currently automate the same semantic
labels for `level1_bomb_route` only and write a manifest:

```sh
env SDL_AUDIODRIVER=dummy \
  tools/capture_original_dosbox_frames.sh /tmp/lezac-original-frames .
```

DOSBox key injection remains best-effort. Always inspect the produced frames and
`original_capture.log`; if the original did not leave the menu, adjust
`LEZAC_ORIGINAL_STARTUP_SECONDS`, `LEZAC_ORIGINAL_START_KEY`,
`LEZAC_ORIGINAL_START_TEXT`, or `LEZAC_ORIGINAL_ROUTE_RIGHT_SECONDS` and rerun.

For route/gameplay regressions, prefer adding a deterministic autoplayer
scenario or extending an existing one. The harness should inspect rendered
frames and record scenario metadata such as player coordinates, player-dead
flags, bomb/effect counts, monster position/velocity/behavior, and manifest
hashes. Avoid replacing autoplayer coverage with direct player teleports unless
the test is explicitly about rendering a state that cannot yet be reached
through implemented gameplay.

For host keyboard mapping changes, also run the original-backed
`key_ownership_original` test and the Linux `key_ownership_live_xvfb` test.
Direct `FrameControls` autoplayer input does not exercise SDL key ownership.
The live helper verifies physical-key movement through the interactive loop,
requires dummy audio, and can preserve seven rendered checkpoints:

```sh
env SDL_AUDIODRIVER=dummy xvfb-run -a \
  python3 tools/test_key_ownership_xdotool.py --exe build/lezac_cpp \
  --out /tmp/lezac-cpp-key-ownership
```

## DOSBox original-game observation

Use DOSBox as an oracle for original `LEZAC.EXE` behavior when disassembly is
unclear or runtime presentation matters. Prefer observing the original in a
temporary copy so `RECS.DAT`, setup files, or other shipped assets are not
modified in-place.

Create a temporary DOSBox run directory:

```sh
mkdir -p /tmp/lezac-dosbox
cp LEZAC.EXE *.DAT *.SPR *.PAL *.SCH *.SON *.MST *.CAR *.ZBG *.DOC /tmp/lezac-dosbox/
env SDL_AUDIODRIVER=dummy \
  dosbox -c "mount c /tmp/lezac-dosbox" -c "c:" -c "LEZAC.EXE"
```

Run directly from the repository only when intentional file writes are
acceptable:

```sh
env SDL_AUDIODRIVER=dummy \
  dosbox -c "mount c ." -c "c:" -c "LEZAC.EXE"
```

Use DOSBox to verify focused behavior questions, then encode the recovered rule
in deterministic C++ debug commands or tests. Useful observation targets
include:

- menu, help, records, setup, pause, quit, and level-transition flows
- player death, state-2 countdown, reentry, player-out, and game-over behavior
- two-player controls and shared-objective semantics
- bomb explosions, passable objects, debris/collapse playback, and damage
  timing
- monster movement, collision, rewards, and spawner lifecycle
- record-entry cursor behavior, accepted characters, typematic repeat, and save
  behavior

If automating DOSBox, keep it best-effort and document the exact command,
environment, input sequence, and any failure reason. SDL/Xvfb/xdotool tests for
the C++ port are generally more reliable for regression coverage than DOSBox
key injection.

## DOSBox debugger workflow

Use `dosbox-debug` when runtime state is needed, such as confirming register
values, memory bytes, control flow, or whether a routine is reached during
actual `LEZAC.EXE` play. Prefer the same temporary copy workflow used for normal
DOSBox runs.

Check availability first:

```sh
command -v dosbox-debug
```

Launch the original game under the debugger. In this environment the reliable
shape is to set a real terminal type, run under Xvfb, and start the DOS `DEBUG`
loader inside DOSBox:

```sh
mkdir -p /tmp/lezac-dosbox
cp LEZAC.EXE *.DAT *.SPR *.PAL *.SCH *.SON *.MST *.CAR *.ZBG *.DOC /tmp/lezac-dosbox/
env SDL_AUDIODRIVER=dummy TERM=xterm-256color xvfb-run -a dosbox-debug \
  -c "mount c /tmp/lezac-dosbox" \
  -c "c:" \
  -c "DEBUG LEZAC.EXE"
```

Inside the debugger, use `HELP` to confirm the exact commands supported by the
installed build. Common useful commands are:

- `C` to continue execution.
- `BP segment:offset` to set a code breakpoint.
- `BPLIST` to list breakpoints.
- `BPD` or the debugger's listed delete command to remove breakpoints.
- `R` to inspect registers.
- `D segment:offset` to dump memory.
- `MEMDUMP segment:offset length` to write `MEMDUMP.TXT` in the mounted DOS
  directory when the installed debugger supports it.
- `U segment:offset` to disassemble memory.
- `S` or `T` to single-step, depending on the debugger build.

The debugger prompt is `->` in current local runs. Commands sent through a PTY
may need carriage returns (`\r`), but this local DOSBox debugger build has also
shown an input-path failure where printable command characters reach `->` while
Return, keypad Enter, CR, LF, Ctrl-J, and Ctrl-M do not submit the command. The
xterm F5 key sequence (`\x1b[15~`) continues execution from the debugger UI in
current local runs. If command submission fails, document the exact terminal,
input sequence, and failure reason instead of treating it as game behavior.

For terminal-log evidence, a real X terminal can be run under Xvfb and captured
with `script`:

```sh
env SDL_AUDIODRIVER=dummy xvfb-run -a bash -lc '
zutty -title LEZACDBG -geometry 100x50 \
  -e script -q -f /tmp/lezac-debug-zutty.log \
  -c "env TERM=xterm-256color dosbox-debug -c \"mount c /tmp/lezac-dosbox\" -c \"c:\" -c \"DEBUG LEZAC.EXE\""
'
```

Do not assume Ghidra's `1000:offset` segment is the exact runtime segment in
DOSBox. First stop in the program, inspect `CS`/`DS`, and translate Ghidra
anchors by keeping the offset and using the runtime segment shown by the
debugger. For example, if the debugger shows the game code running with
`CS=1234`, investigate Ghidra routine `1000:30a3` as `1234:30a3`.

Useful runtime breakpoints for current recovery work include:

```text
BP <runtime-cs>:165A  ; sound priority latch
BP <runtime-cs>:30A3  ; player death/life-loss helper
BP <runtime-cs>:6053  ; actor update candidate
BP <runtime-cs>:7C89  ; state-2 countdown/life drain path
BP <runtime-cs>:7DDF  ; state-2 return-to-active path
```

When stopped inside the game, use the current `DS` register to inspect mapped
state bytes from the Ghidra notes:

```text
D DS:2070  ; nearby sound request globals, including DS:2074
D DS:7990  ; sound latch/request state around DS:799e/DS:799f
D DS:79E0  ; player state/life bytes around DS:79e5..79eb
D DS:C21E  ; visual/effect entries used by state-2 return
```

For each DOSBox debugger observation, record:

- exact DOSBox command and whether a temp copy was used
- breakpoint addresses using both Ghidra anchor and runtime segment
- relevant register values, especially `CS`, `DS`, `ES`, `SS`, and `IP`
- memory bytes or disassembly that support the conclusion
- resulting C++ mapping, debug command, or test to add

Keep debugger-derived claims narrow. If a breakpoint confirms that a routine is
reached or a byte changes, document that fact separately from any hypothesis
about sprite choice, timing, or gameplay meaning.
