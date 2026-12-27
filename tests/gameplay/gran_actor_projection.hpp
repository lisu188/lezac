#pragma once

#include "diagnostics/gameplay/gameplay_replay.hpp"
#include "session_host.hpp"

#include <array>
#include <cstdint>
#include <stdexcept>
#include <utility>
#include <vector>

namespace lezac::gameplay::test {

// Same three resources as audit_gran_actors.py. Only the two controls change
// bytes, in memory, across the preservation chunks rather than within a row.
inline resources::GranBank granControl(const resources::AssetCatalog& assets, int mode) {
    auto bytes = assets.gran().payload();
    const auto put = [&](size_t offset, int value) {
        bytes.at(offset) = static_cast<uint8_t>(value);
    };
    const auto word = [&](size_t offset, int value) {
        put(offset, value);
        put(offset + 1, static_cast<uint16_t>(value) >> 8);
    };
    constexpr int hotspots[]{-6, 7, 0, 1, -1, 127, -128};
    for (int i = 0; i < 7 && mode != 0; ++i) {
        const size_t row = 1 + 38 * i;
        if (mode == 1) {
            word(row + 6, -221 - i);
            word(row + 8, 564 + 17 * i);
            word(row + 10, 0xe242 + i);
            word(row + 12, 0xe934 + i);
            put(row + 20, hotspots[i]);
        } else {
            word(row + 6, -32768 + i);
            word(row + 8, 32767 - i);
            word(row + 10, 0x80ff - i);
            word(row + 12, 0xff00 + i);
            put(row + 20, -128);
            word(274 + 4 * i, 32767 - i);
            word(276 + 4 * i, 32667 - i);
        }
    }
    return resources::GranBank{std::move(bytes)};
}

inline void projectGranActors(std::vector<uint8_t>& result, const resources::AssetCatalog& assets,
                              const resources::GranBank& bank, uint8_t actors, uint8_t prior) {
    Host host(assets);
    diagnostics::GameplayReplay replay(host.services());
    auto& game = replay.fixture();
    game.levelIndex_ = 6;
    constexpr uint64_t firstOrder = 1001;
    game.nextActorOrder_ = firstOrder;
    ActorSlots::State initial;
    initial.count = actors;
    initial.visualCount = static_cast<uint8_t>(actors + 2);
    std::array<uint64_t, ActorStorage::capacity + 1> orders{};
    for (size_t slot = 0; slot <= actors; ++slot) {
        initial.actors[slot][1] = static_cast<uint8_t>(slot + 1);
        orders[slot] = slot;
    }
    if (prior) {
        initial.links[0][15] = 1;
        initial.links[1] = {0, 1, 1, 255, 1, 1, 22};
        game.bossLinks_.push_back(detail::BossMotionLink::fromPacked(initial.links[1]));
    }
    auto& slots = game.actorSlots_;
    slots.restoreForFixture(initial, orders);
    replay.spawnLevel7BossFromBank(bank);
    const auto& state = slots.state();
    if (!game.bossPresent_ || game.monsters_.size() != 7 || game.nextActorOrder_ != firstOrder + 7 ||
        state.count != actors + 7 || state.visualCount != actors + 9 ||
        state.links[0][15] != prior + 6 || game.bossLinks_.size() != state.links[0][15])
        throw std::runtime_error("GRAN append lost actors, visuals or links");

    const auto emit = [&](const auto& row) { result.insert(result.end(), row.begin(), row.end()); };
    const auto word = [&](int value) {
        if (value < -32768 || value > 32767) throw std::runtime_error("Unwrapped GRAN coordinate");
        result.push_back(static_cast<uint8_t>(value));
        result.push_back(static_cast<uint8_t>(static_cast<uint16_t>(value) >> 8));
    };
    for (size_t i = 0; i < 7; ++i) emit(state.actors[actors + 1 + i]);
    for (size_t i = 0; i < 7; ++i) emit(state.visuals[actors + 2 + i]);
    constexpr uint8_t sprites[]{40, 42, 43, 45, 45, 46, 46};
    for (size_t i = 0; i < 7; ++i) {
        const auto& actor = game.monsters_[i];
        const auto& row = state.actors[actors + 1 + i];
        if (actor.actorOrder != firstOrder + i || actor.bossGroup != actors + 1 ||
            actor.bossVisualOrder != firstOrder + row[1] - initial.visualCount ||
            actor.animFrame + 1 != sprites[i] || monsterAnimation(actor) != slots.activeAnimation(actor.actorOrder) ||
            actor.animationBackup != slots.animationBackup(actor.actorOrder) ||
            actor.kind != row[0] || actor.stateTimer != row[2] || actor.behavior != row[21] ||
            actor.animationSetLeft != row[3] || actor.animationSetRight != row[4])
            throw std::runtime_error("GRAN actor or animation binding differs");
        if (i == 0 ? (actor.bossLives != row[2] || actor.bossHpByte != row[36] || actor.hp != row[36] ||
                      actor.bossBoxW != row[14] || actor.bossBoxH != row[15])
                   : (actor.linkA != row[14] || actor.linkB != row[15] || actor.linkC != row[16] || actor.hp != 255))
            throw std::runtime_error("GRAN head or segment fields differ");
        word(actor.x);
        word(actor.y);
        word(actor.vx8);
        word(actor.vy8);
        result.insert(result.end(), {actor.fracX, actor.fracY, static_cast<uint8_t>(actor.hotspotY), actor.bossVisual});
    }
    const auto emitLinks = [&] {
        for (size_t i = 0; i < game.bossLinks_.size(); ++i) {
            const auto& row = state.links[i + 1];
            if (game.bossLinks_[i] != detail::BossMotionLink::fromPacked(row))
                throw std::runtime_error("GRAN typed link and physical serial differ");
            emit(row);
        }
    };
    emitLinks();
    replay.updateBossLinks();
    emitLinks();
}

} // namespace lezac::gameplay::test
