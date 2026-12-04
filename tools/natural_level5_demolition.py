"""Original map-plane checks for the seven demolition transitions on Level 5."""
from collections import Counter
import hashlib
import struct
import zlib

from level1_fidelity import EvidenceError
from natural_level5_entry import require

FIRST, LAST = 13072, 13488
WIDTH, HEIGHT = 110, 62
CHANGES = [(13245, 77, 86), (13369, 86, 96), (13400, 96, 103),
           (13435, 103, 112), (13455, 112, 130), (13473, 130, 144), (13474, 144, 146)]


def physical_groups(words):
    require(len(words) == 2*WIDTH*HEIGHT, 'demolition word plane dimensions differ')
    # A hit flags a group before its cells are removed. Compare physical keys
    # across endpoints, not just unflagged cells at the instant of the hit.
    return Counter(n & 0x7fff for n, in struct.iter_unpack('<H', words) if 0 < (n & 0x7fff) < 0x4000)


def check_planes(start, end):
    before, after = start['tiles'], end['tiles']
    require(len(before) == len(after) == WIDTH*HEIGHT, 'demolition object plane dimensions differ')
    objectives = [(56,45), (29,48), (38,48)]
    for plane in (before, after):
        require([(i % WIDTH, i // WIDTH) for i, v in enumerate(plane) if v == 107] == objectives,
                'demolition remaining objectives differ')
    for row in (35, 36):
        section = slice(row*WIDTH + 19, row*WIDTH + 70)
        require(before[section] == after[section], 'demolition floor cross-section differs')
    old, new = physical_groups(start['words']), physical_groups(end['words'])
    require(not (new-old) and old-new == {28:9, 36:7, 42:14, 43:18, 45:2, 55:9, 56:10},
            'demolition physical group loss differs')


def original_plane(path, size, digest):
    with path.open('rb') as stream:
        compressed = stream.read(size + 129)
    require(len(compressed) <= size+128, 'oversize demolition map archive')
    decoder = zlib.decompressobj()
    try:
        data = decoder.decompress(compressed, size+1)
    except zlib.error as exc:
        raise EvidenceError('invalid demolition map stream') from exc
    require(len(data) == size and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
            and hashlib.sha256(data).hexdigest() == digest, 'demolition map fingerprint differs')
    return data


def verify_export(source, rows):
    by_tick = {12270+r['index']:r for r in rows}
    changes = [(t,r['present']['destroyed'],r['post_update']['destroyed']) for t,r in by_tick.items()
               if r['present']['destroyed'] != r['post_update']['destroyed']]
    require(changes == CHANGES, 'demolition destruction boundaries differ')
    endpoints = {}
    for t in (FIRST, *(t for t, _, _ in changes), LAST):
        for phase in ('present','post_update'):
            planes = {k:original_plane(source/f'original-{t}-{phase}-{k}.z', size, by_tick[t][phase][k])
                      for k,size in [('tiles',WIDTH*HEIGHT),('words',2*WIDTH*HEIGHT)]}
            if t in (FIRST,LAST) and phase == 'post_update':
                endpoints[t] = planes
    check_planes(endpoints[FIRST], endpoints[LAST])
