#pragma once

#include "diagnostics/damage_storage_trace.hpp"
#include "diagnostics/level1_trace.hpp"
#include "gameplay/damage_lane_memory.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <ostream>
#include <span>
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
    std::array<uint8_t, 5 + DamageStorageView::byteCount> record;
    for (size_t i = 0; i < 4; ++i) record[i] = static_cast<uint8_t>(tick >> (8 * i));
    record[4] = static_cast<uint8_t>(postUpdate);
    const DamageStorageView storage{flames, debris, collapse};
    storage.encode(std::span{record}.subspan<5>(), DamageStorageView::Layout::Fracture);
    out.write(reinterpret_cast<const char*>(record.data()), static_cast<std::streamsize>(record.size()));
}

}  // namespace lezac::diagnostics
