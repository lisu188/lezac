#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace lezac::resources {

inline constexpr size_t kGranRecordSize = 57;
inline constexpr size_t kGranRecordCount = 7;
inline constexpr size_t kGranPayloadSize = kGranRecordCount * kGranRecordSize;

// The JSON format splits the file into 57-byte preservation chunks. Actor
// and link records cross those boundaries, so the loader owns one payload.
class GranBank {
public:
    static constexpr size_t recordSize = kGranRecordSize;
    using Chunk = std::span<const uint8_t, kGranRecordSize>;

    GranBank() = default;
    explicit GranBank(std::vector<uint8_t> bytes);

    size_t recordCount() const noexcept { return bytes_.size() / kGranRecordSize; }
    Chunk chunk(size_t index) const &;
    Chunk chunk(size_t) const && = delete;
    const std::vector<uint8_t>& payload() const & noexcept { return bytes_; }
    const std::vector<uint8_t>& payload() const && = delete;
    bool operator==(const GranBank&) const = default;

private:
    std::vector<uint8_t> bytes_;
};

GranBank loadGran(const std::string& path);
GranBank loadRawGran(const std::string& path);

}
