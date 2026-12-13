#pragma once

#include "core/random.hpp"
#include "resources/levels.hpp"
#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <span>
#include <stdexcept>
#include <vector>

namespace lezac::gameplay {

constexpr uint8_t kDebrisShatterFrame = 0x76;      // 49B0/4B16 first shatter frame
constexpr uint8_t kDebrisShatterLastStep = 0x79;   // 49DC terminal-frame trigger
constexpr uint8_t kDebrisTerminalBase = 0x6b;      // 49EF add ax,0x6b (+Random(5))
constexpr uint8_t kDebrisDissolveByte = 0xff;      // 49F7 terminal / 4A23 consume
constexpr uint16_t kDebrisFragileWordFloor = 0xffbc;  // 49A4/49E2 cmp fw,0xffbc (ja)
constexpr int8_t kDebrisLandingShatterVyGate = 0x3c;  // 4AED cmp vy,0x3c (jle skips)

// Original 11-byte falling record at DS:2093 + 11*slot, slots 200..1600.
struct DebrisRecord {
    int tileIndex = 0;         // +0 u16: cell index (y*width + x)
    uint16_t flaggedWord = 0;  // +2 u16: word | 0x8000 while airborne
    int8_t velocityX = 0;      // +4 s8: vx, 128 sub-units per tile (lane DS:78D2)
    int8_t velocityY = 0;      // +5 s8: vy (lane DS:78D4)
    int8_t subX = 0;           // +6 s8: x sub-accumulator (lane DS:78D3)
    int8_t subY = 0;           // +7 s8: y sub-accumulator (lane DS:78D5)
    uint8_t restTicks = 0;     // +8 u8: no-move ticks; retire at 100
    uint8_t lookup = 0;        // +9 u8: carried tile code (objectByte at seed)
    uint8_t aux = 0;           // +A u8: bit 7 = cascade spawned by this move

    bool operator==(const DebrisRecord&) const = default;

    static constexpr size_t byteCount = 11;
    using Bytes = std::array<uint8_t, byteCount>;

    // Only the stored cell is a word. The physical seeder may hold a wider index.
    [[nodiscard]] constexpr uint8_t byteAt(size_t offset) const {
        switch (offset) {
        case 0: return static_cast<uint8_t>(tileIndex);
        case 1: return static_cast<uint8_t>(static_cast<uint16_t>(tileIndex) >> 8);
        case 2: return static_cast<uint8_t>(flaggedWord);
        case 3: return static_cast<uint8_t>(flaggedWord >> 8);
        case 4: return static_cast<uint8_t>(velocityX);
        case 5: return static_cast<uint8_t>(velocityY);
        case 6: return static_cast<uint8_t>(subX);
        case 7: return static_cast<uint8_t>(subY);
        case 8: return restTicks;
        case 9: return lookup;
        case 10: return aux;
        default: throw std::out_of_range("invalid debris byte offset");
        }
    }

    [[nodiscard]] constexpr Bytes packed() const {
        Bytes bytes{};
        for (size_t i = 0; i < bytes.size(); ++i) bytes[i] = byteAt(i);
        return bytes;
    }

    [[nodiscard]] static constexpr DebrisRecord fromPacked(std::span<const uint8_t> bytes) {
        if (bytes.size() != byteCount) throw std::invalid_argument("invalid debris record size");
        return {
            .tileIndex = bytes[0] | (bytes[1] << 8),
            .flaggedWord = static_cast<uint16_t>(bytes[2] | (bytes[3] << 8)),
            .velocityX = static_cast<int8_t>(bytes[4]), .velocityY = static_cast<int8_t>(bytes[5]),
            .subX = static_cast<int8_t>(bytes[6]), .subY = static_cast<int8_t>(bytes[7]),
            .restTicks = bytes[8], .lookup = bytes[9], .aux = bytes[10],
        };
    }

    [[nodiscard]] constexpr bool startsShattering() const {
        return flaggedWord > kDebrisFragileWordFloor && lookup <= 0x66;
    }

    // 49D1..4A09: the terminal sentinel is replaced before the map write.
    constexpr void advanceShatter(uint32_t& seed) {
        if (lookup < kDebrisShatterFrame) return;
        ++lookup;
        if (lookup != kDebrisShatterLastStep) return;
        if (flaggedWord > kDebrisFragileWordFloor) {
            core::TurboRandom random(seed);
            lookup = static_cast<uint8_t>(random.range(kDebrisTerminalBase, 5));
            seed = random.seed();
        } else {
            lookup = kDebrisDissolveByte;
        }
    }

    [[nodiscard]] constexpr bool checksLanding(int vy) const {
        return vy > kDebrisLandingShatterVyGate && lookup > 0x66;
    }

    // 4AFA..4B0B: truncate the sum before taking the unsigned remainder.
    [[nodiscard]] static constexpr bool landingPhase(uint32_t frame, uint16_t slot) {
        return static_cast<uint16_t>(frame + slot) % 6u > 2u;
    }
};

enum class FragmentPhase : uint8_t { Load, Advance, Selected, Stamped, Removed, Landing, Restart, Move };

struct FragmentObservation {
    FragmentPhase phase;
    uint16_t frame, slot, bound;
    int cell;
    uint16_t word;
    uint8_t glyph, tile, below;
    uint16_t mapWord;
    int vx, subX, vy, subY;
    uint32_t seed;
};

using FragmentObserver = std::function<void(const FragmentObservation&)>;

template <typename Records, typename ReadWord, typename ReadObject, typename WriteWord>
inline bool seedFallingFragmentPhysical(Records& records, size_t cell,
                                        uint8_t velocityX, uint8_t velocityY,
                                        ReadWord readWord, ReadObject readObject, WriteWord writeWord) {
    const uint16_t word = readWord(cell);
    if (word < 0x4000 || (word & 0x8000) != 0 || 199 + records.size() >= 1600) return false;
    // 1000:374C..37F4 leaves the object byte intact, including on saturation.
    const auto flaggedWord = static_cast<uint16_t>(word | 0x8000);
    writeWord(cell, flaggedWord);
    DebrisRecord record;
    record.tileIndex = static_cast<int>(cell);
    record.flaggedWord = flaggedWord;
    record.velocityX = static_cast<int8_t>(velocityX);
    record.velocityY = static_cast<int8_t>(velocityY);
    record.lookup = readObject(cell);
    records.push_back(record);
    return true;
}

template <typename Records>
inline bool seedFallingFragment(resources::Level& level, Records& records,
                                size_t cell, uint8_t velocityX, uint8_t velocityY) {
    return seedFallingFragmentPhysical(records, cell, velocityX, velocityY,
        [&](size_t address) { return level.wordLayer.at(address); },
        [&](size_t address) { return level.tiles.at(address); },
        [&](size_t address, uint16_t word) { level.wordLayer.at(address) = word; });
}

}
