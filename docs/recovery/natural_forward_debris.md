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
