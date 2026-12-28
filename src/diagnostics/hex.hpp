#pragma once

#include <cstdint>
#include <format>
#include <string>

namespace lezac::diagnostics {

inline std::string bareHex2(uint8_t value) { return std::format("{:02x}", value); }
inline std::string hex2(uint8_t value) { return std::format("0x{:02x}", value); }
inline std::string hex4(uint16_t value) { return std::format("0x{:04x}", value); }
inline std::string hex64(uint64_t value) { return std::format("0x{:016x}", value); }

} // namespace lezac::diagnostics
