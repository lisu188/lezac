#include "diagnostics/frame_inspector.hpp"
#include "rendering/canvas.hpp"
#include "rendering/color.hpp"
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string_view>

using namespace lezac;

namespace {
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}
}

int main() {
    try {
        rendering::Canvas canvas;
        resources::Palette palette{};
        for (size_t i = 0; i < palette.size(); ++i)
            palette[i] = {static_cast<uint8_t>(i), static_cast<uint8_t>(i * 17), static_cast<uint8_t>(255 - i)};
        for (int y = 0; y < rendering::kScreenH; ++y) for (int x = 0; x < rendering::kScreenW; ++x) {
            const auto at = static_cast<size_t>(y * rendering::kScreenW + x);
            if (at % 5 == 0) canvas.pixel(x, y, 0xff123456u);
            else canvas.indexedPixel(x, y, static_cast<uint8_t>(at), 0xffabcdefu);
        }
        const auto indices = canvas.paletteIndices();
        const auto indexed = canvas.indexedPixels();
        canvas.setClip(100, 100, 101, 101);
        require(canvas.resolvePalette(palette), "changed palette was not detected");
        for (size_t at = 0; at < canvas.pixels().size(); ++at)
            require(canvas.pixels()[at] == (indexed[at] ? rendering::argb(palette, indices[at]) : 0xff123456u),
                    "palette refresh clipped indexed pixels or changed direct RGB");
        require(canvas.paletteIndices() == indices && canvas.indexedPixels() == indexed,
                "palette refresh lost index ownership");
        require(!canvas.resolvePalette(palette), "unchanged palette requested another presentation");
        const auto before = canvas.pixels();
        canvas.pixel(0, 0, 0xff000000u);
        require(canvas.pixels() == before, "palette refresh reset the drawing clip");
        canvas.resetClip();
        canvas.pixel(1, 0, 0xff765432u);
        palette[1] = {12, 34, 56};
        require(canvas.resolvePalette(palette), "second palette write was not detected");
        require(canvas.pixels()[1] == 0xff765432u && canvas.indexedPixels()[1] == 0,
                "direct RGB overwrite kept old palette ownership");
        canvas.clear(0xff112233u);
        require(!canvas.resolvePalette(palette), "cleared canvas retained indexed ownership");

        const diagnostics::FrameInspector inspect(canvas);
        const auto uniform = inspect.measureFrame("solid");
        require(uniform.changedPixels == 0 && uniform.hash == 0x9a3267b59bbf4183ull, "uniform frame changed");
        auto expectFailure = [&](std::string_view kind, std::string_view message) {
            try {
                inspect.inspectRenderedFrame("sample", kind);
            } catch (const std::runtime_error& error) {
                return require(error.what() == message, "frame error changed");
            }
            throw std::runtime_error("invalid frame accepted");
        };
        expectFailure("frame", "sample rendered a uniform frame");
        expectFailure("preview", "sample rendered a uniform preview");
        expectFailure("game preview", "sample rendered a uniform game preview");
        const auto cleared = canvas.pixels();
        constexpr int max = std::numeric_limits<int>::max();
        canvas.pixel(319, 199, 1);
        const auto frame = inspect.inspectRenderedFrame("corner");
        require(frame.changedPixels == 1 && frame.hash == 0xa9143932de08f959ull, "last pixel hash changed");
        require(inspect.regionHasVariation(318, 198, max, max), "oversized rectangle missed last pixel");
        require(!inspect.regionHasVariation(319, 199, 2, 2), "clipped one-pixel region varied");
        require(inspect.regionChanged(cleared, 319, 199, 1, 1), "last pixel comparison failed");
        require(!inspect.regionChanged(cleared, 0, 0, 319, 200), "pixel outside rectangle included");
        require(!inspect.regionChanged({}, 0, 0, 320, 200), "mismatched frame compared");
        require(inspect.countColorInRegion(-2, -3, 5, 6, 0xff112233u) == 9, "top-left clipping");
        require(inspect.countColorInRegion(5, 5, -2, 3, 0xff112233u) == 0, "negative width");
        require(!inspect.regionHasVariation(0, 200, 320, 1), "offscreen row varied");
        canvas.pixels().clear();
        expectFailure("preview", "sample frame buffer is empty");
        std::cout << "canvas_palette=ok indices=256 pixels=64000 rgb_preserved=1 ownership_preserved=1 clip_preserved=1 idempotent=1\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
