#pragma once

#include "core/scaled_sine.hpp"

#include <bit>
#include <cstdint>
#include <span>

namespace lezac::gameplay::detail {

// GRAN.MST motion links, rebased into 16-byte records at DS:79EA.
struct BossMotionLink {
    struct Position { int x, y; };

    uint8_t targetVisual = 0;
    uint8_t selfVisual = 0;
    uint8_t gain = 0;
    uint8_t mode = 0;
    uint8_t radiusX = 0;
    uint8_t radiusY = 0;
    uint8_t phase = 0;
    int16_t offX = 0;
    int16_t offY = 0;
    int16_t outX = 0;
    int16_t outY = 0;
    int8_t biasY = 0;

    constexpr bool operator==(const BossMotionLink&) const = default;

    static constexpr BossMotionLink fromPacked(std::span<const uint8_t, 16> row) noexcept {
        const auto word = [row](unsigned offset) {
            return static_cast<int16_t>(row[offset] | (uint16_t{row[offset + 1]} << 8));
        };
        return {row[0], row[1], row[2], row[3], row[4], row[5], row[6],
                word(7), word(9), word(11), word(13), std::bit_cast<int8_t>(row[15])};
    }

    // 1000:432A..4529. The orbit branch never dereferences the self visual.
    template<class Lookup>
    constexpr void update(const Lookup& position) {
        const auto target = position(targetVisual);
        if (!target) return;
        if (mode == 0xff) {
            phase = static_cast<uint8_t>((phase + gain) & 127);
            outX = static_cast<int16_t>(target->x + offX + core::scaledSine(phase + 32u, radiusX));
            outY = static_cast<int16_t>(target->y + offY + core::scaledSine(phase, radiusY));
        } else {
            const auto self = position(selfVisual);
            if (!self) return;
            outX = static_cast<int16_t>((target->x - self->x + offX) * gain);
            outY = static_cast<int16_t>((target->y - self->y + offY) * gain + biasY);
        }
    }
};

} // namespace lezac::gameplay::detail
