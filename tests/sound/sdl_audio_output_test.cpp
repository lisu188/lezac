#include "sound/sdl_audio_output.hpp"
#include "sound/sound_models.hpp"
#include <SDL3/SDL_error.h>
#include <SDL3/SDL_init.h>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <vector>

struct SDL_AudioStream {
    int queued = 0;
    int writes = 0;
    bool running = false;
};

namespace {
using namespace lezac::sound;

enum class Fault { None, Init, Open, Resume, Measure, Put, Clear };
Fault fault = Fault::None;
SDL_AudioStream device;
bool initialized = false;
bool opened = false;

void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

void live(SDL_AudioStream* stream) {
    if (!initialized || !opened || stream != &device) std::abort();
}

void closed(const SdlAudioOutput& out) {
    require(!out.enabled() && !opened && !initialized, "audio stream or subsystem leaked");
}
}

bool SDLCALL SDL_InitSubSystem(SDL_InitFlags flags) {
    if (initialized || flags != SDL_INIT_AUDIO) std::abort();
    initialized = fault != Fault::Init;
    return initialized;
}

void SDLCALL SDL_QuitSubSystem(SDL_InitFlags flags) {
    if (!initialized || opened || flags != SDL_INIT_AUDIO) std::abort();
    initialized = false;
}

SDL_AudioStream* SDLCALL SDL_OpenAudioDeviceStream(SDL_AudioDeviceID id, const SDL_AudioSpec* spec,
                                                   SDL_AudioStreamCallback callback, void* context) {
    if (!initialized || opened || id != SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK || callback || context ||
        !spec || spec->format != SDL_AUDIO_S16 || spec->freq != kAudioSampleRate || spec->channels != 1)
        std::abort();
    if (fault == Fault::Open) return nullptr;
    opened = true;
    device = {};
    return &device;
}

bool SDLCALL SDL_ResumeAudioStreamDevice(SDL_AudioStream* stream) {
    live(stream);
    stream->running = fault != Fault::Resume;
    return stream->running;
}

void SDLCALL SDL_DestroyAudioStream(SDL_AudioStream* stream) {
    live(stream);
    opened = false;
}

bool SDLCALL SDL_PutAudioStreamData(SDL_AudioStream* stream, const void* data, int bytes) {
    live(stream);
    if (!stream->running || !data || bytes <= 0) std::abort();
    ++stream->writes;
    if (fault == Fault::Put) return false;
    stream->queued += bytes;
    return true;
}

bool SDLCALL SDL_ClearAudioStream(SDL_AudioStream* stream) {
    live(stream);
    if (fault == Fault::Clear) return false;
    stream->queued = 0;
    return true;
}

int SDLCALL SDL_GetAudioStreamQueued(SDL_AudioStream* stream) {
    live(stream);
    return fault == Fault::Measure ? -1 : stream->queued;
}

bool SDLCALL SDL_ClearError() { return true; }

namespace {
constexpr int limit = (kAudioSampleRate / 20 + kMaximumClockedTailSamples) * sizeof(int16_t);

void checkMeasurement(const std::vector<int16_t>& tail) {
    SdlAudioOutput output;
    output.open();
    output.playClockedSamples(tail);
    require(device.queued == limit && device.writes == 2, "wrong initial queue");
    fault = Fault::Measure;
    output.playClockedSamples(tail);
    require(device.writes == 2 && device.queued == limit, "failed measurement accepted more PCM");
    closed(output);
    fault = Fault::None;
    output.open();
    output.playClockedSamples(tail);
    require(device.queued == limit, "reopen did not restore the lead");
}

void checkLead(const std::vector<int16_t>& tail) {
    SdlAudioOutput output;
    output.open();
    output.playSamples({0});
    output.playClockedSamples(tail);
    require(device.queued == limit && output.droppedClockedBytes() == sizeof(int16_t),
            "initial lead exceeded the queue bound");
    output.playClockedSamples({0});
    require(device.queued == (kAudioSampleRate / 20 + 1) * sizeof(int16_t) &&
            output.droppedClockedBytes() == limit + sizeof(int16_t), "bad rollover accounting");
    const int writes = device.writes;
    output.playClockedSamples(std::vector<int16_t>(tail.size() - 1));
    require(device.writes == writes + 1 && device.queued == limit &&
            output.droppedClockedBytes() == limit + sizeof(int16_t), "exact fill primed or dropped PCM again");
}

void checkFailures(const std::vector<int16_t>& tail) {
    SdlAudioOutput output;
    for (auto error : {Fault::Init, Fault::Open, Fault::Resume}) {
        fault = error;
        output.open();
        closed(output);
    }
    for (auto error : {Fault::Put, Fault::Measure, Fault::Clear}) {
        fault = Fault::None;
        output.open();
        fault = error;
        if (error == Fault::Put) output.playClockedSamples(tail);
        else output.discardClockedSamples();
        closed(output);
        output.close();
    }
}

bool check(void (*test)(const std::vector<int16_t>&), const std::vector<int16_t>& tail) {
    fault = Fault::None;
    try {
        test(tail);
        require(!initialized && !opened, "unbalanced audio lifetime");
        return true;
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return false;
    }
}
}

int main() {
    const std::vector<int16_t> tail(kMaximumClockedTailSamples);
    const bool measurement = check(checkMeasurement, tail);
    const bool lead = check(checkLead, tail);
    const bool failures = check(checkFailures, tail);
    return measurement && lead && failures ? EXIT_SUCCESS : EXIT_FAILURE;
}
