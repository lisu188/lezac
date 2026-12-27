#include "resources/records.hpp"

#include "resources/io.hpp"
#include "resources/json.hpp"
#include "resources/binary.hpp"

#include <algorithm>
#include <cctype>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <ranges>
#include <span>
#include <stdexcept>

namespace lezac::resources {

std::vector<Record> parseJsonRecords(const std::string& json) {
    std::vector<Record> records;
    for (const auto& recJson : extractObjectArray(json, "records")) {
        auto& r = records.emplace_back();
        r.score = static_cast<uint32_t>(extractInt(recJson, "score"));
        r.level = static_cast<uint8_t>(extractInt(recJson, "level"));
        const int length = extractInt(recJson, "name_length", 8);
        if (length < 0 || length > 8) throw std::runtime_error("invalid record name length");
        r.nameLength = static_cast<uint8_t>(length);
        r.name = extractString(recJson, "decoded_name", "nessuno");
        r.encodedName = extractString(recJson, "encoded_name");
    }
    return records;
}

std::string decodeRawRecordName(std::string encoded) {
    std::replace(encoded.begin(), encoded.end(), ':', ' ');
    while (!encoded.empty() && encoded.back() == ' ') {
        encoded.pop_back();
    }
    return encoded.empty() ? std::string("nessuno") : encoded;
}

std::vector<Record> parseRawRecords(const std::vector<uint8_t>& data,
                                    const std::string& path) {
    constexpr size_t kRecordSize = RecordWireBytes{}.size();
    if (data.empty()) {
        throw std::runtime_error(path + " is empty");
    }
    uint8_t count = data[0];
    if (data.size() != 1 + static_cast<size_t>(count) * kRecordSize) {
        throw std::runtime_error(path + " raw record table size mismatch");
    }
    std::vector<Record> records(count);
    for (size_t i = 0; i < count; ++i) {
        const size_t off = 1 + i * kRecordSize;
        auto& record = records[i];
        record.score = le32(data, off);
        record.nameLength = data[off + 4];
        if (record.nameLength > 8) throw std::runtime_error(path + " invalid record name length");
        const auto name = std::span(data).subspan(off + 5, 8);
        record.encodedName.assign(name.begin(), name.end());
        record.name = decodeRawRecordName(record.encodedName.substr(0, record.nameLength));
    }
    return records;
}

std::vector<Record> loadRawRecords(const std::string& path) {
    return parseRawRecords(readFile(path), path);
}

std::vector<Record> loadRecords(const std::string& path) {
    auto data = readFile(path);
    const auto first = std::ranges::find_if_not(data, [](uint8_t byte) { return std::isspace(byte); });
    if (first != data.end() && *first == '{') {
        return parseJsonRecords(std::string(data.begin(), data.end()));
    }
    return parseRawRecords(data, path);
}

std::string encodeRecordName(const std::string& name) {
    std::string out = name;
    out.resize(8, ':');
    return out;
}

std::string encodedRecordName(const Record& record) {
    if (record.encodedName.size() == 8) {
        return record.encodedName;
    }
    return encodeRecordName(record.name);
}

RecordWireBytes encodedRecordBytes(const Record& record) {
    if (record.nameLength > 8) throw std::runtime_error("invalid record name length");
    RecordWireBytes bytes{};
    for (size_t i = 0; i < 4; ++i) bytes[i] = static_cast<uint8_t>(record.score >> (8 * i));
    bytes[4] = record.nameLength;
    std::ranges::copy(encodedRecordName(record), bytes.begin() + 5);
    return bytes;
}

Record makeRecord(uint32_t score, uint8_t level, const std::string& enteredName) {
    Record record;
    record.score = score;
    record.level = level;
    record.encodedName = encodeRecordName(enteredName);
    record.name = decodeRawRecordName(record.encodedName);
    return record;
}

bool isJsonRecordPath(const std::string& path) {
    std::string ext = std::filesystem::path(path).extension().string();
    std::transform(ext.begin(), ext.end(), ext.begin(), [](unsigned char ch) {
        return static_cast<char>(std::tolower(ch));
    });
    return ext == ".json";
}

void saveRecords(const std::string& path, const std::vector<Record>& allRecords) {
    const auto records = allRecords | std::views::take(255);
    for (const auto& record : records) {
        if (record.nameLength > 8) throw std::runtime_error("invalid record name length");
    }
    const bool json = isJsonRecordPath(path);
    std::ofstream out(path, json ? std::ios::out : std::ios::binary);
    if (!out) throw std::runtime_error("cannot create " + path);
    if (!json) {
        out.put(static_cast<char>(records.size()));
        for (const auto& record : records) {
            const auto bytes = encodedRecordBytes(record);
            out.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
        }
        return;
    }

    out << "{\n";
    out << "  \"file\": \"RECS.DAT\",\n";
    out << "  \"type\": \"high_scores\",\n";
    out << "  \"record_count\": " << records.size() << ",\n";
    out << "  \"records\": [\n";
    for (size_t i = 0; i < records.size(); ++i) {
        std::string name = encodedRecordName(records[i]);
        out << "    {\n";
        out << "      \"index\": " << i << ",\n";
        out << "      \"score\": " << records[i].score << ",\n";
        out << "      \"level\": " << static_cast<int>(records[i].level) << ",\n";
        out << "      \"name_length\": " << static_cast<int>(records[i].nameLength) << ",\n";
        out << "      \"encoded_name\": " << std::quoted(name) << ",\n";
        out << "      \"decoded_name\": " << std::quoted(records[i].name) << "\n";
        out << "    }" << (i + 1 == records.size() ? "\n" : ",\n");
    }
    out << "  ]\n";
    out << "}\n";
}

}
