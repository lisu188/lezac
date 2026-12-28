#pragma once

#include "core/dos_time.hpp"
#include "core/timer_irq.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <ranges>
#include <span>
#include <stdexcept>
#include <utility>
#include <vector>

namespace lezac::test::replay {

using Registers = core::DosGetTimeRegisters;
using Bytes = std::vector<uint8_t>;

inline constexpr std::array members{
    &Registers::ax, &Registers::bx, &Registers::cx, &Registers::dx, &Registers::si,
    &Registers::di, &Registers::bp, &Registers::cs, &Registers::ds, &Registers::es,
    &Registers::ss, &Registers::sp, &Registers::ip
};

inline void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

struct Reader {
    Bytes bytes;
    const char* truncated;
    std::size_t at = 0;

    uint32_t number(unsigned width) {
        require(width <= 4 && at <= bytes.size() && width <= bytes.size() - at, truncated);
        uint32_t value = 0;
        for (unsigned i = 0; i < width; ++i) value |= uint32_t{bytes[at++]} << (i * 8);
        return value;
    }

    Registers registers() {
        Registers row;
        for (auto member : members) row.*member = static_cast<uint16_t>(number(2));
        row.flags = number(4);
        return row;
    }

    std::vector<Registers> columns(uint32_t count) {
        std::vector<Registers> rows(count);
        for (auto member : members)
            for (auto& row : rows) row.*member = static_cast<uint16_t>(number(2));
        for (auto& row : rows) row.flags = number(4);
        return rows;
    }

    std::vector<Registers> deltas(uint32_t count, const char* invalidMask) {
        std::vector<Registers> rows;
        rows.reserve(count);
        Registers previous{};
        for (uint32_t i = 0; i < count; ++i) {
            const auto mask = number(2);
            require(mask < 0x4000 && (i || mask == 0x3fff), invalidMask);
            for (const auto& [bit, member] : std::views::enumerate(members))
                if (mask & (1u << bit)) previous.*member = static_cast<uint16_t>(number(2));
            if (mask & 0x2000u) previous.flags = number(4);
            rows.push_back(previous);
        }
        return rows;
    }

    std::vector<Registers> countedDeltas(const char* invalidCount, const char* invalidMask) {
        const auto count = number(4);
        require(count > 1 && count <= 3'000'000, invalidCount);
        return deltas(count, invalidMask);
    }
};

struct Input {
    const char* missing;
    const char* truncated;

    Bytes read(const std::filesystem::path& path) const {
        std::ifstream input(path, std::ios::binary);
        require(input.good(), missing);
        return {std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
    }

    Reader open(const std::filesystem::path& path) const { return {read(path), truncated}; }

    Reader checked(const std::filesystem::path& path, std::size_t expected,
                   const char* sizeError, const char* extentError) const {
        require(std::filesystem::file_size(path) == expected, sizeError);
        auto input = open(path);
        require(input.bytes.size() == expected, extentError);
        return input;
    }
};

inline uint64_t fingerprint(std::span<const uint8_t> bytes) {
    uint64_t value = 14695981039346656037ull;
    for (auto byte : bytes) value = (value ^ byte) * 1099511628211ull;
    return value;
}

struct Write {
    uint32_t address;
    uint8_t size;
    uint16_t value;
    bool operator==(const Write&) const = default;
};

enum class Ports { Basic, WithTimer };

struct IrqPolicy {
    Ports ports;
    const char* inputError;
    const char* outputError;
};

// Independent of the operation being checked: only bus writes enter the trace.
template<const IrqPolicy& irq>
struct Memory {
    static constexpr uint32_t mask = 0xfffff;
    Bytes bytes = Bytes(mask + 1);
    std::vector<Write> writes;

    static constexpr uint32_t address(uint16_t segment, uint16_t offset) {
        return (uint32_t{segment} * 16 + offset) & mask;
    }

    uint16_t word(uint16_t segment, uint16_t offset) const {
        const auto a = address(segment, offset);
        return static_cast<uint16_t>(bytes[a] | (uint16_t{bytes[(a + 1) & mask]} << 8));
    }

    void store(uint32_t a, uint16_t value, uint8_t size = 2) {
        bytes[a] = static_cast<uint8_t>(value);
        if (size == 2) bytes[(a + 1) & mask] = static_cast<uint8_t>(value >> 8);
    }

    core::TimerIrqBus bus() & {
        return {
            [this](uint16_t s, uint16_t o) { return bytes[address(s, o)]; },
            [this](uint16_t s, uint16_t o) { return word(s, o); },
            [this](uint16_t s, uint16_t o) {
                return uint32_t{word(s, o)} | (uint32_t{word(s, static_cast<uint16_t>(o + 2))} << 16);
            },
            [this](uint16_t s, uint16_t o, uint8_t v) { record(address(s, o), v, 1); },
            [this](uint16_t s, uint16_t o, uint16_t v) { record(address(s, o), v, 2); },
            [this](uint16_t s, uint16_t o, uint32_t v) {
                // Reads wrap the 16-bit offset; writes advance the linear address.
                const auto a = address(s, o);
                record(a, static_cast<uint16_t>(v), 2);
                record((a + 2) & mask, static_cast<uint16_t>(v >> 16), 2);
            },
            [](uint16_t port) -> uint8_t {
                require(port == 0x61, irq.inputError);
                return 0;
            },
            [](uint16_t port, uint8_t) {
                require(port == 0x20 || port == 0x61 ||
                        (irq.ports == Ports::WithTimer && (port == 0x42 || port == 0x43)), irq.outputError);
            }
        };
    }

    static Memory relocate(Reader& exe, const char* layoutError, const char* relocationError) {
        constexpr uint32_t base = 0x10000;
        exe.at = 6;
        const auto relocations = exe.number(2), header = exe.number(2) * 16;
        exe.at = 24;
        const auto table = exe.number(2);
        require(header < exe.bytes.size() && table + relocations * 4 <= header &&
                exe.bytes.size() - header <= mask + 1 - base, layoutError);
        Memory result;
        std::ranges::copy(std::span(exe.bytes).subspan(header), result.bytes.begin() + base);
        exe.at = table;
        for (unsigned i = 0; i < relocations; ++i) {
            const auto offset = exe.number(2), segment = exe.number(2);
            const auto a = base + segment * 16 + offset;
            require(a + 1 < result.bytes.size(), relocationError);
            const auto value = result.bytes[a] | (uint16_t{result.bytes[a + 1]} << 8);
            result.store(a, static_cast<uint16_t>(value + base / 16));
        }
        return result;
    }

private:
    void record(uint32_t a, uint16_t value, uint8_t size) {
        store(a, value, size);
        writes.push_back({a, size, value});
    }
};

} // namespace lezac::test::replay
