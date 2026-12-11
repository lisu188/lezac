#pragma once

#include <cstdint>
#include <span>

namespace lezac::core {

[[nodiscard]] bool countsForDestructionProgress(uint8_t tile, uint8_t objectiveTile) noexcept;
[[nodiscard]] bool countsForPhysicalDamageProgress(uint16_t word) noexcept;
[[nodiscard]] int countPhysicalDamageProgressCells(std::span<const uint16_t> words) noexcept;

// Live progress; the displayed percentage is latched separately by the HUD.
[[nodiscard]] constexpr int terrainDestructionPercent(int credits, int initialCells) noexcept {
    if (initialCells == 0 || credits >= initialCells) return 100;
    return static_cast<int>(static_cast<int64_t>(credits) * 100 / initialCells);
}

}
