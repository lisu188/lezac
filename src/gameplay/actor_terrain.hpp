#pragma once

#include "gameplay/actor_models.hpp"

#include <array>
#include <cstdint>

namespace lezac::gameplay {

// 1000:655B..65A2. BP-42 is a WORD offset, not a clipped grid position.
struct ActorTerrainWindow {
    uint16_t origin;
    std::array<uint8_t, 16> cells{};

    static constexpr uint16_t originAt(uint16_t x, uint16_t y, uint16_t stride) noexcept {
        const int column = static_cast<uint16_t>(x + 4u) >> 3;
        const int row = y >> 3;
        return static_cast<uint16_t>((row - 1) * stride + column - 1);
    }

    static constexpr ActorTerrainWindow sample(uint16_t x, uint16_t y, uint16_t stride, const auto& object) {
        ActorTerrainWindow window{originAt(x, y, stride)};
        for (int i = 0; i < 16; ++i)
            window.cells[i] = object(static_cast<uint16_t>(window.origin + i / 4 * stride + i % 4));
        return window;
    }

    // 6CB8 and 56B6 both visit the four interior offsets clockwise.
    static constexpr std::array<uint16_t, 4> interior(uint16_t origin, uint16_t stride) noexcept {
        const auto top = static_cast<uint16_t>(origin + stride + 1);
        const auto bottom = static_cast<uint16_t>(top + stride);
        return {top, static_cast<uint16_t>(top + 1), static_cast<uint16_t>(bottom + 1), bottom};
    }

    static constexpr bool solid(uint8_t tile) noexcept { return tile >= 1 && tile <= 0x4c; }
    static constexpr bool supports(uint8_t tile) noexcept { return tile >= 1 && tile <= 0x52; }

    constexpr ActiveMonster::EdgeFlags edges() const noexcept {
        return {solid(cells[1]) || solid(cells[2]), supports(cells[13]) || supports(cells[14]),
                solid(cells[4]) || solid(cells[8]), solid(cells[7]) || solid(cells[11])};
    }

    // 65DA..6640 tests just one cell per side for kind 13.
    constexpr ActiveMonster::EdgeFlags smallBombEdges() const noexcept {
        return {solid(cells[5]), supports(cells[13]), solid(cells[8]), solid(cells[10])};
    }

    constexpr bool stepLeft() const noexcept { return !solid(cells[4]) && solid(cells[8]); }
    constexpr bool stepRight() const noexcept { return !solid(cells[7]) && solid(cells[11]); }
    constexpr bool strongBottom() const noexcept { return solid(cells[13]) || solid(cells[14]); }
    constexpr uint8_t lowerLeft() const noexcept { return cells[13]; }
    constexpr std::array<uint8_t, 4> floorRow() const noexcept {
        return {cells[12], cells[13], cells[14], cells[15]};
    }
};

// 56B6 rereads the map after movement work using the saved origin. Players
// pay two for solid top cells; monsters pay one for any solid cell.
struct TerrainDamage {
    enum class Subject { Player, Monster };
    uint16_t footprint;
    uint16_t lastCell = 0;
    int8_t delta = 0;

    static constexpr TerrainDamage scan(uint16_t origin, uint16_t stride, Subject subject, const auto& object) {
        const auto cells = ActorTerrainWindow::interior(origin, stride);
        TerrainDamage hit{cells.front()};
        for (unsigned i = 0; i < cells.size(); ++i) {
            const auto glyph = object(cells[i]);
            if (glyph == 0x75) {
                hit.lastCell = cells[i];
                hit.delta -= 2;
            } else if (ActorTerrainWindow::solid(glyph)) {
                if (subject == Subject::Monster) --hit.delta;
                else if (i < 2) hit.delta -= 2;
            }
        }
        return hit;
    }
};

} // namespace lezac::gameplay
