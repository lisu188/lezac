"""Read a frozen projection from its compact checkout or original producer output.

The pinned manifest describes the generator's gzip, not the checkout transport.
For a fresh compact copy, authenticate the gzip with its family checker in a
separate directory, then compress the returned bytes with lzma.FORMAT_XZ and
preset 4. Check the packed size and SHA-256 against the family checker, and
compare the entire decoded projection before replacing the checkout copy.
Different liblzma releases need not produce the same compressed bytes.
"""

import gzip
import hashlib
import io
import lzma
from pathlib import Path
import stat


def protected_files(fixture):
    # Reserve both names even when only one exists. Reports are written on failure too.
    return [fixture / 'manifest.json', fixture / 'oracle.bin.gz',
            fixture / 'oracle.bin.xz', Path(__file__).resolve()]


def _present(path):
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(mode):
        raise ValueError(f'Not a regular projection: {path}')
    return True


def read_projection(fixture, manifest, xz_bytes, xz_sha256):
    """Call after checking the frozen manifest hash and family-specific size limits."""
    xz = fixture / 'oracle.bin.xz'
    gz = fixture / 'oracle.bin.gz'
    compact = _present(xz)
    if compact == _present(gz):
        raise ValueError('Expected exactly one frozen projection')
    path = xz if compact else gz
    length, digest = ((xz_bytes, xz_sha256) if compact else
                      (manifest['compressed_bytes'], manifest['compressed_sha256']))
    with path.open('rb') as stream:
        packed = stream.read(length + 1)
    if len(packed) != length or hashlib.sha256(packed).hexdigest() != digest:
        raise ValueError(f'Compressed projection differs: {path}')

    size = manifest['projection_bytes']
    if compact:
        decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=32 * 1024**2)
        decoded = decoder.decompress(packed, max_length=size + 1)
        if not decoder.eof or decoder.unused_data:
            raise ValueError('Expected a single complete XZ stream')
    else:
        with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream:
            decoded = stream.read(size + 1)
    if len(decoded) != size or hashlib.sha256(decoded).hexdigest() != manifest['projection_sha256']:
        raise ValueError(f'Decoded projection differs: {path}')
    return decoded
