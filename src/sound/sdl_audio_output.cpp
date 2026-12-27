#include "sound/sdl_audio_output.hpp"
#include "sound/sound_models.hpp"
#include <SDL3/SDL_error.h>
#include <SDL3/SDL_init.h>
#include <algorithm>
#include <limits>

namespace lezac::sound {

void SdlAudioOutput::StreamDeleter::operator()(SDL_AudioStream* stream) const noexcept {
    // Destroying a stream opened with SDL_OpenAudioDeviceStream closes its device.
    SDL_DestroyAudioStream(stream);
    SDL_QuitSubSystem(SDL_INIT_AUDIO);
}

void SdlAudioOutput::close() noexcept {
    stream_.reset();
    clockedPrimed_ = false;
    droppedClockedBytes_ = 0;
}

void SdlAudioOutput::open() {
    close();
    if (!SDL_InitSubSystem(SDL_INIT_AUDIO)) {
        SDL_ClearError();
        return;
    }
    // The stream converts continuously; queue lengths stay in source PCM bytes.
    constexpr SDL_AudioSpec format{SDL_AUDIO_S16, 1, kAudioSampleRate};
    stream_.reset(SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &format, nullptr, nullptr));
    if (!stream_) {
        SDL_QuitSubSystem(SDL_INIT_AUDIO);
        SDL_ClearError();
        return;
    }
    if (!SDL_ResumeAudioStreamDevice(stream_.get())) {
        stream_.reset();
        SDL_ClearError();
    }
}

void SdlAudioOutput::playSamples(const std::vector<int16_t>& samples) {
    if (!enabled() || samples.empty()) return;
    queueAudio(samples.data(), samples.size() * sizeof(int16_t));
}

void SdlAudioOutput::queueAudio(const void* data, size_t bytes) {
    if (bytes > std::numeric_limits<int>::max() ||
        !SDL_PutAudioStreamData(stream_.get(), data, static_cast<int>(bytes))) {
        stream_.reset();
        SDL_ClearError();
    }
}

Uint32 SdlAudioOutput::queuedBytes() const {
    if (!stream_) return 0;
    const int queued = SDL_GetAudioStreamQueued(stream_.get());
    return static_cast<Uint32>(std::max(queued, 0));
}

void SdlAudioOutput::playClockedSamples(const std::vector<int16_t>& samples) {
    if (!enabled() || samples.empty()) return;
    constexpr size_t leadSamples = kAudioSampleRate / 20;
    constexpr size_t maximumSamples = kMaximumClockedTailSamples;
    constexpr Uint32 maximumBytes = (leadSamples + maximumSamples) * sizeof(int16_t);
    const size_t count = std::min(samples.size(), maximumSamples);
    const Uint32 bytes = static_cast<Uint32>(count * sizeof(int16_t));
    const Uint32 queued = queuedBytes();
    if (queued + bytes > maximumBytes) {
        discardClockedSamples();
        if (!enabled()) return;
    }
    droppedClockedBytes_ += (samples.size() - count) * sizeof(int16_t);
    if (!clockedPrimed_) {
        // Buffer elapsed PCM behind a short initial lead; do not predict future requests.
        const std::vector<int16_t> silence(leadSamples, 0);
        queueAudio(silence.data(), silence.size() * sizeof(int16_t));
        clockedPrimed_ = enabled();
    }
    if (enabled()) queueAudio(samples.data() + samples.size() - count, bytes);
}

void SdlAudioOutput::discardClockedSamples() {
    droppedClockedBytes_ += queuedBytes();
    if (stream_ && !SDL_ClearAudioStream(stream_.get())) {
        stream_.reset();
        SDL_ClearError();
    }
    clockedPrimed_ = false;
}

}  // namespace lezac::sound
