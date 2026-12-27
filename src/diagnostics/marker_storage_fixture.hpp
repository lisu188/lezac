#pragma once

#include "diagnostics/transient_storage_fixture.hpp"

namespace lezac::diagnostics::marker_storage {

using transient_storage::byte;
using transient_storage::word;
using transient_storage::readSeed;
using transient_storage::writeState;
using transient_storage::finish;

struct Header : transient_storage::Header {
    explicit Header(std::istream& input) : transient_storage::Header(input, "LZMW0001", "marker") {}
};

inline void writeHeader(std::ostream& output, uint32_t operations) {
    output.write("LZMO0001", 8);
    transient_storage::write(output, operations, 4);
}

inline gameplay::LaunchPadMarker decode(const gameplay::ActorSlots& slots, uint64_t order) {
    const auto actor = transient_storage::decode(slots, order);
    if (actor.kind != gameplay::kLaunchPadMarkerKind) throw std::runtime_error("non-marker fixture actor");
    gameplay::LaunchPadMarker marker;
    marker.actorOrder = order;
    marker.x = actor.x; marker.y = actor.y;
    marker.velocityX8 = actor.vx8; marker.velocityY8 = actor.vy8;
    marker.fracX = actor.fracX; marker.fracY = actor.fracY;
    marker.kind = actor.kind; marker.timer = actor.timer;
    marker.animation = actor.animation; marker.frame = actor.animation.current;
    return marker;
}

struct Position {
    int16_t x, y;
    explicit Position(std::istream& input)
        : x(static_cast<int16_t>(word(input))), y(static_cast<int16_t>(word(input))) {}
};

} // namespace lezac::diagnostics::marker_storage
