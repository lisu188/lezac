#pragma once

#include "sound/sound_models.hpp"
#include <chrono>
#include <cstdint>

namespace lezac::sound {

// Service timestamps are independent of frame rate. Keep fractional samples
// between calls, even when several requests occur within one millisecond.
class PlaybackTimeline {
public:
    using Time = std::chrono::microseconds;

    constexpr explicit PlaybackTimeline(Time start = {}) : lastService_(start) {}

    constexpr Time lastService() const { return lastService_; }
    constexpr uint32_t sampleRemainder() const { return sampleRemainder_; }

    [[nodiscard]] constexpr uint64_t advanceTo(Time now) {
        auto elapsed = now - lastService_;
        // The replay diagnostics also exercise the original 32-bit ms rollover.
        if (elapsed < Time::zero()) elapsed += std::chrono::milliseconds{1LL << 32};
        lastService_ = now;
        const auto scaled = static_cast<uint64_t>(elapsed.count()) * kAudioSampleRate + sampleRemainder_;
        sampleRemainder_ = static_cast<uint32_t>(scaled % Time::period::den);
        return scaled / Time::period::den;
    }

    bool operator==(const PlaybackTimeline&) const = default;

private:
    Time lastService_;
    uint32_t sampleRemainder_ = 0;
};

}  // namespace lezac::sound
