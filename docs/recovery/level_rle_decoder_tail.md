# Level Decoder Output Tails

The original decoder at `082D:0000` (file `0x8a40`, 273 bytes) writes each
run inclusively. Its run length is a nibble plus one; it writes both the start
and end positions, then advances the output cursor by the run length. When
that cursor reaches the requested output length, the last run has already
written between one and sixteen bytes beyond the logical plane.

`decodeLevelRle3WithTail` retains that exact written suffix separately from
the logical payload. The existing `decodeLevelRle3` payload-only interface is
unchanged. `PresentationState` still overwrites only the compressed prefix of
the retained 60,000-byte input/background buffer. `App` applies the object
decoder tail before decoding words, and applies the word tail afterwards.
`MapPlaneMemory` preserves the suffix in the same backing used for wrapped
and overlapping map reads. A small allocation can alias an object tail with
the later word allocation, so this write order is significant.

The C++26 map and ZBG readers share `expandRle3`. Each complete three-byte
group specifies two runs: high nibble plus one of byte 1, then low nibble
plus one of byte 2. Stop after either run reaches the target. Each new run
overwrites the previous endpoint, so only level planes append one final
inclusive byte before splitting off the tail. The ZBG loader counts cursor
advances inside the declared payload and crops to 64,000 pixels. It rejects
a short stream, even one that advances 63,999 pixels. This is a C++ input
validation rule, not evidence about malformed files in DOS.

## Rebuilding the shipped compressed input

The JSON rows describe the result of decoding just the stored bytes into a
zero-filled plane. During play the same decoder instead continues reading the
shared input buffer. Using the rows directly therefore loses both the buffer
writes and any output from retained bytes.

For the seven shipped maps, greedily take two runs of at most 16 bytes each,
high nibble first, while at least 32 bytes remain. Word rows are serialized
low byte first. The cursor stops short by the following byte counts in level
order (tiles/words): 9/12, 25/5, 11/11, 9/15, 13/30, 9/22, 9/12. The last
inclusive write is part of the decoded rows. This is an inference from the
shipped data, not a general specification for the original authoring tool.
Only restore the pair if both sizes match and decoding each prefix alone
reproduces its rows exactly. Otherwise keep the authored arrays directly.

`level_bank_roundtrip` reconstructs 40,275 compressed bytes plus 772 bytes of
headers, counts and records from JSON and compares all 41,047 bytes with
`LIVELS.SCH` (SHA-256
`d8b553871014108515d6af05b0853de8ccc22e4d3e44d63533ba1167fdc8c7b2`).
`lezac_level_bank_test --emit <output>` needs only `LIVELS.SCH.json`.
`level_loading_parity` compares the two C++ asset paths through 18 level
loads and 144 frames, including a restart and a return to a smaller map.
These scripted comparisons do not establish natural DOS campaign parity.

## Original Evidence

The checksummed fixture `tests/fixtures/level_rle_tail_original.json.gz` was
produced by `tools/capture_level_rle_tail.py` using Unicorn 2.1.4 and the
unmodified, relocated original executable. Fourteen cases decode both planes
of all seven shipped levels in ascending order using a retained input buffer.
Eight synthetic cases cover run boundaries, first-run termination, second-run
termination, and both maximum sixteen-byte tails.

Each original call is executed with a write observer and without that observer.
The complete 1 MiB RAM image and all fourteen recorded registers must agree.
There are no memory-read hooks, patched instructions, or interrupt/I/O stubs.
The original code region must remain unchanged and the far return must preserve
the caller's BP and pop the original arguments. These are seeded routine calls,
not natural campaign or level-reload observations.

To regenerate into a new path with Unicorn 2.1.4 available:

```sh
python3 -B tools/capture_level_rle_tail.py --root . --out /tmp/level-rle-tail-original.json.gz
sha256sum /tmp/level-rle-tail-original.json.gz
```

The fixture SHA-256 is
`8a49090e26f0b3d8d55db6dfc2341b34cab29085e9241be4acd626214898f5cb`.
It is byte-pinned with `-text` for cross-platform checkout stability.

## Verification

`level_rle_tail_original` compares the compiled production resource and
presentation decoders with all 22 cases: 143,247 logical payload bytes and
106 tail bytes, with no masks. The test also checks that both payload-only
interfaces retain their previous output contract. `level_rle_tail_unit` covers
exact written extent, empty/truncated input compatibility, alias write order,
and tail persistence across a subsequent allocation. `level_rle_tail_checker`
rejects nine corrupted fixture/output controls.

Focused local GCC and MSVC builds passed these checks and the existing
map-memory unit test passed with the updated header. A separate bounded
production-composition probe used the observed all-zero menu input buffer,
decoded Level 1, and read both complete 64 KiB map windows. Both compiler
outputs matched three unchanged-original startup RAM captures byte-for-byte:
393,216 compared bytes, zero differences, no masks. The previous production
probe differed at eight physical bytes, visible in both overlapping windows.
The original instruction trace and captured startup RAM both identify these
as eight `0x33` bytes written by the final word-plane run.

The startup RAM captures are retained in the task evidence bundle from
`natural-startup-heap-observation-t147`; the corrected compiler probes and
source pins are retained in `rle-tail-native-t149`. The probe uses observed
menu memory as exogenous input. It is not a complete C++ startup replay or a
full App memory-state comparison. The production App integration was checked
locally with `-fsyntax-only`; full build/runtime validation is delegated to CI
while the host disk guard is active.

This fix does not establish arbitrary Pascal heap-fragmentation parity,
natural reload/campaign history, a gameplay consequence of the extra bytes,
frame/pixel parity, sound-runtime parity, or whole-game completion. The broad
completion flags in `port_completion_status.md` remain unchanged.

## C++23 Integration And Failure Evidence

The current integration retains the original decoder and startup-allocation
changes on the C++23 foundation. Original producers and fixtures are unchanged;
logical payload APIs, retained backing ownership and original write order remain
explicitly covered. The physical map is allocated when play is selected, not
while preparing the title menu. Full App startup memory comparison remains a
separate test from the compiled decoder comparison.

Local review reproduced a checker defect: a failed compiled comparison removed
its input and partial output when `TemporaryDirectory` closed. The checker now
reserves a unique evidence directory, retains input/output and stdout/stderr,
and records hashes, exit status and failures. Secondary retention errors cannot
replace the initial native error. A successful comparison cannot pass if its
required evidence was not retained. Only verified redundant raw copies from
successful comparisons are removed.

The optional `--out` argument places those run directories under the CMake
artifact root. Repeated calls never overwrite an earlier run. Focused stdlib
tests exercise success, malformed output, native failures, timeouts, launch
errors, retention errors, repeat ownership, executable identity and silent,
input-only invocation. These injected controls are not original execution or
new App runtime proof. Fresh exact-head native CI and review remain merge gates.
