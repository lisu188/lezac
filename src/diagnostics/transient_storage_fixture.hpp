#pragma once

#include "diagnostics/fixture_reader.hpp"
#include "gameplay/actor_slots.hpp"

#include <ostream>
#include <span>
#include <string>
#include <string_view>

namespace lezac::diagnostics::transient_storage {

inline FixtureReader reader(std::istream& input) {
    return {input, "truncated transient request"};
}

inline uint8_t byte(std::istream& input) { return reader(input).get<uint8_t>(); }
inline uint16_t word(std::istream& input) { return reader(input).get<uint16_t>(); }

inline uint32_t readOperations(std::istream& input, std::string_view expectedMagic, const char* kind,
                               const char* countError = "invalid operation count") {
    std::string magic(8, '\0');
    input.read(magic.data(), 8);
    if (magic != expectedMagic) throw std::runtime_error("invalid " + std::string(kind) + " request magic");
    const auto count = reader(input).get<uint32_t>();
    if (!count || count > 100000) throw std::runtime_error(countError);
    return count;
}

inline void write(std::ostream& output, uint32_t value, size_t size) {
    for (size_t index = 0; index < size; ++index) output.put(static_cast<char>(value >> (index * 8)));
}

template <typename Rows> void writeRows(std::ostream& output, const Rows& rows) {
    for (const auto& row : rows) for (const auto value : row) output.put(static_cast<char>(value));
}

struct Header {
    uint32_t operations;
    std::array<gameplay::ActorSlots::Descriptor, 92> descriptors{};

    explicit Header(std::istream& input) : Header(input, "LZTW0001", "transient") {}

    gameplay::ActorSlots::Descriptor descriptor(uint16_t sprite) const {
        if (sprite >= descriptors.size()) throw std::runtime_error(std::string(kind_) + " sprite outside descriptor bank");
        return descriptors[sprite];
    }

protected:
    Header(std::istream& input, std::string_view magic, const char* kind)
        : operations(readOperations(input, magic, kind)), kind_(kind) {
        reader(input).fields(descriptors);
    }

private:
    const char* kind_;
};

inline gameplay::ActorSlots::State readSeed(std::istream& input) {
    gameplay::ActorSlots::State state;
    reader(input).fields(state.actors, state.visuals, state.links, state.count, state.visualCount);
    if (byte(input) != state.links[0][15]) throw std::runtime_error("inconsistent link count");
    state.success = word(input);
    if (state.count > gameplay::ActorStorage::capacity) throw std::runtime_error("invalid actor count");
    return state;
}

inline void writeHeader(std::ostream& output, uint32_t operations) {
    output.write("LZTO0001", 8);
    write(output, operations, 4);
}

inline void writeState(std::ostream& output, const gameplay::ActorSlots::State& state) {
    writeRows(output, state.actors); writeRows(output, state.visuals); writeRows(output, state.links);
    write(output, state.count, 1); write(output, state.visualCount, 1);
    write(output, state.links[0][15], 1); write(output, state.success, 2);
}

inline int16_t signedWord(std::span<const uint8_t> row, size_t offset) {
    return static_cast<int16_t>(row[offset] | (uint16_t{row[offset + 1]} << 8));
}

inline const auto& decodeMotion(const gameplay::ActorSlots& slots, uint64_t order, auto& actor) {
    const auto& raw = slots.actor(order);
    const auto& row = slots.visual(order);
    actor.actorOrder = order;
    actor.x = signedWord(row, 0); actor.y = signedWord(row, 2);
    actor.vx8 = signedWord(raw, 6); actor.vy8 = signedWord(raw, 8);
    actor.fracX = raw[10]; actor.fracY = raw[12];
    return raw;
}

inline gameplay::TransientActor decode(const gameplay::ActorSlots& slots, uint64_t order) {
    gameplay::TransientActor actor;
    const auto& raw = decodeMotion(slots, order, actor);
    if (raw[21] != 5) throw std::runtime_error("non-transient fixture actor");
    actor.kind = raw[0]; actor.timer = raw[2]; actor.hotspotY = raw[20];
    actor.animation = slots.activeAnimation(order);
    actor.animationBackup = slots.animationBackup(order);
    return actor;
}

struct Constructor {
    gameplay::ActorSlots::Construction input{};
    gameplay::ActorAnimation animation;

    explicit Constructor(std::istream& stream) {
        std::array<uint16_t, 8> values{};
        std::array<uint8_t, 7> bytes{};
        reader(stream).fields(values, bytes);
        if (values[0] != 5 || values[5] != 0) throw std::runtime_error("unsupported fixture constructor");
        input = {static_cast<uint8_t>(values[2]), static_cast<uint8_t>(values[1]), 5, values[3],
            0, static_cast<int16_t>(values[4]), static_cast<int16_t>(values[7]), static_cast<int16_t>(values[6])};
        animation = {bytes[0], bytes[1], bytes[2], bytes[3], bytes[4], bytes[5], static_cast<int8_t>(bytes[6])};
    }
};

inline void finish(std::istream& input, std::ostream& output) {
    if (input.peek() != std::char_traits<char>::eof()) throw std::runtime_error("trailing transient request bytes");
    output.flush();
    if (!output) throw std::runtime_error("cannot write transient output");
}

} // namespace lezac::diagnostics::transient_storage
