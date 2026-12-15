#pragma once

#include "core/actor_motion_prefix.hpp"

namespace lezac::core::test {
ActorMotionPrefixResult interpretActorMotionPrefix(const ActorMotionPrefixInput& input,
    std::span<const uint8_t, 512> animationBytes);
} // namespace lezac::core::test
