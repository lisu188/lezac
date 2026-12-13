#pragma once

#include "diagnostics/gameplay/gameplay_replay.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace lezac::diagnostics {

// tools/audit_player_pickups.py reproduces the projections with the original
// executable. Seed cells independently of the gameplay origin calculation.
inline std::vector<uint8_t> playerPickupWindow(GameplayReplay& game, auto& sound) {
    struct Case {
        int16_t x, y;
        uint16_t first;
        uint8_t player;
        std::array<uint8_t, 4> tiles{};
        std::array<uint16_t, 4> words{};
        std::array<uint16_t, 2> above{};
        bool trigger = false;
    };
    constexpr Case mixed[]{
        {468, 0, 59, 1, {103, 104, 111, 113}, {0, 32770, 32769, 3}, {0, 0}, false},
        {116, 8736, 65535, 2, {108, 109, 110, 114}, {32780, 0, 3, 32772}, {0, 0}, false},
        {4, -8, 32709, 2, {103, 104, 105, 106}, {0, 0, 0, 0}, {16385, 0}, false},
        {-12, 0, 8191, 1, {105, 106, 108, 109}, {0, 0, 0, 0}, {0, 16391}, false},
        {468, 0, 59, 1, {0, 0, 0, 103}, {16385, 0, 0, 0}, {0, 0}, false},
        {468, 0, 59, 2, {114, 37, 96, 0}, {32775, 32776, 0, 0}, {0, 0}, true},
        {0, 0, 0, 1, {114, 37, 96, 0}, {32775, 32776, 0, 0}, {0, 0}, true},
        {0, 264, 1980, 2, {114, 37, 96, 0}, {32775, 32776, 0, 0}, {0, 0}, true},
        {468, 0, 59, 2, {103, 114, 37, 108}, {0, 32775, 32776, 0}, {0, 0}, true},
        {-4, 0, 0, 1, {0, 0, 107, 0}, {0, 32770, 0, 0}, {0, 0}, false},
        {4, -8, 32709, 1, {103, 0, 0, 107}, {0, 0, 0, 0}, {16385, 0}, false},
    };
    constexpr uint64_t expected[]{
        0xeb3bbbdbfdab4645ull, 0x9c6135c2a3a235b9ull, 0x5b1ab13cf659da5dull, 0x3c1b5e2da83bce31ull,
        0x13caba3cf5f78895ull, 0x7f7ed482f55cff51ull, 0x0253dca811ce69e5ull, 0xf8fc5ffb5e25022dull,
        0x4745b73796ebb09dull, 0xc810d8ce4810c7edull, 0xfe8d5b42896516bdull, 0x153bdd709bb5d386ull,
        0x3445c7c89944411dull, 0xf57bfbe8c530e7e1ull, 0x8cfacf510fd29121ull, 0x434ac5eca041b11bull,
        0x8bb76ef039a06d27ull, 0x246a86f7eb84163dull, 0x1b8feedca4de6087ull,
    };
    static_assert(std::size(expected) == 8 + std::size(mixed));

    auto& state = game.fixture();
    auto& level = state.level_;
    if (level.width != 60 || level.tiles.size() != 1980 || state.legacyActorSeedsEnabled_)
        throw std::runtime_error("Wrong player pickup fixture state");
    level.objectiveTile = 103;
    auto& map = state.mapPlaneMemory_;
    std::vector<uint8_t> bytes;
    const auto byte = [&](auto value) { bytes.push_back(static_cast<uint8_t>(value)); };
    const auto word = [&](uint16_t value) { byte(value); byte(value >> 8); };
    const auto dword = [&](uint32_t value) { word(static_cast<uint16_t>(value)); word(static_cast<uint16_t>(value >> 16)); };
    const auto run = [&](const Case& c, bool live) {
        map.restoreSeparatedPlanesForFixture();
        std::ranges::fill(level.tiles, 0);
        std::ranges::fill(level.wordLayer, 0);
        level.tileTriggers.clear();
        if (c.trigger) {
            level.tileTriggers = {
                {7, 8, 7, {114, 37, 0, 0}, {110, 105, 0, 0}},
                {7, 8, 7, {114, 108, 37, 0}, {108, 111, 103, 0}},
            };
        }
        const int first = c.first;
        const std::array cells{first, first + 1, first + 61, first + 60};
        for (size_t i = 0; i < cells.size(); ++i) {
            map.writeObject(cells[i], c.tiles[i], level.tiles, level.wordLayer);
            map.writeWord(cells[i], c.words[i], level.tiles, level.wordLayer);
        }
        for (size_t i = 0; i < c.above.size(); ++i)
            map.writeWord(cells[i] - 60, c.above[i], level.tiles, level.wordLayer);

        state.actorSlots_.resetForLevel(game.actorSpriteDescriptor(1));
        state.transientActors_.clear();
        state.debrisQueue_.clear();
        state.collapseQueue_.clear();
        state.nextActorOrder_ = 1;
        state.randomSeed_ = 0x12345678;
        state.collected_ = 0;
        state.score_ = state.score2_ = 0xfffffff0u;
        state.corpseRewardRoll_ = state.damageLaneData_[0x79ab] = 99;
        sound.writeSharedCursor(3077);
        auto& player = c.player == 1 ? state.player_ : state.player2_;
        player = {};
        player.x = c.x;
        player.y = c.y;
        if (live) game.updatePlayer(player, false, false, false, false, c.player == 1 ? 0 : 19, false);
        else game.collectObjectiveTiles(player, c.player);

        dword(c.player == 1 ? state.score_ : state.score2_);
        if ((c.player == 1 ? state.score2_ : state.score_) != 0xfffffff0u)
            throw std::runtime_error("Pickup credited the wrong player");
        word(static_cast<uint16_t>(state.collected_));
        dword(state.randomSeed_);
        word(state.actorSlots_.state().success);
        word(sound.requestCursor());
        for (auto address : {0xc1e8, 0xc1e9, 0x78d2, 0x78d4}) byte(state.damageLaneData_[address]);
        byte(state.corpseRewardRoll_);
        byte(state.damageLaneData_[0x79ab]);
        byte(state.damageLaneData_[0x661e]);
        word(static_cast<uint16_t>(199 + state.debrisQueue_.size()));
        for (int cell : cells) byte(map.readObject(cell, level.tiles, level.wordLayer));
        for (int cell : cells) word(map.readWord(cell, level.tiles, level.wordLayer));
        for (int cell : {first - 60, first - 59}) word(map.readWord(cell, level.tiles, level.wordLayer));
        if (state.actorSlots_.count() != state.transientActors_.size())
            throw std::runtime_error("Missing physical pickup actor");
        byte(state.transientActors_.size());
        for (const auto& actor : state.transientActors_) {
            word(static_cast<uint16_t>(actor.x));
            word(static_cast<uint16_t>(actor.y));
            word(static_cast<uint16_t>(actor.vy8));
            byte(actor.kind); byte(actor.timer); byte(actor.spriteIndex + 1);
        }
    };
    size_t start = 0, group = 0;
    const auto check = [&] {
        uint64_t hash = 14695981039346656037ull;
        for (; start < bytes.size(); ++start) hash = (hash ^ bytes[start]) * 1099511628211ull;
        if (hash != expected[group])
            throw std::runtime_error("Player pickup differs in group " + std::to_string(group) +
                                     " with digest " + std::to_string(hash));
        ++group;
    };
    for (Case c : {Case{468, 0, 59, 1}, Case{116, 8736, 65535, 2}}) {
        for (size_t slot = 0; slot < c.tiles.size(); ++slot) {
            for (int glyph = 0; glyph < 256; ++glyph) {
                c.tiles[slot] = static_cast<uint8_t>(glyph);
                c.words[slot] = glyph & 1 ? 0x8002 : 7;
                run(c, false);
            }
            c.tiles[slot] = 0;
            c.words[slot] = 0;
            check();
        }
    }
    for (const auto& c : mixed) {
        run(c, true);
        check();
    }
    return bytes;
}

} // namespace lezac::diagnostics
