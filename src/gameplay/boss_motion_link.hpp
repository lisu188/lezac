#pragma once

#include "core/scaled_sine.hpp"
#include "gameplay/actor_models.hpp"

#include <bit>
#include <cstdint>
#include <limits>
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

// 1000:6367..63BE reads up to three consecutive one-based serials. Only
// values strictly above 128 reverse a spring; 128 itself is a forward index.
constexpr void applyBossMotionLinks(ActiveMonster& actor, std::span<const BossMotionLink> links) noexcept {
    for (const uint8_t serial : {actor.linkA, actor.linkB, actor.linkC}) {
        if (serial == 0) break;
        const bool mirrored = serial > 0x80;
        const unsigned index = mirrored ? serial - 0x80u : serial;
        if (index > links.size()) continue;
        const auto& link = links[index - 1];
        if (link.mode == 0xff) {
            // 1000:5967..5995 replaces the pixel words and velocities only.
            actor.x = link.outX;
            actor.y = link.outY;
            actor.vx8 = actor.vy8 = 0;
            continue;
        }

        const auto spring = [mirrored, resistance = link.mode](int16_t speed, int16_t impulse) {
            // The add wraps before the signed WORD absolute-value comparison.
            // At -32768 the absolute value is still negative, so JLE is taken.
            const auto sum = static_cast<int16_t>(speed + (mirrored ? -impulse : impulse));
            if (sum == std::numeric_limits<int16_t>::min()) return sum;
            if (sum > resistance) return static_cast<int16_t>(sum - resistance);
            if (sum < -resistance) return static_cast<int16_t>(sum + resistance);
            return sum;
        };
        actor.vx8 = spring(actor.vx8, link.outX);
        actor.vy8 = spring(actor.vy8, link.outY);
    }
}

} // namespace lezac::gameplay::detail
