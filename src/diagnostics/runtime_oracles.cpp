#include "diagnostics/runtime_oracles.hpp"
#include "diagnostics/hex.hpp"
#include "gameplay/damage_layout.hpp"
#include "resources/io.hpp"

#include <algorithm>
#include <array>
#include <charconv>
#include <cctype>
#include <cstdint>
#include <format>
#include <functional>
#include <initializer_list>
#include <iostream>
#include <iterator>
#include <map>
#include <optional>
#include <ranges>
#include <regex>
#include <span>
#include <sstream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

namespace lezac::diagnostics {
namespace {

struct InvalidCapture : std::runtime_error {
    using std::runtime_error::runtime_error;
};

[[noreturn]] void fail(const std::string& reason) { throw InvalidCapture(reason); }

std::string bareHex4(uint16_t value) { return std::format("{:04x}", value); }
std::string bareHex2(uint8_t value) { return std::format("{:02x}", value); }

std::string_view trim(std::string_view value) {
    while (!value.empty() && std::isspace(static_cast<unsigned char>(value.front()))) value.remove_prefix(1);
    while (!value.empty() && std::isspace(static_cast<unsigned char>(value.back()))) value.remove_suffix(1);
    return value;
}

std::string_view withoutHexPrefix(std::string_view value) {
    return value.starts_with("0x") || value.starts_with("0X") ? value.substr(2) : value;
}

std::optional<uint16_t> hexValue(std::string_view token) {
    if (token.empty() || token.size() > 4) return std::nullopt;
    uint16_t value{};
    const auto [end, error] = std::from_chars(token.data(), token.data() + token.size(), value, 16);
    if (error != std::errc{} || end != token.data() + token.size()) return std::nullopt;
    return value;
}

uint16_t parseHex16(std::string_view token, std::string_view field) {
    if (auto value = hexValue(token)) return *value;
    fail(std::format("bad_hex16 field={} token={}", field, token));
}

uint8_t parseHexByte(std::string_view token, uint16_t address) {
    if (auto value = hexValue(token); token.size() == 2 && value) return static_cast<uint8_t>(*value);
    fail(std::format("non_hex_byte token={} address={:04x}", token, address));
}

int parseInt(const std::string& token, const std::string& field, bool bounded = false) {
    try {
        size_t end = 0;
        // Visual records require an int. Other captures narrow a base-0 long.
        const auto value = bounded ? std::stoi(token, &end, 0) : std::stol(token, &end, 0);
        if (end == token.size()) return static_cast<int>(value);
    } catch (const std::logic_error&) {
        // Report both invalid and out-of-range values in the capture's format.
    }
    fail("bad_int field=" + field + " token=" + token);
}

struct Record {
    std::string name;
    bool visual;
    std::map<std::string, std::string> fields;

    Record(const std::string& line, bool isVisual) : visual(isVisual) {
        std::istringstream input(line);
        input >> name;
        for (const auto& token : std::views::istream<std::string>(input)) {
            const auto eq = token.find('=');
            if (eq == std::string::npos || eq == 0 || eq + 1 == token.size())
                fail(std::format("{} record={} token={}", visual ? "bad_record_token" : "bad_field", name, token));
            fields[token.substr(0, eq)] = token.substr(eq + 1);
        }
        if (visual && fields.empty()) fail("record_without_fields record=" + name);
    }

    const std::string& get(const std::string& key) const {
        if (const auto it = fields.find(key); it != fields.end()) return it->second;
        if (visual) fail(name + "_" + key + "_missing");
        fail("missing_field record=" + name + " field=" + key);
    }

    int integer(const std::string& key, std::optional<int> fallback = {}) const {
        if (fallback && !fields.contains(key)) return *fallback;
        return parseInt(get(key), name + "." + key, visual);
    }

    uint16_t hex(const std::string& key) const {
        return parseHex16(withoutHexPrefix(get(key)), name + "." + key);
    }
};

enum class Format { Frame, Visual, Actor, Sound, Explosion };

struct RuntimeOracle {
    std::string path, fixture;
    std::optional<uint16_t> runtimeCs, runtimeDs;
    std::optional<std::string> scenario;
    std::optional<int> level;
    bool tempCopy = false, visualClaim = false;
    std::vector<uint16_t> breaks, freezes;
    std::vector<std::optional<uint8_t>> memory;
    size_t dumpBytes = 0;

    explicit RuntimeOracle(const std::string& file) : path(file) {
        fixture = path.substr(path.find_last_of("/\\") + 1);
        fixture = fixture.substr(0, fixture.find_last_of('.'));
    }

    using OnRecord = std::function<void(Record)>;
    using OnKey = std::function<void(const std::string&, const std::string&)>;
    void read(Format format, std::initializer_list<std::string_view> records = {},
              OnRecord onRecord = {}, OnKey onKey = {});

    void requireBreaks(std::span<const uint16_t> offsets) const {
        for (const auto offset : offsets) {
            if (!std::ranges::contains(breaks, offset))
                fail("missing_breakpoint offset=" + bareHex4(offset));
        }
    }

    uint8_t requireByte(uint16_t address) const {
        if (!memory[address]) fail("missing_byte address=" + bareHex4(address));
        return *memory[address];
    }

    uint16_t requireLe16(uint16_t address) const {
        return static_cast<uint16_t>(requireByte(address) |
                                     (requireByte(static_cast<uint16_t>(address + 1)) << 8));
    }

    bool bytesPresent(uint16_t address, size_t count) const {
        return address + count <= memory.size() &&
               std::ranges::all_of(std::span(memory).subspan(address, count),
                                   [](const auto& byte) { return byte.has_value(); });
    }

    std::array<uint8_t, 4> frameRow(uint16_t address) const {
        std::array<uint8_t, 4> row{};
        for (auto& byte : row) byte = requireByte(address++);
        return row;
    }

    void debugState2RuntimeFrameOracle();
    void debugVisualTableOracle();
    void debugBehavior4RuntimeOracle();
    void debugActorUpdateRuntimeOracle();
    void debugContactScannerRuntimeOracle();
    void debugSoundCallsiteOracle();
    void debugExplosionPlaybackOracle();
};

void RuntimeOracle::read(Format format, std::initializer_list<std::string_view> records,
                         OnRecord onRecord, OnKey onKey) {
    static const std::regex keyRe("^([A-Za-z0-9_]+)=(.*)$");
    static const std::regex breakRe(
        "^break\\s+ghidra=([0-9A-Fa-f]{4}):([0-9A-Fa-f]{4})\\s+"
        "runtime=([0-9A-Fa-f]{4}):([0-9A-Fa-f]{4})\\s+label=([^\\s]+).*$");
    static const std::regex dumpRe("^dump\\s+DS:([0-9A-Fa-f]{4}).*$");
    static const std::regex rowRe("^([0-9A-Fa-f]{4}):([0-9A-Fa-f]{4})\\s+(.+)$");
    const bool allowPrefix = format == Format::Visual || format == Format::Sound;
    const bool needsLevel = format == Format::Actor || format == Format::Sound;
    if (format != Format::Actor) memory.resize(0x10000);
    std::optional<uint16_t> currentDump;
    std::istringstream lines(resources::readTextFile(path));

    // Parse in file order: misplaced rows and bad records must fail before later metadata.
    for (std::string line; std::getline(lines, line);) {
        line = trim(line);
        if (line.empty() || line.front() == '#') continue;
        std::smatch match;
        if (std::regex_match(line, match, keyRe)) {
            const auto key = match[1].str();
            const std::string value(trim(match[2].str()));
            if (key == "runtime_cs" || key == "runtime_ds") {
                auto& segment = key == "runtime_cs" ? runtimeCs : runtimeDs;
                segment = parseHex16(allowPrefix ? withoutHexPrefix(value) : std::string_view(value), key);
            } else if (key == "temp_copy") tempCopy = value == "1";
            else if (key == "visual_claim") visualClaim = value != "0";
            else if (key == "scenario") scenario = value;
            else if (key == "level" && needsLevel) level = parseInt(value, key);
            else if (onKey) onKey(key, value);
        } else if (std::regex_match(line, match, breakRe)) {
            if (!runtimeCs) fail("runtime_cs_missing_before_break");
            const auto segment = parseHex16(match[1].str(), "ghidra");
            const auto offset = parseHex16(match[2].str(), "ghidra");
            const auto cs = parseHex16(match[3].str(), "runtime");
            const auto ip = parseHex16(match[4].str(), "runtime");
            if (segment != 0x1000)
                fail("breakpoint_ghidra_segment expected=0x1000 actual=" + hex4(segment));
            if (cs != *runtimeCs)
                fail("breakpoint_segment_mismatch expected=" + hex4(*runtimeCs) + " actual=" + hex4(cs));
            if (ip != offset)
                fail("breakpoint_offset_mismatch expected=" + bareHex4(offset) + " actual=" + bareHex4(ip));
            breaks.push_back(offset);
            if (line.contains("observed=runtime_child_memory_freeze_observed") ||
                line.contains("observed=instrumented_temp_copy_freeze_observed"))
                freezes.push_back(offset);
        } else if (std::regex_match(line, match, dumpRe)) {
            currentDump = parseHex16(match[1].str(), "dump");
        } else if (std::regex_match(line, match, rowRe)) {
            if (!currentDump) fail("dump_row_without_header");
            if (!runtimeDs) fail("runtime_ds_missing_before_dump");
            const auto segment = parseHex16(match[1].str(), "row_segment");
            auto address = parseHex16(match[2].str(), "row_address");
            if (segment != *runtimeDs)
                fail("dump_segment_mismatch expected=" + hex4(*runtimeDs) + " actual=" + hex4(segment) +
                     " address=" + bareHex4(address));
            if (address < *currentDump)
                fail("dump_address_before_header header=" + bareHex4(*currentDump) + " address=" + bareHex4(address));
            std::istringstream bytes(match[3].str());
            for (const auto& token : std::views::istream<std::string>(bytes)) {
                const auto byte = parseHexByte(token, address);
                if (!memory.empty()) memory[address] = byte;
                ++address;
                ++dumpBytes;
            }
        } else {
            const auto space = line.find(' ');
            if (space == std::string::npos || !std::ranges::contains(records, std::string_view(line).substr(0, space)))
                fail("unrecognized_line");
            onRecord(Record(line, format == Format::Visual));
        }
    }

    if (!runtimeCs) fail("runtime_cs_missing");
    if (!runtimeDs) fail("runtime_ds_missing");
    if (needsLevel && !scenario) fail("scenario_missing");
    if (needsLevel && !level) fail("level_missing");
    if ((needsLevel || format == Format::Visual) && visualClaim) fail("visual_claim_not_supported");
    if (format == Format::Visual && !scenario) fail("scenario_missing");
}

constexpr uint16_t kFrameEntryBase = 0xc322;

std::string rowString(const std::array<uint8_t, 4>& row) {
    return std::format("{:02x},{:02x},{:02x},{:02x}", row[0], row[1], row[2], row[3]);
}

void RuntimeOracle::debugState2RuntimeFrameOracle() {
    read(Format::Frame);
    if (breaks.empty()) fail("breakpoints_missing");

    uint8_t deathCursor = requireByte(0x006a);
    uint8_t deathStart = requireByte(0x006c);
    uint8_t deathEnd = requireByte(0x006d);
    if (deathEnd < deathStart) {
        fail("death_frame_range_reversed start=" + hex2(deathStart) +
             " end=" + hex2(deathEnd));
    }

    const auto firstEntry = static_cast<uint16_t>(kFrameEntryBase + deathStart * 4);
    const auto lastEntry = static_cast<uint16_t>(kFrameEntryBase + deathEnd * 4);
    const int frameRows = deathEnd - deathStart + 1;
    const auto firstRow = rowString(frameRow(firstEntry));
    const auto lastRow = rowString(frameRow(lastEntry));
    std::array<std::string, 4> columns;
    std::string rows;
    for (int frame = deathStart; frame <= deathEnd; ++frame) {
        const auto entry = static_cast<uint16_t>(kFrameEntryBase + frame * 4);
        const auto row = frameRow(entry);
        if (!rows.empty()) rows += ';';
        rows += std::format("{:02x}@{:04x}:{}", frame, entry, rowString(row));
        for (auto [column, byte] : std::views::zip(columns, row)) {
            if (!column.empty()) column += ',';
            column += bareHex2(byte);
        }
    }
    const auto effectX = requireLe16(0xc21e);
    const auto effectY = requireLe16(0xc220);

    std::cout << "state2_runtime_frame_oracle=ok fixture=" << fixture
              << " runtime_cs=" << hex4(*runtimeCs)
              << " runtime_ds=" << hex4(*runtimeDs)
              << " death_cursor=" << hex2(deathCursor)
              << " death_start=" << hex2(deathStart)
              << " death_end=" << hex2(deathEnd)
              << " table_entry_base=0xc322"
              << " first_entry_addr=" << hex4(firstEntry)
              << " frame_rows=" << frameRows
              << " first_row=" << firstRow
              << " last_row=" << lastRow
              << " rows=" << rows
              << " row0_sequence=" << columns[0]
              << " row1_sequence=" << columns[1]
              << " row2_sequence=" << columns[2]
              << " row3_sequence=" << columns[3]
              << " effect0_xy=" << hex4(effectX) << ',' << hex4(effectY)
              << " breaks=" << breaks.size()
              << " temp_copy=" << int(tempCopy)
              << " visual_claim=0\n";
}

std::array<uint8_t, 4> parseRowBytes(const std::string& value) {
    std::array<uint8_t, 4> bytes{};
    std::istringstream input(value);
    uint16_t index = 0;
    for (std::string token; std::getline(input, token, ','); ++index) {
        if (index >= bytes.size()) fail("too_many_row_bytes field=visual.row");
        bytes[index] = parseHexByte(withoutHexPrefix(trim(token)), index);
    }
    if (index != bytes.size()) fail("row_byte_count field=visual.row");
    return bytes;
}

std::string normalizeBank(std::string bank) {
    std::ranges::transform(bank, bank.begin(), [](unsigned char ch) {
        return static_cast<char>(std::toupper(ch));
    });
    if (bank == "BOMOMIMK.SPR" || bank == "PROVA.SPR" || bank == "FONTS.SPR")
        bank.resize(bank.size() - 4);
    if (bank != "BOMOMIMK" && bank != "PROVA" && bank != "FONTS")
        fail("unknown_sprite_bank value=" + bank);
    return bank;
}

std::string summarize(const auto& rows, char separator, auto describe) {
    std::string summary;
    for (const auto& row : rows) {
        if (!summary.empty()) summary += separator;
        summary += describe(row);
    }
    return summary;
}

void RuntimeOracle::debugVisualTableOracle() {
    std::optional<Record> actor;
    std::vector<Record> visualRecords, effectBeforeRecords, effectAfterRecords;
    read(Format::Visual, {"actor", "visual", "effect_before", "effect_after"}, [&](Record row) {
        if (row.name == "actor") actor = std::move(row);
        else if (row.name == "visual") visualRecords.push_back(std::move(row));
        else if (row.name == "effect_before") effectBeforeRecords.push_back(std::move(row));
        else effectAfterRecords.push_back(std::move(row));
    });

    std::vector<uint16_t> requiredBreaks;
    if (scenario == "state2_death_table_consumption") {
        requiredBreaks = {0x3108, 0x6053, 0x6148, 0x7c89, 0x7ddf};
    } else if (scenario == "monster_death_impact_frame") {
        requiredBreaks = {0x74a6, 0x7513};
    } else if (scenario == "bonus_reward_drop_frame") {
        requiredBreaks = {0x6e4b, 0x6f8d};
    } else if (scenario == "two_player_panel_art" ||
               scenario == "records_menu_cursor") {
        requiredBreaks = {0x1b14, 0x1d42};
    } else {
        fail("unknown_scenario value=" + *scenario);
    }
    requireBreaks(requiredBreaks);

    if (!actor) fail("actor_missing");
    if (visualRecords.empty()) fail("visual_missing");
    if (effectBeforeRecords.empty()) fail("effect_before_missing");
    if (effectAfterRecords.empty()) fail("effect_after_missing");
    const auto checkCount = [&](size_t count, std::string_view field) {
        if (count != 1 && count != visualRecords.size())
            fail(std::format("{}_count_mismatch expected=1_or_{} actual={}", field, visualRecords.size(), count));
    };
    checkCount(effectBeforeRecords.size(), "effect_before");
    checkCount(effectAfterRecords.size(), "effect_after");
    if (effectBeforeRecords.size() != effectAfterRecords.size()) {
        fail("effect_count_shape_mismatch before=" +
             std::to_string(effectBeforeRecords.size()) + " after=" +
             std::to_string(effectAfterRecords.size()));
    }
    const auto actorSlot = actor->integer("slot");
    const auto actorState = actor->integer("state");
    const auto animCurrent = static_cast<uint8_t>(actor->hex("anim_current"));
    const auto animFirst = static_cast<uint8_t>(actor->hex("anim_first"));
    const auto animLast = static_cast<uint8_t>(actor->hex("anim_last"));
    const auto animMode = actor->integer("anim_mode");

    struct VisualSummary {
        uint8_t frame;
        uint16_t rowAddress;
        std::array<uint8_t, 4> row;
        std::string bank;
        int spriteIndex;
        std::string spriteSource;
        int drawDx, drawDy;
    };
    std::vector<VisualSummary> parsedRows;
    parsedRows.reserve(visualRecords.size());
    for (const auto& visual : visualRecords) {
        const auto visualFrame = static_cast<uint8_t>(visual.hex("frame"));
        if (parsedRows.empty()) {
            if (visualFrame != animCurrent) {
                fail("visual_frame_mismatch actor=" + hex2(animCurrent) +
                     " visual=" + hex2(visualFrame));
            }
        } else {
            uint8_t expectedNext =
                static_cast<uint8_t>(parsedRows.back().frame + 1u);
            if (visualFrame != expectedNext) {
                fail("visual_frame_sequence_mismatch expected=" +
                     hex2(expectedNext) + " actual=" + hex2(visualFrame));
            }
        }
        if (visualFrame < animFirst || visualFrame > animLast) {
            fail("visual_frame_out_of_range range=" + hex2(animFirst) +
                 ".." + hex2(animLast) + " visual=" + hex2(visualFrame));
        }
        const auto rowAddress = visual.hex("row_addr");
        const auto expectedRowAddress = static_cast<uint16_t>(kFrameEntryBase + visualFrame * 4);
        if (rowAddress != expectedRowAddress) {
            fail("row_addr_mismatch expected=" + hex4(expectedRowAddress) +
                 " actual=" + hex4(rowAddress));
        }
        if (!visual.fields.contains("row") && visual.fields.contains("sprite_index"))
            fail("visual_row_missing_for_sprite");
        const auto claimedRow = parseRowBytes(visual.get("row"));
        const auto memoryRow = frameRow(rowAddress);
        if (claimedRow != memoryRow) {
            fail("visual_row_mismatch expected=" + rowString(memoryRow) +
                 " actual=" + rowString(claimedRow));
        }

        const auto bank = normalizeBank(visual.get("bank"));
        const auto spriteIndex = visual.integer("sprite_index");
        if (spriteIndex < 0 || spriteIndex >= (bank == "FONTS" ? 68 : 91)) {
            fail("sprite_index_out_of_range bank=" + bank +
                 " index=" + std::to_string(spriteIndex));
        }
        const auto spriteSource = visual.fields.contains("sprite_source") ? visual.get("sprite_source") : "runtime";
        if (spriteSource == "row_byte0" || spriteSource == "row_byte3") {
            const int index = spriteSource == "row_byte0" ? 0 : 3;
            if (spriteIndex != claimedRow[index])
                fail(std::format("sprite_index_row{0}_mismatch row{0}={1} sprite_index={2}",
                                 index, claimedRow[index], spriteIndex));
        } else if (spriteSource != "runtime_draw_call" && spriteSource != "static_table") {
            fail("bad_sprite_source value=" + spriteSource);
        }
        if (!parsedRows.empty() && bank != parsedRows.front().bank) {
            fail("visual_bank_changed first=" + parsedRows.front().bank +
                 " actual=" + bank);
        }
        if (!parsedRows.empty() &&
            spriteSource != parsedRows.front().spriteSource) {
            fail("visual_sprite_source_changed first=" +
                 parsedRows.front().spriteSource + " actual=" +
                 spriteSource);
        }

        parsedRows.push_back({visualFrame, rowAddress, memoryRow, bank, spriteIndex, spriteSource,
                              visual.integer("draw_dx"), visual.integer("draw_dy")});
    }

    struct EffectSummary {
        int slot;
        uint16_t beforeX, beforeY, afterX, afterY;
        uint8_t afterFrame;
    };
    std::vector<EffectSummary> effects;
    for (auto [before, after] : std::views::zip(effectBeforeRecords, effectAfterRecords)) {
        const auto expectedFrame = parsedRows[effects.size()].frame;
        const auto slot = before.integer("slot");
        const auto afterSlot = after.integer("slot");
        if (slot != afterSlot) fail(std::format("effect_slot_changed before={} after={}", slot, afterSlot));
        const auto beforeX = before.hex("x"), beforeY = before.hex("y");
        const auto afterX = after.hex("x"), afterY = after.hex("y");
        const auto beforeFrame = static_cast<uint8_t>(before.hex("frame"));
        const auto afterFrame = static_cast<uint8_t>(after.hex("frame"));
        if (beforeFrame != expectedFrame)
            fail("effect_before_frame_mismatch expected=" + hex2(expectedFrame) + " actual=" + hex2(beforeFrame));
        if (afterFrame != expectedFrame)
            fail("effect_after_frame_mismatch expected=" + hex2(expectedFrame) + " actual=" + hex2(afterFrame));
        effects.push_back({slot, beforeX, beforeY, afterX, afterY, afterFrame});
    }

    const auto& firstRow = parsedRows.front();
    const auto& firstEffect = effects.front();
    std::cout << "visual_table_oracle=ok fixture=" << fixture
              << " scenario=" << *scenario
              << " runtime_cs=" << hex4(*runtimeCs)
              << " runtime_ds=" << hex4(*runtimeDs)
              << " actor_slot=" << actorSlot
              << " actor_state=" << actorState
              << " anim_current=" << hex2(animCurrent)
              << " anim_range=" << hex2(animFirst) << ".."
              << hex2(animLast)
              << " anim_mode=" << animMode;
    if (parsedRows.size() == 1) {
        std::cout << " visual_frame=" << hex2(firstRow.frame)
                  << " row_addr=" << hex4(firstRow.rowAddress)
                  << " row=" << rowString(firstRow.row)
                  << " bank=" << firstRow.bank
                  << " sprite_index=" << firstRow.spriteIndex
                  << " sprite_source=" << firstRow.spriteSource
                  << " draw_offset=" << firstRow.drawDx << ',' << firstRow.drawDy;
    } else {
        std::cout << " visual_rows=" << parsedRows.size()
                  << " visual_frames=" << hex2(firstRow.frame) << ".." << hex2(parsedRows.back().frame)
                  << " rows=" << summarize(parsedRows, ';', [](const auto& row) {
                         return std::format("{:02x}@{:04x}:{}", row.frame, row.rowAddress, rowString(row.row));
                     })
                  << " bank=" << firstRow.bank
                  << " sprite_indices=" << summarize(parsedRows, ',', [](const auto& row) {
                         return std::to_string(row.spriteIndex);
                     })
                  << " sprite_source=" << firstRow.spriteSource
                  << " draw_offsets=" << summarize(parsedRows, ';', [](const auto& row) {
                         return std::format("{},{}", row.drawDx, row.drawDy);
                     });
    }
    std::cout << " effect_slot=" << firstEffect.slot
              << " effect_before_xy=" << hex4(firstEffect.beforeX) << ',' << hex4(firstEffect.beforeY)
              << " effect_after_xy=" << hex4(firstEffect.afterX) << ',' << hex4(firstEffect.afterY)
              << (parsedRows.size() == 1 ? " effect_after_frame=" : " effect_after_frames=")
              << summarize(effects, ',', [](const auto& effect) { return hex2(effect.afterFrame); })
              << " breaks=" << breaks.size() << " temp_copy=" << int(tempCopy) << " visual_claim=0\n";
}

struct ContactRecord {
    bool present = false;
    int subjectSlot, otherSlot, flagsBefore, flagsAfter, contact;
    int playerContact, monsterContact, objectContact, damagePending, overlapX, overlapY;
};

ContactRecord parseContact(const Record& row, bool requireOverlap) {
    return {true, row.integer("subject_slot"), row.integer("other_slot"),
            row.integer("flags_before"), row.integer("flags_after"), row.integer("contact"),
            row.integer("player_contact"), row.integer("monster_contact"), row.integer("object_contact"),
            row.integer("damage_pending"), requireOverlap ? row.integer("overlap_x") : 0,
            requireOverlap ? row.integer("overlap_y") : 0};
}

void RuntimeOracle::debugBehavior4RuntimeOracle() {
    struct Spawner {
        bool present = false;
        int index, behavior, ai0, ai1, ai2, hp, spawnTimer;
    } spawner{};
    struct Actor {
        bool present = false;
        int slot, behavior, x, y, vx8, vy8, motionTimer, target, hp, dead;
    } actorBefore{}, actorAfter{};
    struct Players {
        bool present = false;
        int p1Dead, p2Dead, p1State, p2State, targetBefore, targetAfter;
    } players{};

    read(Format::Actor, {"spawner", "actor_before", "actor_after", "players"}, [&](const Record& row) {
        if (row.name == "spawner") {
            spawner = {true, row.integer("index"), row.integer("behavior"), row.integer("ai0"),
                       row.integer("ai1"), row.integer("ai2"), row.integer("hp"), row.integer("spawn_timer", 0)};
        } else if (row.name == "players") {
            players = {true, row.integer("p1_dead"), row.integer("p2_dead"), row.integer("p1_state"),
                       row.integer("p2_state"), row.integer("target_before"), row.integer("target_after")};
        } else {
            auto& actor = row.name == "actor_after" ? actorAfter : actorBefore;
            actor = {true, row.integer("slot"), row.integer("behavior"), row.integer("x"), row.integer("y"),
                     row.integer("vx8"), row.integer("vy8"), row.integer("motion_timer"), row.integer("target"),
                     row.integer("hp"), row.integer("dead")};
        }
    });
    if (!spawner.present) fail("spawner_missing");
    if (!actorBefore.present) fail("actor_before_missing");
    if (!actorAfter.present) fail("actor_after_missing");
    if (!players.present) fail("players_missing");
    constexpr std::array<uint16_t, 6> kRequiredOffsets{
        0x7a6b, 0x7c2c, 0x70d7, 0x714f, 0x73e5, 0x741b};
    requireBreaks(kRequiredOffsets);
    if (spawner.behavior != 4) {
        fail("spawner_behavior_not_4 actual=" +
             std::to_string(spawner.behavior));
    }
    if (actorBefore.behavior != 4) {
        fail("actor_before_behavior_not_4 actual=" +
             std::to_string(actorBefore.behavior));
    }
    if (actorAfter.behavior != 4) {
        fail("actor_after_behavior_not_4 actual=" +
             std::to_string(actorAfter.behavior));
    }
    if (actorBefore.slot != actorAfter.slot) {
        fail("actor_slot_changed before=" + std::to_string(actorBefore.slot) +
             " after=" + std::to_string(actorAfter.slot));
    }
    if (players.targetBefore != actorBefore.target) {
        fail("target_before_mismatch actor=" +
             std::to_string(actorBefore.target) + " players=" +
             std::to_string(players.targetBefore));
    }
    if (players.targetAfter != actorAfter.target) {
        fail("target_after_mismatch actor=" +
             std::to_string(actorAfter.target) + " players=" +
             std::to_string(players.targetAfter));
    }

    std::cout << "behavior4_runtime_oracle=ok fixture=" << fixture
              << " scenario=" << *scenario
              << " level=" << *level
              << " runtime_cs=" << hex4(*runtimeCs)
              << " runtime_ds=" << hex4(*runtimeDs)
              << " spawner_index=" << spawner.index
              << " spawner_behavior=" << spawner.behavior
              << " spawner_ai=" << spawner.ai0 << ',' << spawner.ai1
              << ',' << spawner.ai2
              << " spawner_hp=" << spawner.hp
              << " actor_slot=" << actorAfter.slot
              << " before_xy=" << hex4(actorBefore.x) << ',' << hex4(actorBefore.y)
              << " after_xy=" << hex4(actorAfter.x) << ',' << hex4(actorAfter.y)
              << " velocity8=" << actorAfter.vx8 << ',' << actorAfter.vy8
              << " motion_timer=" << actorAfter.motionTimer
              << " target_before=" << actorBefore.target
              << " target_after=" << actorAfter.target
              << " players_dead=" << players.p1Dead << ',' << players.p2Dead
              << " breaks=" << breaks.size()
              << " dump_bytes=" << dumpBytes
              << " temp_copy=" << int(tempCopy)
              << " visual_claim=0\n";
}

void RuntimeOracle::debugActorUpdateRuntimeOracle() {
    struct Actor {
        bool present = false;
        int slot, behavior, kind, state, x, y, vx8, vy8, hp, flags, contact, onGround;
    } actorBefore{}, actorAfter{};
    struct TileProbe {
        bool present = false;
        int tileX, tileY, tile, object, passable, standable;
    } tileProbe{};
    ContactRecord contactScan{};

    read(Format::Actor, {"actor_before", "actor_after", "contact_scan", "tile_probe"}, [&](const Record& row) {
        if (row.name == "contact_scan") {
            contactScan = parseContact(row, false);
        } else if (row.name == "tile_probe") {
            tileProbe = {true, row.integer("tile_x"), row.integer("tile_y"), row.integer("tile"),
                         row.integer("object"), row.integer("passable"), row.integer("standable")};
        } else {
            auto& actor = row.name == "actor_after" ? actorAfter : actorBefore;
            actor = {true, row.integer("slot"), row.integer("behavior"), row.integer("kind"), row.integer("state"),
                     row.integer("x"), row.integer("y"), row.integer("vx8"), row.integer("vy8"),
                     row.integer("hp"), row.integer("flags"), row.integer("contact"), row.integer("on_ground", 0)};
        }
    });
    if (!actorBefore.present) fail("actor_before_missing");
    if (!actorAfter.present) fail("actor_after_missing");
    if (!contactScan.present) fail("contact_scan_missing");
    if (!tileProbe.present) fail("tile_probe_missing");
    constexpr std::array<uint16_t, 4> kRequiredOffsets{
        0x5cb0, 0x604f, 0x6053, 0x777f};
    requireBreaks(kRequiredOffsets);
    if (actorBefore.slot != actorAfter.slot) {
        fail("actor_slot_changed before=" + std::to_string(actorBefore.slot) +
             " after=" + std::to_string(actorAfter.slot));
    }
    if (actorBefore.slot != contactScan.subjectSlot) {
        fail("contact_scan_subject_mismatch actor=" +
             std::to_string(actorBefore.slot) + " scan=" +
             std::to_string(contactScan.subjectSlot));
    }
    if (actorBefore.flags != contactScan.flagsBefore) {
        fail("contact_flags_before_mismatch actor=" +
             hex4(actorBefore.flags) + " scan=" +
             hex4(contactScan.flagsBefore));
    }
    if (actorAfter.flags != contactScan.flagsAfter) {
        fail("contact_flags_after_mismatch actor=" +
             hex4(actorAfter.flags) + " scan=" +
             hex4(contactScan.flagsAfter));
    }

    constexpr std::array<std::pair<uint16_t, const char*>, 5>
        kDispatchGateOffsets{{
            {0x65a2, "actor_update_gate5"},
            {0x65d7, "actor_update_gate5_integration"},
            {0x7595, "actor_update_gate5_exit"},
            {0x654e, "actor_update_gate6"},
            {0x6555, "contact_scanner_callsite"},
        }};
    std::string dispatchGates;
    for (auto [offset, label] : kDispatchGateOffsets) {
        if (!std::ranges::contains(breaks, offset)) continue;
        if (!dispatchGates.empty()) dispatchGates += ',';
        dispatchGates += label;
    }
    if (dispatchGates.empty()) dispatchGates = "none";

    std::cout << "actor_update_runtime_oracle=ok fixture=" << fixture
              << " scenario=" << *scenario
              << " level=" << *level
              << " runtime_cs=" << hex4(*runtimeCs)
              << " runtime_ds=" << hex4(*runtimeDs)
              << " actor_slot=" << actorAfter.slot
              << " behavior=" << actorAfter.behavior
              << " kind=" << actorAfter.kind
              << " before_xy=" << hex4(actorBefore.x)
              << ',' << hex4(actorBefore.y)
              << " after_xy=" << hex4(actorAfter.x)
              << ',' << hex4(actorAfter.y)
              << " velocity8=" << actorAfter.vx8 << ',' << actorAfter.vy8
              << " state=" << actorBefore.state << ',' << actorAfter.state
              << " contact_flags=" << hex4(actorBefore.flags) << ',' << hex4(actorAfter.flags)
              << " scan_subject=" << contactScan.subjectSlot
              << " scan_other=" << contactScan.otherSlot
              << " scan_contact=" << contactScan.contact
              << " player_contact=" << contactScan.playerContact
              << " monster_contact=" << contactScan.monsterContact
              << " object_contact=" << contactScan.objectContact
              << " damage_pending=" << contactScan.damagePending
              << " tile_probe=" << tileProbe.tileX << ',' << tileProbe.tileY
              << " tile=" << hex4(tileProbe.tile)
              << " object=" << hex4(tileProbe.object)
              << " passable=" << tileProbe.passable
              << " standable=" << tileProbe.standable
              << " breaks=" << breaks.size()
              << " dump_bytes=" << dumpBytes
              << " temp_copy=" << int(tempCopy)
              << " visual_claim=0"
              << " dispatch_gates=" << dispatchGates << "\n";
}

void RuntimeOracle::debugContactScannerRuntimeOracle() {
    struct ContactActor {
        bool present = false;
        int slot, kind, state, x, y, w, h, flags;
    } subject{}, other{};
    ContactRecord contactScan{};

    read(Format::Actor, {"subject_actor", "other_actor", "contact_scan"}, [&](const Record& row) {
        if (row.name == "contact_scan") {
            contactScan = parseContact(row, true);
        } else {
            auto& actor = row.name == "subject_actor" ? subject : other;
            actor = {true, row.integer("slot"), row.integer("kind"), row.integer("state"), row.integer("x"),
                     row.integer("y"), row.integer("w"), row.integer("h"), row.integer("flags")};
        }
    });
    if (!subject.present) fail("subject_actor_missing");
    if (!other.present) fail("other_actor_missing");
    if (!contactScan.present) fail("contact_scan_missing");
    constexpr std::array<uint16_t, 2> kRequiredOffsets{0x5cb0, 0x604f};
    requireBreaks(kRequiredOffsets);
    if (subject.slot != contactScan.subjectSlot) {
        fail("contact_scan_subject_mismatch actor=" +
             std::to_string(subject.slot) + " scan=" +
             std::to_string(contactScan.subjectSlot));
    }
    if (other.slot != contactScan.otherSlot) {
        fail("contact_scan_other_mismatch actor=" +
             std::to_string(other.slot) + " scan=" +
             std::to_string(contactScan.otherSlot));
    }
    if (subject.flags != contactScan.flagsBefore) {
        fail("contact_flags_before_mismatch actor=" +
             hex4(subject.flags) + " scan=" +
             hex4(contactScan.flagsBefore));
    }

    std::cout << "contact_scanner_runtime_oracle=ok fixture=" << fixture
              << " scenario=" << *scenario
              << " level=" << *level
              << " runtime_cs=" << hex4(*runtimeCs)
              << " runtime_ds=" << hex4(*runtimeDs)
              << " subject_slot=" << subject.slot
              << " other_slot=" << other.slot
              << " subject_kind=" << subject.kind
              << " other_kind=" << other.kind
              << " subject_xy=" << hex4(subject.x)
              << ',' << hex4(subject.y)
              << " other_xy=" << hex4(other.x)
              << ',' << hex4(other.y)
              << " subject_size=" << subject.w << ',' << subject.h
              << " other_size=" << other.w << ',' << other.h
              << " subject_flags=" << hex4(subject.flags) << ',' << hex4(contactScan.flagsAfter)
              << " contact=" << contactScan.contact
              << " player_contact=" << contactScan.playerContact
              << " monster_contact=" << contactScan.monsterContact
              << " object_contact=" << contactScan.objectContact
              << " damage_pending=" << contactScan.damagePending
              << " overlap=" << contactScan.overlapX << ',' << contactScan.overlapY
              << " breaks=" << breaks.size()
              << " dump_bytes=" << dumpBytes
              << " temp_copy=" << int(tempCopy)
              << " visual_claim=0\n";
}

void RuntimeOracle::debugSoundCallsiteOracle() {
    struct SoundRequest {
        bool present = false;
        std::string label;
        uint16_t callsiteSegment, callsiteOffset, latchSegment, latchOffset, cursor;
        int priority, activeBefore, currentPriorityBefore;
        uint16_t pendingCursor;
        int pendingPriority, accepted, activeAfter, currentPriorityAfter;
        uint16_t currentCursorAfter;
        int directSweep;
    } request{};

    read(Format::Sound, {"sound_request"}, [&](const Record& row) {
        const auto pointer = [&](const std::string& key) {
            const std::string_view token = row.get(key);
            const auto colon = token.find(':');
            const auto field = row.name + "." + key;
            if (colon == std::string_view::npos || colon == 0 || colon + 1 == token.size())
                fail(std::format("bad_far_pointer field={} token={}", field, token));
            return std::pair{parseHex16(withoutHexPrefix(token.substr(0, colon)), field + ".segment"),
                             parseHex16(withoutHexPrefix(token.substr(colon + 1)), field + ".offset")};
        };
        request.present = true;
        request.label = row.get("label");
        std::tie(request.callsiteSegment, request.callsiteOffset) = pointer("callsite");
        std::tie(request.latchSegment, request.latchOffset) = pointer("latch");
        request.cursor = row.hex("cursor");
        request.priority = row.integer("priority");
        request.activeBefore = row.integer("active_before");
        request.currentPriorityBefore = row.integer("current_priority_before");
        request.pendingCursor = row.hex("pending_cursor");
        request.pendingPriority = row.integer("pending_priority");
        request.accepted = row.integer("accepted");
        request.activeAfter = row.integer("active_after");
        request.currentPriorityAfter = row.integer("current_priority_after");
        request.currentCursorAfter = row.hex("current_cursor_after");
        request.directSweep = row.integer("direct_sweep");
    });

    if (!request.present) fail("sound_request_missing");
    if (request.callsiteSegment != 0x1000) {
        fail("callsite_segment_not_1000 actual=" + hex4(request.callsiteSegment));
    }
    if (request.latchSegment != 0x1000 || request.latchOffset != 0x165a) {
        fail("latch_address_mismatch actual=" + hex4(request.latchSegment) +
             ":" + bareHex4(request.latchOffset));
    }
    requireBreaks(std::array{request.callsiteOffset, request.latchOffset});
    if (request.pendingCursor != request.cursor) {
        fail("pending_cursor_mismatch expected=" + hex4(request.cursor) +
             " actual=" + hex4(request.pendingCursor));
    }
    if (request.pendingPriority != request.priority) {
        fail("pending_priority_mismatch expected=" +
             std::to_string(request.priority) + " actual=" +
             std::to_string(request.pendingPriority));
    }
    if (request.accepted != 0) {
        if (request.activeAfter == 0) fail("accepted_but_inactive_after");
        if (request.currentPriorityAfter != request.priority) {
            fail("accepted_priority_mismatch expected=" +
                 std::to_string(request.priority) + " actual=" +
                 std::to_string(request.currentPriorityAfter));
        }
        if (request.currentCursorAfter != request.cursor) {
            fail("accepted_cursor_mismatch expected=" + hex4(request.cursor) +
                 " actual=" + hex4(request.currentCursorAfter));
        }
    }
    int expectedDirectSweep = request.cursor > 0xea60 ? 1 : 0;
    if (request.directSweep != expectedDirectSweep) {
        fail("direct_sweep_mismatch expected=" +
             std::to_string(expectedDirectSweep) + " actual=" +
             std::to_string(request.directSweep));
    }
    const auto checkDump = [&](uint16_t address, auto expected, const std::string& reason) {
        if (!bytesPresent(address, sizeof(expected))) return;
        const auto actual = sizeof(expected) == 1 ? requireByte(address) : requireLe16(address);
        if (actual != expected)
            fail(reason + " expected=" + hex4(expected) + " actual=" + hex4(actual));
    };
    checkDump(0x2074, request.pendingCursor, "pending_cursor_dump_mismatch");
    checkDump(0x799f, static_cast<uint8_t>(request.pendingPriority), "pending_priority_dump_mismatch");
    checkDump(0x799e, static_cast<uint8_t>(request.currentPriorityAfter), "current_priority_dump_mismatch");
    checkDump(0x78c0, request.currentCursorAfter, "current_cursor_dump_mismatch");
    checkDump(0x79c4, static_cast<uint8_t>(request.activeAfter), "active_flag_dump_mismatch");

    std::cout << "sound_callsite_oracle=ok fixture=" << fixture
              << " scenario=" << *scenario
              << " level=" << *level
              << " runtime_cs=" << hex4(*runtimeCs)
              << " runtime_ds=" << hex4(*runtimeDs)
              << " label=" << request.label
              << " callsite=" << hex4(request.callsiteSegment) << ':'
              << bareHex4(request.callsiteOffset)
              << " latch=" << hex4(request.latchSegment) << ':'
              << bareHex4(request.latchOffset)
              << " cursor=" << hex4(request.cursor)
              << " priority=" << request.priority
              << " active_before=" << request.activeBefore
              << " current_priority_before=" << request.currentPriorityBefore
              << " accepted=" << request.accepted
              << " active_after=" << request.activeAfter
              << " current_priority_after=" << request.currentPriorityAfter
              << " current_cursor_after=" << hex4(request.currentCursorAfter)
              << " direct_sweep=" << request.directSweep
              << " breaks=" << breaks.size()
              << " dump_bytes=" << dumpBytes
              << " temp_copy=" << int(tempCopy)
              << " visual_claim=0\n";
}

constexpr std::array<std::string_view, 9> kLaneDivFieldNames{
    "ax", "dx", "cx", "bx", "active_count", "loop_index",
    "weight_local", "numerator_low", "numerator_high",
};
constexpr std::array<std::string_view, 6> kLaneWriteFieldNames{
    "output", "di", "tag", "active_count", "loop_index",
    "result_local",
};
constexpr std::array<std::string_view, 9> kLaneResultFieldNames{
    "output", "es", "di", "arg_offset", "arg_segment",
    "result_local", "active_count", "loop_index", "target_before",
};

// The field order is also the register layout and the order in the diagnostic output.
struct LaneFreeze {
    bool forward, reverse;
    bool collapse = false, debris = false, hasResultBytes = false;
};

template<size_t N>
struct LaneScratch {
    std::string name;
    const std::array<std::string_view, N>& fields;
    bool present = false;
    std::optional<uint16_t> offset;
    std::string kind, target;
    std::array<uint16_t, N> values{};
    std::array<bool, N> supplied{};

    LaneScratch(std::string label, const std::array<std::string_view, N>& names)
        : name(std::move(label)), fields(names) {}

    void parse(std::string_view key, const std::string& value) {
        const auto field = key.substr(std::string_view("instrumented_").size() + name.size() + 1);
        if (field == "scratch_present") {
            present = value == "1";
        } else if (field == "cs_offset") {
            offset = parseHex16(withoutHexPrefix(value), key);
        } else if (field == "kind") {
            if (value != "forward" && value != "reverse") fail("bad_" + name + "_kind value=" + value);
            kind = value;
        } else if (field == "target" && name == "lane_write") {
            if (value != "collapse" && value != "debris") fail("bad_lane_write_target value=" + value);
            target = value;
        } else {
            const auto it = std::ranges::find(fields, field);
            if (it == fields.end()) fail(std::format("bad_{}_field field={}", name, field));
            const auto index = static_cast<size_t>(it - fields.begin());
            values[index] = parseHex16(withoutHexPrefix(value), key);
            supplied[index] = true;
        }
    }

    void verifyScratch(LaneFreeze freeze) const {
        if (!present) {
            if (std::ranges::contains(supplied, true)) fail(name + "_field_without_present");
            return;
        }
        if (!freeze.forward && !freeze.reverse)
            fail(name + "_scratch_without_" + (name == "lane_div" ? "lane_divide" : name) + "_freeze");
        if (name == "lane_result" && !freeze.hasResultBytes) fail("lane_result_expected_old_bytes_missing");
        if (!offset) fail(name + "_offset_missing");
        if (name == "lane_result" && *offset != 0xf280) fail("lane_result_scratch_offset_mismatch");
        if (kind.empty()) fail(name + "_kind_missing");
        if (name == "lane_write" && target.empty()) fail("lane_write_target_missing");
        if (kind == "forward" && !freeze.forward) fail(name + "_forward_kind_without_forward_freeze");
        if (kind == "reverse" && !freeze.reverse) fail(name + "_reverse_kind_without_reverse_freeze");
        if (target == "collapse" && !freeze.collapse) fail("lane_write_collapse_target_without_collapse_freeze");
        if (target == "debris" && !freeze.debris) fail("lane_write_debris_target_without_debris_freeze");
        for (auto [field, provided] : std::views::zip(fields, supplied)) {
            if (!provided) fail(std::format("{}_field_missing field={}", name, field));
        }
    }

    void report(std::string_view label) const {
        std::cout << label << int(present);
        if (!present) return;
        std::cout << ' ' << name << "_kind=" << kind;
        if (!target.empty()) std::cout << " lane_write_target=" << target;
        std::cout << ' ' << name << "_cs_offset=" << hex4(*offset);
        for (auto [field, value] : std::views::zip(fields, values))
            std::cout << ' ' << name << '_' << field << '=' << hex4(value);
    }
};

std::string normalizeHexBytes(const std::string& value, const std::string& field) {
    std::string token(withoutHexPrefix(value));
    if (token.size() % 2 || !std::ranges::all_of(token, [](unsigned char ch) { return std::isxdigit(ch); }))
        fail("bad_hex_bytes field=" + field + " token=" + token);
    std::ranges::transform(token, token.begin(), [](unsigned char ch) {
        return static_cast<char>(std::tolower(ch));
    });
    return token;
}

void RuntimeOracle::debugExplosionPlaybackOracle() {
    using namespace gameplay::detail;
    std::optional<bool> instrumentedFreeze, runtimePatch;
    std::optional<std::string> expectedBytes, oldBytes;
    bool runtimeSeeded = false, runtimeSeedPatchApplied = false, bp4Present = false;
    std::string runtimeSeedKind, runtimeSeedDirection;
    std::optional<uint16_t> runtimeSeedWord, bp4Offset, bp4Value;
    std::optional<uint16_t> debrisBase, collapseBase, highDebrisTargetOffset, highDebrisWordLayerValue;
    std::optional<uint8_t> highDebrisTargetByte;
    uint16_t selectedEffectBase = 0xc21e;
    uint16_t highDebrisTargetDelta = 0, highDebrisLookupSegment = 0, highDebrisC204 = 0;
    uint16_t highDebrisWordLayerOffset = 0, highDebrisWordLayerSegment = 0, highDebrisWordLayerAddress = 0;
    LaneScratch divide("lane_div", kLaneDivFieldNames);
    LaneScratch write("lane_write", kLaneWriteFieldNames);
    LaneScratch result("lane_result", kLaneResultFieldNames);

    read(Format::Explosion, {}, {}, [&](const std::string& key, const std::string& value) {
        const auto hex = [&] { return parseHex16(withoutHexPrefix(value), key); };
        if (key == "instrumented_freeze_observed") instrumentedFreeze = value == "1";
        else if (key == "runtime_freeze_patch_applied") runtimePatch = value == "1";
        else if (key == "freeze_expected_old_bytes") expectedBytes = normalizeHexBytes(value, key);
        else if (key == "freeze_old_bytes") oldBytes = normalizeHexBytes(value, key);
        else if (key == "runtime_seeded") runtimeSeeded = value == "1";
        else if (key == "runtime_seed_kind") {
            if (value != "debris-writeback") fail("bad_runtime_seed_kind value=" + value);
            runtimeSeedKind = value;
        } else if (key == "runtime_seed_direction") {
            if (value != "forward" && value != "reverse") fail("bad_runtime_seed_direction value=" + value);
            runtimeSeedDirection = value;
        } else if (key == "runtime_seed_word") runtimeSeedWord = hex();
        else if (key == "runtime_seed_patch_applied") runtimeSeedPatchApplied = value == "1";
        else if (key == "selected_debris_base") debrisBase = parseHex16(value, key);
        else if (key == "selected_collapse_base") collapseBase = parseHex16(value, key);
        else if (key == "selected_effect_base") selectedEffectBase = parseHex16(value, key);
        else if (key == "high_debris_target_delta") highDebrisTargetDelta = hex();
        else if (key == "high_debris_target_offset") highDebrisTargetOffset = hex();
        else if (key == "high_debris_lookup_segment") highDebrisLookupSegment = hex();
        else if (key == "high_debris_word_layer_offset") highDebrisWordLayerOffset = hex();
        else if (key == "high_debris_word_layer_segment") highDebrisWordLayerSegment = hex();
        else if (key == "high_debris_word_layer_address") highDebrisWordLayerAddress = hex();
        else if (key == "high_debris_c204") highDebrisC204 = hex();
        else if (key == "high_debris_target_byte") highDebrisTargetByte = static_cast<uint8_t>(hex());
        else if (key == "high_debris_word_layer_value") highDebrisWordLayerValue = hex();
        else if (key == "instrumented_bp4_local_present") bp4Present = value == "1";
        else if (key == "instrumented_bp4_local_cs_offset") bp4Offset = hex();
        else if (key == "instrumented_bp4_local_value") bp4Value = hex();
        else if (key.starts_with("instrumented_lane_div_")) divide.parse(key, value);
        else if (key.starts_with("instrumented_lane_write_")) write.parse(key, value);
        else if (key.starts_with("instrumented_lane_result_")) result.parse(key, value);
    });

    constexpr uint16_t playbackOffsets[]{
        0x3a7e, 0x3b18, 0x3bb2, 0x3d46, 0x3cd4, 0x3ce3, 0x3e68, 0x3e77, 0x3d1b,
        0x3d2d, 0x3d3f, 0x3eaf, 0x3ec1, 0x3ed3, 0x45fa, 0x492f, 0x4b3f, 0x4b61,
        0x4b6a, 0x4c20, 0x4c75, 0x4c96, 0x4c99, 0x4ca9, 0x4cac,
    };
    const auto dispatcherBreaks = std::ranges::count(breaks, 0x414a);
    const auto damageBreaks = std::ranges::count(breaks, 0x370e);
    const auto playbackBreaks = std::ranges::count_if(breaks, [&](uint16_t offset) {
        return std::ranges::contains(playbackOffsets, offset);
    });
    if (!tempCopy) fail("temp_copy_required");
    if (visualClaim) fail("visual_claim_not_allowed");
    if (dispatcherBreaks == 0) fail("dispatcher_break_missing");
    if (damageBreaks == 0) fail("damage_break_missing");
    if (playbackBreaks == 0) fail("playback_break_missing");
    if (freezes.size() > 1) fail("multiple_observed_freeze_breaks");
    if (instrumentedFreeze == true && runtimePatch == false) fail("instrumented_freeze_without_runtime_patch");
    if (instrumentedFreeze == true && freezes.empty()) fail("instrumented_freeze_without_observed_break");
    if (instrumentedFreeze == false && !freezes.empty()) fail("observed_break_without_instrumented_freeze");
    if (runtimePatch == false && !freezes.empty()) fail("observed_break_without_runtime_patch");
    if (expectedBytes) {
        if (!oldBytes) fail("freeze_expected_without_old_bytes");
        if (!oldBytes->starts_with(*expectedBytes)) fail("freeze_expected_old_bytes_mismatch");
    }

    const uint16_t freeze = freezes.empty() ? 0 : freezes.front();
    const LaneFreeze divideFreeze{.forward = freeze == 0x3cd4 || freeze == 0x3ce3,
                                  .reverse = freeze == 0x3e68 || freeze == 0x3e77};
    const LaneFreeze writeFreeze{.forward = freeze == 0x3d1b || freeze == 0x3d2d,
                                 .reverse = freeze == 0x3eaf || freeze == 0x3ec1,
                                 .collapse = freeze == 0x3d1b || freeze == 0x3eaf,
                                 .debris = freeze == 0x3d2d || freeze == 0x3ec1};
    const LaneFreeze resultFreeze{.forward = freeze == 0x3d3f, .reverse = freeze == 0x3ed3,
                                  .hasResultBytes = expectedBytes == "268805"};
    if (bp4Present) {
        if (freeze != kHighDebrisWordGate) fail("bp4_local_without_word_gate_freeze");
        if (!bp4Offset) fail("bp4_local_offset_missing");
        if (!bp4Value) fail("bp4_local_value_missing");
    } else if (bp4Value) fail("bp4_local_value_without_present");

    divide.verifyScratch(divideFreeze);
    if (divide.present) {
        const auto& [ax, dx, cx, bx, active, index, weight, low, high] = divide.values;
        if (ax != low || dx != high || cx != weight || bx != 0) fail("lane_div_register_local_mismatch");
    }
    write.verifyScratch(writeFreeze);
    if (write.present) {
        const auto& [output, di, tag, activeCount, loopIndex, resultLocal] = write.values;
        if (output != resultLocal || (output & 0xff00u) != 0) {
            fail("lane_write_output_local_mismatch");
        }
        if (loopIndex == 0 || activeCount == 0 || loopIndex > activeCount) {
            fail("lane_write_loop_bounds");
        }
        if (write.target == "collapse") {
            if (tag >= kHighHalfBase || di != static_cast<uint16_t>(tag * kCollapseStride)) {
                fail("lane_write_collapse_tag_di_mismatch");
            }
        } else {
            if (tag < kHighHalfBase ||
                di != static_cast<uint16_t>((tag - kHighHalfBase) * kDebrisStride)) {
                fail("lane_write_debris_tag_di_mismatch");
            }
        }
    }
    result.verifyScratch(resultFreeze);
    if (result.present) {
        const auto& [output, es, di, argOffset, argSegment, resultLocal, activeCount, loopIndex, targetBefore] = result.values;
        if (output != resultLocal || (output & 0xff00u) != 0) {
            fail("lane_result_output_local_mismatch");
        }
        if ((targetBefore & 0xff00u) != 0) {
            fail("lane_result_target_before_width");
        }
        if (es != argSegment || di != argOffset) {
            fail("lane_result_far_pointer_mismatch");
        }
        if (loopIndex == 0 || activeCount == 0 || loopIndex > activeCount) {
            fail("lane_result_loop_bounds");
        }
    }
    if (runtimeSeeded) {
        if (runtimeSeedKind.empty()) fail("runtime_seed_kind_missing");
        if (runtimeSeedDirection.empty()) fail("runtime_seed_direction_missing");
        if (!runtimeSeedWord) fail("runtime_seed_word_missing");
        if (!runtimeSeedPatchApplied) fail("runtime_seed_patch_not_applied");
        if (!write.kind.empty() && write.kind != runtimeSeedDirection) fail("runtime_seed_direction_mismatch");
    }

    const auto byteList = [&](uint16_t address, size_t count) {
        std::string bytes;
        for (size_t i = 0; i < count; ++i) {
            if (i) bytes += ',';
            bytes += bareHex2(requireByte(address++));
        }
        return bytes;
    };
    struct Queue {
        bool haveCount;
        uint16_t count, countBase, selected;
    };
    const auto queue = [&](uint16_t countAddress, uint16_t base, size_t stride, std::optional<uint16_t> selected) {
        const bool present = bytesPresent(countAddress, 2);
        const uint16_t count = present ? requireLe16(countAddress) : 0;
        const auto address = base + stride * count;
        // Report the computed address even if the row is absent, but only select a complete row.
        const uint16_t countBase = count && address + stride <= memory.size() ? static_cast<uint16_t>(address) : 0;
        return Queue{present, count, countBase,
                     selected.value_or(countBase && bytesPresent(countBase, stride) ? countBase : base)};
    };
    constexpr uint16_t kLookupBase = 0xc1e0;
    const auto [haveDebrisCount, debrisQueueCount, debrisCountBase, selectedDebrisBase] =
        queue(0x207e, 0x2093, kDebrisStride, debrisBase);
    const auto [haveCollapseCount, collapseQueueCount, collapseCountBase, selectedCollapseBase] =
        queue(0x2080, 0x6611, kCollapseStride, collapseBase);

    const std::string debris0 = byteList(selectedDebrisBase, kDebrisStride);
    const std::string collapse0 = byteList(selectedCollapseBase, kCollapseStride);
    const std::string effect0 = byteList(selectedEffectBase, 8);
    const uint8_t lookup0 = requireByte(kLookupBase);
    const uint16_t debrisTileIndex = requireLe16(selectedDebrisBase);
    const uint16_t debrisFlagged = requireLe16(static_cast<uint16_t>(selectedDebrisBase + 2));
    const uint8_t debrisForward = requireByte(static_cast<uint16_t>(selectedDebrisBase + 4));
    const uint8_t debrisReverse = requireByte(static_cast<uint16_t>(selectedDebrisBase + 5));
    const uint8_t debrisLookup = requireByte(static_cast<uint16_t>(selectedDebrisBase + 9));
    const uint16_t collapseStart = requireLe16(selectedCollapseBase);
    const uint16_t collapseEnd = requireLe16(static_cast<uint16_t>(selectedCollapseBase + 2));
    const uint16_t collapseStoredWord = requireLe16(static_cast<uint16_t>(selectedCollapseBase + 4));
    const uint16_t collapseWord = static_cast<uint16_t>(collapseStoredWord & ~kDamagedWordBit);
    const uint16_t collapseFlagged = collapseStoredWord;
    const uint8_t collapseForward = requireByte(static_cast<uint16_t>(selectedCollapseBase + 6));
    const uint8_t collapseReverse = requireByte(static_cast<uint16_t>(selectedCollapseBase + 7));
    const uint8_t collapseLane8 = requireByte(static_cast<uint16_t>(selectedCollapseBase + 8));
    const uint8_t collapseLane9 = requireByte(static_cast<uint16_t>(selectedCollapseBase + 9));
    const uint16_t collapseMagnitude = requireLe16(static_cast<uint16_t>(selectedCollapseBase + 0x0a));
    const uint8_t collapseAffectedBytes = requireByte(static_cast<uint16_t>(selectedCollapseBase + 0x0e));
    const uint8_t collapseCount = static_cast<uint8_t>(collapseAffectedBytes / 2);
    const uint16_t effectX = requireLe16(selectedEffectBase);
    const uint16_t effectY = requireLe16(static_cast<uint16_t>(selectedEffectBase + 2));
    const uint8_t effectSprite = requireByte(static_cast<uint16_t>(selectedEffectBase + 4));
    const uint8_t effectDetail = requireByte(static_cast<uint16_t>(selectedEffectBase + 5));
    const uint8_t effectTimer = requireByte(static_cast<uint16_t>(selectedEffectBase + 6));
    const uint8_t effectVariant = requireByte(static_cast<uint16_t>(selectedEffectBase + 7));
    const bool haveLaneGlobals =
        bytesPresent(kHighDebrisLaneUpdateFlag, 1) &&
        bytesPresent(kHighDebrisLaneWordGlobal, 2) &&
        bytesPresent(kHighDebrisLaneTargetOffsetGlobal, 2);
    const uint8_t laneUpdateFlag = haveLaneGlobals ? requireByte(kHighDebrisLaneUpdateFlag) : 0;
    const uint16_t laneWordGlobal = haveLaneGlobals ? requireLe16(kHighDebrisLaneWordGlobal) : 0;
    const uint16_t laneTargetOffsetGlobal = haveLaneGlobals ? requireLe16(kHighDebrisLaneTargetOffsetGlobal) : 0;
    const bool haveEffectInputGlobals =
        bytesPresent(kExplosionEffectForwardInputGlobal, 1) &&
        bytesPresent(kExplosionEffectReverseInputGlobal, 1);
    const uint8_t effectForwardInputGlobal = haveEffectInputGlobals ? requireByte(kExplosionEffectForwardInputGlobal) : 0;
    const uint8_t effectReverseInputGlobal = haveEffectInputGlobals ? requireByte(kExplosionEffectReverseInputGlobal) : 0;

    std::cout << "explosion_playback_oracle=ok fixture=" << fixture
              << " runtime_cs=" << hex4(*runtimeCs)
              << " runtime_ds=" << hex4(*runtimeDs)
              << " dispatcher_break=" << dispatcherBreaks
              << " damage_break=" << damageBreaks
              << " playback_breaks=" << playbackBreaks
              << " observed_freeze_count=" << freezes.size()
              << " observed_freeze_offset=" << hex4(freeze)
              << " observed_high_zero_branch=" << int(freeze == kHighDebrisZeroTargetBranch)
              << " observed_high_word_gate=" << int(freeze == kHighDebrisWordGate)
              << " observed_effect_forward_call=" << int(freeze == kExplosionEffectForwardCall)
              << " observed_effect_reverse_call=" << int(freeze == kExplosionEffectReverseCall)
              << " observed_effect_forward_return=" << int(freeze == kExplosionEffectForwardReturn)
              << " observed_effect_reverse_return=" << int(freeze == kExplosionEffectReverseReturn)
              << " observed_lane_forward_divide=" << int(divideFreeze.forward)
              << " observed_lane_reverse_divide=" << int(divideFreeze.reverse)
              << " observed_lane_forward_write=" << int(writeFreeze.forward)
              << " observed_lane_reverse_write=" << int(writeFreeze.reverse)
              << " observed_lane_collapse_write=" << int(writeFreeze.collapse)
              << " observed_lane_debris_write=" << int(writeFreeze.debris)
              << " observed_lane_forward_result=" << int(resultFreeze.forward)
              << " observed_lane_reverse_result=" << int(resultFreeze.reverse)
              << " bp4_local_present=" << int(bp4Present);
    if (bp4Present)
        std::cout << " bp4_local_cs_offset=" << hex4(*bp4Offset) << " bp4_local_value=" << hex4(*bp4Value);
    divide.report(" lane_div_scratch_present=");
    write.report(" lane_write_scratch_present=");
    result.report(" lane_result_scratch_present=");
    std::cout << " freeze_expected_old_bytes_present=" << int(expectedBytes.has_value());
    if (expectedBytes)
        std::cout << " freeze_expected_old_bytes=" << *expectedBytes << " freeze_old_bytes=" << *oldBytes;
    std::cout << " runtime_seeded=" << int(runtimeSeeded);
    if (runtimeSeeded) {
        std::cout << " runtime_seed_kind=" << runtimeSeedKind
                  << " runtime_seed_direction=" << runtimeSeedDirection
                  << " runtime_seed_word=" << hex4(*runtimeSeedWord)
                  << " runtime_seed_patch_applied=" << int(runtimeSeedPatchApplied);
    }
    std::cout << " lane_globals_present=" << int(haveLaneGlobals)
              << " lane_update_flag=" << hex2(laneUpdateFlag)
              << " lane_word_global_value=" << hex4(laneWordGlobal)
              << " lane_target_offset_global_value=" << hex4(laneTargetOffsetGlobal)
              << " effect_input_globals_present=" << int(haveEffectInputGlobals)
              << " effect_forward_input_global_value=" << hex2(effectForwardInputGlobal)
              << " effect_reverse_input_global_value=" << hex2(effectReverseInputGlobal)
              << " debris_count_present=" << int(haveDebrisCount)
              << " debris_count=" << hex4(debrisQueueCount)
              << " debris_count_base=" << hex4(debrisCountBase)
              << " debris_base=" << hex4(selectedDebrisBase)
              << " debris_stride=" << kDebrisStride
              << " debris0=" << debris0
              << " debris0_tile_index=" << hex4(debrisTileIndex)
              << " debris0_flagged=" << hex4(debrisFlagged)
              << " debris0_forward=" << hex2(debrisForward)
              << " debris0_reverse=" << hex2(debrisReverse)
              << " debris0_lookup=" << hex2(debrisLookup)
              << " collapse_count_present=" << int(haveCollapseCount)
              << " collapse_count=" << hex4(collapseQueueCount)
              << " collapse_count_base=" << hex4(collapseCountBase)
              << " collapse_base=" << hex4(selectedCollapseBase)
              << " collapse_stride=" << kCollapseStride
              << " collapse0=" << collapse0
              << " collapse0_start=" << hex4(collapseStart)
              << " collapse0_end=" << hex4(collapseEnd)
              << " collapse0_word=" << hex4(collapseWord)
              << " collapse0_flagged=" << hex4(collapseFlagged)
              << " collapse0_forward=" << hex2(collapseForward)
              << " collapse0_reverse=" << hex2(collapseReverse)
              << " collapse0_lane8=" << hex2(collapseLane8)
              << " collapse0_lane9=" << hex2(collapseLane9)
              << " collapse0_magnitude=" << hex4(collapseMagnitude)
              << " collapse0_affected_bytes=" << hex2(collapseAffectedBytes)
              << " collapse0_count=" << hex2(collapseCount)
              << " lookup_base=0xc1e0 lookup0=" << hex2(lookup0);
    if (highDebrisTargetOffset) {
        std::cout << " high_debris_target_delta=" << hex4(highDebrisTargetDelta)
                  << " high_debris_target_offset=" << hex4(*highDebrisTargetOffset)
                  << " high_debris_lookup_segment=" << hex4(highDebrisLookupSegment)
                  << " high_debris_word_layer_offset=" << hex4(highDebrisWordLayerOffset)
                  << " high_debris_word_layer_segment=" << hex4(highDebrisWordLayerSegment)
                  << " high_debris_word_layer_address=" << hex4(highDebrisWordLayerAddress)
                  << " high_debris_c204=" << hex4(highDebrisC204);
    }
    if (highDebrisTargetByte) std::cout << " high_debris_target_byte=" << hex2(*highDebrisTargetByte);
    if (highDebrisWordLayerValue) std::cout << " high_debris_word_layer_value=" << hex4(*highDebrisWordLayerValue);
    std::cout << " effect_base=" << hex4(selectedEffectBase)
              << " effect0=" << effect0
              << " effect0_xy=" << hex4(effectX) << ',' << hex4(effectY)
              << " effect0_sprite=" << hex2(effectSprite)
              << " effect0_detail=" << hex2(effectDetail)
              << " effect0_timer=" << hex2(effectTimer)
              << " effect0_variant=" << hex2(effectVariant)
              << " temp_copy=" << int(tempCopy)
              << " visual_claim=0\n";
}

} // namespace

std::optional<int> dispatchRuntimeOracle(std::string_view command, const char* path, bool expectError) {
    struct Oracle {
        std::string_view command;
        std::string_view error;
        void (RuntimeOracle::*verify)();
    };
    static constexpr Oracle oracles[]{
        {"--debug-actor-update-runtime-oracle",
         "actor_update_runtime_oracle=error", &RuntimeOracle::debugActorUpdateRuntimeOracle},
        {"--debug-behavior4-runtime-oracle",
         "behavior4_runtime_oracle=error", &RuntimeOracle::debugBehavior4RuntimeOracle},
        {"--debug-contact-scanner-runtime-oracle",
         "contact_scanner_runtime_oracle=error", &RuntimeOracle::debugContactScannerRuntimeOracle},
        {"--debug-explosion-playback-oracle",
         "explosion_playback_oracle=error", &RuntimeOracle::debugExplosionPlaybackOracle},
        {"--debug-sound-callsite-oracle",
         "sound_callsite_oracle=error", &RuntimeOracle::debugSoundCallsiteOracle},
        {"--debug-state2-runtime-frame-oracle",
         "state2_runtime_frame_oracle=error", &RuntimeOracle::debugState2RuntimeFrameOracle},
        {"--debug-visual-table-oracle",
         "visual_table_oracle=error", &RuntimeOracle::debugVisualTableOracle},
    };
    const auto it = std::ranges::find(oracles, command, &Oracle::command);
    if (it == std::end(oracles)) return std::nullopt;

    RuntimeOracle capture(path);
    try {
        std::invoke(it->verify, capture);
        if (!expectError) return 0;
        std::cout << it->error << " fixture=" << capture.fixture << " reason=expected_error_missing\n";
        return 1;
    } catch (const InvalidCapture& error) {
        std::cout << it->error << " fixture=" << capture.fixture << " reason=" << error.what() << '\n';
    } catch (const std::exception& error) {
        std::cout << error.what() << '\n';
    }
    return expectError ? 0 : 1;
}

} // namespace lezac::diagnostics
