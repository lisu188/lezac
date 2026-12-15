#include "core/actor_steering_vector.hpp"
#include "diagnostics/actor_steering_fixture.hpp"

#include <iostream>
#include <vector>

namespace {
void require(bool yes,const char* message) { if (!yes) throw std::runtime_error(message); }

// Controlled full 710D..714F calls. A 19-bit stop threshold changes both
// components in the first case, X in the second and only work in the third.
void checkConvergence() {
    const auto check = [](int16_t dx, int16_t dy, lezac::core::ActorSteeringVector8 expected, uint64_t work) {
        const auto actual = lezac::core::executeActorSteering(dx, dy, 494);
        require(actual.velocity == expected, "Original Newton steering velocity differs");
        require(actual.instructions == work, "Original Newton convergence work differs");
    };
    check(84, 35, {456, 190}, 4714);
    check(23, 0, {494, 0}, 4499);
    check(5, 3, {423, 254}, 4729);
}

void unit() {
    using lezac::core::actorSteeringVector8;using lezac::core::ActorSteeringVector8;
    require(actorSteeringVector8(0,0,65535)==ActorSteeringVector8{0,0},"Zero vector differs");
    require(actorSteeringVector8(1,0,32768)==ActorSteeringVector8{-32768,0},"Unsigned speed/low word differs");
    require(actorSteeringVector8(1,0,65535)==ActorSteeringVector8{-1,0},"Full unsigned speed differs");
    require(actorSteeringVector8(40,20,494)==ActorSteeringVector8{441,220},"Captured diagonal differs");
    require(actorSteeringVector8(-257,0,494)==ActorSteeringVector8{-493,0},"Original Real48 rounding differs");
    require(lezac::core::executeActorSteering(-257, 0, 494).instructions == 4363, "Short multiply work differs");
    require(lezac::core::executeActorSteering(40, 20, 494).instructions == 4687, "Diagonal work differs");
    require(lezac::core::executeActorSteering(0, 0, 0).instructions == 170, "Zero vector work differs");
    std::cout << "actor_steering_vector_unit=ok original_examples=5 newton_controls=3\n";
}
void replay(const char* path) {
    const auto rows = lezac::diagnostics::readActorSteeringFixture(path);
    unsigned callers = 0, admitted = 0;
    uint64_t instructions = 0, callerWork = 0;
    std::vector<uint8_t> endpoints;
    const auto append = [&](uint64_t value, unsigned bytes) {
        for (unsigned i = 0; i < bytes; ++i) endpoints.push_back(static_cast<uint8_t>(value >> (i * 8)));
    };
    for (const auto& row : rows) {
        const auto execution = lezac::core::executeActorSteering(row.dx, row.dy, row.speed);
        const auto result = execution.velocity;
        if (result.vx8 != row.vx8 || result.vy8 != row.vy8) {
            std::cerr << "case=" << row.originalCase << " input=" << row.dx << ',' << row.dy << ',' << row.speed
                      << " actual=" << result.vx8 << ',' << result.vy8 << " original=" << row.vx8 << ',' << row.vy8 << '\n';
            throw std::runtime_error("Typed steering differs from original writes");
        }
        require(lezac::core::actorSteeringVector8(row.dx, row.dy, row.speed) == result,
                "Steering vector wrapper differs");
        callers += row.domain;
        admitted += row.legacyHomingAdmitted;
        instructions += execution.instructions;
        if (row.domain) callerWork += execution.instructions;
        // Match the caller-adjusted stream derived by export_actor_steering_vectors.py.
        append(row.originalCase, 4);
        append(static_cast<uint16_t>(result.vx8), 2);
        append(static_cast<uint16_t>(result.vy8), 2);
        append(execution.instructions, 4);
    }
    require(rows.size() == 2136 && callers == 64 && admitted == 2097, "Typed steering corpus differs");
    require(instructions == 9086116 && callerWork == 231200 &&
            lezac::diagnostics::level1::fingerprint(endpoints) == "b5a11d1292d205d6",
            "Original per-case steering work differs");
    std::cout << "actor_steering_vector_original=ok cases=2136 original_live_caller_rows=64 legacy_app_homing_cases=2097"
              << " legacy_app_gate_excluded=39 native_callsite=1 instructions=" << instructions
              << " caller_work=" << callerWork << " original_expected_writes=1 full_frame_claim=0\n";
}
}
int main(int argc,char** argv) {
    try {
        checkConvergence();
        if (argc==1) unit();else { require(argc==2,"Steering vector arguments differ");replay(argv[1]); }
        return 0;
    } catch (const std::exception& error) { std::cerr << "actor_steering_vector=failed " << error.what() << '\n';return 1; }
}
