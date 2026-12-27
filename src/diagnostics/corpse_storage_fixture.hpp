#pragma once

#include "diagnostics/reward_storage_fixture.hpp"
#include "sound/sound_engine.hpp"

namespace lezac::diagnostics::corpse_storage {

using reward_storage::byte;
using reward_storage::word;
using reward_storage::finish;
using reward_storage::signedWord;

struct Header : reward_storage::Header {
    explicit Header(std::istream& input) : reward_storage::Header(input, "LZRC0001") {}
};

struct SoundSeed : reward_storage::PlayerSeed {
    uint8_t roll, requestPriority;
    uint16_t requestCursor;
    sound::SoundLatch latch;

protected:
    SoundSeed(std::istream& input, const char* flagError) : PlayerSeed(input) {
        uint8_t active;
        transient_storage::reader(input).fields(roll, requestCursor, requestPriority,
                                                latch.currentSelector, latch.latchedOffset, active);
        if (active > 1) throw std::runtime_error(flagError);
        latch.active = active != 0;
    }

    static bool isEffect(const gameplay::ActorStorage::Actor& raw) {
        return raw[0] == 0x0b && raw[21] == 5;
    }
};

struct Seed : SoundSeed {
    explicit Seed(std::istream& input) : SoundSeed(input, "invalid corpse sound flag") {
        if (!storage.count || !validTable()) throw std::runtime_error("unsupported corpse fixture table shape");
        if (!validGates(0)) throw std::runtime_error("unsupported corpse player gates");
        size_t corpses = 0;
        validateActors("corpse", [&corpses](size_t, const auto& raw) {
            const bool corpse = raw[0] == 0x0c && raw[21] == 2;
            corpses += corpse;
            return corpse || isEffect(raw);
        });
        if (corpses != 1) throw std::runtime_error("corpse seed requires one corpse");
    }
};

inline gameplay::ActiveMonster decode(const gameplay::ActorSlots& slots, uint64_t order) {
    gameplay::ActiveMonster corpse;
    const auto& raw = transient_storage::decodeMotion(slots, order, corpse);
    corpse.kind = raw[0]; corpse.behavior = raw[21];
    corpse.hotspotY = static_cast<int8_t>(raw[20]);
    corpse.y = static_cast<int16_t>(corpse.y - corpse.hotspotY);
    corpse.stateTimer = 2 * raw[2];
    gameplay::setMonsterAnimation(corpse, slots.activeAnimation(order));
    corpse.animationBackup = slots.animationBackup(order);
    corpse.deathRewardPending = true;
    return corpse;
}

inline void writeHeader(std::ostream& output, uint32_t operations) {
    output.write("LZCO0001", 8);
    transient_storage::write(output, operations, 4);
}

inline void writeState(std::ostream& output, const gameplay::ActorSlots::State& state, uint32_t rng,
        const std::array<uint8_t, 2>& pending, const std::array<uint8_t, 2>& hits, const std::array<uint8_t, 2>& alive,
        uint8_t roll, const sound::SoundEngine& sound) {
    reward_storage::writeState(output, state, rng, pending, hits, alive);
    output.put(static_cast<char>(roll));
    transient_storage::write(output, sound.requestCursor(), 2);
    output.put(static_cast<char>(sound.requestSelector()));
    const auto latch = sound.latch();
    output.put(static_cast<char>(latch.currentSelector));
    transient_storage::write(output, latch.latchedOffset, 2);
    output.put(static_cast<char>(latch.active));
}

} // namespace lezac::diagnostics::corpse_storage
