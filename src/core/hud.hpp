#pragma once

#include "core/constants.hpp"

#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <stdexcept>

namespace lezac::core {

inline int hudBonusRemaining(uint16_t required, uint16_t collected) {
    // 31CF..31DA store the low subtraction word, then test it as signed.
    const auto remaining = std::bit_cast<int16_t>(static_cast<uint16_t>(required - collected));
    return remaining > 0 ? remaining : 0;
}

inline int hudDestructionRemaining(uint8_t required, uint8_t current) {
    // 3218..3240 zero-extend both bytes before the signed word comparison.
    return current < required ? required - current : 0;
}

struct HudEnergyBar {
    uint8_t cached = 255;
    uint8_t fill = 0;
    bool painted = false;

    void observe(uint16_t value) {
        // 7FAF compares the whole scratch word to the cached byte. 568A
        // skips painting values above 100, even after the cache changed.
        if (cached == value) return;
        cached = static_cast<uint8_t>(value);
        if (value > 100) return;
        fill = static_cast<uint8_t>(value);
        painted = true;
    }
};

struct HudDigitAtlas {
    static constexpr int firstTile = 121;
    static constexpr int tileBytes = kTileSize * kTileSize;
    static constexpr int payloadOffset = firstTile * tileBytes;

    // 2916 stores tile base + 1E40 at DS:2070. A rolling digit may
    // start partway through a tile and read the following row block.
    static constexpr uint16_t source(int offset) {
        return static_cast<uint16_t>(kOriginalTileBase + payloadOffset + offset);
    }
};

struct HudScoreReel {
    uint32_t value = 0;
    std::array<uint16_t, 9> current{};
    std::array<uint16_t, 9> target{};
    uint8_t phase = 2;

    std::size_t highestVisibleDigit() const {
        std::size_t digit = current.size() - 1;
        while (digit != 0 && current[digit] == 0) --digit;
        return digit; // 127F forces the units digit even for an all-zero score.
    }

    void setValue(uint32_t next) {
        if (value != next) {
            value = next;
            phase = 0;
        }
    }

    void prepareTargets() {
        uint32_t remaining = value;
        std::size_t digit = 0;
        do {
            target[digit++] = static_cast<uint16_t>((remaining % 10) * HudDigitAtlas::tileBytes);
            remaining /= 10;
        } while (remaining != 0 && digit < 8);
        phase = 1;
    }

    uint32_t stepsUntilSettled() const {
        HudScoreReel next = *this;
        for (uint32_t steps = 0; steps <= 81; ++steps) {
            if (next.phase >= 2) return steps;
            next.advance();
        }
        throw std::runtime_error("HUD score reel cannot settle within its native cycle");
    }

    void advance() {
        if (phase >= 2) return;
        if (phase == 0) prepareTargets();
        bool changed = false;
        for (std::size_t digit = 0; digit < current.size(); ++digit) {
            if (current[digit] == target[digit]) continue;
            changed = true;
            current[digit] = static_cast<uint16_t>((current[digit] + (digit % 2 == 0 ? 16 : 8)) % 640);
        }
        if (!changed) phase = 2;
    }
};

struct HudPaletteQueue {
    struct Entry {
        uint8_t index = 0;
        std::array<uint8_t, 3> current{};
        std::array<uint8_t, 3> target{};
    };
    struct Progress {
        uint8_t lastSlot = 0;
        bool changed = false;
    };
    std::array<Entry, 2> entries{};
    uint8_t count = 0;

    bool request(uint8_t index, std::array<uint8_t, 3> current, std::array<uint8_t, 3> target) {
        std::size_t slot = count;
        for (std::size_t i = 0; i < count; ++i) {
            if (entries[i].index == index) slot = i;
        }
        if (slot >= entries.size()) return false;
        if (slot == count) ++count;
        entries[slot] = {index, current, target};
        return true;
    }

    template <typename WriteColor>
    Progress advance(WriteColor writeColor) {
        Progress progress{};
        const uint8_t limit = count;
        for (uint8_t i = 0; i < limit; ++i) {
            auto& entry = entries[i];
            bool changed = false;
            for (std::size_t c = 0; c < 3; ++c) {
                if (entry.current[c] == entry.target[c]) continue;
                changed = true;
                entry.current[c] = static_cast<uint8_t>(entry.current[c] + (entry.current[c] < entry.target[c] ? 2 : -2));
            }
            if (!changed && i + 1 == count) --count;
            progress = {static_cast<uint8_t>(i + 1), changed};
            writeColor(entry.index, entry.current);
        }
        return progress;
    }
};

}
