#pragma once

#include <bit>
#include <cstdint>
#include <span>

namespace lezac::core {

[[nodiscard]] bool countsForDestructionProgress(uint8_t tile, uint8_t objectiveTile) noexcept;
[[nodiscard]] bool countsForPhysicalDamageProgress(uint16_t word) noexcept;
[[nodiscard]] int countPhysicalDamageProgressCells(std::span<const uint16_t> words) noexcept;

// Normalized progress for diagnostics, distinct from the original HUD byte.
[[nodiscard]] constexpr int terrainDestructionPercent(int credits, int initialCells) noexcept {
    if (initialCells == 0 || credits >= initialCells) return 100;
    return static_cast<int>(static_cast<int64_t>(credits) * 100 / initialCells);
}

// 7966..799A: Trunc((credits / initialCells) * 100), stored through AL.
// Both arithmetic operations round to the 40 significant bits of Pascal Real48.
[[nodiscard]] constexpr uint8_t hudDestructionByte(uint16_t credits, uint16_t initialCells) noexcept {
    if (initialCells == 0) return 100;  // Port fallback for empty maps; DOS raises error 200.
    if (credits == 0) return 0;

    constexpr int precision = 40;
    int shift = precision - 1 + std::bit_width(initialCells) - std::bit_width(credits);
    auto scaled = uint64_t{credits} << shift;
    if (scaled < (uint64_t{initialCells} << (precision - 1))) {
        scaled <<= 1;
        ++shift;
    }
    const auto quotient = (scaled + initialCells / 2u) / initialCells;
    const auto product = quotient * 100u;
    const int discarded = std::bit_width(product) - precision;
    const auto rounded = (product + (uint64_t{1} << (discarded - 1))) >> discarded;
    return static_cast<uint8_t>(rounded >> (shift - discarded));
}

}
