# Natural forward debris writeback

The Level 2 extension now compares every observed `1000:3D2D` store in the
500-frame window as well as the pre/post state and RGB. This resolves the
specific natural writeback evidence item. It does not resolve other maps,
arbitrary collision populations, continuous scanout or whole-game fidelity.

## What the boundary samples missed

At tick 911 (native frame 486) three distinct fragments strike slot 201 at
tile 4227. Signed horizontal speeds are bytes. Each existing fragment
contributes weight one. Division truncates toward zero.

| Source slot | Incoming | Target before | Numerator | Divisor | Target after |
|---|---:|---:|---:|---:|---:|
| 200 | 66 | 57 | 123 | 2 | 61 |
| 202 | 65 | 61 | 126 | 2 | 63 |
| 203 | 52 | 63 | 115 | 2 | 57 |

The first and last target speeds agree. A net-difference test cannot
detect omission of this chain. The complete window has 49 stores over 34
ticks: 47 from the fragment caller (return IP `4C99`) and two from
collapse (`5295`). Thirty change the target byte. Six address newly seeded
targets. Nine divisions have a negative numerator with a nonzero remainder.
For example at tick 1007, collapse slot 2 contributes -14 with weight 26;
the target contributes 5. The resulting -359/27 writes -13, not -14.

## Capture and scope

The original is SHA-256
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
Use the existing [Level 2 route](../../tests/fixtures/natural_level2/README.md)
and [producer](evidence/natural_level2_20261005/route-explorer.py) with
the repository root resolved to the checkout. The producer uses the existing
guest handshakes, initial Level 1 RNG seed and held-key inputs. It does not
seed the collision, maps or fragment records. This is instrumented execution,
not a physical input or timing claim. All audio drivers were dummy.

The added [DOSBox 0.74-3 observer](evidence/natural_level2_20261005/forward-debris.inc)
runs before instruction dispatch in the normal core at 6000 fixed cycles.
Call `lezac_audio_edge()` after the core has set the current guest IP and
before executing the instruction. The inherited hook name is shared with the
private sound observer build. Set `LEZAC_T854` to an unused private stream
path. This observer only reads; it makes no additional guest patches.
The original frame handshakes at `7A57` and `8283` delimit frames 318..817.
A fixed 26-word little-endian uint32 header precedes a 65,536-byte DS image
and, at each frame start, a 43,552-byte code sample. The extractor checks
the relocated executable from `3A56` through `5297` at each frame start.
It verifies the captured native live tables at both boundaries against
the pre-existing pinned fixture. The fresh DOS run also reproduced the
Level 1 prefix, handoff, all 500 image hashes and 1,000 mapped/table states.

Capture pins (SHA-256):

- Host: `d702a9e1f8a12acacbf69211f21df633bd6cfd5db80baa8dae2b13b8c6def7ea`.
- Observer: `f4aae52825d3b9ec1f77020512811f74c52dc9d26ee59bd746e89beafe1f0ba9`.
- Private instruction stream, 285,189,320 bytes: `67f4a70f12d5c8a099b87834e54a07c005d2dc56da59ad631b6e69d3c8524f2d`.
- Public projection: `421f399696e8da728afc3392ad146ff8d83966ad62d6f494f07aa1ed5ad58c98`.

The first attempt's postprocessor read unprojected map keys. A second
attempt ended in a partial stack record. Neither supplies the regression.
The final stream is flushed per observation and checks every frame bracket.
Only the ordered numeric projection is committed, not RAM or executable
images. With the retained stream, `python3 -B tools/extract_forward_debris.py
PRIVATE_STREAM` emits the canonical JSON lines. The raw-stream hash is
capture-specific; other runs may differ in interrupt-owned bytes.

## Production check

`natural_level2_original` runs the full menu-to-Level-2 input replay using
`--replay-forward-debris`, with no legacy actor seeding. A synchronous
observer reads the actual destination byte before and after the shared
production write. Ordinary gameplay does not enable it. The comparison
retains the original 500-frame RGB and 1,000-boundary checks. The extra
ordered comparison covers only ticks 743..1242, not the Level 1 prefix.
Both the replay and standalone comparison require the new sidecar; older
bundles without it must be regenerated to pass this stronger test.

Each row contains, in order: replay tick, collapse-caller flag, physical
source slot, contact count, ordinal, target cell, input word, last live
debris slot, encoded tag, DS destination address, old signed byte, incoming
signed byte, caller weight, signed numerator, divisor and stored signed
byte. The private extractor also checks that the original caller received
the result. The public projection does not include the full guest stack.
`natural_forward_writes_guard` rejects omitted, reordered, extra, malformed
and modified stores. The older 3,927-tick evidence and its diagnostic
remain historical observations, not the source of the new inputs.
