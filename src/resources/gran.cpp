#include "resources/gran.hpp"

#include "resources/io.hpp"
#include "resources/json.hpp"

#include <stdexcept>
#include <utility>

namespace lezac::resources {

GranBank::GranBank(std::vector<uint8_t> bytes) : bytes_(std::move(bytes)) {
    if (bytes_.size() != kGranPayloadSize)
        throw std::invalid_argument("GRAN payload size mismatch");
}

GranBank::Chunk GranBank::chunk(size_t index) const & {
    if (index >= recordCount()) throw std::out_of_range("GRAN chunk index");
    return std::span{bytes_}.subspan(index * kGranRecordSize).first<kGranRecordSize>();
}

GranBank loadGran(const std::string& path) {
    const auto json = readTextFile(path);
    const int size = extractInt(json, "record_size", static_cast<int>(kGranRecordSize));
    if (size != static_cast<int>(kGranRecordSize)) {
        throw std::runtime_error(path + " record_size does not match GRAN.MST fixed record size");
    }
    const auto recordObjects = extractObjectArray(json, "records");
    if (recordObjects.size() != kGranRecordCount) {
        throw std::runtime_error(path + " records array does not contain seven records");
    }
    std::vector<uint8_t> bytes;
    bytes.reserve(kGranPayloadSize);
    for (const auto& recJson : recordObjects) {
        const auto chunk = extractRecordBytes(recJson, kGranRecordSize, path);
        bytes.insert(bytes.end(), chunk.begin(), chunk.end());
    }
    return GranBank{std::move(bytes)};
}

GranBank loadRawGran(const std::string& path) {
    auto data = readFile(path);
    if (data.size() != kGranPayloadSize) {
        throw std::runtime_error(path + " raw size does not match seven GRAN records");
    }
    return GranBank{std::move(data)};
}

}
