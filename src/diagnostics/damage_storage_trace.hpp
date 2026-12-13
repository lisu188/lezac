#pragma once

#include "diagnostics/level1_trace.hpp"
#include "gameplay/damage_lane_memory.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace lezac::diagnostics {

// Read only: never grow a queue or initialize a missing slot by observing it.
// Unallocated storage reads as zero. Keep retired records and the two guard
// records (flame 199, debris 1601), but stop before the spawner at DS:74C6.
inline std::string damageStorageHex(
    const gameplay::RetainedRecordQueue<gameplay::FlameRecord>& flames,
    const gameplay::RetainedRecordQueue<gameplay::DebrisRecord>& debris,
    const gameplay::RetainedRecordQueue<gameplay::CollapseRecord>& collapse) {
    std::vector<uint8_t> bytes;
    const auto append = [&](const auto& queue, size_t count, size_t stride, auto read) {
        const auto start = bytes.size();
        bytes.resize(start + count * stride);
        for (size_t i = 0; i < std::min(queue.retainedSize(), count); ++i) {
            const auto& record = queue.retainedSlot(i);
            for (size_t j = 0; j < stride; ++j)
                bytes[start + stride * i + j] = read(record, j);
        }
    };
    append(flames, 199, 11, gameplay::flameLaneByte);
    append(debris, 1402, gameplay::DebrisRecord::byteCount, gameplay::debrisLaneByte);
    append(collapse, 250, 15, gameplay::collapseLaneByte);
    append(flames, 199, 1, [](const auto& ray, size_t) { return ray.mass; });
    return level1::quote(level1::hexBytes(bytes));
}

} // namespace lezac::diagnostics
