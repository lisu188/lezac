#include "app/sdl_runtime.hpp"
#include "sound/sdl_audio_output.hpp"
#include "sound/sound_models.hpp"
#include <SDL3/SDL.h>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace {
void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

bool dummy(const char* driver) {
    return driver && std::string_view{driver} == "dummy";
}

void checkRuntime() {
    using namespace lezac::sound;
    require(dummy(SDL_getenv("SDL_AUDIODRIVER")) && dummy(SDL_getenv("SDL_VIDEODRIVER")),
            "This test requires the silent replay environment");
    require(SDL_GetVersion() >= SDL_VERSIONNUM(3, 2, 0), "SDL3 runtime required");
    lezac::app::SdlRuntime runtime;
    require(dummy(SDL_GetHint(SDL_HINT_AUDIO_DRIVER)) && dummy(SDL_GetHint(SDL_HINT_VIDEO_DRIVER)),
            "inherited SDL3 settings overrode the replay drivers");
    runtime.initialize();
    require(dummy(SDL_GetCurrentVideoDriver()), "wrong SDL3 video driver");

    SdlAudioOutput output;
    const std::vector<int16_t> oversized(kMaximumClockedTailSamples + 257);
    constexpr auto maxBytes = (kAudioSampleRate / 20 + kMaximumClockedTailSamples) * sizeof(int16_t);
    for (int pass = 0; pass < 3; ++pass) {
        output.open();
        require(output.enabled() && dummy(SDL_GetCurrentAudioDriver()), "wrong SDL3 playback driver");
        require(output.queuedBytes() == 0 && output.droppedClockedBytes() == 0, "stale playback stream");
        output.playClockedSamples(oversized);
        require(output.enabled() && output.queuedBytes() <= maxBytes &&
                output.droppedClockedBytes() == 257 * sizeof(int16_t), "clocked PCM queue bound");
        output.discardClockedSamples();
        require(output.enabled() && output.queuedBytes() == 0, "discard did not clear the stream");
        output.playSamples(oversized);
    }
    output.close();
    output.close();
    require(!output.enabled() && output.queuedBytes() == 0 && output.droppedClockedBytes() == 0,
            "closed stream retained its state");
    require(!SDL_WasInit(SDL_INIT_AUDIO) && SDL_WasInit(SDL_INIT_VIDEO),
            "unbalanced audio subsystem lifetime");
}
}

int main() {
    try {
        checkRuntime();
        std::cout << "sdl3_runtime=ok audio=dummy video=dummy stream_opens=3\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
