"""Manually recapture the Level 4 digest rows from an owned DOSBox child in WSL."""
import argparse
import ast
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import zipfile

import capture_original_level1_handoff as handoff
import capture_original_level1_results as reels
import capture_original_level1_typing as typing
import level1_fidelity as fidelity
import level1_original as original
from original_capture_contract import read_canonical_assets, validate_geometry

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/fixtures/natural_level4_far_span'
BASE = ROOT / 'docs/recovery/evidence/natural_level4_bridge_escape_20261103/capture-level4-continuation-t298.py.gz'
HOST = '9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b'
FIRST, LAST = 18700, 19285
require = fidelity.require


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def campaign_session(report):
    # Reuse the exact original campaign handoffs, without executing the archived
    # observer's machine-specific paths, entry point or old observation window.
    raw = gzip.decompress(BASE.read_bytes())
    require(digest(raw) == '3070fded56c191eb5214c4cc2a6a91183941236f028e65681a26a38226ad3ee5',
            'campaign observer fingerprint differs')
    cls, = [node for node in ast.parse(raw).body if isinstance(node, ast.ClassDef) and node.name == 'Session']
    cls.body = [node for node in cls.body if not isinstance(node, ast.FunctionDef) or node.name not in ('observe', 'walk')]
    ns = dict(original=original, handoff=handoff, reels=reels, typing=typing, struct=struct, time=time,
              report=report, save_report=lambda: None)
    exec(compile(ast.Module(body=[cls], type_ignores=[]), str(BASE), 'exec'), ns)
    return ns['Session']


def observe(session, tick, phase, backups):
    state, ds, _, _ = session.native_state()
    require(ds[0x79b7] == 4 and original.word(ds, 0x78c2) == tick - 1623, 'original observation tick differs')
    count = original.word(ds, 0x2080)
    require(count <= 250, 'invalid live collapse count')
    name = f'ds-{tick}-{phase}.bin'
    backups.writestr(name, ds)
    require(backups.read(name) == ds, 'private snapshot readback differs')
    result = dict(collapse_count=count, collapse_sha256=digest(ds[0x6620:0x6620 + 15 * count]),
                  destroyed=original.word(ds, 0x78c8), tiles_sha256=digest(bytes.fromhex(state['tiles'])),
                  words_sha256=digest(bytes.fromhex(state['words'])))
    return result


def gameplay(session, events, out, rows, first, last, level, offset):
    backups = None
    try:
        for tick in range(first, last + 1):
            session.wait(2)
            for event in events.get(tick - 1, []):
                if event['key'] in original.BANK:
                    session.write(session.ds + original.BANK[event['key']], bytes([event['action'] != 'up']))
            session.release(2)
            session.wait(3)
            if tick >= FIRST:
                if (tick - FIRST) % 100 == 0:
                    if backups is not None:
                        backups.close()
                    backups = zipfile.ZipFile(out / f'private-ds-{tick}.zip', 'x', zipfile.ZIP_DEFLATED)
                present = observe(session, tick, 'present', backups)
                rgb = session.screenshot()
                require(len(rgb) == 320 * 200 * 3, 'original RGB extent differs')
            session.release(3)
            session.wait(4)
            require(original.word(session.read(session.ds + 0x78c2, 2), 0) == tick - offset and
                    session.read(session.ds + 0x79b7, 1) == bytes([level]), 'campaign frame differs')
            if tick >= FIRST:
                rows.append(dict(tick=tick, present=present, rgb_sha256=digest(rgb),
                                 post_update=observe(session, tick, 'post_update', backups)))
            if tick % 500 == 0:
                print(f'original level={level} tick={tick}', flush=True)
            if tick != last:
                session.release(4)
    finally:
        if backups is not None:
            backups.close()


def capture(out):
    import resource
    require(sys.platform == 'linux' and not sys.flags.optimize and Path.cwd() == Path('/dev/shm'),
            'use the documented WSL command, from /dev/shm, without Python optimization')
    require(os.environ.get('DISPLAY') and os.environ.get('SDL_AUDIODRIVER') == 'dummy' and
            'SDL_VIDEODRIVER' not in os.environ, 'private display and dummy audio required')
    screen = subprocess.check_output(['xdpyinfo'], text=True)
    require(any(line.split()[:2] == ['dimensions:', '640x480'] for line in screen.splitlines()),
            'private screen must measure 640x480')
    host = Path(shutil.which('dosbox') or '').resolve(strict=True)
    require(host.is_file() and fidelity.sha256(host) == HOST, 'DOSBox fingerprint differs')
    route = FIXTURE / 'far-span.route'
    require(fidelity.sha256(route) == '021b38e53beeef901fd33250dd7009ab9aab652d3be8aba7e877e17eb9bb1933',
            'capture route fingerprint differs')
    settings, events = fidelity.read_route(route)
    prefix = ROOT / 'tests/fixtures/level1_original/completion_gate/route.txt'
    initial, inputs = fidelity.read_route(prefix)
    require(settings == dict(initial, ticks=LAST) and {t:r for t,r in events.items() if t<initial['ticks']} == inputs,
            'completion-gate prefix differs')
    assets = read_canonical_assets(ROOT)
    out = out.resolve()
    require(not out.is_relative_to(ROOT) and not out.is_relative_to(Path('/dev/shm')),
            'choose a fresh private durable directory outside the checkout')
    disk = shutil.disk_usage(out.parent)
    require(disk.free > disk.total * .1 + 256 * 1024**2, 'private backup disk guard')
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    out.mkdir(mode=0o700)
    report = dict(status='incomplete', handoffs=[], route_sha256=fidelity.sha256(route), host_sha256=HOST)
    session = None
    try:
        work = Path(tempfile.mkdtemp(prefix='lezac-span-', dir='/dev/shm'))
        report['scratch'] = str(work)
        for key in ('TMP', 'TEMP', 'TMPDIR'):
            os.environ[key] = str(work)
        runtime = work / 'runtime'
        runtime.mkdir()
        for name, value in assets.items():
            if name != 'SETUP.LOG':
                (runtime / name).write_bytes(value)
        session = campaign_session(report)(argparse.Namespace(route=prefix, startup_seconds=10, intro_seconds=3),
                                           runtime, work)
        def verify_header(row):
            if row['kind'] == 'header':
                require(row['dosbox_sha256'] == HOST and row['exe_sha256'] == original.EXE_SHA256, 'live image differs')
                geom = validate_geometry(session.xdo('getwindowgeometry', '--shell', session.window), session.window)
                require(0 <= geom['X'] <= 320 and 0 <= geom['Y'] <= 280 and
                        session.xdo('getwindowpid', session.window) == str(session.child.pid), 'owned window differs')
                require(fidelity.sha256(work / 'dosbox.conf') == '2cccf1599309e199146203434f90a7660064f44cfa145a285bbcf06c44ed541f' and
                        fidelity.sha256(work / 'L1ORACLE.COM') == '3266289aa2e088088a5ff3be48a415321f527265a0de1c1a810cd978ca1ff400',
                        'DOSBox configuration or resident loader differs')
                report['geometry'] = geom
        require(session.capture(verify_header) == 305 and 'geometry' in report, 'original prefix incomplete')
        rows = []
        for level, first, last, offset in ((2,731,3094,425),(3,3777,8905,1107),(4,9422,LAST,1623)):
            session.handoff(level - 1)
            gameplay(session, events, out, rows, first, last, level, offset)
        (out / 'observed-rows.json').write_text(json.dumps(rows, separators=(',', ':')), encoding='ascii')
        # Compare only after recording the original; no C++ state feeds the observer.
        from natural_level4_far_span import original_rows
        require(len(rows) == LAST - FIRST + 1 and rows == original_rows(), 'original recapture differs')
        report['status'] = 'match'
    except BaseException as error:
        report['error'] = repr(error)
        raise
    finally:
        try:
            if session is not None:
                session.close()
                report['restored'] = bool(session.restored and session.extra_restored)
                report['child_terminal'] = session.child is None or session.child.poll() is not None
                if report['status'] == 'match':
                    require(report['restored'] and report['child_terminal'], 'capture cleanup incomplete')
        except BaseException as error:
            report.update(status='incomplete', cleanup_error=repr(error))
            raise
        finally:
            (out / 'capture.json').write_text(json.dumps(report, indent=2), encoding='ascii')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-out', type=Path, required=True)
    parser.add_argument('--approve-owned-dosbox-observer', action='store_true', required=True)
    args = parser.parse_args()
    def interrupt(*unused):
        raise TimeoutError('bounded original capture interrupted')
    signal.signal(signal.SIGALRM, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    signal.alarm(2400)
    try:
        capture(args.private_out)
    finally:
        signal.alarm(0)
