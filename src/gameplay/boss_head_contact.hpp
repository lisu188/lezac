#pragma once

#include "gameplay/actor_models.hpp"

#include <cstdint>

namespace lezac::gameplay::detail {

// 1000:5CB0..6050. The perimeter is sampled once, before the turn and
// damage calls. Reflections use those same flags even if the map changed.
struct BossHeadContact {
    uint16_t origin;
    bool top;
    bool bottom;
    bool left;
    bool right;

    static constexpr BossHeadContact scan(const ActiveMonster& head, uint16_t stride,
                                          const auto& object) {
        const auto column = static_cast<uint16_t>(head.x) >> 3;
        const auto row = static_cast<uint16_t>(head.y) >> 3;
        const auto base = static_cast<uint16_t>(row * stride + column);
        const auto solid = [&](int start, int step, int count, int limit) {
            for (int i = 0; i < count; ++i) {
                const auto tile = object(static_cast<uint16_t>(start + i * step));
                if (tile >= 1 && tile <= limit) return true;
            }
            return false;
        };
        return {
            base,
            solid(base - stride, 1, head.bossBoxW, 76),
            solid(base + head.bossBoxH * stride, 1, head.bossBoxW, 82),
            solid(base - 1, stride, head.bossBoxH, 76),
            solid(base + head.bossBoxW, stride, head.bossBoxH, 76),
        };
    }

    constexpr void steer(ActiveMonster& head, uint16_t tick, int16_t dx,
                         auto&& draw, auto&& roar) const {
        head.bossTick = tick;
        if (tick % 29 != 0) return;
        // The odd ticks still advance the seed with the roar roll.
        if (draw(100) > 70 && (tick & 1) == 0) roar();
        const int speed = 150 + draw(800);
        head.vx8 = static_cast<int16_t>(dx > 0 ? speed : -speed);
        if (bottom) head.vy8 = static_cast<int16_t>(-300 - draw(1500));
    }

    constexpr void finish(ActiveMonster& head) const noexcept {
        // 5FCE wraps a word before the signed edge tests and IDIV by two.
        if (!bottom) head.vy8 = static_cast<int16_t>(head.vy8 + 64);
        if ((top && head.vy8 < 0) || (bottom && head.vy8 > 0))
            head.vy8 = static_cast<int16_t>(-(head.vy8 / 2));
        if ((left && head.vx8 < 0) || (right && head.vx8 > 0))
            head.vx8 = static_cast<int16_t>(-(head.vx8 / 2));
    }
};

} // namespace lezac::gameplay::detail
