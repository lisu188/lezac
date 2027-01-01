#include "resources/binary.hpp"

#include <ranges>

namespace lezac::resources {

uint16_t le16(const std::vector<uint8_t>& data, std::size_t off) {
    return detail::readLittle<uint16_t>(data, off, "unexpected EOF while reading u16");
}

uint32_t le32(const std::vector<uint8_t>& data, std::size_t off) {
    return detail::readLittle<uint32_t>(data, off, "unexpected EOF while reading u32");
}

uint8_t getU8(const std::vector<uint8_t>& data, std::size_t& off) {
    if (off >= data.size()) {
        throw std::runtime_error("unexpected EOF while reading u8");
    }
    return data[off++];
}

uint16_t getU16(const std::vector<uint8_t>& data, std::size_t& off) {
    uint16_t value = le16(data, off);
    off += 2;
    return value;
}

std::vector<uint8_t> getBytes(const std::vector<uint8_t>& data, std::size_t& off,
                              std::size_t size) {
    if (off > data.size() || size > data.size() - off) {
        throw std::runtime_error("truncated byte block");
    }
    const auto bytes = std::span(data).subspan(off, size);
    std::vector<uint8_t> out(bytes.begin(), bytes.end());
    off += size;
    return out;
}

std::vector<uint8_t> expandRle3(std::span<const uint8_t> encoded, std::size_t targetSize) {
    std::vector<uint8_t> bytes;
    bytes.reserve(targetSize + 16);  // Room for the final run and inclusive level endpoint.
    for (const auto group : encoded | std::views::chunk(3)) {
        if (group.size() != 3 || bytes.size() >= targetSize) break;
        bytes.insert(bytes.end(), (group[0] >> 4) + 1, group[1]);
        if (bytes.size() >= targetSize) break;
        bytes.insert(bytes.end(), (group[0] & 0x0f) + 1, group[2]);
    }
    return bytes;
}

}
