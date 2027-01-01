#pragma once
#include "gameplay/session_support.hpp"
#include "sound/playback_timeline.hpp"
#include "core/frame_pacing.hpp"
#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <utility>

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

namespace detail {

// Live operations own the fixture. A view borrows it through a pointer to const.
// Parenthesized decltype preserves the reference and the fixture's constness.
template <class Handle>
class GameplayFields {
    Handle storage_;

protected:
    explicit GameplayFields(Handle storage) : storage_(std::move(storage)) {}
    decltype(*storage_) fixture_ = *storage_;

public:
    decltype((fixture_.clockedSoundEnabled_)) clockedSoundEnabled_ = fixture_.clockedSoundEnabled_;
    decltype((fixture_.soundTimeline_)) soundTimeline_ = fixture_.soundTimeline_;
    decltype((fixture_.level_)) level_ = fixture_.level_;
    decltype((fixture_.levelIndex_)) levelIndex_ = fixture_.levelIndex_;
    decltype((fixture_.playerCount_)) playerCount_ = fixture_.playerCount_;
    decltype((fixture_.player_)) player_ = fixture_.player_;
    decltype((fixture_.player2_)) player2_ = fixture_.player2_;
    decltype((fixture_.spawnerStates_)) spawnerStates_ = fixture_.spawnerStates_;
    decltype((fixture_.spawnerStorage_)) spawnerStorage_ = fixture_.spawnerStorage_;
    decltype((fixture_.monsters_)) monsters_ = fixture_.monsters_;
    decltype((fixture_.bossLinks_)) bossLinks_ = fixture_.bossLinks_;
    decltype((fixture_.bossPresent_)) bossPresent_ = fixture_.bossPresent_;
    decltype((fixture_.bossDefeated_)) bossDefeated_ = fixture_.bossDefeated_;
    decltype((fixture_.bonusDrops_)) bonusDrops_ = fixture_.bonusDrops_;
    decltype((fixture_.playerContacts_)) playerContacts_ = fixture_.playerContacts_;
    decltype((fixture_.bombs_)) bombs_ = fixture_.bombs_;
    decltype((fixture_.flashes_)) flashes_ = fixture_.flashes_;
    decltype((fixture_.launchPadMarkers_)) launchPadMarkers_ = fixture_.launchPadMarkers_;
    decltype((fixture_.transientActors_)) transientActors_ = fixture_.transientActors_;
    decltype((fixture_.cameraShakeTicks_)) cameraShakeTicks_ = fixture_.cameraShakeTicks_;
    decltype((fixture_.cameraShakeOffset_)) cameraShakeOffset_ = fixture_.cameraShakeOffset_;
    decltype((fixture_.explosionEffects_)) explosionEffects_ = fixture_.explosionEffects_;
    decltype((fixture_.flameRecords_)) flameRecords_ = fixture_.flameRecords_;
    decltype((fixture_.debrisQueue_)) debrisQueue_ = fixture_.debrisQueue_;
    decltype((fixture_.collapseQueue_)) collapseQueue_ = fixture_.collapseQueue_;
    decltype((fixture_.damageLaneData_)) damageLaneData_ = fixture_.damageLaneData_;
    decltype((fixture_.mapPlaneMemory_)) mapPlaneMemory_ = fixture_.mapPlaneMemory_;
    decltype((fixture_.nextCollapseFragmentWord_)) nextCollapseFragmentWord_ = fixture_.nextCollapseFragmentWord_;
    decltype((fixture_.bonusRainTicks_)) bonusRainTicks_ = fixture_.bonusRainTicks_;
    decltype((fixture_.collected_)) collected_ = fixture_.collected_;
    decltype((fixture_.destroyed_)) destroyed_ = fixture_.destroyed_;
    decltype((fixture_.completeTimer_)) completeTimer_ = fixture_.completeTimer_;
    decltype((fixture_.portalCooldown_)) portalCooldown_ = fixture_.portalCooldown_;
    decltype((fixture_.triggerCooldown_)) triggerCooldown_ = fixture_.triggerCooldown_;
    decltype((fixture_.portalCooldown2_)) portalCooldown2_ = fixture_.portalCooldown2_;
    decltype((fixture_.triggerCooldown2_)) triggerCooldown2_ = fixture_.triggerCooldown2_;
    decltype((fixture_.portalDownConsumed_)) portalDownConsumed_ = fixture_.portalDownConsumed_;
    decltype((fixture_.energy_)) energy_ = fixture_.energy_;
    decltype((fixture_.energy2_)) energy2_ = fixture_.energy2_;
    decltype((fixture_.lives_)) lives_ = fixture_.lives_;
    decltype((fixture_.lives2_)) lives2_ = fixture_.lives2_;
    decltype((fixture_.playerDead_)) playerDead_ = fixture_.playerDead_;
    decltype((fixture_.player2Dead_)) player2Dead_ = fixture_.player2Dead_;
    decltype((fixture_.reentryTimer_)) reentryTimer_ = fixture_.reentryTimer_;
    decltype((fixture_.reentryTimer2_)) reentryTimer2_ = fixture_.reentryTimer2_;
    decltype((fixture_.reentryGate_)) reentryGate_ = fixture_.reentryGate_;
    decltype((fixture_.levelIntroFrame_)) levelIntroFrame_ = fixture_.levelIntroFrame_;
    decltype((fixture_.deathStateTimer_)) deathStateTimer_ = fixture_.deathStateTimer_;
    decltype((fixture_.deathStateTimer2_)) deathStateTimer2_ = fixture_.deathStateTimer2_;
    decltype((fixture_.pendingLifeLoss_)) pendingLifeLoss_ = fixture_.pendingLifeLoss_;
    decltype((fixture_.pendingLifeLoss2_)) pendingLifeLoss2_ = fixture_.pendingLifeLoss2_;
    decltype((fixture_.state2Visual_)) state2Visual_ = fixture_.state2Visual_;
    decltype((fixture_.state2Visual2_)) state2Visual2_ = fixture_.state2Visual2_;
    decltype((fixture_.state2Effect_)) state2Effect_ = fixture_.state2Effect_;
    decltype((fixture_.state2Effect2_)) state2Effect2_ = fixture_.state2Effect2_;
    decltype((fixture_.state2VisualCursorPreview_)) state2VisualCursorPreview_ = fixture_.state2VisualCursorPreview_;
    decltype((fixture_.state2VisualRowPreview_)) state2VisualRowPreview_ = fixture_.state2VisualRowPreview_;
    decltype((fixture_.damageCooldown_)) damageCooldown_ = fixture_.damageCooldown_;
    decltype((fixture_.damageCooldown2_)) damageCooldown2_ = fixture_.damageCooldown2_;
    decltype((fixture_.levelResetGeneration_)) levelResetGeneration_ = fixture_.levelResetGeneration_;
    decltype((fixture_.bombInventory_)) bombInventory_ = fixture_.bombInventory_;
    decltype((fixture_.bombInventory2_)) bombInventory2_ = fixture_.bombInventory2_;
    decltype((fixture_.weaponSwitchHoldTicks_)) weaponSwitchHoldTicks_ = fixture_.weaponSwitchHoldTicks_;
    decltype((fixture_.weaponSwitchHoldTicks2_)) weaponSwitchHoldTicks2_ = fixture_.weaponSwitchHoldTicks2_;
    decltype((fixture_.logicTick_)) logicTick_ = fixture_.logicTick_;
    decltype((fixture_.nextActorOrder_)) nextActorOrder_ = fixture_.nextActorOrder_;
    decltype((fixture_.actorSlots_)) actorSlots_ = fixture_.actorSlots_;
    decltype((fixture_.monsterTileDamageDelta_)) monsterTileDamageDelta_ = fixture_.monsterTileDamageDelta_;
    decltype((fixture_.tileSeederResult_)) tileSeederResult_ = fixture_.tileSeederResult_;
    decltype((fixture_.legacyActorSeedsEnabled_)) legacyActorSeedsEnabled_ = fixture_.legacyActorSeedsEnabled_;
    decltype((fixture_.legacyActorAdoptions_)) legacyActorAdoptions_ = fixture_.legacyActorAdoptions_;
    decltype((fixture_.legacyActorRetirements_)) legacyActorRetirements_ = fixture_.legacyActorRetirements_;
    decltype((fixture_.pendingActorConversions_)) pendingActorConversions_ = fixture_.pendingActorConversions_;
    decltype((fixture_.orderedActorPass_)) orderedActorPass_ = fixture_.orderedActorPass_;
    decltype((fixture_.randomSeed_)) randomSeed_ = fixture_.randomSeed_;
    decltype((fixture_.corpseRewardRoll_)) corpseRewardRoll_ = fixture_.corpseRewardRoll_;
    decltype((fixture_.score_)) score_ = fixture_.score_;
    decltype((fixture_.score2_)) score2_ = fixture_.score2_;
};

}  // namespace detail

struct GameplayView final : detail::GameplayFields<const GameplayFixture*> {
    explicit GameplayView(const GameplayFixture& state) : GameplayFields(&state) {}
    GameplayView(const GameplayFixture&&) = delete;

    const bool& reentryFire1_ = fixture_.fireLatches_.first;
    const bool& reentryFire2_ = fixture_.fireLatches_.second;
    const uint8_t& noActivePlayerTicks_ = fixture_.sharedWait_.ticks;
    const bool& levelRestartPromoted_ = fixture_.sharedWait_.promoted;
};
}
