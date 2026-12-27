#pragma once

#include "resources/binary.hpp"
#include "resources/io.hpp"
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <optional>
#include <ranges>
#include <span>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace lezac::diagnostics {

// All diagnostic offsets are relative to the loaded image, not its MZ header.
class OriginalImage {
    std::vector<uint8_t> file_;

public:
    static constexpr std::size_t fileOffset = 0x0770;

    explicit OriginalImage(const std::string& purpose,
                           std::vector<uint8_t> file = resources::readFile("LEZAC.EXE"))
        : file_(std::move(file)) {
        if (file_.size() < fileOffset || file_[0] != 'M' || file_[1] != 'Z')
            throw std::runtime_error("LEZAC.EXE missing MZ header");
        if (resources::le16(file_, 0x08) * 16 != fileOffset)
            throw std::runtime_error("LEZAC.EXE image base changed for " + purpose);
    }

    std::span<const uint8_t> bytes() const & { return std::span(file_).subspan(fileOffset); }
    std::span<const uint8_t> bytes() const && = delete;

    uint16_t word(std::size_t offset) const {
        if (offset >= bytes().size()) throw std::runtime_error("unexpected EOF while reading u16");
        return resources::le16(file_, fileOffset + offset);
    }

    void require(std::size_t offset, std::span<const uint8_t> expected,
                 const std::string& label) const {
        const auto data = bytes();
        if (offset > data.size() || expected.size() > data.size() - offset)
            throw std::runtime_error(label + " extends past LEZAC.EXE");
        if (!std::ranges::equal(data.subspan(offset, expected.size()), expected))
            throw std::runtime_error(label + " bytes changed");
    }

    void require(std::size_t offset, const std::string& hex, const std::string& label) const {
        require(offset, resources::parseHexByteList(hex), label);
    }

    // Count overlapping occurrences in the half-open interval [first, last).
    int count(const std::string& hex, std::size_t first = 0,
              std::size_t last = std::dynamic_extent) const {
        if (last == std::dynamic_extent) last = bytes().size();
        if (first > last || last > bytes().size())
            throw std::runtime_error("scan extends past LEZAC.EXE");
        const auto pattern = resources::parseHexByteList(hex);
        if (pattern.empty()) throw std::runtime_error("empty byte pattern");
        const auto windows = bytes().subspan(first, last - first) | std::views::slide(std::ssize(pattern));
        return static_cast<int>(std::ranges::count_if(windows, [&](auto window) {
            return std::ranges::equal(window, pattern);
        }));
    }

    uint16_t relativeTarget(std::size_t offset) const {
        if (offset >= bytes().size()) throw std::runtime_error("unexpected EOF while reading u16");
        // The 16-bit IP wraps, including for a negative relative displacement.
        return static_cast<uint16_t>(offset + 3 + word(offset + 1));
    }

    std::optional<uint16_t> nearCall(std::size_t offset) const {
        const auto data = bytes();
        if (offset >= data.size() || data.size() - offset < 3 || data[offset] != 0xe8)
            return std::nullopt;
        return relativeTarget(offset);
    }
};

}
