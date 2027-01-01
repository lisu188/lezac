#pragma once

#include <algorithm>
#include <array>
#include <bit>
#include <concepts>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <span>
#include <stdexcept>
#include <vector>

namespace lezac::resources {

namespace detail {
template <std::unsigned_integral T>
    requires (!std::same_as<T, bool>)
T readLittle(std::span<const uint8_t> data, std::size_t off, const char* error) {
    if (off > data.size() || data.size() - off < sizeof(T)) throw std::runtime_error(error);
    static_assert(std::endian::native == std::endian::little || std::endian::native == std::endian::big);
    T value;
    std::memcpy(&value, data.data() + off, sizeof(T));
    if constexpr (std::endian::native == std::endian::big) return std::byteswap(value);
    return value;
}
}

uint16_t le16(const std::vector<uint8_t>& data, std::size_t off);
uint32_t le32(const std::vector<uint8_t>& data, std::size_t off);

template <std::size_t N>
uint16_t recLe16(const std::array<uint8_t, N>& rec, std::size_t off) {
    return detail::readLittle<uint16_t>(rec, off, "unexpected EOF while reading record u16");
}

uint8_t getU8(const std::vector<uint8_t>& data, std::size_t& off);
uint16_t getU16(const std::vector<uint8_t>& data, std::size_t& off);

template <std::size_t N>
std::vector<std::array<uint8_t, N>> getFixedRecords(const std::vector<uint8_t>& data,
                                                     std::size_t& off) {
    std::size_t cursor = off;
    uint8_t count = getU8(data, cursor);
    if (count != 0 && N > (data.size() - cursor) / count) {
        throw std::runtime_error("truncated fixed record block");
    }
    std::vector<std::array<uint8_t, N>> out(count);
    for (auto& rec : out) {
        std::ranges::copy(std::span(data).subspan(cursor, N), rec.begin());
        cursor += N;
    }
    off = cursor;
    return out;
}

std::vector<uint8_t> getBytes(const std::vector<uint8_t>& data, std::size_t& off,
                              std::size_t size);

// Return the bytes advanced by whole runs, stopping at or beyond the target.
std::vector<uint8_t> expandRle3(std::span<const uint8_t> encoded, std::size_t targetSize);

}
