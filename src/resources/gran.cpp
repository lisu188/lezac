#include "resources/gran.hpp"

#include "resources/binary.hpp"
#include "resources/io.hpp"
#include "resources/json.hpp"

#include <stdexcept>

namespace lezac::resources {

GranBank loadGran(const std::string& path) {
    auto json = readTextFile(path);
    GranBank bank;
    bank.recordSize = static_cast<size_t>(extractInt(json, "record_size", static_cast<int>(kGranRecordSize)));
    if (bank.recordSize != kGranRecordSize) {
        throw std::runtime_error(path + " record_size does not match GRAN.MST fixed record size");
    }
    auto recordObjects = extractObjectArray(json, "records");
    if (recordObjects.size() != 7) {
        throw std::runtime_error(path + " records array does not contain seven records");
    }
    for (const auto& recJson : recordObjects) {
        bank.records.push_back({extractRecordBytes(recJson, bank.recordSize, path)});
    }
    return bank;
}

GranBank loadRawGran(const std::string& path) {
    auto data = readFile(path);
    if (data.size() != 7 * kGranRecordSize) {
        throw std::runtime_error(path + " raw size does not match seven GRAN records");
    }
    GranBank bank;
    for (size_t off = 0; off < data.size();) {
        bank.records.push_back({getBytes(data, off, kGranRecordSize)});
    }
    return bank;
}

}
