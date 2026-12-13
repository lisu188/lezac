#pragma once

#include "core/startup_timing.hpp"

#include <cstdint>

namespace lezac::core {

// Original CS:7903..7919; the wrapping counter also samples at zero.
constexpr bool framePacingSampleDue(uint16_t counter) {
    return counter % 30u == 0;
}

constexpr bool advanceFramePacingCounter(uint16_t& counter) {
    counter = static_cast<uint16_t>(counter + 1u);
    return framePacingSampleDue(counter);
}

// Original CS:799a..79cd. Elapsed is a raw centisecond word over 30 frames.
constexpr uint16_t adjustOriginalFrameDelay(uint16_t delay, uint16_t elapsed, uint16_t step) {
    if (elapsed > 125 && delay > 0)
        return delay > step ? static_cast<uint16_t>(delay - step) : uint16_t{0};
    if (elapsed < 120) return static_cast<uint16_t>(delay + step);
    return delay;
}

struct GameplayFrameClock {
    // Match the same calibration as the 81 ms intro character profile.
    static constexpr auto profile = startupTimingFromElapsed(99).value();
    DosClockSample previous{};
    uint16_t delay = profile.auxiliaryDelay;
    uint16_t step = profile.minimumWord;

    constexpr uint16_t sample(DosClockSample now) {
        const auto elapsed = startupElapsedWord(previous, now);
        delay = adjustOriginalFrameDelay(delay, elapsed, step);
        previous = now;
        return elapsed;
    }

    bool operator==(const GameplayFrameClock&) const = default;
};

}
