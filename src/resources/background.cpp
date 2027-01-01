#include "resources/background.hpp"

#include "core/constants.hpp"
#include "resources/binary.hpp"
#include "resources/io.hpp"
#include "resources/json.hpp"
#include "resources/palette.hpp"

#include <algorithm>
#include <cstddef>
#include <span>
#include <stdexcept>

namespace lezac::resources {

IndexedImage loadBackground(const std::string& path, Palette& paletteOut) {
    auto json = readTextFile(path);
    if (!parseRgb8Palette(json, paletteOut)) throw std::runtime_error(path + " palette section is incomplete");

    IndexedImage image;
    image.width = extractInt(json, "width", lezac::core::kBackgroundW);
    image.height = extractInt(json, "height", lezac::core::kBackgroundH);
    image.pixels.reserve(lezac::core::kBackgroundW * lezac::core::kBackgroundH);
    appendHexRows(json, "pixel_rows_hex", image.pixels, parseHexByteList);
    if (image.pixels.size() != static_cast<std::size_t>(image.width) * image.height) {
        throw std::runtime_error(path + " decoded to " + std::to_string(image.pixels.size()) +
                                 " bytes, expected " +
                                 std::to_string(static_cast<std::size_t>(image.width) * image.height));
    }
    return image;
}

IndexedImage loadRawBackground(const std::string& path, Palette& paletteOut) {
    auto data = readFile(path);
    if (data.size() < 770) {
        throw std::runtime_error(path + " is too small for a palette and header");
    }
    paletteOut = loadPalette(data, 0);

    // ZBG display (1000:030b) uses the same decoder as the level planes.
    // Only the declared payload after the palette and length belongs to it.
    const auto payload = std::span(data).subspan(770);
    const auto length = std::min<std::size_t>(payload.size(), le16(data, 768));
    const std::size_t targetPixels =
        static_cast<std::size_t>(lezac::core::kBackgroundW) * lezac::core::kBackgroundH;

    IndexedImage image;
    image.width = lezac::core::kBackgroundW;
    image.height = lezac::core::kBackgroundH;
    image.pixels = expandRle3(payload.first(length), targetPixels);
    if (image.pixels.size() < targetPixels) {
        throw std::runtime_error(path + " raw RLE decoded to " +
                                 std::to_string(image.pixels.size()) +
                                 " bytes, expected " + std::to_string(targetPixels));
    }
    image.pixels.resize(targetPixels);
    return image;
}

}
