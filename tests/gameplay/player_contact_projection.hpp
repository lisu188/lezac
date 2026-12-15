#pragma once

#include "diagnostics/gameplay/gameplay_replay.hpp"
#include "session_host.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
#include <stdexcept>
#include <vector>

namespace lezac::gameplay::test::contact {

// Global state 1 covers both ordinary play and the death countdown.
// Waiting slots have the same dying behavior byte but global state 2.
struct Phase {
    uint8_t slot;
    bool dead;
    bool pending;
};

template <typename Visit>
void forEachSite(diagnostics::GameplayReplay& replay, int x, int y, std::span<const uint8_t> kinds, Visit visit) {
    constexpr Phase phases[]{{0, true, false}, {1, false, false}, {1, true, true}, {2, true, false}};
    constexpr int16_t deltas[][4]{
        {0, 0, 0, 0}, {9, -9, -9, 9}, {10, 0, 0, 9}, {0, -9, -10, 0},
        {-9, 10, 10, -9}, {-32768, 0, 0, -32768}, {-32768, -32768, 10, 9},
        {32767, 1, 0, 0}, {0, -10, 0, -9}, {1, 1, 10, -32768},
    };
    const auto setPosition = [&](Player& player, int dx, int dy) {
        player.x = static_cast<float>(static_cast<int16_t>(x + dx));
        player.y = static_cast<float>(static_cast<int16_t>(y + dy));
    };
    auto& state = replay.fixture();
    state.playerCount_ = 2;
    state.levelRestartPromoted_ = false;
    for (const auto first : phases) {
        state.lives_ = first.slot == 0 ? -1 : 2;
        state.playerDead_ = first.dead;
        state.pendingLifeLoss_ = first.pending;
        for (const auto second : phases) {
            state.lives2_ = second.slot == 0 ? -1 : 2;
            state.player2Dead_ = second.dead;
            state.pendingLifeLoss2_ = second.pending;
            if (replay.originalPlayerState(1) != first.slot || replay.originalPlayerState(2) != second.slot)
                throw std::runtime_error("Contact player states differ");
            for (const auto kind : kinds) {
                for (const auto& delta : deltas) {
                    setPosition(state.player_, delta[0], delta[1]);
                    setPosition(state.player2_, delta[2], delta[3]);
                    visit(kind, first.pending, second.pending);
                }
            }
        }
    }
}

inline void spawnReward(diagnostics::GameplayReplay& replay, BonusType type) {
    const auto sprite = static_cast<uint16_t>(bonusSpriteIndex(type) + 1);
    replay.spawnBonusDrop(80, 80.0f + (16 - replay.actorSpriteDescriptor(sprite)[1]), type);
}

inline void appendDword(std::vector<uint8_t>& bytes, uint32_t value) {
    for (int shift = 0; shift < 32; shift += 8)
        bytes.push_back(static_cast<uint8_t>(value >> shift));
}

// End of the 6053..777F call in tools/audit_reward_contacts.py. A collected
// actor changes kind and descriptor, retaining its slot for the movement pass.
inline void projectRewards(std::vector<uint8_t>& bytes, const resources::AssetCatalog& assets) {
    Host host(assets);
    diagnostics::GameplayReplay replay(host.services());
    auto& state = replay.fixture();
    auto& slots = state.actorSlots_;
    state.level_.width = 64;
    state.level_.height = 33;
    state.level_.tiles.assign(64 * 33, 0);
    state.level_.wordLayer.assign(64 * 33, 0);
    state.logicTick_ = 49;
    constexpr uint8_t kinds[]{19, 20, 21, 22, 23, 24, 25};
    constexpr std::array<uint8_t, 2> held[]{{0, 0}, {0, 4}, {7, 0}, {1, 3}};
    unsigned dying = 0, both = 0, converted = 0;
    for (int level : {0, 6}) {
        state.levelIndex_ = level;
        forEachSite(replay, 80, 80, kinds, [&](uint8_t kind, bool dying1, bool dying2) {
            for (const auto& pending : held) {
                slots.resetForLevel(replay.actorSpriteDescriptor(1));
                state.transientActors_.clear();
                state.bonusDrops_.clear();
                state.randomSeed_ = 0x12345678;
                state.pendingBonuses_ = pending;
                spawnReward(replay, static_cast<BonusType>(kind - 19));
                const auto order = slots.order(1);
                replay.updateOrderedActors(0);
                const auto& actor = slots.actor(order);
                const bool a = state.pendingBonuses_[0] != pending[0];
                const bool b = state.pendingBonuses_[1] != pending[1];
                dying += (dying1 && a) + (dying2 && b);
                both += a && b;
                converted += actor[0] == 11;
                if (slots.count() != 1 || state.transientActors_.size() != (a || b ? 1u : 0u) ||
                    state.bonusDrops_.size() != (a || b ? 0u : 1u) ||
                    state.pendingDamage_ || state.pendingDamage2_)
                    throw std::runtime_error("Reward contact changed actor ownership or damage");
                for (auto v : state.pendingBonuses_) bytes.push_back(v);
                appendDword(bytes, state.randomSeed_);
                bytes.insert(bytes.end(), actor.begin(), actor.begin() + 3);
                bytes.insert(bytes.end(), actor.begin() + 6, actor.begin() + 14);
                bytes.push_back(actor[20]);
                bytes.push_back(actor[21]);
                bytes.push_back(actor[27]);
                const auto& visual = slots.visual(order);
                bytes.insert(bytes.end(), visual.begin(), visual.end());
            }
        });
    }
    if (dying != 1344 || both != 168 || converted != 2520 ||
        state.legacyActorAdoptions_ || state.legacyActorRetirements_)
        throw std::runtime_error("Reward contact coverage differs");
}

inline void prepareRewardPlayers(diagnostics::GameplayReplay& replay, unsigned deaths, unsigned touching) {
    replay.uiActions().prepareNewGame(2);
    replay.resetLevel(0);
    auto& state = replay.fixture();
    std::ranges::fill(state.level_.tiles, 0);
    std::ranges::fill(state.level_.wordLayer, 0);
    state.player_.x = (touching & 1u) ? 80.0f : 128.0f;
    state.player2_.x = (touching & 2u) ? 80.0f : 128.0f;
    state.player_.y = state.player2_.y = 80;
    if (deaths & 1u)
        replay.beginPlayerDeath(state.player_, state.energy_, state.lives_, state.playerDead_,
                                state.reentryTimer_, 1);
    if (deaths & 2u)
        replay.beginPlayerDeath(state.player2_, state.energy2_, state.lives2_, state.player2Dead_,
                                state.reentryTimer2_, 2);
    state.energy_ = state.energy2_ = 40;
}

inline void appendGrants(std::vector<uint8_t>& bytes, const GameplayFixture& state) {
    const auto collect = [&](uint32_t score, int energy, const BombInventory& inventory) {
        appendDword(bytes, score);
        bytes.push_back(static_cast<uint8_t>(energy));
        for (int count : inventory.counts) bytes.push_back(static_cast<uint8_t>(count));
    };
    collect(state.score_, state.energy_, state.bombInventory_);
    collect(state.score2_, state.energy2_, state.bombInventory2_);
}

// Run two actual update passes, with a different player dying in each half.
// The dying slot can trigger the marker but never receives the grant.
inline void projectGrants(std::vector<uint8_t>& bytes, const resources::AssetCatalog& assets,
                          uint32_t seed) {
    for (size_t dying : {0u, 1u}) {
        for (int bonus = 0; bonus < 7; ++bonus) {
            Host host(assets);
            diagnostics::GameplayReplay replay(host.services());
            prepareRewardPlayers(replay, 1u << dying, 3u);
            auto& state = replay.fixture();
            spawnReward(replay, static_cast<BonusType>(bonus));
            state.randomSeed_ = seed;
            replay.updateWithControls({}, 0);
            if (state.pendingBonuses_[dying] != bonus + 1 || !state.bonusDrops_.empty() ||
                state.transientActors_.size() != 1 || state.transientActors_.front().kind != 11)
                throw std::runtime_error("Dying reward did not make a single marker");
            appendGrants(bytes, state);
            replay.updateWithControls({}, 0);
            const auto marker = static_cast<uint8_t>(dying + 1);
            if (state.pendingBonuses_[0] || state.pendingBonuses_[1] || replay.scoreForPlayer(marker) != 0)
                throw std::runtime_error("Dying reward survived into the next frame");
        }
    }
}

// One or two overlapping rewards, then a second update with no new actors.
inline void projectRewardFrames(std::vector<uint8_t>& bytes, std::vector<uint8_t>& health,
                                const resources::AssetCatalog& assets,
                                unsigned count, unsigned deaths, unsigned touching, unsigned bonus) {
    Host host(assets);
    diagnostics::GameplayReplay replay(host.services());
    prepareRewardPlayers(replay, deaths, touching);
    auto& state = replay.fixture();
    for (unsigned slot = 0; slot < count; ++slot)
        spawnReward(replay, static_cast<BonusType>((bonus + slot) % 7));
    state.pendingBonuses_ = {7, 6};
    state.logicTick_ = 48;
    state.randomSeed_ = 0x12345678;
    const auto latches = [&] {
        for (const auto pending : state.pendingBonuses_) bytes.push_back(pending);
    };
    host.present = latches;
    host.actorPass = latches;
    // Retain every write, including stores that leave the health unchanged.
    host.health = [&](uint8_t marker, uint8_t value) {
        health.insert(health.end(), {marker, state.damageLaneData_[0x2082], state.damageLaneData_[0x2083], value});
    };
    for (int update = 0; update < 2; ++update) {
        const auto start = health.size();
        health.push_back(0);
        replay.updateWithControls({}, 0);
        const auto writes = (health.size() - start - 1) / 4;
        if (writes > 8) throw std::runtime_error("Too many health writes in reward frame");
        health[start] = static_cast<uint8_t>(writes);
        latches();
        appendDword(bytes, state.randomSeed_);
        appendGrants(bytes, state);
    }
}

inline void checkReentryReset(const resources::AssetCatalog& assets) {
    Host host(assets);
    diagnostics::GameplayReplay replay(host.services());
    prepareRewardPlayers(replay, 0, 0);
    auto& state = replay.fixture();
    state.playerDead_ = true;
    state.reentryTimer_ = 10;
    state.reentryGate_ = true;
    constexpr std::array<uint8_t, 2> prior{7, 6};
    state.pendingBonuses_ = prior;
    state.pendingDamage_ = 3;
    state.pendingDamage2_ = 2;
    const auto priorRetained = [&] {
        return state.pendingBonuses_ == prior && state.pendingDamage_ == 3 && state.pendingDamage2_ == 2;
    };
    host.ui.setMenu(true);
    replay.updateWithControls({}, 0);
    if (!priorRetained())
        throw std::runtime_error("Menu unexpectedly reset a reward or damage counter");
    host.ui.setMenu(false);
    bool presented = false;
    bool reentered = false;
    host.present = [&] { presented = priorRetained(); };
    host.health = [&](uint8_t marker, uint8_t energy) {
        if (marker == 1 && energy == 100) {
            if (!presented || state.pendingBonuses_[0] || state.pendingBonuses_[1] ||
                state.pendingDamage_ || state.pendingDamage2_)
                throw std::runtime_error("Contact reset must follow display and precede reentry");
            reentered = true;
        }
    };
    FrameControls controls{};
    controls.p1Reenter = true;
    replay.updateWithControls(controls, 0);
    if (!reentered || state.playerDead_) throw std::runtime_error("Missing reward reentry observation");
}

} // namespace lezac::gameplay::test::contact
