#pragma once

#include "diagnostics/level1_trace.hpp"
#include "gameplay/damage_lane_memory.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string>

namespace lezac::diagnostics {

// Both replay formats retain retired rows and guards, but the fracture
// sidecar stores flame masses immediately after the rays, not at the end.
struct DamageStorageView {
    const gameplay::RetainedRecordQueue<gameplay::FlameRecord>& flames;
    const gameplay::RetainedRecordQueue<gameplay::DebrisRecord>& debris;
    const gameplay::RetainedRecordQueue<gameplay::CollapseRecord>& collapse;

    enum class Layout { DataSegment, Fracture };
    static constexpr size_t flameSlots = 199;
    static constexpr size_t debrisSlots = 1402;
    static constexpr size_t collapseSlots = 250;
    static constexpr size_t flameStride = 11;
    static constexpr size_t collapseStride = 15;
    static constexpr size_t byteCount = flameSlots * (flameStride + 1)
        + debrisSlots * gameplay::DebrisRecord::byteCount + collapseSlots * collapseStride;
    static_assert(byteCount == 21560);

    void encode(std::span<uint8_t, byteCount> bytes, Layout layout) const {
        auto cursor = bytes.begin();
        // Going through DamageLaneMemory would allocate missing slots.
        const auto append = [&](const auto& bank, size_t count, size_t width, auto lane) {
            const size_t retained = std::min(count, bank.retainedSize());
            for (size_t i = 0; i < retained; ++i) {
                const auto& row = bank.retainedSlot(i);
                for (size_t j = 0; j < width; ++j) *cursor++ = lane(row, j);
            }
            cursor = std::fill_n(cursor, (count - retained) * width, uint8_t{0});
        };
        const auto masses = [&] {
            append(flames, flameSlots, 1, [](const auto& ray, size_t) { return ray.mass; });
        };
        append(flames, flameSlots, flameStride, gameplay::flameLaneByte);
        if (layout == Layout::Fracture) masses();
        append(debris, debrisSlots, gameplay::DebrisRecord::byteCount, gameplay::debrisLaneByte);
        append(collapse, collapseSlots, collapseStride, gameplay::collapseLaneByte);
        if (layout != Layout::Fracture) masses();
    }
};

inline std::string damageStorageHex(
    const gameplay::RetainedRecordQueue<gameplay::FlameRecord>& flames,
    const gameplay::RetainedRecordQueue<gameplay::DebrisRecord>& debris,
    const gameplay::RetainedRecordQueue<gameplay::CollapseRecord>& collapse) {
    std::array<uint8_t, DamageStorageView::byteCount> bytes;
    const DamageStorageView storage{flames, debris, collapse};
    storage.encode(bytes, DamageStorageView::Layout::DataSegment);
    return level1::quote(level1::hexBytes(bytes));
}

}  // namespace lezac::diagnostics
