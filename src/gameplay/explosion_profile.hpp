#pragma once

#include <array>
#include <cstdint>
#include <span>

namespace lezac::gameplay {

struct FlameSeed {
    int8_t vx, vy;
    uint8_t column = 0, row = 0;
};

struct ExplosionProfile {
    uint8_t ticks, variant, mass;
    std::span<const FlameSeed> rays;
};

// Original real48 truncation gives asymmetric velocities (79, not 80).
// Keep construction order: a full bank can accept only a prefix, and the
// updater visits those slots in reverse. Super uses four adjacent origins.
inline constexpr auto kSmallRays = std::to_array<FlameSeed>({
    {79,0}, {56,-56}, {0,-79}, {-56,-56}, {-79,0}, {-56,56}, {0,79}, {56,56},
});
inline constexpr auto kMediumRays = std::to_array<FlameSeed>({
    {109,0}, {95,-54}, {55,-95}, {0,-109}, {-54,-95}, {-95,-55},
    {-109,0}, {-95,54}, {-55,95}, {0,109}, {54,95}, {95,55},
});
inline constexpr auto kLargeRays = std::to_array<FlameSeed>({
    {109,0}, {101,-41}, {79,-76}, {44,-100}, {3,-109}, {-37,-103},
    {-73,-81}, {-98,-48}, {-109,-7}, {-104,33}, {-84,70}, {-51,97},
    {-11,109}, {30,105}, {67,86}, {95,55}, {108,15},
});
inline constexpr auto kSuperRays = std::to_array<FlameSeed>({
    {0,-125}, {-32,-121}, {-62,-109}, {-88,-89}, {-109,-63}, {-121,-32}, {-125,0},
    {125,0,1,0}, {121,-32,1,0}, {109,-62,1,0}, {89,-89,1,0}, {63,-109,1,0}, {32,-121,1,0},
    {-125,0,0,1}, {-121,32,0,1}, {-109,62,0,1}, {-89,88,0,1}, {-63,108,0,1}, {-32,121,0,1}, {0,125,0,1},
    {21,124,1,1}, {52,114,1,1}, {80,96,1,1}, {103,72,1,1}, {118,43,1,1}, {125,11,1,1},
});

inline constexpr std::array kExplosionProfiles{
    ExplosionProfile{8, 5, 1, kSmallRays},
    ExplosionProfile{9, 5, 1, kMediumRays},
    ExplosionProfile{9, 3, 9, kLargeRays},
    ExplosionProfile{58, 10, 221, kSuperRays},
};

[[nodiscard]] constexpr const ExplosionProfile* explosionProfile(int selector) noexcept {
    if (selector < 1 || selector > static_cast<int>(kExplosionProfiles.size())) return nullptr;
    return &kExplosionProfiles[static_cast<std::size_t>(selector - 1)];
}

}  // namespace lezac::gameplay
