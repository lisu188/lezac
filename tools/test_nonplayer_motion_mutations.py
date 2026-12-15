"""Compile faults in native and reference paths and require the motion tests to reject each."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
REFERENCE_FAULTS=(
    ('tick','input.tick>>','(input.tick+1u)>>'),
    ('rng','auto randomSeed=input.randomSeed;','auto randomSeed=input.randomSeed^1u;'),
    ('dx','static_cast<uint16_t>(input.dx)','static_cast<uint16_t>(input.dx+1)'),
    ('velocity','static_cast<uint16_t>(input.vx8)','static_cast<uint16_t>(input.vx8+1)'),
    ('tile','input.tiles[offset-0x2054u]','input.tiles[(offset-0x2054u+1u)%4u]'),
    ('animation','animationBytes[offset-0x58u]','animationBytes[(offset-0x58u+1u)%512u]'),
    ('scratch','auto shared=input.shared;','auto shared=input.shared;shared[1]^=1;'),
    ('fault','outcome=ActorMotionPrefixOutcome::DivideError','outcome=ActorMotionPrefixOutcome::Terrain'),
    ('terrain','operation.registers().ip==0x732c','operation.registers().ip==0x732e'),
)
NATIVE_FAULTS=(
    ('flyer_clock','input.tick % period == 0','(input.tick + 1u) % period == 0'),
    ('flyer_threshold','distance < threshold','distance <= threshold'),
    ('flyer_speed','speed * 2u','speed * 3u'),
    ('flyer_random','TurboRandom random(input.randomSeed);','TurboRandom random(input.randomSeed ^ 0x10000u);'),
    ('flyer_scratch','{period, threshold, speed}','{period, speed, threshold}'),
    ('flyer_clock_fault','result.stopIp = 0x70dc;','result.stopIp = 0x70de;'),
    ('flyer_zero_span_cost','span == 0 ? 35 : 38','span == 0 ? 36 : 38'),
    ('friction_stop','magnitude < 43','magnitude <= 43'),
    ('friction_min','static_cast<int16_t>(std::abs(int{velocity}))','std::abs(int{velocity})'),
    ('gravity','vy8 + 0x40','vy8 + 0x41'),
    ('gravity_cap','std::min<int16_t>(next, 0x7ff)','std::min<int16_t>(next, 0x800)'),
    ('landing','y & ~7','y & ~31'),
    ('gravity_work','next > 0x7ff','next >= 0x7ff'),
    ('gravity_request','GroundActor::Walker && step.landed','GroundActor::Timed && step.landed'),
    ('gravity_preserve','if (actor == GroundActor::Walker && step.landed)',
     'motion.facingRequest = !!motion.facingRequest; if (actor == GroundActor::Walker && step.landed)'),
    ('gravity_rebound','vy8 > 1600','vy8 >= 1600'),
    ('gravity_quarter','-vy8 / 4','-vy8 / 3'),
    ('ground_cost','? 27 : (motion.vx8','? 28 : (motion.vx8'),
    ('walker_sign','magnitude / motion.vx8','motion.vx8 < 0 ? -1 : 1'),
    ('ledge_class','tile == 0 || tile > 0x52','tile == 0 || tile > 0x4c'),
    ('ledge_turn','negative ? left : right','negative ? right : left'),
    ('ledge_restore','motion.x = input.originalX;','motion.x = input.x;'),
    ('walker_selector','actor[negative ? 3 : 4]','actor[negative ? 4 : 3]'),
    ('passthrough','.instructions = 8,','.instructions = 7,'),
)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cxx',required=True)
    parser.add_argument('--fixture',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    args.out=Path(tempfile.mkdtemp(prefix='run-',dir=args.out))
    native = ROOT/'src/core/actor_motion_prefix.cpp'
    reference = ROOT/'tests/core/actor_motion_prefix_reference.cpp'
    sources = (native, reference, ROOT/'src/core/actor_steering_vector.cpp',
               ROOT/'tests/core/actor_motion_prefix_test.cpp')
    originals = {path: path.read_bytes() for path in sources}
    environment = dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy')
    flags = [args.cxx, '-std=c++23', '-O1', '-Wall', '-Wextra', '-Werror', '-pedantic',
             '-I'+str(ROOT/'src'), '-I'+str(ROOT/'tests/core')]
    objects = {src: args.out/(src.stem+'.o') for src in sources}
    for path, obj in objects.items():
        subprocess.run([*flags, '-c', path, '-o', obj], env=environment, check=True, timeout=180)

    results = []
    faults = [(reference, fault) for fault in REFERENCE_FAULTS] + [(native, fault) for fault in NATIVE_FAULTS]
    for source, (name, before, after) in faults:
        text = originals[source].decode()
        if text.count(before)!=1:
            raise ValueError('Motion fault anchor differs: '+name)
        altered = args.out/(name+'.cpp')
        altered.write_text(text.replace(before, after), encoding='utf-8')
        exe = args.out/name
        linked = [obj for path, obj in objects.items() if path != source]
        build = subprocess.run([*flags, altered, *linked, '-o', exe], env=environment,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
        (args.out/(name+'-build.log')).write_bytes(build.stdout)
        if build.returncode:
            raise ValueError('Motion mutant did not compile: '+name)
        # Direct phase probes exercise the rebound and non-boolean request bytes;
        # only the distinct-X probe separates the original and adjusted locals.
        direct = ('ledge_restore', 'gravity_work', 'gravity_request', 'gravity_preserve',
                  'gravity_rebound', 'gravity_quarter')
        command = [exe] if name in direct else [exe, args.fixture]
        run = subprocess.run(command, env=environment, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=180)
        (args.out/(name+'-run.log')).write_bytes(run.stdout)
        if run.returncode == 0 or b'nonplayer_motion=failed' not in run.stdout:
            raise ValueError('Motion fault was not rejected: '+name)
        results.append(dict(fault=name, exit_code=run.returncode))
        if any(path.read_bytes() != original for path, original in originals.items()):
            raise ValueError('Motion source changed')
    (args.out/'report.json').write_text(json.dumps(dict(status='passed', results=results,
        original_sha256=hashlib.sha256(originals[native]).hexdigest(),
        reference_sha256=hashlib.sha256(originals[reference]).hexdigest()), indent=2)+'\n')
    print(f'nonplayer_motion_mutations=ok faults={len(results)} sources_preserved=1')


if __name__=='__main__':
    main()
