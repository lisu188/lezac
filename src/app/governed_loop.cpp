#include "app/governed_loop.hpp"

#include <algorithm>

namespace lezac::app {

long GovernedLoop::pump(bool& running, const GovernedLoopCallbacks& callbacks) {
    constexpr auto cap = kGovernedTick * kMaxCatchUpTicks;
    constexpr auto seconds = std::chrono::duration<float>{kGovernedTick}.count();
    uint32_t last = callbacks.now();
    auto pending = std::chrono::microseconds::zero();
    auto sinceTick = std::chrono::milliseconds::zero();
    long ticks = 0;
    stats_ = {};
    while (running && !callbacks.stop()) {
        callbacks.processEvents(running);
        const uint32_t now = callbacks.now();
        // Subtract in the wrapping clock domain, then accumulate across polls.
        const auto elapsed = std::chrono::milliseconds{now - last};
        last = now;
        pending += elapsed;
        sinceTick += elapsed;
        if (pending > cap) {
            // Discard all excess time, counting only whole missed ticks.
            stats_.droppedTicks += (pending - cap) / kGovernedTick;
            pending = cap;
        }
        bool ticked = false;
        while (pending >= kGovernedTick) {
            pending -= kGovernedTick;
            callbacks.tickAndPresent(seconds);
            ++ticks;
            ticked = true;
        }
        if (ticked) {
            stats_.maxTickGapMs = std::max(stats_.maxTickGapMs, sinceTick.count());
            sinceTick = std::chrono::milliseconds::zero();
        }
        callbacks.delay(kEventPollDelayMs);
    }
    return ticks;
}

}
