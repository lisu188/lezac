#pragma once

#include "gameplay/actor_storage.hpp"
#include "gameplay/boss_motion_link.hpp"
#include "gameplay/gran_group.hpp"
#include "resources/binary.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <limits>
#include <optional>
#include <span>
#include <stdexcept>
#include <variant>
#include <vector>

namespace lezac::gameplay {

// Bind typed gameplay identities to physical records without changing the
// verified allocator's stable compaction or untouched inactive tail bytes.
class ActorSlots {
public:
    bool operator==(const ActorSlots&) const = default;
    using State = ActorStorage::State;
    using Construction = ActorStorage::Construction;
    using Descriptor = ActorStorage::Descriptor;

    size_t count() const { return storage_.state().count; }
    const State& state() const { return storage_.state(); }
    const ActorStorage::Actor& playerRecord(size_t index) const {
        if (index >= 2) throw std::out_of_range("invalid player record index");
        return index == 0 ? state().player1 : state().actors[0];
    }
    void setPlayerHealth(size_t index, uint8_t value) { storage_.player(index)[36] = value; }
    void setPlayerIdle(size_t index, uint8_t value) { storage_.player(index)[2] = value; }
    void setPlayerDropTicks(size_t index, uint16_t value) { storeWord<14>(storage_.player(index), value); }
    void setPlayerCountdown(size_t index, uint16_t value) { storeWord<16>(storage_.player(index), value); }
    void setPlayerBehavior(size_t index, uint8_t value) { storage_.player(index)[21] = value; }
    void setPlayerAnimation(size_t index, const ActorAnimation& animation, bool backup = false) {
        auto& raw = storage_.player(index);
        std::ranges::copy(animation.packed(), raw.begin() + (backup ? 29 : 22));
    }
    void writePlayerMotion(size_t index, const Player& player) {
        storeMotion(storage_.player(index), player.vx8, player.vy8, player.fracX, player.fracY);
    }
    void setSharedResult(uint16_t value) { storage_.setSharedResult(value); }
    void setPlayer2Health(uint8_t value) { setPlayerHealth(1, value); }
    void setPlayerReserve(size_t index, uint8_t value) { storage_.setPlayerReserve(index, value); }
    uint8_t& hudEnergyCache(size_t index) { return storage_.hudEnergyCache(index); }
    void setSavedViewportColumns(uint16_t value) { storage_.setSavedViewportColumns(value); }
    void setViewportDestination(size_t index, uint16_t value) { storage_.setViewportDestination(index, value); }
    [[nodiscard]] std::array<uint16_t, 2> hudScoreDestinations() const {
        return storage_.hudScoreDestinations();
    }
    void resetHudDestinations() { storage_.resetHudDestinations(); }
    void setSpriteBankTag(uint8_t value) { storage_.setSpriteBankTag(value); }
    const ActorStorage::Actor& actor(uint64_t order) const { return state().actors[require(order)]; }
    const ActorStorage::Visual& visual(uint64_t order) const { return state().visuals[actor(order)[1]]; }

    void setPlayerPosition(size_t index, uint16_t x, uint16_t y) {
        storePosition(playerVisual(index), x, y);
    }

    void setPlayerY(size_t index, uint16_t y) { storeWord<2>(playerVisual(index), y); }
    void hidePlayer(size_t index) { storeWord<0>(playerVisual(index), 10000); }

    void setPlayerSpriteOffset(size_t index, const Descriptor& descriptor) {
        storePixelOffset(playerVisual(index), descriptor);
    }

    void setPlayerDescriptor(size_t index, const Descriptor& descriptor) {
        setPlayerSpriteOffset(index, descriptor);
        auto& row = playerVisual(index);
        row[4] = descriptor[0]; row[5] = descriptor[1];
    }

    void reducePlayerDimensions(size_t index) {
        auto& row = playerVisual(index);
        row[4] = row[5] = 1;
    }

    size_t find(uint64_t order) const {
        if (order == 0) return 0;
        for (size_t slot = 1; slot <= count(); ++slot) {
            if (orders_[slot] == order) return slot;
        }
        return 0;
    }

    uint64_t order(size_t slot) const {
        if (slot == 0 || slot > count()) throw std::out_of_range("inactive actor identity");
        return orders_[slot];
    }

    bool append(uint64_t order, const Construction& input, const Descriptor& descriptor) {
        if (order == 0 || find(order)) throw std::invalid_argument("invalid actor allocation identity");
        const size_t slot = storage_.append(input, descriptor);
        if (slot == 0) return false;
        orders_[slot] = order;
        return true;
    }

    template<class DescriptorLookup,class AnimationRange>
    void appendGranGroup(uint64_t firstOrder,const GranGroup& group,int16_t x,int16_t y,
                         const DescriptorLookup& descriptor,const AnimationRange& range) {
        const size_t oldCount=count();
        if (!firstOrder || firstOrder > std::numeric_limits<uint64_t>::max()-group.actorCount())
            throw std::invalid_argument("Invalid GRAN identity range");
        for (size_t i=0;i<group.actorCount();++i)
            if (find(firstOrder+i)) throw std::invalid_argument("Duplicate GRAN actor identity");
        auto loaded=state();
        group.append(loaded,x,y,descriptor,range);
        storage_.restore(loaded);
        for (size_t i=0;i<group.actorCount();++i) orders_[oldCount+i+1]=firstOrder+i;
    }

    // Read a member of the group just appended. The loader allocates visual
    // rows in file order, independently of the actor-to-visual permutation.
    [[nodiscard]] ActiveMonster loadedGranActor(const GranGroup& group, uint64_t firstOrder, size_t index) const {
        if (index >= group.actorCount() || group.actorCount() > count())
            throw std::out_of_range("invalid GRAN actor index");
        const auto order = firstOrder + index;
        const auto& row = actor(order);
        const auto& position = visual(order);
        const size_t visualBase = state().visualCount - group.actorCount();
        const size_t entry = row[1] - visualBase;
        ActiveMonster monster;
        monster.actorOrder = order;
        monster.bossVisual = row[1];
        monster.animFrame = static_cast<uint8_t>(group.sprite(entry) - 1);
        monster.bossVisualOrder = firstOrder + entry;
        monster.kind = row[0];
        monster.behavior = row[21];
        monster.stateTimer = row[2];
        monster.animationSetLeft = row[3];
        monster.animationSetRight = row[4];
        setMonsterAnimation(monster, activeAnimation(order));
        monster.animationBackup = animationBackup(order);

        // 1000:625C..62B6 reads signed velocity words but only the low
        // carry bytes. The visual holds Y before signed hotspot subtraction.
        monster.vx8 = static_cast<int16_t>(resources::recLe16(row, 6));
        monster.vy8 = static_cast<int16_t>(resources::recLe16(row, 8));
        monster.fracX = row[10];
        monster.fracY = row[12];
        monster.hotspotY = static_cast<int8_t>(row[20]);
        monster.x = static_cast<int16_t>(resources::recLe16(position, 0));
        monster.y = static_cast<int16_t>(resources::recLe16(position, 2) - monster.hotspotY);
        if (monster.kind == 0x1e) {
            monster.bossGroup = resources::recLe16(row, 18);
            monster.bossHpByte = row[36];
            monster.bossLives = row[2];
            monster.bossBoxW = row[14];
            monster.bossBoxH = row[15];
            monster.hp = monster.bossHpByte;
        } else {
            monster.bossGroup = row[37];
            monster.linkA = row[14];
            monster.linkB = row[15];
            monster.linkC = row[16];
            monster.hp = 255;
        }
        return monster;
    }

    [[nodiscard]] std::vector<detail::BossMotionLink> loadedGranLinks() const {
        const auto rows = granLinkRows();
        std::vector<detail::BossMotionLink> links;
        links.reserve(rows.size());
        for (const auto& row : rows) links.push_back(detail::BossMotionLink::fromPacked(row));
        return links;
    }

    void advanceGranLinks(std::span<detail::BossMotionLink> links) {
        const auto rows = granLinkRows();
        if (links.size() != rows.size()) throw std::invalid_argument("GRAN link count mismatch");

        using Position = detail::BossMotionLink::Position;
        const auto position = [this](uint8_t index) -> std::optional<Position> {
            // 1000:432A still reads retained physical rows after the last actor retires.
            const auto& row = state().visuals.at(index);
            return Position{static_cast<int16_t>(resources::recLe16(row, 0)),
                            static_cast<int16_t>(resources::recLe16(row, 2))};
        };
        for (size_t i = 0; i < links.size(); ++i) {
            auto& link = links[i];
            // Compaction rebases the indices, not the phase or the link serial.
            link.targetVisual = rows[i][0];
            link.selfVisual = rows[i][1];
            link.update(position);
            writeLinkMotion(i + 1, link.phase, link.outX, link.outY);
        }
    }

    void writeLinkMotion(size_t index, uint8_t phase, int16_t x, int16_t y) {
        auto& link = storage_.link(index);
        link[6] = phase;
        storeWord<11>(link, static_cast<uint16_t>(x));
        storeWord<13>(link, static_cast<uint16_t>(y));
    }

    bool retire(uint64_t order) {
        const size_t slot = find(order);
        if (slot == 0) return false;
        const size_t oldCount = count();
        storage_.retire(slot);
        for (size_t index = slot; index < oldCount; ++index) orders_[index] = orders_[index + 1];
        orders_[oldCount] = 0;
        return true;
    }

    ActorAnimation animationBackup(uint64_t order) const {
        const auto& raw = actor(order);
        return {raw[29], raw[30], raw[31], raw[32], raw[33], raw[34], static_cast<int8_t>(raw[35])};
    }

    ActorAnimation activeAnimation(uint64_t order) const {
        const auto& raw = actor(order);
        return {raw[22], raw[23], raw[24], raw[25], raw[26], raw[27], static_cast<int8_t>(raw[28])};
    }

    void disableAnimation(uint64_t order) {
        storage_.actor(require(order))[27] = 0;
    }

    void setActiveAnimation(uint64_t order, const ActorAnimation& animation) {
        auto& raw = storage_.actor(require(order));
        std::ranges::copy(animation.packed(), raw.begin() + 22);
    }

    void setAnimationBackup(uint64_t order, const ActorAnimation& animation) {
        auto& raw = storage_.actor(require(order));
        std::ranges::copy(animation.packed(), raw.begin() + 29);
    }

    void setTimer(uint64_t order, uint8_t timer) { storage_.actor(require(order))[2] = timer; }

    void writeBombMotion(uint64_t order, const Bomb& bomb) {
        auto& raw = storage_.actor(require(order));
        auto& row = storage_.visual(raw[1]);
        storePosition(row, bomb.pixelX, bomb.pixelY);
        storeMotion(raw, bomb.vx8, bomb.vy8, bomb.fracX, bomb.fracY);
    }

    void enterBombFade(uint64_t order, const TransientActor& fade, const Descriptor& descriptor) {
        auto& raw = storage_.actor(require(order));
        // 1000:7604..766A changes dispatch/visual state before particle creation.
        raw[0] = 0; raw[2] = fade.timer; raw[21] = 5;
        std::fill(raw.begin() + 6, raw.begin() + 10, uint8_t{0});
        setSpriteDescriptor(order, descriptor);
        setActiveAnimation(order, fade.animation);
    }

    void setSpriteDescriptor(uint64_t order, const Descriptor& descriptor) {
        auto& raw = storage_.actor(require(order));
        auto& row = storage_.visual(raw[1]);
        std::ranges::copy(descriptor, row.begin() + 4);
        raw[20] = static_cast<uint8_t>(16 - descriptor[1]);
    }

    void initializeSpawnedMonster(uint64_t order, const ActiveMonster& monster, uint8_t source) {
        auto& raw = storage_.actor(require(order));
        raw[3] = monster.animationSetLeft;
        raw[4] = monster.animationSetRight;
        storeWord<14>(raw, monster.ai0);
        storeWord<16>(raw, monster.ai1);
        storeWord<18>(raw, monster.ai2);
        setActiveAnimation(order, monsterAnimation(monster));
        // 1000:7B43..7C36 leaves opaque byte5 and animation backup29..35 intact.
        raw[36] = static_cast<uint8_t>(monster.hp - 1);
        raw[37] = source;
    }

    void writeMonsterAnimation(uint64_t order, const ActiveMonster& monster, bool advanced,
                               const Descriptor& descriptor) {
        setActiveAnimation(order, monsterAnimation(monster));
        if (advanced) storePixelOffset(storage_.visual(actor(order)[1]), descriptor);
    }

    void writeMonsterMotion(uint64_t order, const ActiveMonster& monster) {
        auto& raw = storage_.actor(require(order));
        auto& row = storage_.visual(raw[1]);
        storeMotion(raw, monster.vx8, monster.vy8, monster.fracX, monster.fracY);
        storePosition(row, monster.x, monster.y + monster.hotspotY);
    }

    void applyMonsterImpact(uint64_t order, const Descriptor& descriptor) {
        setSpriteDescriptor(order, descriptor);
        auto& raw = storage_.actor(require(order));
        raw[25] = static_cast<uint8_t>(raw[26] - 4);
    }

    void writeBossDamage(uint64_t order,uint8_t health,uint8_t lives,const Descriptor& descriptor) {
        auto& raw=storage_.actor(require(order));
        raw[36]=health;raw[2]=lives;
        setSpriteDescriptor(order,descriptor);
    }

    void enterBossDebris(uint64_t order,uint8_t timer) {
        auto& raw=storage_.actor(require(order));
        raw[0]=14;raw[2]=timer;raw[21]=2;raw[27]=0;
    }

    void enterMonsterCorpse(uint64_t order) {
        auto& raw = storage_.actor(require(order));
        // 1000:74BB..7517 preserves stored HP, source, backup and opaque bytes.
        raw[0] = 12;
        raw[2] = kInitialCorpseTimer;
        raw[21] = 2;
        raw[27] = 0;
    }

    bool applyMonsterDamage(uint64_t order, int8_t delta) {
        auto& raw = storage_.actor(require(order));
        const int health = static_cast<int>(raw[36]) + delta;
        if (health < 0) {
            enterMonsterCorpse(order);
            return true;
        }
        raw[36] = static_cast<uint8_t>(health);
        return false;
    }

    void writeCorpse(uint64_t order, const ActiveMonster& corpse, uint8_t timer,
                     bool animationAdvanced, const Descriptor& descriptor) {
        auto& raw = storage_.actor(require(order));
        auto& row = storage_.visual(raw[1]);
        raw[0] = corpse.kind;
        raw[2] = timer;
        storeMotion(raw, corpse.vx8, corpse.vy8, corpse.fracX, corpse.fracY);
        raw[20] = static_cast<uint8_t>(corpse.hotspotY);
        raw[21] = corpse.behavior;
        setActiveAnimation(order, monsterAnimation(corpse));
        storePosition(row, corpse.x, corpse.y + corpse.hotspotY);
        if (animationAdvanced) storePixelOffset(row, descriptor);
    }

    void convertCorpse(uint64_t order, const CorpseRewardConversion& conversion, const Descriptor& descriptor) {
        auto& raw = storage_.actor(require(order));
        setSpriteDescriptor(order, descriptor);
        // 1000:766d..76f4 preserves coordinates, fractions, backup and opaque bytes.
        if (const auto* reward = std::get_if<BonusDrop>(&conversion)) {
            raw[0] = static_cast<uint8_t>(reward->type) + 0x13;
            raw[2] = reward->timer;
            storeWord<8>(raw, static_cast<uint16_t>(reward->vy8));
            raw[27] = 0;
        } else {
            const auto& fade = std::get<TransientActor>(conversion);
            raw[0] = fade.kind;
            raw[2] = fade.timer;
            std::fill(raw.begin() + 6, raw.begin() + 10, uint8_t{0});
            raw[21] = 5;
            setActiveAnimation(order, fade.animation);
        }
    }

    void writeReward(uint64_t order, const BonusDrop& drop, bool animationAdvanced,
                     const Descriptor& descriptor) {
        auto& raw = storage_.actor(require(order));
        auto& row = storage_.visual(raw[1]);
        raw[0] = static_cast<uint8_t>(static_cast<uint8_t>(drop.type) + 0x13);
        raw[2] = drop.timer;
        storeMotion(raw, drop.vx8, drop.vy8, drop.fracX, drop.fracY);
        raw[20] = drop.hotspotY;
        raw[21] = 2;
        setActiveAnimation(order, drop.animation);
        storePosition(row, static_cast<int16_t>(drop.x), static_cast<int16_t>(drop.y));
        if (animationAdvanced) storePixelOffset(row, descriptor);
    }

    void writeTransient(uint64_t order, const TransientActor& actor, bool animationAdvanced,
                        const Descriptor& descriptor) {
        auto& raw = storage_.actor(require(order));
        auto& row = storage_.visual(raw[1]);
        raw[0] = actor.kind;
        raw[2] = actor.timer;
        storeMotion(raw, actor.vx8, actor.vy8, actor.fracX, actor.fracY);
        raw[20] = actor.hotspotY;
        raw[21] = 5;
        std::ranges::copy(actor.animation.packed(), raw.begin() + 22);
        storePosition(row, actor.x, actor.y);
        if (animationAdvanced) storePixelOffset(row, descriptor);
    }

    void writeMarker(uint64_t order, const LaunchPadMarker& marker, bool animationAdvanced,
                     const Descriptor& descriptor) {
        auto& raw = storage_.actor(require(order));
        auto& row = storage_.visual(raw[1]);
        raw[0] = marker.kind;
        raw[2] = marker.timer;
        storeMotion(raw, marker.velocityX8, marker.velocityY8, marker.fracX, marker.fracY);
        raw[21] = marker.mode;
        setActiveAnimation(order, marker.animation);
        storePosition(row, marker.x, marker.y);
        if (animationAdvanced) storePixelOffset(row, descriptor);
    }

    void beginLevelIntro() {
        storage_.beginLevelIntro();
        orders_.fill(0);
    }

    void resetForLevel(const Descriptor& playerDescriptor) {
        storage_.resetForLevel(playerDescriptor);
        orders_.fill(0);
    }

    // Fixture restoration is deliberately explicit; normal play never rebuilds
    // physical storage from the typed actor vectors.
    void restoreForFixture(const State& state, const std::array<uint64_t, ActorStorage::capacity + 1>& orders) {
        if (state.count > ActorStorage::capacity) throw std::invalid_argument("invalid fixture actor count");
        for (size_t slot = 1; slot <= state.count; ++slot) {
            if (orders[slot] == 0) throw std::invalid_argument("missing fixture actor identity");
            for (size_t previous = 1; previous < slot; ++previous) {
                if (orders[previous] == orders[slot]) throw std::invalid_argument("duplicate fixture actor identity");
            }
        }
        for (size_t slot = state.count + 1; slot < orders.size(); ++slot) {
            if (orders[slot] != 0) throw std::invalid_argument("inactive fixture actor identity");
        }
        if (orders[0] != 0) throw std::invalid_argument("player2 fixture identity");
        storage_.restore(state);
        orders_ = orders;
    }

private:
    [[nodiscard]] std::span<const ActorStorage::Link> granLinkRows() const {
        // DS:79EA row zero aliases globals. Serials include any previously loaded group.
        const auto& table = state().links;
        return std::span{table}.subspan(1, table[0][15]);
    }

    template<size_t Offset, size_t Size>
    static constexpr void storeWord(std::array<uint8_t, Size>& bytes, uint16_t value) noexcept {
        static_assert(Offset < Size && Size - Offset >= 2);
        bytes[Offset] = static_cast<uint8_t>(value);
        bytes[Offset + 1] = static_cast<uint8_t>(value >> 8);
    }

    static constexpr void storeMotion(ActorStorage::Actor& raw, int16_t vx, int16_t vy,
                                      uint8_t fracX, uint8_t fracY) noexcept {
        storeWord<6>(raw, static_cast<uint16_t>(vx));
        storeWord<8>(raw, static_cast<uint16_t>(vy));
        // The carries are bytes, but both high bytes are cleared on writeback.
        storeWord<10>(raw, fracX);
        storeWord<12>(raw, fracY);
    }

    static constexpr void storePosition(ActorStorage::Visual& row, int x, int y) noexcept {
        storeWord<0>(row, static_cast<uint16_t>(x));
        storeWord<2>(row, static_cast<uint16_t>(y));
    }

    // 1000:6156 advances the pixel offset without installing new dimensions.
    static constexpr void storePixelOffset(ActorStorage::Visual& row, const Descriptor& descriptor) noexcept {
        row[6] = descriptor[2];
        row[7] = descriptor[3];
    }

    ActorStorage::Visual& playerVisual(size_t index) {
        if (index >= 2) throw std::out_of_range("invalid player visual index");
        return storage_.visual(index);
    }

    size_t require(uint64_t order) const {
        const size_t slot = find(order);
        if (slot == 0) throw std::out_of_range("unbound production actor");
        return slot;
    }

    ActorStorage storage_;
    std::array<uint64_t, ActorStorage::capacity + 1> orders_{};
};

} // namespace lezac::gameplay
