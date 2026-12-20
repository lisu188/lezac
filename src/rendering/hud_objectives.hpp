#pragma once

#include "core/hud.hpp"
#include <cstdint>
#include <functional>

namespace lezac::rendering {

using HudWordWriter = std::function<void(uint16_t)>;

// 313D draws the units first. Each 3163 glyph source precedes the 3169
// destination step, including the step after the last visible digit.
inline void advanceHudDigits(uint16_t cursor, int value, const HudWordWriter& writeShared,
                             const HudWordWriter& writeSource) {
    for (int digit = 0; digit < 2; ++digit) {
        if (writeSource) writeSource(core::HudDigitAtlas::source(value % 10 * core::HudDigitAtlas::tileBytes));
        value /= 10;
        cursor = static_cast<uint16_t>(cursor - 9);
        if (writeShared) writeShared(cursor);
    }
}

struct HudObjectives {
    static constexpr int initialCollected = 20000;
    static constexpr int initialDestruction = 200;

    int previousCollected = initialCollected;
    int previousDestruction = initialDestruction;
    int destructionPercent = 0;
    bool bonusComplete = false;
    bool destructionComplete = false;

    void prepare(uint16_t frame, uint16_t collected, uint8_t livePercent,
                 uint16_t requiredBonus, uint8_t requiredDestruction,
                 core::HudPaletteQueue& palette, const HudWordWriter& writeShared,
                 const HudWordWriter& writeSource) {
        // 7903..7918 samples the live value only on every thirtieth frame.
        if (frame % 30 == 0) destructionPercent = livePercent;
        if (collected == previousCollected && destructionPercent == previousDestruction) return;

        // 319B seeds DS:2072 even when only destruction is dirty. The writes
        // bracket the palette requests and completion latches, not just drawing.
        uint16_t cursor = 0xd028;
        if (writeShared) writeShared(cursor);
        if (collected != previousCollected) {
            previousCollected = collected;
            palette.request(245, {63, 63, 63}, {1, 1, 41});
            const int remaining = core::hudBonusRemaining(requiredBonus, collected);
            if (remaining == 0) bonusComplete = true;
            advanceHudDigits(cursor, remaining, writeShared, writeSource);
        }
        if (destructionPercent != previousDestruction) {
            previousDestruction = destructionPercent;
            palette.request(246, {63, 63, 63}, {1, 1, 41});
            cursor = 0xe428;
            if (writeShared) writeShared(cursor);
            const int remaining = core::hudDestructionRemaining(requiredDestruction, static_cast<uint8_t>(destructionPercent));
            if (remaining == 0) destructionComplete = true;
            advanceHudDigits(cursor, remaining, writeShared, writeSource);
        }
        if (bonusComplete && destructionComplete)
            palette.request(224, {63, 63, 63}, {1, 1, 41});
    }
};

}
