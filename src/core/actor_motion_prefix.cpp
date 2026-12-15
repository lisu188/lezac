#include "core/actor_motion_prefix.hpp"
#include "core/actor_steering_vector.hpp"
#include "core/random.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdlib>

namespace lezac::core {

// 1000:5B86 is shared by the player and timed-object paths. Word ABS
// leaves -32768 negative, so it takes the stop branch too.
int16_t actorFloorFriction(int16_t velocity) {
    const auto magnitude = static_cast<int16_t>(std::abs(int{velocity}));
    if (magnitude < 43) return 0;
    return static_cast<int16_t>(velocity + (velocity < 0 ? 42 : -42));
}

namespace {

uint16_t actorParameter(const std::array<uint8_t, 38>& actor, std::size_t offset) {
    return static_cast<uint16_t>(actor[offset] | (uint16_t{actor[offset + 1]} << 8));
}

// Count the original instructions on each taken path. The counts are part
// of the prefix contract, not host CPU time or a replacement for IRQ delivery.
void applyFlyerFloor(const ActorMotionPrefixInput& input, ActorMotionPrefixResult& result) {
    auto& work = result.instructions;
    const auto solid = [&](uint8_t tile) {
        work += tile == 0 ? 2 : 4;
        return tile >= 1 && tile <= 0x4c;
    };
    // 7062..708E short-circuits the two center tiles. Platforms 4D..52
    // set the ordinary bottom edge but do not reflect a flyer.
    const bool floor = solid(input.tiles[1]) || solid(input.tiles[2]);
    work += (floor ? 2 : 1) + 4;  // Store flag, then test it twice.
    if (!floor) return;
    work += 4;  // Test ceiling and signed vertical velocity.
    if (input.edges[0]) {
        result.vy8 = 0;
        work += 2;
    } else if (result.vy8 > 0) {
        result.vy8 = static_cast<int16_t>(-result.vy8 / 2);
        work += 6;
    }
}

ActorMotionPrefixResult flyerMotion(const ActorMotionPrefixInput& input) {
    const auto period = actorParameter(input.actor, 14);
    const auto speed = actorParameter(input.actor, 16);
    const auto threshold = actorParameter(input.actor, 18);
    // 70B9..70D7 stores all three words before DIV, even on a fault.
    ActorMotionPrefixResult result{
        .actor = input.actor, .x = input.x, .y = input.y, .vx8 = input.vx8, .vy8 = input.vy8,
        .shared = {period, threshold, speed}, .randomSeed = input.randomSeed,
        .facingRequest = input.facingRequest, .stopIp = 0x732c, .instructions = 4,
    };
    applyFlyerFloor(input, result);
    result.instructions += 12;  // Three argument copies and the unsigned clock division.
    if (!period) {
        result.outcome = ActorMotionPrefixOutcome::DivideError;
        result.stopIp = 0x70dc;
        return result;
    }
    result.instructions += 3;
    if (input.tick % period == 0) {
        // 70EC..710B sign-extends the wrapped sum, but zero-extends the threshold.
        const auto distance = static_cast<int16_t>(std::abs(int{input.dx}) + std::abs(int{input.dy}));
        result.instructions += distance < 0 ? 19 : 22;
        if (distance < threshold) {
            const auto steering = executeActorSteering(input.dx, input.dy, speed);
            result.vx8 = steering.velocity.vx8;
            result.vy8 = steering.velocity.vy8;
            result.instructions += steering.instructions;
        } else {
            // 712B..714C draws X, then Y. A wrapped zero span still advances
            // the generator, but skips the three division-path instructions.
            const auto span = static_cast<uint16_t>(speed * 2u);
            TurboRandom random(input.randomSeed);
            result.vx8 = static_cast<int16_t>(random.range(0, span) - speed);
            result.vy8 = static_cast<int16_t>(random.range(0, span) - speed);
            result.randomSeed = random.seed();
            result.instructions += 2 * (span == 0 ? 35 : 38);
        }
    }
    ++result.instructions;  // 714F: jump to the common terrain pass.
    return result;
}

struct GravityStep {
    int y;
    int16_t vy8;
    bool landed;
    unsigned groundInstructions;  // Timed actor, before the extra walker facing write.
};

// 6743, 7028 and 717A add in a word before the signed terminal-speed test.
GravityStep gravityStep(int y, int16_t vy8, bool bottom) {
    if (!bottom || vy8 < 0) {
        const auto next = static_cast<int16_t>(vy8 + 0x40);
        const unsigned work = (bottom ? 4u : 2u) + (next > 0x7ff ? 5u : 4u);
        return {y, std::min<int16_t>(next, 0x7ff), false, work};
    }
    if (vy8 == 0) return {y, 0, false, 6};
    return {y & ~7, 0, true, 11};
}

void applyTimedMotion(ActorMotionPrefixResult& motion, bool bottom) {
    motion.instructions = 2;  // 7018: behavior 2.
    applyGroundGravity(motion, bottom, GroundActor::Timed);
    motion.instructions += 3;
    if (!bottom) return;
    motion.vx8 = actorFloorFriction(motion.vx8);
    // PUSH/CALL, 5B86 including the successful stack check, and RET 2.
    motion.instructions += motion.vx8 == 0 ? 27 : (motion.vx8 < 0 ? 29 : 28);
}

void setWalkerSpeed(ActorMotionPrefixResult& motion) {
    const auto speed = actorParameter(motion.actor, 14);
    auto& work = motion.instructions;
    work += 2;
    if (motion.vx8 == 0) {
        motion.vx8 = static_cast<int16_t>(speed);
        work += 3;
        return;
    }
    // 71B3..71F7 compares a sign-extended word magnitude with an unsigned
    // speed. At -32768 ABS is still negative, so IDIV returns +1, not -1.
    const auto magnitude = static_cast<int16_t>(std::abs(int{motion.vx8}));
    work += magnitude < 0 ? 13 : 15;
    if (magnitude == speed) return;
    const int direction = magnitude / motion.vx8;
    motion.vx8 = static_cast<int16_t>(direction * speed);
    motion.facingRequest = 1;
    work += 31;  // Includes the 16-instruction long multiply at 0920:092A.
}

void applyWalkerLedges(const ActorMotionPrefixInput& input, ActorMotionPrefixResult& motion) {
    auto& work = motion.instructions;
    const auto gap = [&](uint8_t tile) {
        // Outer supports include 4D..52, unlike the center test for flyers.
        work += tile == 0 ? 4 : (tile > 0x52 ? 6 : 7);
        return tile == 0 || tile > 0x52;
    };
    const bool left = gap(input.tiles.front());
    const bool right = gap(input.tiles.back());
    work += 6;
    if (left || right) {
        motion.facingRequest = 1;
        ++work;
    }
    if (left && right) return;
    // 724D restores the pre-snap coordinate even without a reversal.
    motion.x = input.originalX;
    const bool negative = motion.vx8 < 0;
    work += negative ? 7 : 6;
    if (negative ? left : right) {
        motion.vx8 = static_cast<int16_t>(-motion.vx8);
        work += 3;
    }
}

void applyWalkerFacing(ActorMotionPrefixResult& motion, std::span<const uint8_t, 512> animation) {
    auto& work = motion.instructions;
    work += motion.facingRequest ? 2 : 3;
    if (!motion.facingRequest) return;
    const bool negative = motion.vx8 < 0;
    work += negative ? 2 : 4;
    if (motion.vx8 == 0) return;
    // 728C/72E0 use the physical selector, including 0 and 255. The
    // visible latch and the animation delay are not part of this write.
    auto& actor = motion.actor;
    const auto index = 2u * actor[negative ? 3 : 4];
    actor[23] = animation[index];
    actor[24] = animation[index + 1];
    actor[22] = actor[23];
    work += negative ? 26 : 25;
}

void applyWalkerMotion(const ActorMotionPrefixInput& input, std::span<const uint8_t, 512> animation,
                       ActorMotionPrefixResult& motion) {
    const bool bottom = input.edges[1] != 0;
    const bool left = input.edges[2] != 0;
    motion.facingRequest = left || input.edges[3];
    motion.instructions = 7 + (left ? 2 : 4) + (motion.facingRequest ? 2 : 3);
    applyGroundGravity(motion, bottom, GroundActor::Walker);
    motion.instructions += bottom ? 2 : 3;
    if (bottom) {
        setWalkerSpeed(motion);
        applyWalkerLedges(input, motion);
    }
    applyWalkerFacing(motion, animation);
}

} // namespace

void applyGroundGravity(ActorMotionPrefixResult& motion, bool bottom, GroundActor actor) {
    const auto step = gravityStep(motion.y, motion.vy8, bottom);
    motion.y = static_cast<int16_t>(step.y);
    motion.vy8 = step.vy8;
    motion.instructions += step.groundInstructions;
    if (actor == GroundActor::Walker && step.landed) {
        motion.facingRequest = 1;
        ++motion.instructions;
    }
}

PlayerGravityStep playerGravity(int y, int16_t vy8, bool bottom) {
    const auto step = gravityStep(y, vy8, bottom);
    const bool rebound = step.landed && vy8 > 1600;
    return {step.y, rebound ? static_cast<int16_t>(-vy8 / 4) : step.vy8, rebound};
}

ActorMotionPrefixResult actorMotionPrefix(const ActorMotionPrefixInput& input,
        std::span<const uint8_t, 512> animationBytes) {
    const auto behavior = input.actor[21];
    if (behavior == 4) return flyerMotion(input);

    // Every other selector reaches 732C by way of the three dispatch tests.
    ActorMotionPrefixResult result{
        .actor = input.actor, .x = input.x, .y = input.y, .vx8 = input.vx8, .vy8 = input.vy8,
        .shared = input.shared, .randomSeed = input.randomSeed, .facingRequest = input.facingRequest,
        .stopIp = 0x732c, .instructions = 8,
    };
    if (behavior == 2) applyTimedMotion(result, input.edges[1] != 0);
    if (behavior == 3) applyWalkerMotion(input, animationBytes, result);
    return result;
}

} // namespace lezac::core
