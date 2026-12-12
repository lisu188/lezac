#pragma once

#include "gameplay/fracture_records.hpp"
#include "gameplay/retained_record_queue.hpp"

#include <cstddef>
#include <cstdint>
#include <span>

namespace lezac::gameplay {

// 1000:414A calls 3FA6 once per origin. These are the signed results of
// the original Real48 sine/cosine and truncation, not symmetric estimates.
class FlamePattern {
    struct Ray {
        int8_t vx, vy;
    };
    struct Arc {
        int column, row;
        std::span<const Ray> rays;
    };

    std::span<const Arc> arcs_;
    uint8_t mass_;

    constexpr FlamePattern(std::span<const Arc> arcs, uint8_t ticks, uint8_t variant, uint8_t mass)
        : arcs_(arcs), mass_(mass), lifetime(ticks), initialVariant(variant) {}

public:
    const uint8_t lifetime;
    const uint8_t initialVariant;

    static const FlamePattern& forSelector(int selector) {
        static constexpr Ray small[]{
            {79,0}, {56,-56}, {0,-79}, {-56,-56}, {-79,0}, {-56,56}, {0,79}, {56,56}
        };
        static constexpr Ray medium[]{
            {109,0}, {95,-54}, {55,-95}, {0,-109}, {-54,-95}, {-95,-55},
            {-109,0}, {-95,54}, {-55,95}, {0,109}, {54,95}, {95,55}
        };
        static constexpr Ray large[]{
            {109,0}, {101,-41}, {79,-76}, {44,-100}, {3,-109}, {-37,-103},
            {-73,-81}, {-98,-48}, {-109,-7}, {-104,33}, {-84,70}, {-51,97},
            {-11,109}, {30,105}, {67,86}, {95,55}, {108,15}
        };
        static constexpr Ray upperLeft[]{
            {0,-125}, {-32,-121}, {-62,-109}, {-88,-89}, {-109,-63}, {-121,-32}, {-125,0}
        };
        static constexpr Ray upperRight[]{
            {125,0}, {121,-32}, {109,-62}, {89,-89}, {63,-109}, {32,-121}
        };
        static constexpr Ray lowerLeft[]{
            {-125,0}, {-121,32}, {-109,62}, {-89,88}, {-63,108}, {-32,121}, {0,125}
        };
        static constexpr Ray lowerRight[]{
            {21,124}, {52,114}, {80,96}, {103,72}, {118,43}, {125,11}
        };

        static constexpr Arc smallArcs[]{{0, 0, small}};
        static constexpr Arc mediumArcs[]{{0, 0, medium}};
        static constexpr Arc largeArcs[]{{0, 0, large}};
        static constexpr Arc superArcs[]{
            {0, 0, upperLeft}, {1, 0, upperRight}, {0, 1, lowerLeft}, {1, 1, lowerRight}
        };
        static constexpr FlamePattern patterns[]{
            {smallArcs, 8, 5, 1}, {mediumArcs, 9, 5, 1},
            {largeArcs, 9, 3, 9}, {superArcs, 58, 10, 221}
        };
        return patterns[selector >= 1 && selector <= 4 ? selector - 1 : 0];
    }

    void append(RetainedRecordQueue<FlameRecord>& flames, uint16_t cell, int width) const {
        for (const auto& arc : arcs_) {
            const auto origin = static_cast<uint16_t>(cell + arc.column + arc.row * width);
            for (const auto ray : arc.rays) {
                if (flames.size() >= 198) return;
                // 406A writes +0, then 409A..4103 write +4..+10. Keep +2.
                const auto retained = flames.retainedSlot(flames.size()).retainedWord;
                flames.push_back({origin, ray.vx, ray.vy, 0, 0, lifetime, 0x75,
                                  initialVariant, mass_, retained});
            }
        }
    }
};

}  // namespace lezac::gameplay
