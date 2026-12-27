#include "diagnostics/frame_inspector.hpp"
#include <algorithm>
#include <ranges>
#include <stdexcept>

namespace lezac::diagnostics {
using rendering::kScreenW;
using rendering::kScreenH;

namespace {
auto clippedAxis(int start, int length, int limit) {
    const auto first = std::clamp(start, 0, limit);
    const auto end = std::clamp<int64_t>(int64_t{start} + length, first, limit);
    return std::views::iota(first, static_cast<int>(end));
}

auto pixelIndices(int x, int y, int w, int h) {
    return std::views::cartesian_product(clippedAxis(y, h, kScreenH), clippedAxis(x, w, kScreenW))
         | std::views::transform([](auto position) {
               auto [row, column] = position;
               return static_cast<size_t>(row * kScreenW + column);
           });
}
} // namespace

FrameInspection FrameInspector::inspectRenderedFrame(const std::string& label) const {
    if (canvas_.pixels().empty()) {
        throw std::runtime_error(label + " frame buffer is empty");
    }
    FrameInspection inspection;
    uint32_t first = canvas_.pixels().front();
    uint64_t hash = 1469598103934665603ull;
    for (uint32_t pixelValue : canvas_.pixels()) {
        if (pixelValue != first) ++inspection.changedPixels;
        hash ^= static_cast<uint64_t>(pixelValue);
        hash *= 1099511628211ull;
    }
    inspection.hash = hash;
    if (inspection.changedPixels == 0) {
        throw std::runtime_error(label + " rendered a uniform frame");
    }
    return inspection;
}

bool FrameInspector::regionHasVariation(int x, int y, int w, int h) const {
    const auto indices = pixelIndices(x, y, w, h);
    if (indices.empty()) return false;
    const auto first = canvas_.pixels()[indices.front()];
    return std::ranges::any_of(indices, [&](size_t i) { return canvas_.pixels()[i] != first; });
}

bool FrameInspector::regionChanged(const std::vector<uint32_t>& before, int x, int y, int w, int h) const {
    return before.size() == canvas_.pixels().size() && std::ranges::any_of(
        pixelIndices(x, y, w, h), [&](size_t i) { return canvas_.pixels()[i] != before[i]; });
}

size_t FrameInspector::countColorInRegion(int x, int y, int w, int h, uint32_t color) const {
    return std::ranges::count(pixelIndices(x, y, w, h), color, [&](size_t i) { return canvas_.pixels()[i]; });
}
}
