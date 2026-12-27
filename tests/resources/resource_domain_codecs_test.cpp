#include "resources/gran.hpp"
#include "resources/levels.hpp"
#include "resources/records.hpp"
#include "resources/sound.hpp"

#include <algorithm>
#include <array>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <numeric>
#include <span>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using namespace lezac::resources;

namespace {
template <typename T>
concept BorrowsChunk = requires { std::declval<T>().chunk(0); };
template <typename T>
concept BorrowsPayload = requires { std::declval<T>().payload(); };
static_assert(BorrowsChunk<const GranBank&> && !BorrowsChunk<GranBank&&>);
static_assert(BorrowsPayload<const GranBank&> && !BorrowsPayload<GranBank&&>);
static_assert(GranBank::Chunk::extent == 57 && kGranPayloadSize == 399);

struct TestFile {
    std::string path;
    ~TestFile() { std::remove(path.c_str()); }
    void bytes(const std::vector<uint8_t>& data) const {
        std::ofstream out(path, std::ios::binary);
        out.write(reinterpret_cast<const char*>(data.data()), static_cast<std::streamsize>(data.size()));
    }
    void text(const std::string& data) const { std::ofstream(path) << data; }
};
void require(bool condition) {
    if (!condition) throw std::runtime_error("domain resource codec mismatch");
}
size_t rejectionCount = 0;
template <typename Error = std::runtime_error, typename Fn> void rejects(Fn fn) {
    try {
        fn();
    } catch (const Error&) {
        ++rejectionCount;
        return;
    }
    throw std::runtime_error("invalid resource input accepted");
}
}

int main() {
    TestFile binary{"resource_domain_codecs_test.bin"};
    TestFile json{"resource_domain_codecs_test.json"};
    const Record record = makeRecord(0x12345678, 7, "A B");
    require(record.name == "A B" && record.encodedName == "A B:::::");
    saveRecords(binary.path, {record});
    auto rawRecords = loadRawRecords(binary.path);
    require(rawRecords.size() == 1 && rawRecords[0].score == 0x12345678 &&
            rawRecords[0].level == 0 && rawRecords[0].nameLength == 8 &&
            rawRecords[0].encodedName == record.encodedName);
    saveRecords(json.path, rawRecords);
    const auto jsonRecords = loadRecords(json.path);
    require(jsonRecords.size() == 1 && jsonRecords[0].name == record.name &&
            jsonRecords[0].encodedName == record.encodedName);
    rejects([&] { parseRawRecords({}, "empty"); });
    rejects([&] { parseRawRecords({1, 0}, "truncated"); });

    std::vector<Record> capped(256, record);
    capped.back().nameLength = 9;
    for (const auto& path : {binary.path, json.path}) {
        saveRecords(path, capped);
        capped[254].nameLength = 9;
        rejects([&] { saveRecords(path, capped); });
        require(loadRecords(path).size() == 255);
        capped[254].nameLength = 8;
    }

    std::vector<uint8_t> sound(2 + 130 * kSoundStepSize);
    sound[0] = 130;
    binary.bytes(sound);
    const auto bank = loadRawSon(binary.path);
    require(bank.stepCount == 130 && bank.records.size() == 6 && bank.recordSize == 130);
    binary.bytes({0});
    rejects([&] { loadRawSon(binary.path); });
    binary.bytes({1, 0, 1});
    rejects([&] { loadRawSon(binary.path); });
    binary.bytes({1, 0, 0, 0, 0, 0, 0, 0});
    rejects([&] { loadRawSon(binary.path); });
    json.text(R"({"record_size":6,"record_count":1,"records":[{"bytes_hex":"01 02 03 04 05 06"}]})");
    require(loadSon(json.path).payload == std::vector<uint8_t>({1, 2, 3, 4, 5, 6}));
    json.text(R"({"record_size":6,"record_count":2,"records":[]})");
    rejects([&] { loadSon(json.path); });
    json.text(R"({"record_size":5,"records":[{"bytes_hex":"01 02 03 04 05"}]})");
    rejects([&] { loadSon(json.path); });

    std::vector<uint8_t> payload(399);
    std::iota(payload.begin(), payload.end(), uint8_t{0});
    binary.bytes(payload);
    const auto gran = loadRawGran(binary.path);
    require(gran.recordCount() == 7 && gran.payload() == payload);
    auto copy = gran;
    require(copy == gran && copy.payload().data() != gran.payload().data());
    const auto moved = std::move(copy);
    for (const auto* owner : {&gran, &moved}) {
        for (size_t i = 0; i < 7; ++i) {
            const auto view = owner->chunk(i);
            require(view.data() == owner->payload().data() + i * 57);
            require(std::ranges::equal(view, std::span{payload}.subspan(i * 57, 57)));
        }
    }
    const GranBank empty;
    rejects<std::out_of_range>([&] { empty.chunk(0); });
    rejects<std::out_of_range>([&] { gran.chunk(7); });
    rejects<std::out_of_range>([&] { gran.chunk(static_cast<size_t>(-1)); });
    for (size_t size : {size_t{398}, size_t{400}}) {
        rejects<std::invalid_argument>([&] {
            static_cast<void>(GranBank{std::vector<uint8_t>(size)});
        });
        binary.bytes(std::vector<uint8_t>(size));
        rejects([&] { loadRawGran(binary.path); });
    }
    json.text(R"({"record_size":56,"records":[]})");
    rejects([&] { loadGran(json.path); });
    json.text(R"({"record_size":57,"records":[]})");
    rejects([&] { loadGran(json.path); });

    // The total is still 399 bytes; each individual chunk must have 57.
    for (const int first : {56, 58}) {
        std::string doc = R"({"record_size":57,"records":[)";
        for (const int length : {first, 114 - first, 57, 57, 57, 57, 57}) {
            doc += R"({"bytes_hex":")";
            for (int i = 0; i < length; ++i) doc += "00 ";
            doc += R"("},)";
        }
        doc.pop_back();
        json.text(doc + "]}");
        rejects([&] { loadGran(json.path); });
    }

    // A symmetric field swap can pass a round trip, so check the decoded fields independently.
    std::array<uint8_t, 30> wire{};
    std::iota(wire.begin(), wire.end(), 1);
    const MonsterSpawner expected{
        0x0201, 0x0403, 0x0605, 0x0807, 9, 10, 11, 12,
        0x0e0d, 0x100f, 0x1211, 0x1413, 0x1615, 0x1817, 25, 26, 27, 28, 29, 30};
    require(parseMonsterSpawner(wire) == expected && packMonsterSpawner(expected) == wire);

    std::vector<uint8_t> level{1,0,1,0,1,1,0,0, 3,0,0,1,0, 3,0,0,0,0, 0,0,0,0, 0,0,0};
    binary.bytes(level);
    const auto rawLevels = loadRawLevels(binary.path);
    require(rawLevels.size() == 1 && rawLevels[0].tiles == std::vector<uint8_t>({1}) &&
            rawLevels[0].wordLayer == std::vector<uint16_t>({0}) &&
            rawLevels[0].startingObjectiveTiles == 1);
    level.pop_back();
    binary.bytes(level);
    rejects([&] { loadRawLevels(binary.path); });
    binary.bytes({0,0,1,0});
    rejects([&] { loadRawLevels(binary.path); });
    json.text(R"({"levels":[{"width":1,"height":1,"objectiveTile":1,"tiles_rows_hex":["01"],"word_rows_hex":["0000"]}]})");
    require(loadLevels(json.path).front().startingObjectiveTiles == 1);
    require(loadLevels(json.path).front().encodedTiles.empty());

    const auto sample = [&](int tileSize, int wordSize, bool editTile = false, bool editWord = false) {
        std::string tiles, words;
        for (int i = 0; i < 33; ++i) {
            tiles += "01 ";
            words += "0000 ";
        }
        tiles += editTile ? "02" : "00";
        words += editWord ? "8000" : "0000";
        json.text(R"({"levels":[{"width":34,"height":1,"tileEncodedSize":)" + std::to_string(tileSize) +
                  R"(,"wordEncodedSize":)" + std::to_string(wordSize) + R"(,"tiles_rows_hex":[")" + tiles +
                  R"("],"word_rows_hex":[")" + words + R"("]}]})");
        return loadLevels(json.path).front();
    };
    const auto pair = sample(3, 6);
    require(pair.encodedTiles == std::vector<uint8_t>({0xff, 1, 1}) &&
            pair.encodedWords == std::vector<uint8_t>({0xff, 0, 0, 0xff, 0, 0}));
    const auto decodedOnly = [](const Level& map) {
        return map.encodedTiles.empty() && map.encodedWords.empty();
    };
    require(decodedOnly(sample(0, 6)) && decodedOnly(sample(3, 0)));
    require(decodedOnly(sample(6, 6)) && decodedOnly(sample(3, 3)));
    require(decodedOnly(sample(65539, 6)) && decodedOnly(sample(3, -65530)));
    const auto tileEdit = sample(3, 6, true);
    const auto wordEdit = sample(3, 6, false, true);
    require(decodedOnly(tileEdit) && tileEdit.tiles.back() == 2);
    require(decodedOnly(wordEdit) && wordEdit.wordLayer.back() == 0x8000);

    json.text(R"({"levels":[{"width":1,"height":1,"tiles_rows_hex":[],"word_rows_hex":["0000"]}]})");
    rejects([&] { loadLevels(json.path); });
    json.text(R"({"levels":[{"width":1,"height":1,"fieldB":1,"tiles_rows_hex":["01"],"word_rows_hex":["0000"]}]})");
    rejects([&] { loadLevels(json.path); });
    std::cout << "resource_domain_codecs=ok records=2 sound=2 gran=1 levels=2 rejected="
              << rejectionCount << '\n';
}
