#pragma once

#include <chrono>
#include <cstdint>
#include <functional>

namespace lezac::app {

inline constexpr auto kGovernedTick = std::chrono::microseconds{40'800};
inline constexpr double kGovernedTickMs = std::chrono::duration<double, std::milli>{kGovernedTick}.count();
inline constexpr uint32_t kEventPollDelayMs = 4;
inline constexpr int kMaxCatchUpTicks = 5;

struct GovernedLoopCallbacks {
    std::function<void(bool&)> processEvents;
    std::function<void(float)> tickAndPresent;
    std::function<bool()> stop;
    std::function<uint32_t()> now;
    std::function<void(uint32_t)> delay;
};

struct GovernedLoopStats {
    int64_t droppedTicks = 0;
    std::chrono::milliseconds::rep maxTickGapMs = 0;
};

// Owns cadence and statistics only. The application supplies all SDL and game work.
class GovernedLoop {
public:
    long pump(bool& running, const GovernedLoopCallbacks& callbacks);
    const GovernedLoopStats& stats() const { return stats_; }

private:
    GovernedLoopStats stats_;
};

}
