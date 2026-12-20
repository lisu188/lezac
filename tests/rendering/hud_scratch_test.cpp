#include "rendering/presentation_state.hpp"
#include <iostream>
#include <stdexcept>
#include <vector>

namespace {
void checkObjectiveWritePhases() {
    lezac::rendering::PresentationState presentation;
    struct Write {
        uint16_t cursor;
        int collected, destruction;
        bool bonusComplete, destructionComplete;
        uint8_t paletteCount;
        bool operator==(const Write&) const = default;
    };
    std::vector<Write> actual;
    presentation.prepareHudObjectives(30, 8, 40, 8, 40, [&](uint16_t cursor) {
        actual.push_back({cursor, presentation.hudPreviousCollected(), presentation.hudPreviousDestruction(),
                          presentation.hudBonusComplete(), presentation.hudDestructionComplete(),
                          presentation.hudPaletteQueue().count});
    });
    const std::vector<Write> expected{
        {0xd028, 20000, 200, false, false, 0},
        {0xd01f, 8, 200, true, false, 1},
        {0xd016, 8, 200, true, false, 1},
        {0xe428, 8, 40, true, false, 2},
        {0xe41f, 8, 40, true, true, 2},
        {0xe416, 8, 40, true, true, 2},
    };
    if (actual != expected) throw std::runtime_error("objective latch or palette write phase differs");
}

void checkAmmoWrites() {
    using lezac::gameplay::BombInventory;
    using lezac::rendering::PresentationState;
    struct Write {
        bool source;
        uint16_t word;
        bool operator==(const Write&) const = default;
    };
    PresentationState presentation;
    BombInventory inventory;
    std::vector<Write> actual;
    const auto dest = [&](uint16_t word) {
        if (inventory.hudDirty != 0) throw std::runtime_error("ammo cursor preceded dirty reset");
        actual.push_back({false, word});
    };
    const auto source = [&](uint16_t word) { actual.push_back({true, word}); };
    for (size_t player : {0u, 1u}) {
        for (const uint16_t x : {uint16_t{0}, uint16_t{180}, uint16_t{0x1c00}}) {
            for (const int count : {0, 3, 19, 20, 99, 200, 256}) {
                for (const uint8_t dirty : {uint8_t{1}, uint8_t{2}, uint8_t{255}}) {
                    inventory.hudDirty = dirty;
                    inventory.counts[0] = count;
                    actual.clear();
                    presentation.sampleHudInventory(player, inventory, 2, x, dest, source);
                    presentation.sampleHudInventory(player, inventory, 0, x, dest, source);
                    if (!actual.empty() || inventory.hudDirty != dirty)
                        throw std::runtime_error("inactive ammo panel touched shared words");
                    presentation.sampleHudInventory(player, inventory, 1, x, dest, source);
                    const int shown = count == 256 ? 0 : count > 99 ? 99 : count;
                    // The original leaves E3EF for P1 and E4A3 for P2 (X = 180).
                    const std::vector<Write> expected{
                        {false, static_cast<uint16_t>(0xe401 + x)},
                        {true, static_cast<uint16_t>(0x9db4 + (shown % 10) * 64)},
                        {false, static_cast<uint16_t>(0xe3f8 + x)},
                        {true, static_cast<uint16_t>(0x9db4 + (shown / 10) * 64)},
                        {false, static_cast<uint16_t>(0xe3ef + x)},
                    };
                    if (actual != expected) throw std::runtime_error("ammo digit write order differs");
                    actual.clear();
                    presentation.sampleHudInventory(player, inventory, 1, x, dest, source);
                    if (!actual.empty()) throw std::runtime_error("clean ammo panel rewrote shared words");
                }
            }
        }
    }
}

void checkGlyphWrites() {
    using lezac::rendering::PresentationState;
    constexpr uint16_t zero = 0x9db4; // Observed DS:2070 in the original two-player route.
    for (unsigned value = 0; value < 256; ++value) {
        PresentationState presentation;
        std::vector<uint16_t> writes;
        const auto record = [&](uint16_t word) { writes.push_back(word); };
        presentation.prepareHudObjectives(30, 0, 0, static_cast<int>(value), 255 - static_cast<int>(value),
                                          record, record);
        const auto glyph = [&](unsigned digit) { return static_cast<uint16_t>(zero + 64 * (digit % 10)); };
        const auto other = 255 - value;
        const std::vector<uint16_t> expected{
            0xd028, glyph(value), 0xd01f, glyph(value / 10), 0xd016,
            0xe428, glyph(other), 0xe41f, glyph(other / 10), 0xe416,
        };
        if (writes != expected) throw std::runtime_error("objective glyph and destination order differs");
    }
    for (size_t player : {0u, 1u}) {
        PresentationState presentation;
        const uint16_t x = player == 0 ? 0 : 180;
        for (size_t slot = 0; slot < 9; ++slot) for (uint16_t offset = 0; offset < 640; offset += 8) {
            auto state = presentation.snapshot();
            auto& reel = state.hudScores[player];
            reel = {};
            reel.phase = 1;
            reel.current[slot] = reel.target[slot] = offset;
            presentation.restore(state);
            uint16_t cursor = static_cast<uint16_t>(0xdc00 + x);
            std::vector<uint16_t> actual, expected{cursor, cursor};
            const auto record = [&](uint16_t word) { actual.push_back(word); };
            for (int digit = 8; digit >= 0; --digit) {
                if (digit == 0 || (offset && static_cast<size_t>(digit) <= slot))
                    expected.push_back(static_cast<uint16_t>(zero + (static_cast<size_t>(digit) == slot ? offset : 0)));
                cursor = static_cast<uint16_t>(cursor + 9);
                expected.push_back(cursor);
            }
            presentation.advanceScoreReel(player, x, record, record);
            if (actual != expected) throw std::runtime_error("last rolling glyph or leading zero suppression differs");
            actual.clear();
            presentation.advanceScoreReel(player, x, record, record);
            if (!actual.empty()) throw std::runtime_error("settled score rewrote HUD scratch");
        }
    }
}
}

int main() {
    using lezac::rendering::PresentationState;
    checkObjectiveWritePhases();
    checkAmmoWrites();
    checkGlyphWrites();
    for (size_t player : {0u, 1u}) {
        PresentationState presentation;
        const uint16_t destination = player == 0 ? 0 : 180;
        std::vector<uint16_t> writes, expected;
        presentation.beginResultScore(player, player == 0 ? 5690 : 5240);
        presentation.advanceScoreReel(player, destination, [&](uint16_t value) { writes.push_back(value); });
        for (unsigned digit = 0; digit <= 9; ++digit)
            expected.push_back(static_cast<uint16_t>(0xdc00 + destination + 9 * digit));
        if (writes != expected || !presentation.hudColumnReady()[player])
            throw std::runtime_error("result cursor did not use the player's HUD destination");
    }
    unsigned objectives = 0, scores = 0;
    for (unsigned dirty = 0; dirty < 4; ++dirty) {
        PresentationState presentation;
        auto state = presentation.snapshot();
        state.hudPreviousCollected = (dirty & 1) != 0 ? 1 : 0;
        state.hudPreviousDestruction = (dirty & 2) != 0 ? 1 : 0;
        presentation.restore(state);
        std::vector<uint16_t> actual, expected;
        if (dirty != 0) expected.push_back(0xd028);
        if ((dirty & 1) != 0) expected.insert(expected.end(), {0xd01f, 0xd016});
        if ((dirty & 2) != 0) expected.insert(expected.end(), {0xe428, 0xe41f, 0xe416});
        presentation.prepareHudObjectives(1, 0, 0, 10, 10, [&](uint16_t value) { actual.push_back(value); });
        if (actual != expected) throw std::runtime_error("objective shared-word write order differs");
        ++objectives;
    }
    for (int count : {1, 2}) for (uint8_t phase : {uint8_t{0}, uint8_t{1}, uint8_t{2}, uint8_t{255}})
        for (unsigned gate = 0; gate < 4; ++gate) for (uint16_t x : {uint16_t{0}, uint16_t{180}, uint16_t{65535}})
            for (bool moving : {false, true}) {
                PresentationState presentation;
                auto state = presentation.snapshot();
                for (auto& reel : state.hudScores) {
                    reel.phase = phase;
                    if (moving) reel.target[0] = 64;
                }
                presentation.restore(state);
                std::vector<uint16_t> actual, expected, sources, expectedSources;
                for (int player = 0; player < count; ++player) {
                    const bool active = (gate & (1u << player)) == 0;
                    presentation.updateHudScore(static_cast<size_t>(player), 0, active, x,
                        [&](uint16_t value) { actual.push_back(value); },
                        [&](uint16_t value) { sources.push_back(value); });
                    if (!active) continue;
                    if (phase < 2) {
                        expectedSources.push_back(static_cast<uint16_t>(0xdc00u + x));
                        expectedSources.push_back(static_cast<uint16_t>(0x9db4 + (moving && phase == 1 ? 16 : 0)));
                    }
                    expected.push_back(static_cast<uint16_t>(player * 46));
                    if (phase < 2) for (unsigned digit = 0; digit <= 9; ++digit)
                        expected.push_back(static_cast<uint16_t>(0xdc00u + x + digit * 9));
                }
                if (actual != expected || sources != expectedSources)
                    throw std::runtime_error("score shared-word write order differs");
                ++scores;
            }
    if (objectives != 4 || scores != 192) throw std::runtime_error("HUD scratch coverage differs");
    std::cout << "hud_scratch=ok objective_cases=4 score_cases=192 ordered_writes=1 whole_game_claim=0\n";
}
