#pragma once

#include "core/fixed_point.hpp"

#include <cstdint>

namespace lezac::gameplay {

struct ActorEdges {
    bool top = false, bottom = false, left = false, right = false;
    bool operator==(const ActorEdges&) const = default;

    // 1000:738F..741E. Floor response and facing precede this step.
    // Boss heads reflect in a different order at 5FCE and skip it.
    constexpr void integrate(int& x, int& y, int16_t& vx, int16_t& vy,
                             uint8_t& fracX, uint8_t& fracY) const noexcept {
        core::Fixed8_8Axis horizontal{static_cast<int16_t>(x), fracX};
        core::Fixed8_8Axis vertical{static_cast<int16_t>(y), fracY};
        if (top && vy < 0) vy = 1;
        if (left && right) {
            vx = 0;
        } else if ((left && vx < 0) || (right && vx > 0)) {
            // NEG AX before CWD/IDIV: -32768 stays negative. Zero pushes right.
            const auto negated = static_cast<int16_t>(-vx);
            vx = static_cast<int16_t>(negated / 2);
            horizontal.position += vx < 0 ? -1 : 1;
        }
        core::integrateFixed8_8(vertical, vy);
        core::integrateFixed8_8(horizontal, vx);
        y = static_cast<int16_t>(vertical.position);
        x = static_cast<int16_t>(horizontal.position);
        fracY = vertical.fraction;
        fracX = horizontal.fraction;
    }
};

} // namespace lezac::gameplay
