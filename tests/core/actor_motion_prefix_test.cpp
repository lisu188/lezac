#include "core/actor_motion_prefix.hpp"
#include "actor_motion_prefix_reference.hpp"
#include "diagnostics/nonplayer_motion_fixture.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace {
using lezac::core::test::interpretActorMotionPrefix;
void require(bool yes,const char* message) { if (!yes) throw std::runtime_error(message); }
void checkFlyerBoundaries() {
    using namespace lezac::core;
    ActorMotionPrefixInput input;
    input.actor[21] = 4;
    input.actor[14] = 7;
    input.tick = 6;
    input.vx8 = -257;
    input.facingRequest = 0xff;
    input.shared = {0x1234, 0x5678, 0x9abc};
    const std::array<uint8_t, 512> animation{};
    const auto compare = [&] {
        const auto expected = interpretActorMotionPrefix(input, animation);
        const auto actual = actorMotionPrefix(input, animation);
        require(actual == expected, "Native behavior-4 boundary differs from the instruction path");
    };

    // Exhaust both tile bytes, including short-circuit order. A support tile
    // and a platform can have the same generic bottom edge but different motion.
    input.edges[1] = 1;
    for (unsigned pair = 0; pair <= 0xffff; ++pair) {
        input.tiles[1] = static_cast<uint8_t>(pair >> 8);
        input.tiles[2] = static_cast<uint8_t>(pair);
        input.edges[0] = 0;
        input.vy8 = 257;
        compare();
        input.edges[0] = 1;
        input.vy8 = -32768;
        compare();
    }

    // Exercise signed distance wrap, threshold equality, high-word speed
    // and the zero-span RNG path with both destination words already live.
    input.tiles[1] = 1;
    input.edges[0] = 0;
    input.vy8 = 33;
    input.tick = 0;
    input.randomSeed = 0x89abcdef;
    constexpr int16_t deltas[]{-32768, -257, -1, 0, 1, 32767};
    constexpr uint16_t speeds[]{0, 1, 494, 32768, 65535};
    constexpr uint16_t thresholds[]{0, 1, 257, 32767, 65535};
    for (const auto speed : speeds) {
        input.actor[16] = static_cast<uint8_t>(speed);
        input.actor[17] = static_cast<uint8_t>(speed >> 8);
        for (const auto threshold : thresholds) {
            input.actor[18] = static_cast<uint8_t>(threshold);
            input.actor[19] = static_cast<uint8_t>(threshold >> 8);
            for (const auto dx : deltas) {
                for (const auto dy : deltas) {
                    input.dx = dx;
                    input.dy = dy;
                    compare();
                }
            }
        }
    }
}

std::vector<uint8_t> checkGroundBoundaries() {
    using namespace lezac::core;
    std::array<uint8_t, 512> animation{};
    for (size_t i = 0; i < animation.size(); ++i)
        animation[i] = static_cast<uint8_t>(i * 29 + 3);
    const auto compare = [&](const ActorMotionPrefixInput& input) {
        const auto actual = actorMotionPrefix(input, animation);
        require(actual == interpretActorMotionPrefix(input, animation),
                "Native ground motion differs from the instruction reference");
        return actual;
    };

    ActorMotionPrefixInput timed;
    timed.actor[21] = 2;
    timed.y = 83;
    timed.facingRequest = 0xff;
    ActorMotionPrefixInput walker;
    walker.actor[21] = 3;
    walker.actor[4] = 255;
    walker.actor[22] = walker.actor[23] = 6;
    walker.actor[24] = 7;
    walker.originalX = 80;
    walker.x = 87;
    walker.y = 80;
    walker.edges[1] = 1;
    walker.tiles.fill(1);
    for (unsigned word = 0; word <= 0xffff; ++word) {
        timed.vx8 = timed.vy8 = static_cast<int16_t>(word);
        timed.edges[1] = 0;
        compare(timed);
        timed.edges[1] = 255;
        compare(timed);

        // Independent sweeps: every velocity, every unsigned speed, and
        // every pair of outer tile bytes in both directions.
        auto sweep = walker;
        sweep.actor[14] = 214;
        sweep.vx8 = static_cast<int16_t>(word);
        compare(sweep);
        sweep.actor[14] = static_cast<uint8_t>(word);
        sweep.actor[15] = static_cast<uint8_t>(word >> 8);
        sweep.vx8 = -32768;
        compare(sweep);
        sweep = walker;
        sweep.actor[14] = 214;
        sweep.tiles.front() = static_cast<uint8_t>(word);
        sweep.tiles.back() = static_cast<uint8_t>(word >> 8);
        sweep.vx8 = -214;
        compare(sweep);
        sweep.vx8 = 214;
        compare(sweep);
    }

    // Same 1,050 distinct-X probes as tools/audit_walker_ledges.py. Pack
    // endpoints explicitly: X, VX, animation triple, request and work.
    std::vector<uint8_t> endpoints;
    const auto append = [&](uint64_t value, unsigned bytes) {
        for (unsigned i = 0; i < bytes; ++i) endpoints.push_back(static_cast<uint8_t>(value >> (i * 8)));
    };
    constexpr std::array<uint8_t, 5> tiles{0, 1, 0x4d, 0x52, 0x53};
    for (const int vx : {-32768, -214, -1, 0, 1, 214, 32767}) {
        walker.vx8 = static_cast<int16_t>(vx);
        for (const int speed : {0, 1, 214, 32767, 32768, 65535}) {
            walker.actor[14] = static_cast<uint8_t>(speed);
            walker.actor[15] = static_cast<uint8_t>(speed >> 8);
            for (const auto left : tiles) {
                walker.tiles.front() = left;
                for (const auto right : tiles) {
                    walker.tiles.back() = right;
                    const auto result = compare(walker);
                    append(static_cast<uint16_t>(result.x), 2);
                    append(static_cast<uint16_t>(result.vx8), 2);
                    for (size_t i = 22; i <= 24; ++i) endpoints.push_back(result.actor[i]);
                    endpoints.push_back(result.facingRequest);
                    append(result.instructions, 4);
                }
            }
        }
    }
    require(endpoints.size() == 12600 && lezac::diagnostics::level1::fingerprint(endpoints) == "12a7418622718afd",
            "Original walker ledge endpoints differ");
    return endpoints;
}

// Ordered like tools/audit_actor_gravity.py: every signed word with and
// without floor contact. Y and the incoming request vary with the word.
std::vector<uint8_t> checkGravity() {
    using namespace lezac::core;
    std::vector<uint8_t> endpoints;
    endpoints.reserve(2228224);
    const auto appendWord = [&](int value) {
        endpoints.push_back(static_cast<uint8_t>(value));
        endpoints.push_back(static_cast<uint8_t>(static_cast<uint16_t>(value) >> 8));
    };
    constexpr std::array<uint8_t, 4> requests{0, 1, 0xa5, 0xff};
    const auto sweep = [](auto&& sample) {
        for (const bool bottom : {false, true}) {
            for (unsigned word = 0; word <= 0xffff; ++word) {
                sample(bottom, word, static_cast<int16_t>(word * 73 + 83), static_cast<int16_t>(word));
            }
        }
    };
    for (const auto actor : {GroundActor::Timed, GroundActor::Walker}) {
        sweep([&](bool bottom, unsigned word, int16_t y, int16_t vy8) {
            ActorMotionPrefixResult motion{.y = y, .vy8 = vy8, .facingRequest = requests[word % 4]};
            applyGroundGravity(motion, bottom, actor);
            appendWord(motion.y);
            appendWord(motion.vy8);
            endpoints.push_back(motion.facingRequest);
            require(motion.instructions <= 12, "Gravity work exceeds the original branch");
            endpoints.push_back(static_cast<uint8_t>(motion.instructions));
        });
    }
    sweep([&](bool bottom, unsigned, int16_t y, int16_t vy8) {
        const auto step = playerGravity(y, vy8, bottom);
        appendWord(step.y);
        appendWord(step.vy8);
        endpoints.push_back(step.rebound);
    });
    require(endpoints.size() == 2228224 && lezac::diagnostics::level1::fingerprint(endpoints) == "cf5bc8f58f0791ed",
            "Original gravity endpoints differ");
    return endpoints;
}

void unit() {
    using namespace lezac::core;
    ActorMotionPrefixInput input;input.actor[21]=2;input.vx8=-32768;input.edges[1]=1;
    input.originalX=input.x=80;input.y=83;std::array<uint8_t,512> animation{};
    const auto before=input;
    auto result=actorMotionPrefix(input,animation);
    require(input==before && result.outcome==ActorMotionPrefixOutcome::Terrain && result.stopIp==0x732c &&
        result.vx8==0 && result.vy8==0 && result.y==83,"Original friction minimum-word behavior differs");
    input.actor[21]=3;input.actor[4]=1;input.actor[14]=8;input.actor[15]=1;
    input.vx8=0;input.vy8=1;input.tiles.fill(1);animation[2]=55;animation[3]=57;
    result=actorMotionPrefix(input,animation);
    require(result.vx8==264 && result.vy8==0 && result.y==80 && result.facingRequest==1 &&
        result.actor[22]==55 && result.actor[23]==55 && result.actor[24]==57,
        "Original landing/seed/facing order differs");
    input.actor[21]=4;input.actor[14]=0;input.actor[15]=0;input.tick=48;
    result=actorMotionPrefix(input,animation);
    require(result.outcome==ActorMotionPrefixOutcome::DivideError && result.stopIp==0x70dc,
        "Original zero-period divide fault was hidden");
    checkFlyerBoundaries();
    checkGroundBoundaries();
    checkGravity();
    std::cout << "nonplayer_motion_unit=ok friction_min_word=1 landing_facing=1 precise_divide_fault=1 input_preserved=1 flyer_floor_pairs=65536 flyer_vectors=900"
              << " ground_sweeps=393216 original_ledge_cases=1050 gravity_endpoints=393216\n";
}
void original(const char* path) {
    using namespace lezac::core;
    const auto rows=lezac::diagnostics::readNonplayerMotionFixture(path);
    uint64_t instructions=0;unsigned faults=0;
    std::array<unsigned, 4> counts{};
    std::array<uint64_t, 4> work{};
    for (const auto& row : rows) {
        const auto actual=actorMotionPrefix(row.input,row.animationBytes);
        const auto behavior = row.input.actor[21];
        const auto group = behavior >= 2 && behavior <= 4 ? behavior - 2 : 3;
        ++counts[group];
        work[group] += actual.instructions;
        require(interpretActorMotionPrefix(row.input, row.animationBytes) == row.expected,
                "Instruction reference differs from original");
        if (actual!=row.expected) {
            std::cerr << "case=" << row.originalCase << " actual_xyv=" << actual.x << ',' << actual.y << ','
                << actual.vx8 << ',' << actual.vy8 << " original=" << row.expected.x << ',' << row.expected.y << ','
                << row.expected.vx8 << ',' << row.expected.vy8 << " instructions=" << actual.instructions << '/'
                << row.expected.instructions << " rng=" << actual.randomSeed << '/' << row.expected.randomSeed << '\n';
            throw std::runtime_error("Typed nonplayer motion differs from original prefix");
        }
        instructions+=actual.instructions;faults+=actual.outcome==ActorMotionPrefixOutcome::DivideError;
    }
    require(counts == std::array<unsigned, 4>{2085, 2570, 1660, 254} &&
            work == std::array<uint64_t, 4>{42803, 249382, 5826116, 2032},
            "Original motion prefix coverage differs");
    std::cout << "nonplayer_motion_original=ok cases=" << rows.size() << " continuous_actor_cases=54 real_caller_cases=54"
        << " divide_faults=" << faults << " instructions=" << instructions
        << " actual_7018_to_732C=1 owned_stack=1 terrain_executed=0 full_frame_claim=0 native_flyers=" << counts[2]
        << " flyer_instructions=" << work[2] << " native_timed=" << counts[0] << " native_walkers=" << counts[1]
        << " passthrough=" << counts[3] << '\n';
}
}
int main(int argc,char** argv) {
    try {
        if (argc==1) unit();
        else if (argc == 2 && std::string_view(argv[1]) == "--gravity")
            std::cout << lezac::diagnostics::level1::hexBytes(checkGravity()) << '\n';
        else if (argc == 2 && std::string_view(argv[1]) == "--walker-ledges")
            std::cout << lezac::diagnostics::level1::hexBytes(checkGroundBoundaries()) << '\n';
        else { require(argc==2,"Nonplayer motion arguments differ");original(argv[1]); }
        return 0;
    } catch (const std::exception& error) { std::cerr << "nonplayer_motion=failed " << error.what() << '\n';return 1; }
}
