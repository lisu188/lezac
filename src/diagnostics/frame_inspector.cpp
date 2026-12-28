#include "diagnostics/frame_inspector.hpp"
#include <algorithm>
#include <format>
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

FrameInspection FrameInspector::measureFrame(const std::string& label) const {
    const auto& pixels = canvas_.pixels();
    if (pixels.empty()) throw std::runtime_error(label + " frame buffer is empty");

    FrameInspection result{.hash = 1469598103934665603ull};
    const auto first = pixels.front();
    for (const auto pixel : pixels) {
        result.changedPixels += pixel != first;
        result.hash = (result.hash ^ pixel) * 1099511628211ull;
    }
    return result;
}

FrameInspection FrameInspector::inspectRenderedFrame(const std::string& label, std::string_view kind) const {
    const auto result = measureFrame(label);
    if (!result.changedPixels) throw std::runtime_error(std::format("{} rendered a uniform {}", label, kind));
    return result;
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
