#pragma once

#include "core/random.hpp"
#include "resources/levels.hpp"

#include <cstdint>

namespace lezac::gameplay {

struct MonsterSpawnParameters {
    uint16_t ai0;
    uint16_t ai1;
    uint16_t ai2;
    int hp;

    bool operator==(const MonsterSpawnParameters&) const = default;

    // 1000:7B55..7BC5: four draws in order, even for zero spans. Only the
    // low byte of the last sum is stored in the actor, as health minus one.
    [[nodiscard]] static constexpr MonsterSpawnParameters draw(
        const resources::MonsterSpawner& row, core::TurboRandom& random) {
        return {
            random.range(row.param0Base, row.param0Range),
            random.range(row.param1Base, row.param1Range),
            random.range(row.param2Base, row.param2Range),
            1 + static_cast<uint8_t>(random.range(row.randomBase, row.randomRange)),
        };
    }
};

} // namespace lezac::gameplay
