#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace lezac::resources {

std::array<uint8_t, 4> extractU8Array4(const std::string& json, const std::string& key);
std::vector<std::string> extractStringArray(const std::string& json, const std::string& key);
std::vector<std::string> extractObjectArray(const std::string& json, const std::string& key);
std::vector<uint8_t> extractRecordBytes(const std::string& json, std::size_t size, const std::string& path);
int extractInt(const std::string& json, const std::string& key, int fallback = 0);
std::string extractString(const std::string& json, const std::string& key,
                          const std::string& fallback = "");

void appendHexRows(const std::string& json, const std::string& key, auto& out, auto parseRow) {
    for (const auto& row : extractStringArray(json, key)) {
        const auto values = parseRow(row);
        out.insert(out.end(), values.begin(), values.end());
    }
}

}
