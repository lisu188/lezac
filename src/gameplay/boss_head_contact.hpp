#pragma once

#include "gameplay/actor_models.hpp"

#include <cstdint>
#include <optional>

namespace lezac::gameplay::detail {

// 1000:5CB0..6050. The perimeter is sampled once, before the turn and
// damage calls. Reflections use those same flags even if the map changed.
struct BossHeadContact {
    uint16_t origin;
    bool top;
    bool bottom;
    bool left;
    bool right;

    static constexpr uint16_t tileOrigin(const ActiveMonster& head, uint16_t stride) noexcept {
        const auto column = static_cast<uint16_t>(head.x) >> 3;
        const auto row = static_cast<uint16_t>(head.y) >> 3;
        return static_cast<uint16_t>(row * stride + column);
    }

    static constexpr BossHeadContact scan(const ActiveMonster& head, uint16_t stride,
                                          const auto& object) {
        const auto base = tileOrigin(head, stride);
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

// 1000:5EF4..5FB3. Cell zero and a byte count that wrapped to zero
// are both possible. Only the latter suppresses the damage call.
struct BossFlameContact {
    std::optional<uint16_t> lastCell;
    uint8_t amount = 0;

    static constexpr BossFlameContact scan(const ActiveMonster& head, uint16_t stride,
                                           const auto& object) {
        BossFlameContact hit;
        const auto origin = BossHeadContact::tileOrigin(head, stride);
        for (int y = 0; y < head.bossBoxH; ++y) {
            for (int x = 0; x < head.bossBoxW; x += 2) {
                const auto cell = static_cast<uint16_t>(origin + y * stride + x);
                if (object(cell) == 0x75) {
                    hit.lastCell = cell;
                    ++hit.amount;
                }
            }
        }
        return hit;
    }

    constexpr bool active() const noexcept {
        return static_cast<int8_t>(amount) > 0;
    }

    // 3A56 starts at (count-1)*11. With zero records the first probe
    // is DS:2093, not an empty range. DX keeps the high multiplication
    // word across the backwards search and the final unsigned DIV.
    constexpr uint16_t owner(uint16_t count, uint16_t prior, const auto& read) const {
        if (!lastCell) return prior;
        const auto product = uint32_t{static_cast<uint16_t>(count - 1)} * 11u;
        auto offset = static_cast<uint16_t>(product);
        for (;;) {
            const auto address = static_cast<uint16_t>(0x209e + offset);
            const auto cell = address == 0x2072 ? *lastCell :
                static_cast<uint16_t>(read(address) | (uint16_t{read(static_cast<uint16_t>(address + 1))} << 8));
            if (cell == *lastCell)
                return static_cast<uint16_t>(((product & 0xffff0000u) | offset) / 11u + 1u);
            if (offset < 11) return prior;
            offset = static_cast<uint16_t>(offset - 11);
        }
    }

    constexpr void apply(ActiveMonster& head, uint8_t mass) noexcept {
        if (mass > 1) amount = static_cast<uint8_t>(amount * 2);
        // Only the signed overkill comparison uses the extended byte.
        if (static_cast<int8_t>(amount) > head.bossHpByte) --head.bossLives;
        head.bossHpByte = static_cast<uint8_t>(head.bossHpByte - amount);
    }
};

} // namespace lezac::gameplay::detail
