#include "resources/palette.hpp"

#include "resources/io.hpp"

#include <regex>
#include <stdexcept>

namespace lezac::resources {

uint8_t vga6To8(uint8_t v) noexcept {
    return static_cast<uint8_t>((v << 2) | (v >> 4));
}

Palette loadPalette(const std::vector<uint8_t>& data, std::size_t off) {
    if (off + 768 > data.size()) {
        throw std::runtime_error("palette data is truncated");
    }
    Palette palette{};
    for (int i = 0; i < 256; ++i) {
        palette[i] = {vga6To8(data[off + i * 3]),
                      vga6To8(data[off + i * 3 + 1]),
                      vga6To8(data[off + i * 3 + 2])};
    }
    return palette;
}

bool parseRgb8Palette(const std::string& json, Palette& palette) {
    static const std::regex rgbRe(R"("rgb8"\s*:\s*\[\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\])");
    std::sregex_iterator it(json.begin(), json.end(), rgbRe);
    for (auto& color : palette) {
        if (it == std::sregex_iterator{}) return false;
        color = {
            static_cast<uint8_t>(std::stoi((*it)[1].str())),
            static_cast<uint8_t>(std::stoi((*it)[2].str())),
            static_cast<uint8_t>(std::stoi((*it)[3].str())),
        };
        ++it;
    }
    return true;
}

Palette loadPaletteFile(const std::string& path) {
    Palette palette{};
    if (!parseRgb8Palette(readTextFile(path), palette)) {
        throw std::runtime_error(path + " does not contain 256 rgb8 palette entries");
    }
    return palette;
}

}
