#include "diagnostics/ui_diagnostics.hpp"
#include "diagnostics/hex.hpp"
#include "diagnostics/original_image.hpp"
#include "resources/io.hpp"
#include "resources/json.hpp"
#include <algorithm>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>

namespace lezac::diagnostics {
using namespace resources;
namespace {
constexpr uint16_t kEndFlowDispatcherStart = 0x1b14;
constexpr uint16_t kEndFlowDispatcherRet = 0x1d42;
}

void UiDiagnostics::debugRecordUpdate(const ui::RecordStore& store, const std::string& path) {
    std::vector<Record> testRecords = store.records();
    bool changed = ui::RecordStore::insertRecord(testRecords, makeRecord(999999u, 9u, "TEST"));
    if (!changed) {
        throw std::runtime_error("test record was not inserted");
    }
    saveRecords(path, testRecords);
    auto reloaded = loadRecords(path);
    const bool binary = !isJsonRecordPath(path);
    if (reloaded.empty() || reloaded[0].score != 999999u ||
        reloaded[0].level != (binary ? 0u : 9u) || reloaded[0].nameLength != 8 ||
        reloaded[0].name != "TEST") {
        throw std::runtime_error("saved test record did not round-trip");
    }
    size_t rawSize = 0;
    std::string encodedName = encodeRecordName(reloaded[0].name);
    if (binary) {
        auto bytes = readFile(path);
        rawSize = bytes.size();
        if (bytes.size() != 92 || bytes[0] != 7 || le32(bytes, 1) != 999999u ||
            bytes[5] != 8u) {
            throw std::runtime_error("saved raw test record layout changed");
        }
        encodedName = std::string(bytes.begin() + 6, bytes.begin() + 14);
        if (encodedName != "TEST::::") {
            throw std::runtime_error("saved raw test record name encoding changed");
        }
    }
    std::cout << "record_update=ok top=" << reloaded[0].score
              << " level=" << static_cast<int>(reloaded[0].level)
              << " name=" << reloaded[0].name
              << " binary=" << binary
              << " raw_size=" << rawSize
              << " encoded=" << encodedName << '\n';
}

void UiDiagnostics::debugRecordsRawRoundtrip(const ui::RecordStore& store) {
    auto rawBytes = readFile("RECS.DAT");
    constexpr size_t kRecordSize = 13;
    if (rawBytes.empty()) {
        throw std::runtime_error("RECS.DAT raw file is empty");
    }
    uint8_t rawCount = rawBytes[0];
    if (rawCount != 7 ||
        rawBytes.size() != 1 + static_cast<size_t>(rawCount) * kRecordSize) {
        throw std::runtime_error("RECS.DAT raw layout mismatch");
    }

    auto jsonRecords = extractObjectArray(readTextFile("RECS.DAT.json"), "records");
    if (jsonRecords.size() != rawCount || store.records().size() != rawCount) {
        throw std::runtime_error("RECS.DAT JSON record count mismatch");
    }
    auto decodeRawName = [](std::string encoded) {
        std::replace(encoded.begin(), encoded.end(), ':', ' ');
        while (!encoded.empty() && encoded.back() == ' ') {
            encoded.pop_back();
        }
        return encoded.empty() ? std::string("nessuno") : encoded;
    };

    uint64_t scoreSum = 0;
    int nameLength8Count = 0;
    int decodedAgaCount = 0;
    int encodedColonPaddedCount = 0;
    int byteSum = 0;
    int weightedSum = 0;
    uint8_t xorValue = 0;
    uint32_t previousScore = UINT32_MAX;
    for (size_t i = 0; i < rawBytes.size(); ++i) {
        uint8_t byte = rawBytes[i];
        byteSum += byte;
        weightedSum += static_cast<int>((i + 1) * byte);
        xorValue = static_cast<uint8_t>(xorValue ^ byte);
    }

    for (size_t i = 0; i < rawCount; ++i) {
        size_t off = 1 + i * kRecordSize;
        uint32_t rawScore = le32(rawBytes, off);
        uint8_t rawNameLength = rawBytes[off + 4];
        std::string rawEncoded(rawBytes.begin() + static_cast<std::ptrdiff_t>(off + 5),
                               rawBytes.begin() + static_cast<std::ptrdiff_t>(off + 13));
        std::string rawDecoded = decodeRawName(rawEncoded.substr(0, rawNameLength));

        const std::string& recJson = jsonRecords[i];
        uint32_t jsonScore = static_cast<uint32_t>(extractInt(recJson, "score"));
        uint8_t jsonLevel = static_cast<uint8_t>(extractInt(recJson, "level"));
        uint8_t jsonNameLength = static_cast<uint8_t>(extractInt(recJson, "name_length"));
        std::string jsonEncoded = extractString(recJson, "encoded_name");
        std::string jsonDecoded = extractString(recJson, "decoded_name");
        if (rawScore != jsonScore || rawNameLength != jsonNameLength || jsonLevel != 0 ||
            rawEncoded != jsonEncoded || rawDecoded != jsonDecoded ||
            store.records()[i].score != rawScore || store.records()[i].level != 0 ||
            store.records()[i].nameLength != rawNameLength ||
            store.records()[i].name != rawDecoded) {
            throw std::runtime_error("RECS.DAT raw/json record mismatch");
        }
        if (i != 0 && rawScore > previousScore) {
            throw std::runtime_error("RECS.DAT scores are no longer descending");
        }
        previousScore = rawScore;
        scoreSum += rawScore;
        if (rawNameLength == 8) ++nameLength8Count;
        if (rawDecoded == "aga") ++decodedAgaCount;
        if (rawEncoded == "aga:::::") ++encodedColonPaddedCount;
    }
    if (scoreSum != 3508890 || byteSum != 6047 ||
        weightedSum != 278918 || xorValue != 0xdd ||
        nameLength8Count != 7 || decodedAgaCount != 7 ||
        encodedColonPaddedCount != 7) {
        throw std::runtime_error("RECS.DAT raw aggregate changed");
    }

    std::cout << "records_raw_roundtrip=ok raw_size=" << rawBytes.size()
              << " count=" << static_cast<int>(rawCount)
              << " record_size=" << kRecordSize
              << " score_sum=" << scoreSum
              << " top=" << store.records().front().score
              << " cutoff=" << store.records().back().score
              << " name_length8_count=" << nameLength8Count
              << " decoded_aga=" << decodedAgaCount
              << " encoded_colon_padded=" << encodedColonPaddedCount
              << " byte_sum=" << byteSum
              << " weighted_sum=" << weightedSum
              << " xor=0x" << std::hex << std::setw(2) << std::setfill('0')
              << static_cast<int>(xorValue) << std::dec << std::setfill(' ')
              << '\n';
}

void UiDiagnostics::debugRecordEntryStaticModel() {
    const OriginalImage image("record entry scan");
    constexpr uint16_t kTemplate = 0x183c;
    constexpr uint16_t kRoutineStart = 0x1845;
    constexpr uint16_t kPromptSound = 0x1857;
    constexpr uint16_t kBackspaceCheck = 0x1a07;
    constexpr uint16_t kEnterCheck = 0x1a3a;
    constexpr uint16_t kCommitSound = 0x1a44;
    constexpr uint16_t kRecordShift = 0x1a76;
    constexpr uint16_t kStoredRecordPointer = 0x1a9e;
    constexpr uint16_t kNameCopy = 0x1aab;
    constexpr uint16_t kScoreWrite = 0x1ac0;
    constexpr uint16_t kRoutineRet = 0x1ad6;

    image.require(kTemplate, "08 3a 3a 3a 3a 3a 3a 3a 3a",
                 "record empty-name template");
    image.require(kRoutineStart, "55 89 e5 b8 10 02 9a df 04 20 09",
                 "record entry prologue");
    image.require(kPromptSound,
                 "c7 06 74 20 78 00 c6 06 9f 79 0b e8 f5 fd",
                 "record prompt sound request");
    image.require(kBackspaceCheck, "80 3e 58 20 08",
                 "record backspace key check");
    image.require(kEnterCheck, "80 3e 58 20 0d 74 03 e9 3c ff",
                 "record enter key check");
    image.require(kCommitSound,
                 "c7 06 74 20 08 00 c6 06 9f 79 0b e8 08 fc",
                 "record commit sound request");
    image.require(kRecordShift,
                 "6b f8 0d 81 c7 f7 1a 1e 57 6b 3e 82 20 0d "
                 "81 c7 f7 1a 1e 57 6a 0d 9a 0e 09 20 09",
                 "record table shift copy");
    image.require(kStoredRecordPointer, "6b f8 0d 81 c7 f7 1a",
                 "record stored pointer stride");
    image.require(kNameCopy,
                 "8d 7e f0 16 57 c4 7e ec 81 c7 04 00 06 57 "
                 "6a 08 9a f4 09 20 09",
                 "record name copy");
    image.require(kScoreWrite,
                 "8b 46 08 8b 56 0a c4 7e ec 26 89 05 26 89 55 02",
                 "record score dword write");
    image.require(kRoutineRet - 3, "c9 c2 08 00", "record entry return");

    int strideImulCount = image.count("6b f8 0d", kRoutineStart, kRoutineRet + 1);
    int copy13Count = image.count("6a 0d 9a 0e 09 20 09", kRoutineStart, kRoutineRet + 1);
    int copy8Count = image.count("6a 08 9a f4 09 20 09", kRoutineStart, kRoutineRet + 1);
    if (strideImulCount != 3 || copy13Count != 1 || copy8Count != 2) {
        throw std::runtime_error("record entry stride/copy model changed");
    }

    std::cout << "record_entry_static_model=ok"
              << " routine=" << hex4(kRoutineStart) << ".." << hex4(kRoutineRet)
              << " template=" << hex4(kTemplate)
              << " template_len=8"
              << " template_byte=0x3a"
              << " record_stride=13"
              << " stride_imuls=" << strideImulCount
              << " shift_copy_bytes=13"
              << " shift_copies=" << copy13Count
              << " name_offset=4"
              << " name_copy_bytes=8"
              << " name_copies=" << copy8Count
              << " score_offset=0"
              << " score_bytes=4"
              << " backspace_key=0x08"
              << " enter_key=0x0d"
              << " prompt_sound=0x0078/p11"
              << " commit_sound=0x0008/p11\n";
}

void UiDiagnostics::debugEndFlowStaticModel() {
    const OriginalImage image("end-flow scan");

    image.require(0x1ae1, "09 67 61 6d 65 20 6f 76 65 72",
                 "game-over string");
    image.require(0x1aeb, "0d 65 63 63 65 6c 6c 65 6e 74 65 3e 3e 3e",
                 "completed-game title string");
    image.require(0x1af9,
                 "17 68 61 69 20 63 6f 6d 70 6c 65 74 61 74 6f "
                 "20 69 6c 20 67 69 6f 63 6f",
                 "completed-game body string");
    image.require(kEndFlowDispatcherStart,
                 "55 89 e5 b8 0c 03 9a df 04 20 09 81 ec 0c 03",
                 "end-flow dispatcher prologue");
    image.require(0x1b63,
                 "8a 46 04 3c 01 75 1e 6a 3c 6a 4d bf e1 1a",
                 "end-flow mode-1 branch");
    image.require(0x1b88,
                 "3c 02 75 3d 6a 3c 6a 37 bf eb 1a",
                 "end-flow mode-2 branch");
    image.require(0x1bc4, "c6 06 8c 20 01", "completed-game flag write");
    image.require(0x1bf8,
                 "c7 46 fc 01 00 eb 03 ff 46 fc 83 7e fc 01 75 13 "
                 "b8 5a 78 8c da a3 b6 78 89 16 b8 78 c6 06 58 "
                 "20 31 eb 11 b8 88 78 8c da a3 b6 78 89 16 b8 "
                 "78 c6 06 58 20 32",
                 "end-flow player score pointer setup");
    image.require(0x1c4b,
                 "83 bb f2 fe 00 7f 0f 7d 03 e9 98 00 83 bb f0 "
                 "fe 00 77 03 e9 8e 00",
                 "end-flow nonpositive-score display skip");
    image.require(0x1cf8, "9a 0f 03 4a 08 a2 58 20",
                 "end-flow key wait");
    image.require(0x1d00, "c7 46 fc 01 00 eb 03 ff 46 fc",
                 "end-flow record loop");
    image.require(0x1d18,
                 "3b 16 54 1b 7f 08 7c 1b 3b 06 52 1b 72 15",
                 "end-flow seventh-record cutoff compare");
    image.require(0x1d2c,
                 "ff b3 f2 fe ff b3 f0 fe ff 76 fc 55 e8 0a fb",
                 "end-flow record-entry call setup");
    image.require(0x1d3b, "83 7e fc 02 75 c6 c9 c2 02 00",
                 "end-flow record loop return");
    const auto recordEntryTarget = image.nearCall(0x1d38);
    if (!recordEntryTarget) throw std::runtime_error("end-flow record-entry call is not a near call");
    if (*recordEntryTarget != 0x1845) {
        throw std::runtime_error("end-flow record-entry target changed");
    }

    std::cout << "end_flow_static_model=ok"
              << " routine=" << hex4(kEndFlowDispatcherStart)
              << ".." << hex4(kEndFlowDispatcherRet)
              << " game_over_string=0x1ae1"
              << " completed_strings=0x1aeb,0x1af9"
              << " mode_param=bp+4"
              << " completed_flag=0x208c"
              << " player_score_ptrs=0x785a,0x7888"
              << " player_markers=0x31,0x32"
              << " key_latch=0x2058"
              << " record_cutoff=0x1b52/0x1b54"
              << " record_stride=13"
              << " record_entry_call=" << hex4(*recordEntryTarget)
              << " signed_cutoff=1 inclusive_cutoff=1 acknowledgement_before_records=1"
              << " player_order=1,2\n";
}
}
