#pragma once

#include "diagnostics/corpse_storage_fixture.hpp"
#include "gameplay/monster_spawners.hpp"

namespace lezac::diagnostics::fatal_entry {

using corpse_storage::byte;
using corpse_storage::word;
using corpse_storage::finish;
using corpse_storage::signedWord;

struct Header : reward_storage::Header {
    explicit Header(std::istream& input) : reward_storage::Header(input, "LZFE0001") {}
};

struct Seed : corpse_storage::SoundSeed {
    gameplay::MonsterSpawnerStorage::State spawners{};
    int8_t damage;

    Seed(std::istream& input, uint8_t target) : SoundSeed(input, "invalid fatal-entry sound flag") {
        transient_storage::reader(input).fields(spawners, damage);
        if (!target || target > storage.count || !validTable())
            throw std::runtime_error("unsupported fatal-entry fixture table shape");
        if (!validGates(0)) throw std::runtime_error("unsupported fatal-entry player gates");
        validateActors("fatal-entry", [target](size_t slot, const auto& raw) {
            if (slot != target) return isEffect(raw);
            return raw[0] >= 1 && raw[0] <= 8 && (raw[21] == 3 || raw[21] == 4) && raw[37] < 9;
        });
    }
};

inline gameplay::ActiveMonster decode(const gameplay::ActorSlots& slots, uint64_t order) {
    auto monster = corpse_storage::decode(slots, order);
    const auto& raw = slots.actor(order);
    const auto wordAt = [&](size_t at) { return static_cast<uint16_t>(raw[at] | (uint16_t(raw[at + 1]) << 8)); };
    monster.hp = raw[36] + 1;
    monster.ai0 = wordAt(14); monster.ai1 = wordAt(16); monster.ai2 = wordAt(18);
    monster.animationSetLeft = raw[3]; monster.animationSetRight = raw[4];
    monster.hasSpawner = raw[37] != 0;
    monster.spawnerIndex = monster.hasSpawner ? raw[37] - 1 : 0;
    monster.deathRewardPending = false;
    return monster;
}

inline void writeHeader(std::ostream& output, uint32_t operations) {
    output.write("LZFO0001", 8);
    transient_storage::write(output, operations, 4);
}

inline void writeState(std::ostream& output, const gameplay::ActorSlots::State& state, uint32_t rng,
        const std::array<uint8_t, 2>& pending, const std::array<uint8_t, 2>& hits, const std::array<uint8_t, 2>& alive,
        uint8_t roll, const sound::SoundEngine& sound, const gameplay::MonsterSpawnerStorage& spawners, int8_t damage) {
    corpse_storage::writeState(output, state, rng, pending, hits, alive, roll, sound);
    for (const auto& row : spawners.state())
        output.write(reinterpret_cast<const char*>(row.data()), row.size());
    output.put(static_cast<char>(damage));
}

} // namespace lezac::diagnostics::fatal_entry
