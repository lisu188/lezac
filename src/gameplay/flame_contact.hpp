#pragma once

#include "gameplay/monster_damage.hpp"

#include <array>
#include <cstdint>

namespace lezac::gameplay::detail {

// 3A56 starts at (count-1)*11. With zero records the first probe
// is DS:2093, not an empty range. DX keeps the high multiplication
// word across the backwards search and the final unsigned DIV.
constexpr uint16_t flameOwner(uint16_t lastCell, uint16_t count, uint16_t prior, const auto& read) {
    const auto product = uint32_t{static_cast<uint16_t>(count - 1)} * 11u;
    auto offset = static_cast<uint16_t>(product);
    for (;;) {
        const auto address = static_cast<uint16_t>(0x209e + offset);
        const auto cell = address == 0x2072 ? lastCell :
            static_cast<uint16_t>(read(address) | (uint16_t{read(static_cast<uint16_t>(address + 1))} << 8));
        if (cell == lastCell)
            return static_cast<uint16_t>(((product & 0xffff0000u) | offset) / 11u + 1u);
        if (offset < 11) return prior;
        offset = static_cast<uint16_t>(offset - 11);
    }
}

// 6F90 calls 56B6 with a cutoff and body-damage unit of two. Unlike
// boss contact, a last flame at cell zero suppresses the entire lookup.
struct PlayerTerrainContact {
    uint16_t footprint;
    uint16_t lastCell = 0;
    int8_t delta = 0;

    static constexpr PlayerTerrainContact scan(uint16_t x, uint16_t y, uint16_t stride, const auto& object) {
        const auto origin = monsterObjectScanOrigin(x, y, stride);
        PlayerTerrainContact hit{static_cast<uint16_t>(origin + stride + 1)};
        const auto top = hit.footprint;
        const auto bottom = static_cast<uint16_t>(top + stride);
        const std::array cells{top, static_cast<uint16_t>(top + 1), static_cast<uint16_t>(bottom + 1), bottom};
        for (unsigned i = 0; i < cells.size(); ++i) {
            const auto glyph = object(cells[i]);
            if (glyph == 0x75) {
                hit.lastCell = cells[i];
                hit.delta -= 2;
            } else if (i < 2 && glyph >= 1 && glyph <= 0x4c) {
                hit.delta -= 2;
            }
        }
        return hit;
    }
};

} // namespace lezac::gameplay::detail
