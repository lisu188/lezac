#include "app/sdl_runtime.hpp"

#include <SDL3/SDL.h>
#include <SDL3/SDL_main.h>
#include <stdexcept>
#include <string_view>

namespace lezac::app {

namespace {
void forceDummy(const char* hint) {
    if (!SDL_SetHintWithPriority(hint, "dummy", SDL_HINT_OVERRIDE)) {
        throw std::runtime_error("Cannot enforce dummy SDL driver");
    }
}

bool requestsDummy(const char* variable) {
    const char* value = SDL_getenv(variable);
    return value && std::string_view{value} == "dummy";
}
}

SdlRuntime::SdlRuntime() {
    SDL_SetMainReady();
    // The existing replay launchers also drive DOSBox. Their silence and
    // headless settings must win over any inherited SDL3 driver preference.
    if (requestsDummy("SDL_AUDIODRIVER")) useDummyAudio();
    if (requestsDummy("SDL_VIDEODRIVER")) forceDummy(SDL_HINT_VIDEO_DRIVER);
}

SdlRuntime::~SdlRuntime() { SDL_Quit(); }

void SdlRuntime::useDummyAudio() const { forceDummy(SDL_HINT_AUDIO_DRIVER); }

uint32_t SdlRuntime::ticks() noexcept {
    // Keep the game's elapsed-time subtraction in the original 32-bit domain.
    return static_cast<uint32_t>(SDL_GetTicks());
}

void SdlRuntime::initialize() {
    if (!SDL_Init(SDL_INIT_VIDEO)) {
        throw std::runtime_error(SDL_GetError());
    }
}

}
