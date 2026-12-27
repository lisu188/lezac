"""Keep the recovered clock on live paths, with the legacy pump diagnostic-only."""
from gameplay_source import gameplay_source_text
from pathlib import Path
from functools import lru_cache

from source_guardrails import function_ranges, mask_cpp


ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=128)
def body(text, name):
    ranges = function_ranges(text, [name])
    if name not in ranges:
        raise RuntimeError(f"missing function {name}")
    first, last = ranges[name]
    return mask_cpp("".join(text.splitlines(keepends=True)[first - 1:last]))


def require(text, name, *snippets):
    function = body(text, name)
    for snippet in snippets:
        if snippet not in function:
            raise RuntimeError(f"{name} missing {snippet}")


def replace_in_function(text, name, before, after):
    ranges = function_ranges(text, [name])
    if name not in ranges:
        raise RuntimeError(f"missing mutation function {name}")
    lines = text.splitlines(keepends=True)
    first, last = ranges[name]
    function = "".join(lines[first - 1:last])
    if not before or before == after or function.count(before) != 1:
        raise RuntimeError(f"mutation target must occur once in {name}: {before}")
    return "".join(lines[:first - 1]) + function.replace(before, after, 1) + "".join(lines[last:])


def require_changed_mutation(original, changed, index):
    if changed == original:
        raise RuntimeError(f"routing mutation {index} is a no-op")


def check(app, engine, audio):
    require(app, "debugLevel1Replay", "startClockedSound();", "clockedSoundEnabled_ = false;")
    require(app, "debugLevel1Replay", "replayTime_ = std::chrono::microseconds{uint64_t(tick - 1) * route.stepUs};")
    require(app, "soundTime", "replayTime_ + std::chrono::milliseconds{replayPresentationOffset_}",
            "std::chrono::steady_clock::now()")
    require(app, "startClockedSound", "soundTimeline_ = sound::PlaybackTimeline{services_.soundTime()};")
    require(app, "runInteractive", "startClockedSound();")
    for name in ("processEvents", "latchSoundRequest", "requestSoundCursor",
                 "requestSoundOffset", "playCompatibilitySound"):
        require(app, name, "serviceSoundClock();")
    require(app, "pumpSoundLatch", "if (clockedSoundEnabled_)", "serviceSoundClock();", "return;")
    require(app, "serviceSoundClock", "if (!clockedSoundEnabled_) return;",
            "soundTimeline_.advanceTo(services_.soundTime())",
            "audioOutput_.playClockedSamples(sound_.renderClockedTail(remaining))",
            "remaining > lezac::sound::kMaximumClockedTailSamples", "audioOutput_.discardClockedSamples();")
    require(engine, "renderClockedSamples", "uint64_t{kAudioSampleRate} * kBiosTimerDivisor",
            "applyClockedInterrupt();")
    require(engine, "applyClockedInterrupt", "advanceSoundInterruptWorkOrdered()", "speakerDivisorForFrequency(action.frequency)",
            "if (action.silence) speaker_.enabled = false;")
    require(engine, "renderClockedTail", "sampleCount > kMaximumClockedTailSamples",
            "skipClockedSamples(sampleCount - kMaximumClockedTailSamples);",
            "sampleCount = kMaximumClockedTailSamples;")
    require(engine, "skipClockedSamples", "if (!soundLatch_.active)",
            "advanceSpeakerPhase(sampleCount);", "advanceSpeakerPhase(count);",
            "soundClock_.pitAccumulator = partial % threshold;", "applyClockedInterrupt();",
            "soundInterruptWork_.callbacks += interrupts;",
            "soundInterruptWork_.dispatchedInstructions += interrupts * uint64_t{24};")
    if "clearSoundLatch(" in body(engine, "renderClockedSamples"):
        raise RuntimeError("clock renderer clears the latch")
    require(audio, "open", "SDL_AudioSpec format{SDL_AUDIO_S16, 1, kAudioSampleRate}",
            "SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &format, nullptr, nullptr)",
            "SDL_ResumeAudioStreamDevice(stream_.get())")
    require(audio, "queueAudio", "SDL_PutAudioStreamData(stream_.get(), data, static_cast<int>(bytes))")
    require(audio, "queuedBytes", "SDL_GetAudioStreamQueued(stream_.get())")
    require(audio, "playClockedSamples", "discardClockedSamples();", "maximumBytes")
    require(audio, "discardClockedSamples", "SDL_ClearAudioStream(stream_.get())", "clockedPrimed_ = false;")


def main():
    app = gameplay_source_text(ROOT)
    engine = (ROOT / "src/sound/sound_engine.cpp").read_text(encoding="utf-8")
    audio = (ROOT / "src/sound/sdl_audio_output.cpp").read_text(encoding="utf-8")
    check(app, engine, audio)
    mutations = [
        (replace_in_function(app, "debugLevel1Replay", "startClockedSound();", ";"), engine, audio),
        (replace_in_function(app, "runInteractive", "startClockedSound();", ";"), engine, audio),
        (app.replace("void processEvents(bool& running) {\n        serviceSoundClock();",
                     "void processEvents(bool& running) {"), engine, audio),
        (app.replace("if (clockedSoundEnabled_)", "if (false)"), engine, audio),
        (app.replace("audioOutput_.playClockedSamples(sound_.renderClockedTail(remaining))",
                     "audioOutput_.playSamples(sound_.pumpSoundLatch())"), engine, audio),
        (app, engine.replace("uint64_t{kAudioSampleRate} * kBiosTimerDivisor",
                             "uint64_t{kAudioSampleRate} * 28"), audio),
        (app, engine.replace("if (action.silence) speaker_.enabled = false;", ";"), audio),
        (app, engine.replace("skipClockedSamples(sampleCount - kMaximumClockedTailSamples);", ";"), audio),
        (app, engine.replace("sampleCount = kMaximumClockedTailSamples;", ";"), audio),
        (app, engine.replace("soundClock_.pitAccumulator = partial % threshold;", ";"), audio),
        (app.replace("audioOutput_.discardClockedSamples();", ";"), engine, audio),
        (app, engine.replace("advanceSpeakerPhase(sampleCount);", ";"), audio),
        (app, engine.replace("advanceSoundInterruptWorkOrdered()", "advanceSoundInterrupt()"), audio),
        (app, engine.replace("soundInterruptWork_.callbacks += interrupts;", ";"), audio),
        (app, engine.replace("soundInterruptWork_.dispatchedInstructions += interrupts * uint64_t{24};", ";"), audio),
        (app.replace("uint64_t(tick - 1) * route.stepUs", "uint64_t(tick - 1) * route.stepUs / 1000 * 1000"), engine, audio),
        (app.replace("replayTime_ + std::chrono::milliseconds{replayPresentationOffset_}", "replayTime_"), engine, audio),
        (app.replace("std::chrono::steady_clock::now()", "std::chrono::system_clock::now()"), engine, audio),
        (app.replace("soundTimeline_.advanceTo(services_.soundTime())", "0"), engine, audio),
        (app, engine, audio.replace("SDL_ResumeAudioStreamDevice(stream_.get())", "true")),
        (app, engine, audio.replace("SDL_PutAudioStreamData(stream_.get(), data, static_cast<int>(bytes))", "true")),
        (app, engine, audio.replace("SDL_GetAudioStreamQueued(stream_.get())", "0")),
        (app, engine, audio.replace("SDL_ClearAudioStream(stream_.get())", "true")),
    ]
    rejected = 0
    for index, changed in enumerate(mutations):
        require_changed_mutation((app, engine, audio), changed, index)
        try:
            check(*changed)
        except RuntimeError:
            rejected += 1
    if rejected != len(mutations):
        raise RuntimeError(f"routing mutations accepted: {len(mutations) - rejected}")
    print(f"clocked_sound_routing=ok live_paths=2 request_paths=4 mutations={rejected} native_timing_claim=0")


if __name__ == "__main__":
    main()
