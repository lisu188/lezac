#pragma once

#include <array>
#include <bit>
#include <concepts>
#include <cstdint>
#include <istream>
#include <span>
#include <spanstream>
#include <stdexcept>
#include <string_view>

namespace lezac::diagnostics {

// Each field has its on-disk width. Never read a padded record or a raw bool.
struct FixtureReader {
    std::istream& input;
    const char* truncated;

    void fields(auto&... values) const { (read(values), ...); }
    bool atEnd() const { return input.peek() == std::char_traits<char>::eof(); }

    template<std::integral T> T get() const {
        T value;
        read(value);
        return value;
    }

private:
    template<std::integral T> void readValues(std::span<T> values) const {
        static_assert(!std::same_as<T, bool> && sizeof(T) <= 4);
        static_assert(std::endian::native == std::endian::little || std::endian::native == std::endian::big);
        if (!input.read(reinterpret_cast<char*>(values.data()), static_cast<std::streamsize>(values.size_bytes())))
            throw std::runtime_error(truncated);
        if constexpr (std::endian::native == std::endian::big)
            for (auto& value : values) value = std::byteswap(value);
    }

    template<std::integral T> void read(T& value) const { readValues(std::span{&value, 1}); }
    template<class T, size_t N> void read(std::array<T, N>& values) const {
        if constexpr (std::integral<T>) readValues<T>(values);
        else for (auto& row : values) read(row);
    }
};

inline std::ispanstream fixtureStream(std::span<const uint8_t> bytes) {
    return std::ispanstream{std::span{reinterpret_cast<const char*>(bytes.data()), bytes.size()}};
}

// Steering and nonplayer motion projections share a 44-byte prefix.
struct MotionHeader {
    uint32_t count;
    std::array<uint8_t, 32> parent;

    MotionHeader(FixtureReader reader, std::string_view magic, const char* badMagic) {
        std::array<char, 8> version;
        reader.fields(version, count, parent);
        if (std::string_view(version) != magic) throw std::runtime_error(badMagic);
    }
};

} // namespace lezac::diagnostics
