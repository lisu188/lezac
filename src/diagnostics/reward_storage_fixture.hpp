#pragma once

#include "diagnostics/transient_storage_fixture.hpp"

#include <algorithm>
#include <span>

namespace lezac::diagnostics::reward_storage {

using transient_storage::byte;
using transient_storage::word;
using transient_storage::finish;
using transient_storage::signedWord;

struct Header {
    uint32_t operations;
    std::array<uint8_t, 60 * 33> tiles{};
    std::array<uint16_t, 60 * 33> words{};
    std::array<gameplay::ActorSlots::Descriptor, 92> descriptors{};

    explicit Header(std::istream& input, const char* expectedMagic = "LZRW0001")
        : operations(transient_storage::readOperations(input, expectedMagic, "reward", "invalid reward operation count")) {
        transient_storage::reader(input).fields(tiles, words, descriptors);
    }

    gameplay::ActorSlots::Descriptor descriptor(uint16_t sprite) const {
        if (!sprite || sprite >= descriptors.size()) throw std::runtime_error("reward sprite outside descriptor bank");
        return descriptors[sprite];
    }
};

// Corpse and fatal-entry requests append fields before validating this prefix.
struct PlayerSeed {
    gameplay::ActorSlots::State storage;
    uint32_t rng;
    std::array<uint8_t, 2> pending{}, hits{}, alive{};

protected:
    explicit PlayerSeed(std::istream& input) : storage(transient_storage::readSeed(input)) {
        transient_storage::reader(input).fields(rng, pending, hits, alive);
    }

    bool validTable() const {
        return storage.visualCount == storage.count + 2 && !storage.links[0][15] && storage.actors[0][1] == 1;
    }

    bool validGates(uint8_t maxAlive) const {
        return std::ranges::max(pending) <= 7 && std::ranges::max(alive) <= maxAlive;
    }

    void validateActors(const std::string& kind, auto accepts) const {
        std::array<bool, gameplay::ActorStorage::capacity + 3> seen{};
        for (size_t slot = 1; slot <= storage.count; ++slot) {
            const auto& raw = storage.actors[slot];
            const auto visual = raw[1];
            if (!accepts(slot, raw) || visual < 2 || visual >= storage.visualCount || seen[visual])
                throw std::runtime_error("unsupported " + kind + " fixture actor");
            seen[visual] = true;
            for (const size_t at : {22u, 29u}) {
                const auto frames = std::span{raw}.subspan(at, 3);
                if (!std::ranges::all_of(frames, [](uint8_t sprite) { return sprite > 0 && sprite < 92; }) ||
                    raw[at + 5] > 3 || (raw[at + 6] != 1 && raw[at + 6] != 255))
                    throw std::runtime_error("unsupported " + kind + " fixture animation");
            }
        }
    }
};

struct Seed : PlayerSeed {
    explicit Seed(std::istream& input) : PlayerSeed(input) {
        if (!validTable()) throw std::runtime_error("unsupported reward fixture table shape");
        if (!validGates(1)) throw std::runtime_error("invalid reward player gates");
        validateActors("reward", [](size_t, const auto& raw) {
            return raw[0] >= 0x13 && raw[0] <= 0x19 && raw[21] == 2;
        });
    }
};

inline gameplay::BonusDrop decode(const gameplay::ActorSlots& slots, uint64_t order) {
    gameplay::BonusDrop drop;
    const auto& raw = transient_storage::decodeMotion(slots, order, drop);
    drop.type = static_cast<gameplay::BonusType>(raw[0] - 0x13);
    drop.timer = raw[2]; drop.hotspotY = raw[20];
    drop.animation = slots.activeAnimation(order);
    return drop;
}

inline void writeHeader(std::ostream& output, uint32_t operations) {
    output.write("LZRO0001", 8);
    transient_storage::write(output, operations, 4);
}

inline void writeState(std::ostream& output, const gameplay::ActorSlots::State& state, uint32_t rng,
        const std::array<uint8_t, 2>& pending, const std::array<uint8_t, 2>& hits, const std::array<uint8_t, 2>& alive) {
    transient_storage::writeState(output, state);
    transient_storage::write(output, rng, 4);
    for (const auto& values : {pending, hits, alive}) for (const auto value : values) output.put(static_cast<char>(value));
}

} // namespace lezac::diagnostics::reward_storage
