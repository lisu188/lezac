#pragma once

#include "gameplay/explosion_profile.hpp"
#include "gameplay/fracture_records.hpp"
#include "gameplay/retained_record_queue.hpp"

namespace lezac::gameplay {

// Use the same ordered Real48 rays for production and retained-slot construction.
class FlamePattern {
    const ExplosionProfile& profile_;

    explicit constexpr FlamePattern(const ExplosionProfile& profile)
        : profile_(profile), lifetime(profile.ticks), initialVariant(profile.variant) {}

public:
    const uint8_t lifetime;
    const uint8_t initialVariant;

    [[nodiscard]] static constexpr FlamePattern forSelector(int selector) {
        const auto* profile = explosionProfile(selector);
        return FlamePattern(profile ? *profile : kExplosionProfiles.front());
    }

    void append(RetainedRecordQueue<FlameRecord>& flames, uint16_t cell, int width) const {
        for (const auto& ray : profile_.rays) {
            if (flames.size() >= 198) return;
            const auto origin = static_cast<uint16_t>(cell + ray.column + ray.row * width);
            // 406A writes +0, then 409A..4103 write +4..+10. Keep +2.
            const auto retained = flames.retainedSlot(flames.size()).retainedWord;
            flames.push_back({origin, ray.vx, ray.vy, 0, 0, lifetime, 0x75,
                              initialVariant, profile_.mass, retained});
        }
    }
};

}  // namespace lezac::gameplay
