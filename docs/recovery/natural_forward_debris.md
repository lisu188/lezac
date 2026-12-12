# Natural horizontal fragment writes at 1000:3D2D

Run `ctest --test-dir build --output-on-failure -R '^natural_forward_debris_original$'`.
The [test](../../tools/natural_forward_debris.py) plays the same
[two-player input](../../tests/routes/two_player_handoff.route) twice from
the menu with dummy SDL video and sound. No saved game, actor injection or
original state enters the C++ simulation. The only difference between runs
is the opt-in `--forward-debris` observer on `--replay-campaign-scout`.

## Original observations

A fresh run of the supplied original executable used a private DOSBox display,
dummy audio, a fixed initial RNG, normalized gameplay controls and Return at
the results and intro waits. The contact observation records four boundaries:

| CS offset | Observation |
| --- | --- |
| 3BC0 | Caller, incoming signed velocity, mass, contact cell and pre-seed live bound |
| 3CD4 | Signed 32-bit numerator and unsigned 16-bit denominator before division |
| 3D21 | Resolved physical target, live bound and old velocity before the store |
| 3D31 | Target row after 3D2D, including unchanged bytes on either side of velocity |

The 882 observations cover 221 forward calls with one contact each. Two target
the collapse bank, not 3D2D. Of 219 debris writes, 192 are in Level 1 and 27
in Level 2. They span 117 ticks; 173 change the stored byte and four target
newly seeded slots. For every write the target is live (slot 200 through the
current DS:207E). The signed numerator is incoming velocity times caller mass
plus previous target velocity. The divisor is caller mass plus one; 81 cases
distinguish truncation of negative quotients toward zero from floor division.

| Route tick | Caller | Slot | Incoming | Mass | Previous | Store |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 253 | fragment | 211 (new) | 95 | 1 | 0 | 47 |
| 257 | fragment | 207 | -23 | 1 | -48 | -35 |
| 272 | collapse | 213 | -26 | 20 | -16 | -25 |
| 905 | collapse | 204 | -10 | 26 | 0 | -9 |

The additional observation points were restored and the child exited. All
585 selected RGB images matched the earlier run without the contact observers.
The full data segments were not identical: 23 distinct byte offsets differed
at least once. No timing or complete RAM equivalence is inferred. The earlier
standalone queue execution from rendered states was exploratory only: it
matched the selected end state on 317 of 353 updates, and skipped the preceding
actor and player passes. All 123 candidate velocity changes it identified
were subsequently found in the direct run; it is not the reference.

## Comparison

For each original 3D2D event, append one compact ASCII JSON array plus LF:

```text
[tick,frame,collapse,incoming,mass,cell,initial_bound,live_bound,slot,previous,numerator,divisor,stored]
```

The caller is 0 for return 4C99 and 1 for 5295. The cell is DS:659A divided by
two and the slot is the target tag minus 20000. Sample the divisor at 3CD4:
the same local at BP-8 is reused for the target tag by 3D21. Record the
actual post-store byte, even if it is unchanged. The C++ observer surrounds
the existing production store and reads the destination back. It does not
replace the calculation or write. The checker verifies the event order and
all fields against the original SHA-256, then compares every ordinary replay
file byte for byte with observation disabled.

The RGB digest concatenates raw 320 by 200 RGB payloads at ticks 4-384,
660, 730, and 731-932. The two waits are event-aligned, not a claim about
every intermediate presentation. This one route does not establish reverse
writes, multiple contacts per call, unrelated routes, the three historical
Level 2 writes, physical input or whole-game fidelity.

SHA-256 identities (private observations and RAM remain outside Git):

- LEZAC.EXE: `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`
- DOSBox: `9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`
- Observer: `f1095aecd03c39e78afb81e1e3f52ff12f4ea0f02d15e3472df949428ccb53c5`
- Original contact observations (uncompressed): `e99b2c961a6a8077eb9a3f058d0a7a7c8e94c2bf427c100531110059b10ec25e`
- Private capture archive: `8b96024e7f301c2b70a88513bfeb8de4bc922d6c09e27a23b3107e45a3959996`

## Physical storage and the resident loader

A second DOS capture checks the backing, not just live rows. At each
presentation and post-update boundary concatenate these half-open DS slices
in order, without masking or converting fields:

| DS bytes | Contents |
| --- | --- |
| 209E:292B | 199 eleven-byte flame rows including the word at +2 |
| 78D6:799D | 199 mass bytes |
| 292B:6569 | 1401 debris rows and the eleven-byte contact guard at 655E |
| 6620:74C6 | 250 fifteen-byte collapse rows, stopping before the spawners |

Each C++ `fracture_storage.bin` record begins with the little-endian 32-bit
route tick and a byte (0 present, 1 post-update), then the 21,560 bytes
above. The checker verifies all 1,858 headers. The DOS digest includes only
payloads, ordered by tick then phase, for ticks 4-384 and 731-932, plus
only the presentations at 660 and 730. There are 1,168 samples and
25,182,080 bytes. The presentation at the next intro retains the entire
physical contents from the results wait. This check is independent of
live counts: it cannot detect an incorrect queue length on its own.

The comparison includes 768 live flame, 10,691 live debris and 2,083 live
collapse rows. Inactive tails contain nonzero bytes in 739, 491 and 816
samples respectively. The guard is nonzero in 749. Reading a slot through
the mutating lane adapter would allocate it, so the observer uses const
retained rows and zero-extends only unallocated storage.

### Why there are two captures

In the first run, all 1,168 snapshots contain `0d 01 92 01 02 72` at
DS:4428 in unused debris slot 828. This is the COM loader's interrupt frame:
IP 010D follows its INT 21h, CS 0192 is the resident segment, and FLAGS
is 7202. The address is 0192:FFF8 (linear 11918). Adding a second resident
moved this sequence to DS:4178 and left another frame, `08 01 9d 02 02 72`,
at DS:5228. Moving SP inside the first COM allocation alone left part of
the earlier DOS entry frame. That attempted capture was rejected. Even
launching LEZAC directly without the recorder left three nonzero bytes at
DS:54DB-54DD in this DOSBox configuration. Unused slots depend on launch
history; none of those constants belong in the C++ seeder.

For the second run, use the same resident program generator with
`RESIDENT_PARAGRAPHS = 0x600` instead of 0x100, including the corresponding
COM length and DOS allocation check. The original executable then loads at
CS 07AD, DS 124F. The old COM stack falls inside the loaded code image,
not the game's uninitialized queues. The complete debris bank was verified
zero before gameplay. No queue memory was cleared by the observer.
The two captures match in all other physical bytes, all 219 projected
contact events and all 585 RGB frames. Only the second capture supplies the
storage digest. The first loader and its historical fixtures remain unchanged.
This is not a claim about arbitrary DOS memory layouts or whole-RAM equality.

Second-run SHA-256 identities:

- Observer: `93663f2e5528c8a970ba70cb15135f40ebbe7c05c81ee6d1bbdf4d85ad048a64`
- Resident loader: `d32519b4a4ee25d06002ac0598db9bd5376ee1dfa238daa290fba2e32edc2e11`
- Original contact observations (uncompressed): `80e0648e1c0a3b4f7dc2f697e9f32029e33c8760963a4c3bf20bcf48df92046f`
- Physical payloads: `8f2532d137e90effaa743fd65e782d737f1b4f8e5b7d80ca1a20ebc23013fb1c`
- Private capture archive: `39e3f0954d9e66da8e30dac070bf305b5d7ae9a657e13c9d2ce8265daf316b3d`
