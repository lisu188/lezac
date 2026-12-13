# Title selection sound (1000:2079)

The 0024 / priority 2 request is a title selection cue, not a Records-only
effect. The historical `records_page` diagnostic name still identifies a
real caller. Do not treat 0024 alone as a unique effect ID: the weapon
switch also requests it.

## Original control flow

In LEZAC.EXE (SHA-256
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`),
1000:23d5 reads a CRT character into DS:2058. The calls to 2079 precede
the corresponding actions:

| Byte | Call | Action |
| --- | --- | --- |
| 31 | 23e5 | One player |
| 32 | 23f9 | Two players |
| 69 | 240d | Information |
| 7a | 2428 | Instructions |
| 72 | 2444 | Records |
| 6c | 2456 | Toggle language |

2083 writes 0024 to DS:2074 and 2089 writes 02 to DS:799f before the
call to the existing priority latch at 208e -> 165a. Escape (2464)
exits without that call. These are decoded bytes, not SDL scancodes.

Isolated 16-bit execution with Unicorn 2.1.4 started at 23dd, stopping
at 2091 (after the latch) or 2474 (no call). Testing every byte against
inactive selector 0 and active selectors 0, 1, 2, 3 and 128 gave 1,500
silent cases, 24 accepted requests and 12 rejected requests. Equal priority
wins. This probe does not exercise the BIOS keyboard queue or speakers.

`main_menu_models` checks both languages, ready and skipped title states,
ignored keys, Escape and callback order. The records, end-run and abort
tests distinguish an acknowledgement from the next fresh choice.
`menu_frame_flow_dummy` also covers the port's existing Instructions to
Records shortcut. That shortcut is preserved, not asserted as a DOS path.

## Two-player observation and limit

Separate private integration check with PRs #538 through #549 (including
the level intro and collapse work in #546), not a claim about this patch
alone. Route: `tests/routes/two_player_handoff.route`, SHA-256
`7e7da09b41929384dd5caed985819184c036e086bebccdddbb686d381d7d8f46`.
A muted DOSBox 0.74-3 run used controlled initial seed and key inputs,
temporary gameplay capture stops and host CPU logging. The stops allow
timer activity. This is not a real-time audio reference.

- 175 calls at 165a, 140 accepted at 166c. Before the fix the integrated
  C++ replay omitted the first (0024, 2) request. Afterward all 175
  cursor/priority pairs matched in order. Logging did not change the trace
  or any of the 1,013 C++ frames; 585 sampled original RGB frames matched.
- Ordinary C++ playback agreed on only 128/175 acceptance decisions
  (95 accepted). Request identity is not playback timing.
- Starting with the default sound engine at the first request, interleave
  the C++ pairs with the observed 1,941 timer calls at 0fbe, in DOS order.
  Compare active, selector, latched cursor, accumulator, gate and period
  at 167d and 1090. All 2,116 resulting states matched without seeding
  intermediate state. This isolates an ordering difference for this trace,
  not a fix for the game's clock or proof of waveform fidelity.

Private event stream SHA-256:
`652c012c73488fbe39342fdea804b117176bc5d3a9549e340be5187cb1206cde`.
No raw memory, trace or frame archive is included.
