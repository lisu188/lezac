#pragma once

#include "diagnostics/level1_trace.hpp"
#include "gameplay/damage_lane_memory.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <ostream>
#include <string>
#include <vector>

namespace lezac::diagnostics {

inline void writeDamageLaneTransfer(std::ostream& transfers, std::ostream& forward,
                                    uint32_t tick, uint16_t frame, gameplay::DamageLaneTransfer::Caller caller,
                                    uint16_t slot, const gameplay::DamageLaneTransfer& blend, int returned) {
    const bool collapse = caller == gameplay::DamageLaneTransfer::Caller::Collapse;
    std::vector<std::string> rows;
    rows.reserve(1 + blend.targets.size());
    rows.push_back(level1::numbers({tick, frame, blend.reverse, collapse, slot, blend.incoming,
        blend.ownWeight, blend.initialDebris, blend.liveDebris, blend.initialCollapse,
        blend.liveCollapse, blend.numerator, blend.divisor, returned}));
    for (const auto& t : blend.targets) {
        rows.push_back(level1::numbers({t.cell, t.word, t.tag, t.weight, t.previous, t.stored}));
        // Keep the independent 3D2D projection byte-identical.
        if (!blend.reverse && t.tag >= 0x4e20) {
            forward << level1::numbers({tick, frame, collapse, blend.incoming, blend.ownWeight,
                t.cell, blend.initialDebris, blend.liveDebris, t.tag - 0x4e20, t.previous,
                blend.numerator, blend.divisor, t.stored}) << '\n';
        }
    }
    transfers << level1::array(rows) << '\n';
}

// Physical DS rows, independent of the live counts in the ordinary replay.
// The last debris-sized row aliases the contact guard at DS:655E.
inline void writeFractureStorage(std::ostream& out, uint32_t tick, bool postUpdate,
                                 const gameplay::RetainedRecordQueue<gameplay::FlameRecord>& flames,
                                 const gameplay::RetainedRecordQueue<gameplay::DebrisRecord>& debris,
                                 const gameplay::RetainedRecordQueue<gameplay::CollapseRecord>& collapse) {
    constexpr size_t flameSlots = 199, debrisSlots = 1401 + 1, collapseSlots = 250;
    constexpr size_t bytes = flameSlots * (11 + 1) + debrisSlots * 11 + collapseSlots * 15;
    static_assert(bytes == 21560);
    std::array<uint8_t, 5 + bytes> record{};
    for (size_t i = 0; i < 4; ++i) record[i] = static_cast<uint8_t>(tick >> (8 * i));
    record[4] = static_cast<uint8_t>(postUpdate);

    // Reading through DamageLaneMemory would allocate slots. Untouched rows
    // are zero, while retired rows must come from the const physical backing.
    auto cursor = record.begin() + 5;
    auto append = [&](const auto& bank, size_t count, size_t width, auto lane) {
        const size_t retained = std::min(count, bank.retainedSize());
        for (size_t i = 0; i < retained; ++i) {
            const auto& row = bank.retainedSlot(i);
            for (size_t j = 0; j < width; ++j) *cursor++ = lane(row, j);
        }
        cursor += static_cast<std::ptrdiff_t>((count - retained) * width);
    };
    append(flames, flameSlots, 11, gameplay::flameLaneByte);
    append(flames, flameSlots, 1, [](const auto& flame, size_t) { return flame.mass; });
    append(debris, debrisSlots, 11, gameplay::debrisLaneByte);
    append(collapse, collapseSlots, 15, gameplay::collapseLaneByte);
    out.write(reinterpret_cast<const char*>(record.data()), static_cast<std::streamsize>(record.size()));
}

}  // namespace lezac::diagnostics
