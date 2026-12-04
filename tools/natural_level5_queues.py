"""Original live record fingerprints for the Level 5 pickup routes."""
import gzip
import hashlib
import struct

from level1_fidelity import require

FIRST, LAST = 13876, 14360
PHASES = ('present', 'post_update')
SIZE = (LAST - FIRST + 1) * len(PHASES) * 32
SHA = 'b1f2fcb76ec43350d04bbbcbc325f1da6c6a191656ede05164a56522395a2c9d'
DEBRIS = struct.Struct('<HHbbbbBBB')
COLLAPSE = struct.Struct('<HHHBBbbHBBB')


def fingerprint(tick, phase, debris, collapse):
    n, c = len(debris) // DEBRIS.size, len(collapse) // COLLAPSE.size
    require(len(debris) == n * DEBRIS.size and n <= 1401 and
            len(collapse) == c * COLLAPSE.size and c <= 250, 'invalid live record extent')
    header = struct.pack('<IBHH', tick, PHASES.index(phase), n + 199, c)
    return hashlib.sha256(header + debris + collapse).digest()


def original_digest(tick, phase, ds):
    require(len(ds) == 65536, 'incomplete DOS data segment')
    bound, c = struct.unpack_from('<HH', ds, 0x207e)
    require(199 <= bound <= 1600 and c <= 250, 'invalid DOS live record count')
    return fingerprint(tick, phase, ds[0x292b:0x292b + (bound - 199) * DEBRIS.size],
                       ds[0x6620:0x6620 + c * COLLAPSE.size])


def original_reference(snapshots):
    return b''.join(original_digest(t, ph, snapshots.read(f'ds-{t-12270}-{ph}.bin'))
                    for t in range(FIRST, LAST + 1) for ph in PHASES)


def read_reference(directory):
    with gzip.open(directory / 'fallen-queues.bin.gz', 'rb') as f:
        raw = f.read(SIZE + 1)
    require(len(raw) == SIZE and hashlib.sha256(raw).hexdigest() == SHA,
            'fallen DOS queue fixture differs')
    return raw


def cpp_digest(tick, phase, state):
    debris = b''.join(DEBRIS.pack(*row) for row in state['debris'])
    # Trace coordinates, unflagged word and cell count are derived. All 15
    # stored bytes, including both phases and the two subpixels, are below.
    collapse = b''.join(COLLAPSE.pack(r[2], r[3], r[5], r[6], r[7], r[8], r[9],
                                      r[12], r[10], r[11], r[13]) for r in state['collapse'])
    return fingerprint(tick, phase, debris, collapse)


def check(state, tick, phase, reference):
    require(FIRST <= tick <= LAST and phase in PHASES, 'outside fallen queue window')
    offset = 32 * (len(PHASES) * (tick - FIRST) + PHASES.index(phase))
    require(cpp_digest(tick, phase, state) == reference[offset:offset+32],
            f'{tick} {phase}: live debris or collapse records differ')


# The queue digest binds tick, phase, counts and occupied bytes. The original
# flame projection excludes the retained word at +2 and all unoccupied slots.
EASTERN_RECORDS_SHA = '781ae966d47ddd3b37ffbf44e9e26de59ac8ec804782c75b7a54ea35b0b7e2dd'
FLAME = struct.Struct('<HbbbbBBBB')


def eastern_sample(queue_digest, flames):
    return queue_digest + bytes([len(flames)]) + b''.join(FLAME.pack(*row) for row in flames)
