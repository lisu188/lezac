#pragma once

#include "diagnostics/gameplay/gameplay_replay.hpp"
#include "diagnostics/nonplayer_motion_fixture.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
#include <stdexcept>
#include <string>
#include <vector>

namespace lezac::diagnostics {

// tools/audit_timed_motion.py observes the six movement locals at 1000:741E.
// Tile work for kind 4 is not part of this projection.
inline std::vector<uint8_t> timedMotionProjection(GameplayReplay& game, auto& sound,
                                                  std::span<const NonplayerMotionRow> rows,
                                                  bool offsetControls) {
    auto& state = game.fixture();
    auto& slots = state.actorSlots_;
    auto& level = state.level_;
    level.width = level.height = 64;
    level.tiles.assign(64 * 64, 0);
    state.mapPlaneMemory_.restoreSeparatedPlanesForFixture();
    state.playerCount_ = 2;
    std::vector<uint8_t> data;
    std::array<unsigned, 3> domains{};
    const auto emit = [&](int value) {
        const auto word = static_cast<uint16_t>(value);
        data.push_back(static_cast<uint8_t>(word));
        data.push_back(static_cast<uint8_t>(word >> 8));
    };
    const auto read = [](const auto& bytes, size_t at) {
        return static_cast<uint16_t>(bytes[at] | (uint16_t{bytes[at + 1]} << 8));
    };
    for (const auto& row : rows) {
        const auto& input = row.input;
        if (input.actor[21] != 2 || (offsetControls && row.domain != 0)) continue;
        ++domains[row.domain == 0 ? 0 : row.domain == 4 ? 1 : 2];
        if (input.x != 80 || input.y != 80 || read(input.actor, 10) || read(input.actor, 12))
            throw std::runtime_error("Timed motion input domain changed");
        const auto startY = offsetControls ? 87 : 80;
        const auto startFx = static_cast<uint8_t>(offsetControls ? 1 + row.originalCase % 255 : 0);
        const auto startFy = static_cast<uint8_t>(offsetControls ? 1 + (row.originalCase * 73 + 19) % 255 : 0);
        const gameplay::ActiveMonster::EdgeFlags edges{
            input.edges[0] != 0, input.edges[1] != 0, input.edges[2] != 0, input.edges[3] != 0};

        // Same 2x2 origin at both Y values. Dying players read these four edges themselves.
        game.tileRef(10, 9) = edges.top ? 0x4c : 0;
        game.tileRef(10, 12) = edges.bottom ? 0x52 : 0;
        game.tileRef(9, 10) = edges.left ? 1 : 0;
        game.tileRef(12, 10) = edges.right ? 1 : 0;
        if (game.scanActorEdges(input.x, startY) != edges)
            throw std::runtime_error("Timed motion fixture edge setup differs");
        state.logicTick_ = input.tick;
        state.randomSeed_ = input.randomSeed;
        state.damageLaneData_[0xc1e8] = static_cast<uint8_t>(input.shared[0]);
        state.damageLaneData_[0xc1e9] = static_cast<uint8_t>(input.shared[0] >> 8);
        slots.setSharedResult(input.shared[1]);
        sound.writeSharedCursor(input.shared[2]);
        const auto checkShared = [&] {
            if (read(state.damageLaneData_, 0xc1e8) != input.shared[0] ||
                slots.state().success != input.shared[1] || sound.requestCursor() != input.shared[2] ||
                state.randomSeed_ != input.randomSeed)
                throw std::runtime_error("Timed motion modified shared state");
        };

        int x = input.x, y = startY;
        auto vx = input.vx8, vy = input.vy8;
        auto fx = startFx, fy = startFy;
        game.updateTimedActorMotion(x, y, vx, vy, fx, fy, edges);
        checkShared();
        emit(x);
        emit(y);
        emit(vx);
        emit(vy);
        data.push_back(fx);
        data.push_back(fy);

        for (size_t index = 0; index < 2; ++index) {
            auto& player = index == 0 ? state.player_ : state.player2_;
            player.x = static_cast<float>(input.x);
            player.y = static_cast<float>(startY);
            player.vx8 = input.vx8;
            player.vy8 = input.vy8;
            player.fracX = startFx;
            player.fracY = startFy;
            game.updateDyingPlayerMotion(player);
            checkShared();
            const auto& record = slots.playerRecord(index);
            const auto& visual = slots.state().visuals[index];
            if (player.x != static_cast<float>(x) || player.y != static_cast<float>(y) ||
                player.vx8 != vx || player.vy8 != vy || player.fracX != fx || player.fracY != fy ||
                player.grounded != (edges.bottom && vy == 0) ||
                read(visual, 0) != static_cast<uint16_t>(x) || read(visual, 2) != static_cast<uint16_t>(y) ||
                read(record, 6) != static_cast<uint16_t>(vx) || read(record, 8) != static_cast<uint16_t>(vy) ||
                read(record, 10) != fx || read(record, 12) != fy)
                throw std::runtime_error("Dying player motion differs in case " + std::to_string(row.originalCase));
        }
    }
    const auto expected = offsetControls ? std::array{2049u, 0u, 0u} : std::array{2049u, 18u, 18u};
    const auto digest = offsetControls ? "6546e5ce12c9e6f7" : "410773cc0670f78f";
    if (domains != expected || level1::fingerprint(data) != digest)
        throw std::runtime_error("Timed motion differs from the original");
    return data;
}

} // namespace lezac::diagnostics
