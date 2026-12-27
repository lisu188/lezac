#pragma once
#include <SDL3/SDL_audio.h>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <vector>

namespace lezac::sound {

// Owns the SDL playback stream; logical latch state remains in SoundEngine.
class SdlAudioOutput {
public:
    SdlAudioOutput() = default;
    ~SdlAudioOutput() = default;
    SdlAudioOutput(const SdlAudioOutput&) = delete;
    SdlAudioOutput& operator=(const SdlAudioOutput&) = delete;
    void open();
    void close() noexcept;
    bool enabled() const { return stream_ != nullptr; }
    void playSamples(const std::vector<int16_t>& samples);
    void playClockedSamples(const std::vector<int16_t>& samples);
    void discardClockedSamples();
    Uint32 queuedBytes();
    uint64_t droppedClockedBytes() const { return droppedClockedBytes_; }
private:
    struct StreamDeleter { void operator()(SDL_AudioStream*) const noexcept; };
    void disableStream() noexcept;
    void queueAudio(const void* data, size_t bytes);
    std::unique_ptr<SDL_AudioStream, StreamDeleter> stream_;
    bool clockedPrimed_ = false;
    uint64_t droppedClockedBytes_ = 0;
};

}  // namespace lezac::sound
