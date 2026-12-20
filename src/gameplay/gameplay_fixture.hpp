#pragma once
#include "gameplay/session_support.hpp"
#include "sound/playback_timeline.hpp"
#include "core/frame_pacing.hpp"
#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>

namespace lezac::gameplay {
using namespace detail;

// DS:1B7B and DS:1B80 survive until release, successful reentry or a
// nonempty placement attempt. A consumer always clears the pair together.
struct PlayerFireLatches {
    bool first = false;
    bool second = false;

    constexpr bool operator==(const PlayerFireLatches&) const = default;

    constexpr bool& forPlayer(int player) noexcept {
        return player == 2 ? second : first;
    }

    constexpr void merge(bool p1, bool p2) noexcept {
        first = first || p1;
        second = second || p2;
    }

    constexpr void clear() noexcept { first = second = false; }
};

// DS:79B9 counts shared waiting ticks, independently of the two actor
// countdown words. Promotion changes global state before the caption; the
// physical player records keep behavior 2 until the caption is acknowledged.
struct SharedReentryWait {
    uint8_t ticks = 0;
    bool promoted = false;

    constexpr bool operator==(const SharedReentryWait&) const = default;

    constexpr void prepare(bool gateOpen) noexcept {
        if (!gateOpen) ticks = kSharedReentryTicks - 1;
    }

    [[nodiscard]] constexpr uint8_t playerState(int reserves, bool dead, bool pendingLifeLoss) const noexcept {
        if (reserves < 0) return 0;
        return dead && !pendingLifeLoss && !promoted ? 2 : 1;
    }

    // 7EEA..7F34 checks the states after both fire latches have been sampled.
    [[nodiscard]] bool advance(uint8_t first, uint8_t second,
                               const std::function<void(const char*)>& observe) {
        if (first == 1 || second == 1) {
            ticks = 0;
            return false;
        }
        if (observe) observe("fallback_increment");
        ++ticks;
        if (ticks != kSharedReentryTicks) return false;
        if (observe) observe("fallback_promote");
        promoted = true;
        return true;
    }
};

// DS:79E8/9 count hits; DS:79AE/F hold one-based rewards. Both pairs
// remain visible through the next presentation, including during death.
struct PlayerContacts {
    std::array<uint8_t, 2> hits{};
    std::array<uint8_t, 2> pickups{};

    constexpr bool operator==(const PlayerContacts&) const = default;

    constexpr void queueDamage(std::size_t slot, uint8_t amount, bool dying, int cooldown) {
        if (amount == 0 || (!dying && cooldown > 0)) return;
        auto& counter = hits.at(slot);
        counter = static_cast<uint8_t>(counter + amount);
    }

    constexpr void clear() noexcept {
        hits.fill(0);
        pickups.fill(0);
    }
};

struct GameplayFixture {
    bool clockedSoundEnabled_ = false;
    sound::PlaybackTimeline soundTimeline_{};
    Level level_;
    int levelIndex_ = 0;
    int playerCount_ = 1;
    Player player_;
    Player player2_;
    std::vector<SpawnerState> spawnerStates_;
    lezac::gameplay::MonsterSpawnerStorage spawnerStorage_;
    std::vector<ActiveMonster> monsters_;
    std::vector<BossMotionLink> bossLinks_;
    bool bossPresent_ = false;
    bool bossDefeated_ = false;
    std::vector<BonusDrop> bonusDrops_;
    PlayerContacts playerContacts_;
    std::vector<Bomb> bombs_;
    std::vector<Flash> flashes_;
    std::vector<LaunchPadMarker> launchPadMarkers_;
    std::vector<TransientActor> transientActors_;
    uint16_t cameraShakeTicks_ = 0;
    uint16_t cameraShakeOffset_ = 0;
    std::vector<ExplosionEffect> explosionEffects_;
    lezac::gameplay::RetainedRecordQueue<FlameRecord> flameRecords_;
    lezac::gameplay::RetainedRecordQueue<DebrisRecord> debrisQueue_;
    lezac::gameplay::RetainedRecordQueue<CollapseRecord> collapseQueue_;
    std::array<uint8_t, 65536> damageLaneData_ = lezac::gameplay::initialDamageLaneData();
    lezac::gameplay::MapPlaneMemory mapPlaneMemory_;
    uint16_t nextCollapseFragmentWord_ = 0;
    uint8_t bonusRainTicks_ = 0;
    int collected_ = 0;
    uint16_t destroyed_ = 0;  // DS:78C8 wraps before the HUD and completion checks.
    int completeTimer_ = 0;
    int portalCooldown_ = 0;
    int triggerCooldown_ = 0;
    int portalCooldown2_ = 0;
    int triggerCooldown2_ = 0;
    std::array<bool, 2> portalDownConsumed_{{false, false}};
    int energy_ = 100;
    int energy2_ = 100;
    int lives_ = kInitialReserveLives;
    int lives2_ = kInitialReserveLives;
    bool playerDead_ = false;
    bool player2Dead_ = false;
    int reentryTimer_ = 0;
    int reentryTimer2_ = 0;
    PlayerFireLatches fireLatches_;
    bool reentryGate_ = true;
    SharedReentryWait sharedWait_;
    uint32_t levelIntroFrame_ = 0;
    int deathStateTimer_ = 0;
    int deathStateTimer2_ = 0;
    bool pendingLifeLoss_ = false;
    bool pendingLifeLoss2_ = false;
    State2VisualCursor state2Visual_;
    State2VisualCursor state2Visual2_;
    State2EffectEntry state2Effect_;
    State2EffectEntry state2Effect2_;
    bool state2VisualCursorPreview_ = false;
    bool state2VisualRowPreview_ = false;
    int damageCooldown_ = 0;
    int damageCooldown2_ = 0;
    int levelResetGeneration_ = 0;
    BombInventory bombInventory_;
    BombInventory bombInventory2_;
    uint8_t weaponSwitchHoldTicks_ = 0;
    uint8_t weaponSwitchHoldTicks2_ = 0;
    uint32_t logicTick_ = 0;
    core::GameplayFrameClock frameClock_;
    uint64_t nextActorOrder_ = 1;
    lezac::gameplay::ActorSlots actorSlots_;
    int8_t monsterTileDamageDelta_ = 0;
    uint8_t tileSeederResult_ = 0;
    bool legacyActorSeedsEnabled_ = false;
    size_t legacyActorAdoptions_ = 0;
    size_t legacyActorRetirements_ = 0;
    std::vector<uint64_t> pendingActorConversions_;
    bool orderedActorPass_ = false;
    uint32_t randomSeed_ = 0x1234abcd;
    uint8_t corpseRewardRoll_ = 0;
    uint32_t score_ = 0;
    uint32_t score2_ = 0;

    bool operator==(const GameplayFixture&) const = default;
};
struct GameplayView {
    const decltype(GameplayFixture::clockedSoundEnabled_)& clockedSoundEnabled_;
    const decltype(GameplayFixture::soundTimeline_)& soundTimeline_;
    const decltype(GameplayFixture::level_)& level_;
    const decltype(GameplayFixture::levelIndex_)& levelIndex_;
    const decltype(GameplayFixture::playerCount_)& playerCount_;
    const decltype(GameplayFixture::player_)& player_;
    const decltype(GameplayFixture::player2_)& player2_;
    const decltype(GameplayFixture::spawnerStates_)& spawnerStates_;
    const decltype(GameplayFixture::spawnerStorage_)& spawnerStorage_;
    const decltype(GameplayFixture::monsters_)& monsters_;
    const decltype(GameplayFixture::bossLinks_)& bossLinks_;
    const decltype(GameplayFixture::bossPresent_)& bossPresent_;
    const decltype(GameplayFixture::bossDefeated_)& bossDefeated_;
    const decltype(GameplayFixture::bonusDrops_)& bonusDrops_;
    const PlayerContacts& playerContacts_;
    const decltype(GameplayFixture::bombs_)& bombs_;
    const decltype(GameplayFixture::flashes_)& flashes_;
    const decltype(GameplayFixture::launchPadMarkers_)& launchPadMarkers_;
    const decltype(GameplayFixture::transientActors_)& transientActors_;
    const decltype(GameplayFixture::cameraShakeTicks_)& cameraShakeTicks_;
    const decltype(GameplayFixture::cameraShakeOffset_)& cameraShakeOffset_;
    const decltype(GameplayFixture::explosionEffects_)& explosionEffects_;
    const decltype(GameplayFixture::flameRecords_)& flameRecords_;
    const decltype(GameplayFixture::debrisQueue_)& debrisQueue_;
    const decltype(GameplayFixture::collapseQueue_)& collapseQueue_;
    const decltype(GameplayFixture::damageLaneData_)& damageLaneData_;
    const decltype(GameplayFixture::mapPlaneMemory_)& mapPlaneMemory_;
    const decltype(GameplayFixture::nextCollapseFragmentWord_)& nextCollapseFragmentWord_;
    const decltype(GameplayFixture::bonusRainTicks_)& bonusRainTicks_;
    const decltype(GameplayFixture::collected_)& collected_;
    const decltype(GameplayFixture::destroyed_)& destroyed_;
    const decltype(GameplayFixture::completeTimer_)& completeTimer_;
    const decltype(GameplayFixture::portalCooldown_)& portalCooldown_;
    const decltype(GameplayFixture::triggerCooldown_)& triggerCooldown_;
    const decltype(GameplayFixture::portalCooldown2_)& portalCooldown2_;
    const decltype(GameplayFixture::triggerCooldown2_)& triggerCooldown2_;
    const decltype(GameplayFixture::portalDownConsumed_)& portalDownConsumed_;
    const decltype(GameplayFixture::energy_)& energy_;
    const decltype(GameplayFixture::energy2_)& energy2_;
    const decltype(GameplayFixture::lives_)& lives_;
    const decltype(GameplayFixture::lives2_)& lives2_;
    const decltype(GameplayFixture::playerDead_)& playerDead_;
    const decltype(GameplayFixture::player2Dead_)& player2Dead_;
    const decltype(GameplayFixture::reentryTimer_)& reentryTimer_;
    const decltype(GameplayFixture::reentryTimer2_)& reentryTimer2_;
    const bool& reentryFire1_;
    const bool& reentryFire2_;
    const decltype(GameplayFixture::reentryGate_)& reentryGate_;
    const uint8_t& noActivePlayerTicks_;
    const bool& levelRestartPromoted_;
    const decltype(GameplayFixture::levelIntroFrame_)& levelIntroFrame_;
    const decltype(GameplayFixture::deathStateTimer_)& deathStateTimer_;
    const decltype(GameplayFixture::deathStateTimer2_)& deathStateTimer2_;
    const decltype(GameplayFixture::pendingLifeLoss_)& pendingLifeLoss_;
    const decltype(GameplayFixture::pendingLifeLoss2_)& pendingLifeLoss2_;
    const decltype(GameplayFixture::state2Visual_)& state2Visual_;
    const decltype(GameplayFixture::state2Visual2_)& state2Visual2_;
    const decltype(GameplayFixture::state2Effect_)& state2Effect_;
    const decltype(GameplayFixture::state2Effect2_)& state2Effect2_;
    const decltype(GameplayFixture::state2VisualCursorPreview_)& state2VisualCursorPreview_;
    const decltype(GameplayFixture::state2VisualRowPreview_)& state2VisualRowPreview_;
    const decltype(GameplayFixture::damageCooldown_)& damageCooldown_;
    const decltype(GameplayFixture::damageCooldown2_)& damageCooldown2_;
    const decltype(GameplayFixture::levelResetGeneration_)& levelResetGeneration_;
    const decltype(GameplayFixture::bombInventory_)& bombInventory_;
    const decltype(GameplayFixture::bombInventory2_)& bombInventory2_;
    const decltype(GameplayFixture::weaponSwitchHoldTicks_)& weaponSwitchHoldTicks_;
    const decltype(GameplayFixture::weaponSwitchHoldTicks2_)& weaponSwitchHoldTicks2_;
    const decltype(GameplayFixture::logicTick_)& logicTick_;
    const decltype(GameplayFixture::nextActorOrder_)& nextActorOrder_;
    const decltype(GameplayFixture::actorSlots_)& actorSlots_;
    const decltype(GameplayFixture::monsterTileDamageDelta_)& monsterTileDamageDelta_;
    const decltype(GameplayFixture::tileSeederResult_)& tileSeederResult_;
    const decltype(GameplayFixture::legacyActorSeedsEnabled_)& legacyActorSeedsEnabled_;
    const decltype(GameplayFixture::legacyActorAdoptions_)& legacyActorAdoptions_;
    const decltype(GameplayFixture::legacyActorRetirements_)& legacyActorRetirements_;
    const decltype(GameplayFixture::pendingActorConversions_)& pendingActorConversions_;
    const decltype(GameplayFixture::orderedActorPass_)& orderedActorPass_;
    const decltype(GameplayFixture::randomSeed_)& randomSeed_;
    const decltype(GameplayFixture::corpseRewardRoll_)& corpseRewardRoll_;
    const decltype(GameplayFixture::score_)& score_;
    const decltype(GameplayFixture::score2_)& score2_;

};
}
