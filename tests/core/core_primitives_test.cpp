#include "core/constants.hpp"
#include "core/fixed_point.hpp"
#include "core/progress.hpp"
#include "core/random.hpp"

#include <array>
#include <cstdint>
#include <iostream>
#include <limits>

int main() {
    using lezac::core::Fixed8_8Axis;
    using lezac::core::TurboRandom;
    using lezac::core::countPhysicalDamageProgressCells;
    using lezac::core::countsForDestructionProgress;
    using lezac::core::countsForPhysicalDamageProgress;
    using lezac::core::integrateFixed8_8;
    using lezac::core::kBackgroundH;
    using lezac::core::kBackgroundW;
    using lezac::core::kTileSize;

    static_assert(lezac::core::dosTimeRandomSeed(0, 0, 0, 0) == 0);
    static_assert(lezac::core::dosTimeRandomSeed(23, 59, 59, 99) == 0x3b63173bu);
    static_assert(lezac::core::dosTimeRandomSeed(13, 30, 18, 23) == 0x12170d1eu);
    for (uint8_t hour = 0; hour < 24; ++hour)
        for (uint8_t minute = 0; minute < 60; ++minute)
            if (lezac::core::dosTimeRandomSeed(hour, minute, 0, 0) !=
                (uint32_t(hour) << 8 | minute)) return 1;
    for (uint8_t second = 0; second < 60; ++second)
        for (uint8_t hundredth = 0; hundredth < 100; ++hundredth)
            if (lezac::core::dosTimeRandomSeed(0, 0, second, hundredth) !=
                (uint32_t(second) << 24 | uint32_t(hundredth) << 16)) return 1;

    static_assert(kTileSize == 8 && kBackgroundW == 320 && kBackgroundH == 200);

    if (countsForDestructionProgress(0, 108) ||
        countsForDestructionProgress(1, 108) ||
        countsForDestructionProgress(0xff, 108) ||
        countsForDestructionProgress(108, 108) ||
        !countsForDestructionProgress(2, 108)) {
        return 1;
    }

    using lezac::core::terrainDestructionPercent;
    static_assert(terrainDestructionPercent(0, 0) == 100);
    static_assert(terrainDestructionPercent(0, 2724) == 0);
    static_assert(terrainDestructionPercent(263, 2724) == 9);
    static_assert(terrainDestructionPercent(1089, 2724) == 39);
    static_assert(terrainDestructionPercent(1090, 2724) == 40);
    static_assert(terrainDestructionPercent(2725, 2724) == 100);
    static_assert(terrainDestructionPercent(std::numeric_limits<int>::max() - 1,
                                           std::numeric_limits<int>::max()) == 99);
    constexpr std::array<uint16_t, 5> words{0, 1, 0x3fff, 0x4000, 0x8001};
    if (countPhysicalDamageProgressCells(std::span{words}.subspan(2, 2)) != 1 ||
        countPhysicalDamageProgressCells({}) != 0) return 1;
    if (!countsForPhysicalDamageProgress(1) ||
        !countsForPhysicalDamageProgress(0x3fff) ||
        countsForPhysicalDamageProgress(0) ||
        countsForPhysicalDamageProgress(0x4000) ||
        countsForPhysicalDamageProgress(0x8001) ||
        countPhysicalDamageProgressCells(words) != 2) {
        return 1;
    }

    Fixed8_8Axis positive;
    for (int i = 0; i < 4; ++i) integrateFixed8_8(positive, 64);

    Fixed8_8Axis negativeOnce;
    integrateFixed8_8(negativeOnce, -64);

    Fixed8_8Axis negativeFour;
    for (int i = 0; i < 4; ++i) integrateFixed8_8(negativeFour, -64);

    Fixed8_8Axis wholePositive;
    for (int i = 0; i < 4; ++i) integrateFixed8_8(wholePositive, 256);

    Fixed8_8Axis wholeNegative;
    for (int i = 0; i < 4; ++i) integrateFixed8_8(wholeNegative, -256);

    // Native actor adapters narrow words; the generic core position stays 32-bit.
    Fixed8_8Axis upperWordBoundary{32760, 165};
    integrateFixed8_8(upperWordBoundary, 32767);
    Fixed8_8Axis lowerWordBoundary{-32760, 165};
    integrateFixed8_8(lowerWordBoundary, -32768);

    if (positive.position != 1 || positive.fraction != 0 ||
        negativeOnce.position != -1 || negativeOnce.fraction != 192 ||
        negativeFour.position != -1 || negativeFour.fraction != 0 ||
        wholePositive.position != 4 || wholePositive.fraction != 0 ||
        wholeNegative.position != -4 || wholeNegative.fraction != 0 ||
        upperWordBoundary.position != 32888 || upperWordBoundary.fraction != 164 ||
        lowerWordBoundary.position != -32888 || lowerWordBoundary.fraction != 165) {
        return 1;
    }

    TurboRandom random100(0);
    constexpr std::array<uint16_t, 12> expected100{
        0, 56, 29, 76, 86, 17, 85, 3, 95, 96, 74, 16,
    };
    for (uint16_t expected : expected100) {
        if (random100.range(0, 100) != expected) return 1;
    }

    TurboRandom random1000(0x1234abcdu);
    constexpr std::array<uint16_t, 8> expected1000{
        949, 374, 129, 775, 697, 545, 722, 975,
    };
    for (uint16_t expected : expected1000) {
        if (random1000.range(0, 1000) != expected) return 1;
    }

    TurboRandom zeroRange(0);
    if (zeroRange.range(37, 0) != 37 || zeroRange.seed() != 1) return 1;

    std::cout << "core_primitives=ok constants=3 progress=1 fixed=1 random=1\n";
    return 0;
}
