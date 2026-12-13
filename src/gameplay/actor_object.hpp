#pragma once

#include <array>
#include <cstdint>

namespace lezac::gameplay {

struct ActorObjectConsumption {
    uint8_t glyph;
    uint16_t word;
    uint8_t scratch = 0;
    uint16_t sprite = 0;
    uint16_t score = 0;
    bool seedAbove = false;
    bool consumed = false;
};

// 1000:5AFD resets all three outputs even when the glyph is not consumable.
inline constexpr ActorObjectConsumption queryActorObjectConsumption(uint8_t glyph, uint16_t word, uint16_t above) {
    ActorObjectConsumption result{glyph, word};
    if (glyph <= 0x66 || glyph >= 0x73) return result;
    constexpr std::array<uint16_t, 12> scores{{50, 100, 200, 250, 500, 800, 1000, 1500, 2000, 3000, 5000, 1000}};
    constexpr std::array<uint16_t, 12> sprites{{80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 86}};
    result.scratch = glyph;
    result.sprite = sprites[glyph - 0x67];
    result.score = scores[glyph - 0x67];
    result.seedAbove = above != 0 && above < 0x8000;
    result.consumed = true;
    result.glyph = word < 0x8000 ? 0 : 0xff;
    if (word < 0x8000) result.word = 0;
    return result;
}

} // namespace lezac::gameplay
