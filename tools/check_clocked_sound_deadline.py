"""Guard live deadline assertions; compiled CTests exercise the actual loop."""
from gameplay_source import gameplay_source_text
from pathlib import Path

from source_guardrails import function_ranges, mask_cpp


ROOT = Path(__file__).resolve().parents[1]


def check(app, cmake):
    ranges = function_ranges(app, ['debugClockedSoundLive'])
    if 'debugClockedSoundLive' not in ranges:
        raise RuntimeError('missing live diagnostic')
    first, last = ranges['debugClockedSoundLive']
    raw = ''.join(app.splitlines(keepends=True)[first - 1:last])
    live = mask_cpp(raw)
    required = (
        'if (stallAtDeadline && !stalled)', 'SDL_Delay(850);',
        'return soundTime() - start >= std::chrono::milliseconds{600};',
        'start = soundTimeline_.lastService();',
        'initialRemainder = soundTimeline_.sampleRemainder();',
        'initialClock = sound_.clockState();',
        'const auto serviced = soundTimeline_.lastService();',
        'const auto elapsed = serviced - start;',
        '(static_cast<uint64_t>(elapsed.count()) * kAudioSampleRate + initialRemainder) / 1000000',
        'initialClock.pitAccumulator +',
        'advancedSamples * lezac::sound::kPitClockRate',
        'uint64_t{kAudioSampleRate} * lezac::sound::kBiosTimerDivisor',
        'elapsed < std::chrono::milliseconds{600}',
        'serviced < beforeFinalService',
        'serviced > afterFinalService',
        'state.renderedSamples != initialClock.renderedSamples + advancedSamples',
        'state.interrupts != initialClock.interrupts + scaledPit / threshold',
        'state.pitAccumulator != scaledPit % threshold',
    )
    for snippet in required:
        if snippet not in live:
            raise RuntimeError('missing deadline contract: ' + snippet)
    final_service = (
        '        const auto beforeFinalService = soundTime();\n'
        '        serviceSoundClock();\n'
        '        const auto afterFinalService = soundTime();'
    )
    if final_service not in live or live.index(final_service) < live.index('runInteractive('):
        raise RuntimeError('missing bracketed final service')
    if 'sdl_.useDummyAudio();' not in live or live.index('sdl_.useDummyAudio();') > live.index('runInteractive('):
        raise RuntimeError('audible diagnostic')
    if '12000' in live or '18000' in live or 'state.interrupts <' in live:
        raise RuntimeError('fixed wall-clock window restored')
    for snippet in (
        'foreach(clock_state IN ITEMS menu pause)',
        'NAME clocked_sound_live_${clock_state}_stalled',
        '"${CMAKE_CURRENT_BINARY_DIR}/clocked-sound-checks" --stall-at-deadline',
        'ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"',
        'stalled_deadline=1',
    ):
        if snippet not in cmake:
            raise RuntimeError('missing compiled regression: ' + snippet)


def main():
    app = gameplay_source_text(ROOT)
    cmake = (ROOT / 'CMakeLists.txt').read_text(encoding='utf-8')
    check(app, cmake)
    mutations = (
        (app.replace('        serviceSoundClock();\n        const auto afterFinalService',
                     '        const auto afterFinalService', 1), cmake),
        (app.replace('const auto elapsed = serviced - start;',
                     'const auto elapsed = std::chrono::milliseconds{600};', 1), cmake),
        (app.replace('+ initialRemainder) / 1000000', ') / 1000000', 1), cmake),
        (app.replace('initialClock.pitAccumulator +', 'uint64_t{0} +', 1), cmake),
        (app.replace('state.renderedSamples != initialClock.renderedSamples + advancedSamples',
                     'state.renderedSamples < 12000', 1), cmake),
        (app.replace('state.interrupts != initialClock.interrupts + scaledPit / threshold',
                     'state.interrupts < 10', 1), cmake),
        (app.replace('state.pitAccumulator != scaledPit % threshold', 'false', 1), cmake),
        (app.replace('serviced < beforeFinalService',
                     'false', 1), cmake),
        (app.replace('SDL_Delay(850);', 'SDL_Delay(1);', 1), cmake),
        (app.replace('sdl_.useDummyAudio();', ';'), cmake),
        (app, cmake.replace('NAME clocked_sound_live_${clock_state}_stalled',
                            'NAME disabled_live_${clock_state}_stalled', 1)),
        (app, cmake.replace('"${CMAKE_CURRENT_BINARY_DIR}/clocked-sound-checks" --stall-at-deadline',
                            '"${CMAKE_CURRENT_BINARY_DIR}/clocked-sound-checks"', 1)),
    )
    for index, changed in enumerate(mutations):
        if changed == (app, cmake):
            raise RuntimeError(f'mutation {index} did not change source')
        try:
            check(*changed)
        except RuntimeError:
            continue
        raise RuntimeError(f'mutation {index} was accepted')
    print('clocked_sound_deadline_contract=ok mutations=12 compiled_live_claim=0 native_timing_claim=0')


if __name__ == '__main__':
    main()
