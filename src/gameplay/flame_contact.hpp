#pragma once

#include <cstdint>

namespace lezac::gameplay {

// 1000:47DF..4850 wraps the signed numerator to a word before IDIV.
[[nodiscard]]
constexpr int8_t blendFlameVelocity(int own, int incoming, uint8_t mass, int weight) noexcept {
    const auto numerator = static_cast<int16_t>(own * mass + incoming * weight);
    return static_cast<int8_t>(numerator / (mass + weight));
}

namespace detail {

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

} // namespace detail
} // namespace lezac::gameplay
