#pragma once

#include "diagnostics/fixture_reader.hpp"
#include "diagnostics/level1_trace.hpp"

#include <cstdlib>
#include <iterator>

namespace lezac::diagnostics {

struct ActorSteeringFixtureRow {
    uint32_t originalCase=0;
    int16_t dx=0,dy=0;
    uint16_t speed=0;
    int16_t vx8=0,vy8=0;
    uint8_t domain=0;
    // Frozen wide-sum classification, not the signed 16-bit gate at 7100.
    bool legacyHomingAdmitted=false;
};

inline std::vector<ActorSteeringFixtureRow> readActorSteeringFixture(const std::filesystem::path& path) {
    if (std::filesystem::file_size(path)!=34220) throw std::runtime_error("Steering vector fixture size differs");
    std::ifstream input(path,std::ios::binary);
    if (!input.good()) throw std::runtime_error("Missing steering vector fixture");
    const std::vector<uint8_t> bytes{std::istreambuf_iterator<char>(input),std::istreambuf_iterator<char>()};
    // The exporter authenticates SHA-256 against the original projection. This
    // independent in-process fingerprint also rejects changed direct CLI input.
    if (bytes.size()!=34220 || level1::fingerprint(bytes)!="152636e6eac73d06")
        throw std::runtime_error("Steering vector fixture fingerprint differs");
    auto stream = fixtureStream(bytes);
    const FixtureReader reader{stream, "Truncated steering vector fixture"};
    const MotionHeader header(reader, "LZSTV001", "Steering vector fixture magic differs");
    if (header.count != 2136 || level1::hexBytes(header.parent) !=
            "acc7c781d4fcf5d24e16ffdccefd13032830c1010b8453b30aefd1210f8ed334")
        throw std::runtime_error("Steering vector parent/corpus differs");
    std::vector<ActorSteeringFixtureRow> rows(header.count);
    unsigned callers = 0, admitted = 0;
    for (size_t i = 0; i < rows.size(); ++i) {
        auto& row = rows[i];
        uint8_t gate;
        reader.fields(row.originalCase, row.dx, row.dy, row.speed, row.vx8, row.vy8, row.domain, gate);
        if (row.originalCase >= 3736 || (i && row.originalCase <= rows[i - 1].originalCase) || row.domain > 1 || gate > 1 ||
            bool(gate) != (std::abs(int{row.dx}) + std::abs(int{row.dy}) < 65535))
            throw std::runtime_error("Steering vector row/domain differs");
        row.legacyHomingAdmitted = gate != 0;
        callers += row.domain;
        admitted += row.legacyHomingAdmitted;
    }
    if (!reader.atEnd() || callers != 64 || admitted != 2097)
        throw std::runtime_error("Steering vector fixture coverage differs");
    return rows;
}

} // namespace lezac::diagnostics
