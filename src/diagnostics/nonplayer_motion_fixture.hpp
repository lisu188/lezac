#pragma once

#include "core/actor_motion_prefix.hpp"
#include "diagnostics/fixture_reader.hpp"
#include "diagnostics/level1_trace.hpp"

#include <iterator>

namespace lezac::diagnostics {

struct NonplayerMotionRow {
    uint32_t originalCase=0;
    uint8_t domain=0;
    core::ActorMotionPrefixInput input;
    std::array<uint8_t,512> animationBytes{};
    core::ActorMotionPrefixResult expected;
};

inline std::vector<NonplayerMotionRow> readNonplayerMotionFixture(const std::filesystem::path& path) {
    if (std::filesystem::file_size(path)!=4296170) throw std::runtime_error("Nonplayer motion fixture size differs");
    std::ifstream stream(path,std::ios::binary);
    if (!stream.good()) throw std::runtime_error("Missing nonplayer motion fixture");
    const std::vector<uint8_t> bytes{std::istreambuf_iterator<char>(stream),std::istreambuf_iterator<char>()};
    if (bytes.size()!=4296170 || level1::fingerprint(bytes)!="ffca38be79cab355")
        throw std::runtime_error("Nonplayer motion fixture fingerprint differs");
    auto payload = fixtureStream(bytes);
    const FixtureReader reader{payload, "Truncated nonplayer motion fixture"};
    const MotionHeader header(reader, "LZNPM001", "Nonplayer motion magic differs");
    if (header.count != 6569 || level1::hexBytes(header.parent) !=
            "07f6cc24b0e2460b23908306d34445cd1b4a5e0014253dc394ca2b3b945756b8")
        throw std::runtime_error("Nonplayer motion parent/domain differs");
    std::vector<NonplayerMotionRow> rows(header.count);
    std::array<unsigned,3> domains{},outcomes{};
    for (size_t i = 0; i < rows.size(); ++i) {
        auto& row = rows[i];
        reader.fields(row.originalCase, row.domain);
        if (row.originalCase >= 78927 || (i && row.originalCase <= rows[i - 1].originalCase) ||
            (row.domain != 0 && row.domain != 4 && row.domain != 5))
            throw std::runtime_error("Nonplayer motion row/domain differs");
        ++domains[row.domain==0 ? 0u : row.domain==4 ? 1u : 2u];
        auto& input = row.input;
        reader.fields(input.actor, input.originalX, input.x, input.y, input.dx, input.dy, input.vx8, input.vy8,
                      input.edges, input.tiles, input.shared, input.tick, input.randomSeed, input.facingRequest, row.animationBytes);
        auto& expected = row.expected;
        uint8_t outcome;
        reader.fields(expected.actor, expected.x, expected.y, expected.vx8, expected.vy8, expected.shared,
                      expected.randomSeed, expected.facingRequest, outcome, expected.stopIp);
        expected.outcome = static_cast<core::ActorMotionPrefixOutcome>(outcome);
        expected.instructions = reader.get<uint32_t>();
        if (outcome>2 || expected.instructions==0 || expected.instructions>=65536 ||
                (outcome==0 && expected.stopIp!=0x732c) || (outcome==2 && expected.stopIp!=0x70dc))
            throw std::runtime_error("Nonplayer motion outcome differs");
        ++outcomes[outcome];
    }
    if (!reader.atEnd() || domains!=std::array<unsigned,3>{6461,54,54} ||
            outcomes!=std::array<unsigned,3>{6539,0,30})
        throw std::runtime_error("Nonplayer motion fixture coverage differs");
    return rows;
}

} // namespace lezac::diagnostics
