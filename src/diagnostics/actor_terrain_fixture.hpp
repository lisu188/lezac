#pragma once

#include "diagnostics/gameplay/gameplay_replay.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <string>

namespace lezac::diagnostics {

constexpr uint8_t terrainEdgeMask(gameplay::ActorEdges edges) {
    return static_cast<uint8_t>((edges.top ? 1 : 0) | (edges.bottom ? 2 : 0) |
                                (edges.left ? 4 : 0) | (edges.right ? 8 : 0));
}

// Original 1000:655B..7517, width 60, behavior 4. The captured cursor
// locates the first inner cell; do not use the code under test to seed it.
inline void verifyWrappedMonsterTerrain(GameplayReplay& game, const auto& sound) {
    struct Case {
        int16_t x, y;
        uint8_t kind;
        std::array<uint8_t, 16> cells;
        uint8_t flags;
        uint16_t lastFlame, cursor;
        int delta, finalX, finalY, vx, vy, fracX, fracY;
        std::array<uint16_t, 2> pickupWords{};
    };
    constexpr Case cases[] = {
        {468, 0, 1, {0, 0, 0, 0, 0, 0, 117, 0, 0, 0, 76, 0, 0, 0, 0, 0},
            0, 60, 59, -3, 470, 2, 513, 513, 1, 1},
        {468, 8, 2, {0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0},
            8, 0, 119, -1, 466, 10, -256, 513, 0, 1},
        {4, 0, 3, {0, 76, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0},
            1, 0, 1, -1, 6, 2, 513, 513, 1, 1},
        {116, 8736, 4, {0, 0, 0, 0, 0, 117, 117, 0, 0, 76, 77, 0, 0, 0, 0, 0},
            0, 0, 65535, -5, 118, 8738, 513, 513, 1, 1},
        {116, 8736, 5, {0, 0, 0, 0, 1, 0, 0, 1, 0, 117, 117, 0, 0, 0, 0, 0},
            12, 59, 65535, -4, 116, 8738, 0, 513, 0, 1},
        {4, -8, 6, {0, 1, 0, 0, 0, 0, 76, 0, 0, 0, 1, 0, 0, 0, 82, 0},
            3, 0, 32709, -2, 6, -6, 513, 513, 1, 1},
        {-12, 0, 7, {0, 0, 0, 0, 0, 0, 0, 0, 0, 117, 0, 76, 0, 77, 0, 0},
            10, 8251, 8191, -2, -14, 2, -256, 513, 0, 1},
        {-4, 0, 8, {0, 0, 0, 0, 0, 117, 0, 0, 1, 0, 0, 0, 0, 0, 83, 0},
            4, 0, 0, -2, -2, 2, 513, 513, 1, 1},
        {468, 0, 3, {0, 0, 0, 117, 0, 0, 0, 0, 0, 77, 0, 0, 0, 82, 0, 0},
            2, 0, 59, 0, 470, 2, 513, 513, 1, 1},
        {116, 8736, 1, {0, 77, 0, 0, 0, 0, 0, 0, 0, 0, 117, 0, 0, 76, 0, 0},
            2, 60, 65535, -2, 118, 8735, 513, -256, 1, 0},
        {4, -8, 8, {0, 0, 0, 0, 0, 76, 1, 77, 0, 117, 117, 0, 0, 0, 82, 0},
            2, 32769, 32709, -6, 6, -6, 513, 513, 1, 1},
        {-12, 0, 2, {0, 76, 0, 0, 0, 117, 117, 0, 0, 117, 117, 76, 0, 0, 76, 0},
            11, 8251, 8191, -8, -14, 0, -256, 0, 0, 0},
        {4, -8, 4, {0, 0, 0, 0, 103, 0, 0, 0, 0, 114, 0, 0, 0, 0, 0, 0},
            0, 0, 32709, 0, 6, -6, 513, 513, 1, 1, {19, 0x8234}},
        {4, -8, 4, {0, 0, 0, 0, 103, 0, 0, 0, 0, 114, 0, 0, 0, 0, 0, 0},
            0, 0, 32709, 0, 6, -6, 513, 513, 1, 1, {0x8234, 19}},
    };

    auto& state = game.fixture();
    auto& level = state.level_;
    if (level.width != 60) throw std::runtime_error("wrong actor terrain stride");
    state.legacyActorSeedsEnabled_ = false;
    for (const auto& c : cases) {
        for (int i = 0; i < 16; ++i)
            state.mapPlaneMemory_.writeObject(c.cursor - 61 + i / 4 * 60 + i % 4,
                c.cells[i], level.tiles, level.wordLayer);
        constexpr std::array<uint16_t, 2> pickups{32708, 32769};
        const bool consumes = c.pickupWords[0] != 0;
        if (consumes) {
            for (size_t i = 0; i < pickups.size(); ++i) {
                state.mapPlaneMemory_.writeWord(pickups[i] - 60, 0, level.tiles, level.wordLayer);
                state.mapPlaneMemory_.writeWord(pickups[i], c.pickupWords[i], level.tiles, level.wordLayer);
            }
        }
        auto& slots = state.actorSlots_;
        slots.resetForLevel(game.actorSpriteDescriptor(1));
        gameplay::ActiveMonster actor;
        actor.x = c.x; actor.y = c.y; actor.kind = c.kind; actor.behavior = 4;
        actor.vx8 = actor.vy8 = 513;
        actor.ai0 = 14; actor.ai1 = 271; actor.ai2 = 75;
        actor.hp = 11; actor.actorOrder = 1;
        actor.animStart = actor.animFrame = actor.animCursor = 39;
        actor.animEnd = 41; actor.animDelay = 3; actor.animMode = actor.animStep = 1;
        if (!slots.append(1, {c.kind, 0, 4, 40, 513, 513, c.x, c.y}, game.actorSpriteDescriptor(40)))
            throw std::runtime_error("wrapped actor terrain allocation failed");
        slots.initializeSpawnedMonster(1, actor, 0);
        state.monsters_ = {actor};
        state.randomSeed_ = 0x12345678;
        state.logicTick_ = 421;
        const auto requests = sound.requestAttemptCount();
        game.updateMonsters(0.0f);
        const auto& actual = state.monsters_.at(0);
        if (terrainEdgeMask(actual.edges) != c.flags || actual.x != c.finalX || actual.y != c.finalY ||
            actual.vx8 != c.vx || actual.vy8 != c.vy || actual.fracX != c.fracX || actual.fracY != c.fracY ||
            actual.hp != 11 + c.delta || slots.actor(1)[36] != 10 + c.delta ||
            slots.state().success != c.lastFlame || sound.requestCursor() != c.cursor ||
            state.monsterTileDamageDelta_ != c.delta || sound.requestAttemptCount() != requests + (consumes ? 1u : 0u))
            throw std::runtime_error("wrapped monster terrain differs at cursor " + std::to_string(c.cursor));
        const auto& data = state.damageLaneData_;
        if (data[0x208c] != 1 || data[0x661e] != static_cast<uint8_t>(c.delta) ||
            !std::equal(c.cells.begin(), c.cells.end(), data.begin() + 0x2048))
            throw std::runtime_error("wrapped monster terrain scratch differs");
        if (consumes) {
            if (state.corpseRewardRoll_ != 114 || data[0xc1e8] != 1 || data[0xc1e9] != 128)
                throw std::runtime_error("wrapped pickup scratch differs");
            for (size_t i = 0; i < pickups.size(); ++i) {
                const bool flagged = c.pickupWords[i] == 0x8234;
                if (state.mapPlaneMemory_.readObject(pickups[i], level.tiles, level.wordLayer) != (flagged ? 255 : 0) ||
                    state.mapPlaneMemory_.readWord(pickups[i], level.tiles, level.wordLayer) != (flagged ? 0x8234 : 0))
                    throw std::runtime_error("wrapped pickup object/word differs");
            }
        }
    }
}

// The original scans every glyph at each single-cell position across
// the 0xffff to zero offset wrap. Bits 4 and 5 are behavior-zero step flags.
inline void verifyWrappedEdgeMasks(GameplayReplay& game) {
    auto& state = game.fixture();
    auto& level = state.level_;
    const auto set = [&](int index, uint8_t glyph) {
        state.mapPlaneMemory_.writeObject(65535 - 61 + index / 4 * 60 + index % 4,
                                          glyph, level.tiles, level.wordLayer);
    };
    for (int i = 0; i < 16; ++i) set(i, 0);
    uint64_t digest = 14695981039346656037ull;
    for (const bool small : {false, true}) {
        for (int i = 0; i < 16; ++i) {
            for (int glyph = 0; glyph < 256; ++glyph) {
                set(i, static_cast<uint8_t>(glyph));
                const auto window = game.actorTerrainWindow(116, 8736);
                const auto bits = small ? terrainEdgeMask(window.smallBombEdges()) :
                    terrainEdgeMask(window.edges()) | (window.stepLeft() << 4) | (window.stepRight() << 5);
                digest = (digest ^ static_cast<uint64_t>(bits)) * 1099511628211ull;
            }
            set(i, 0);
        }
        if (digest != (small ? 0x0395eaa029bb16e9ull : 0xf8d13c468671923dull))
            throw std::runtime_error("wrapped actor edge masks differ from original");
    }
}

// 1000:655B..7517 with the live regression's synthetic 12-column map.
// Compare each pre-motion window and the resulting walker, including the
// two damage updates that cross the right edge into the next linear row.
inline void verifyWrappedWalkerStep(int step, const gameplay::ActorTerrainWindow& before,
                                    const gameplay::ActiveMonster& after) {
    struct Step {
        std::array<uint8_t, 16> cells;
        int origin, x, y, vy8, fracY, hp;
    };
    static constexpr std::array<Step, 13> steps{{
        {{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2}, 21, 81, 16, 64, 64, 4},
        {{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2}, 21, 82, 16, 128, 192, 4},
        {{117, 117, 117, 117, 117, 0, 0, 117, 117, 0, 0, 117, 117, 117, 117, 2}, 21, 83, 17, 192, 128, 4},
        {{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 117, 117, 117, 0, 2}, 21, 84, 18, 256, 128, 4},
        {{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 117, 117, 0, 2, 2}, 22, 85, 16, 0, 128, 4},
        {{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 117, 117, 0, 2, 2}, 22, 86, 16, 0, 128, 4},
        {{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 117, 117, 0, 2, 2}, 22, 87, 16, 0, 128, 4},
        {{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 2}, 22, 88, 16, 0, 128, 4},
        {{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 2}, 22, 89, 16, 0, 128, 4},
        {{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 2}, 22, 90, 16, 0, 128, 4},
        {{0, 0, 0, 117, 0, 0, 0, 117, 0, 0, 0, 0, 0, 0, 2, 2}, 22, 91, 16, 0, 128, 4},
        {{0, 0, 117, 0, 0, 0, 117, 0, 0, 0, 0, 117, 0, 0, 2, 2}, 22, 92, 16, 0, 128, 2},
        {{117, 0, 0, 0, 117, 0, 0, 0, 0, 0, 117, 0, 0, 2, 2, 2}, 23, 93, 16, 0, 128, 0},
    }};
    const auto& expected = steps.at(static_cast<size_t>(step));
    const bool fatal = expected.hp == 0;
    if (before.origin != expected.origin || before.cells != expected.cells ||
        after.x != expected.x || after.y != expected.y || after.vx8 != 256 || after.vy8 != expected.vy8 ||
        after.fracX != 0 || after.fracY != expected.fracY || after.hp != expected.hp ||
        after.behavior != (fatal ? 2 : 3) || after.kind != (fatal ? 12 : 1) ||
        (expected.hp < 4 && after.animFrame != 48)) {
        throw std::runtime_error("wrapped walker impact differs at update " + std::to_string(step + 1));
    }
}

} // namespace lezac::diagnostics
