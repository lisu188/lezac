#pragma once

#include <cstdint>

namespace lezac::core {

struct ActorSteeringVector8 {
    int16_t vx8=0,vy8=0;
    bool operator==(const ActorSteeringVector8&) const = default;
};

struct ActorSteeringExecution {
    ActorSteeringVector8 velocity;
    uint64_t instructions;
    bool runtimeError;
};

// 710D through the return to 714F, excluding the final jump to terrain.
// Both destination words are caller-owned, including on an RTL fault.
[[nodiscard]] ActorSteeringExecution executeActorSteering(
    int16_t dx, int16_t dy, uint16_t speed, ActorSteeringVector8 initial);

// Signed component words and unsigned speed have the original helper's types.
ActorSteeringVector8 actorSteeringVector8(int16_t dx,int16_t dy,uint16_t speed);

} // namespace lezac::core
