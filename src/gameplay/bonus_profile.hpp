#pragma once

#include <array>
#include <cstdint>
#include <optional>
#include <utility>

namespace lezac::gameplay {

enum class BonusType : uint8_t {
    Present,
    FirstAid,
    HotDog,
    JollyCloud,
    YellowBombBox,
    GreenBombBox,
    BigDiamond,
};

struct BonusProfile {
    BonusType type;
    uint8_t lastRoll;
    uint8_t sprite;       // One-based descriptor, not a renderer index.
    uint8_t scoreSprite;
};

// 1000:768C..76D8 indexes DS:0052..0059. The upper limits are inclusive.
inline constexpr std::array kBonusProfiles{
    BonusProfile{BonusType::Present,       65, 62, 88},
    BonusProfile{BonusType::FirstAid,      71, 63, 86},
    BonusProfile{BonusType::HotDog,        78, 64, 87},
    BonusProfile{BonusType::JollyCloud,    83, 65, 88},
    BonusProfile{BonusType::YellowBombBox, 89, 66, 89},
    BonusProfile{BonusType::GreenBombBox,  93, 67, 86},
    BonusProfile{BonusType::BigDiamond,   100, 68, 90},
};

[[nodiscard]] constexpr std::optional<BonusProfile> corpseRewardProfile(uint8_t roll) noexcept {
    if (roll < 40) return std::nullopt;
    for (const auto& profile : kBonusProfiles) {
        if (roll <= profile.lastRoll) return profile;
    }
    // Preserve the port's defensive fallback outside the Random(100) domain.
    return kBonusProfiles.back();
}

[[nodiscard]] constexpr int bonusSpriteIndex(BonusType type) noexcept {
    const auto index = std::to_underlying(type);
    const auto& profile = index < kBonusProfiles.size() ? kBonusProfiles[index] : kBonusProfiles.front();
    return profile.sprite - 1;
}

} // namespace lezac::gameplay
