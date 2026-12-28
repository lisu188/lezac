#include "resources/levels.hpp"

#include "resources/io.hpp"
#include "resources/json.hpp"
#include "resources/binary.hpp"
#include "core/progress.hpp"

#include <algorithm>
#include <span>
#include <stdexcept>
#include <utility>

namespace lezac::resources {

using lezac::core::countPhysicalDamageProgressCells;

DecodedLevelPlane decodeLevelRle3WithTail(const std::vector<uint8_t>& encoded, size_t targetSize) {
    std::vector<uint8_t> out(targetSize + 32, 0);
    size_t in = 0;
    size_t pos = 0;
    size_t writtenEnd = 0;

    auto run = [&](uint8_t value, size_t len) {
        const size_t end = std::min(pos + len, out.size() - 1);
        for (size_t i = pos; i <= end; ++i) {
            out[i] = value;
        }
        writtenEnd = std::max(writtenEnd, end + 1);
        pos += len;
    };

    while (pos < targetSize && in + 2 < encoded.size()) {
        uint8_t cmd = encoded[in++];
        uint8_t a = encoded[in++];
        uint8_t b = encoded[in++];
        run(a, static_cast<size_t>((cmd >> 4) + 1));
        if (pos >= targetSize) {
            break;
        }
        run(b, static_cast<size_t>((cmd & 0x0f) + 1));
    }

    // 082D:0000 writes each run inclusively, including up to 16 tail bytes.
    std::vector<uint8_t> tail;
    if (writtenEnd > targetSize) {
        tail.assign(out.begin() + targetSize, out.begin() + writtenEnd);
    }
    out.resize(targetSize);
    return {std::move(out), std::move(tail)};
}

std::vector<uint8_t> decodeLevelRle3(const std::vector<uint8_t>& encoded, size_t targetSize) {
    return decodeLevelRle3WithTail(encoded, targetSize).bytes;
}

namespace {

std::vector<uint8_t> recoverLevelPrefix(const std::vector<uint8_t>& decoded, int declaredSize) {
    if (declaredSize <= 0 || declaredSize > 60000 || declaredSize % 3 != 0) return {};
    const auto expected = static_cast<size_t>(declaredSize);
    std::vector<uint8_t> encoded;
    encoded.reserve(expected);

    constexpr size_t maxRun = 16;
    std::span<const uint8_t> remaining(decoded);
    const auto takeRun = [&] {
        const auto value = remaining.front();
        size_t length = 1;
        while (length < maxRun && remaining[length] == value) ++length;
        remaining = remaining.subspan(length);
        return std::pair{length - 1, value};
    };

    // All 14 shipped planes stop when a full pair might overrun the target.
    // The remaining output comes from the shared input buffer during play.
    while (remaining.size() >= 2 * maxRun) {
        if (encoded.size() == expected) return {};
        const auto [high, first] = takeRun();
        const auto [low, second] = takeRun();
        encoded.push_back(static_cast<uint8_t>((high << 4) | low));
        encoded.push_back(first);
        encoded.push_back(second);
    }
    if (encoded.size() != expected || decodeLevelRle3(encoded, decoded.size()) != decoded) return {};
    return encoded;
}

void recoverLevelStreams(Level& level, int tileSize, int wordSize) {
    auto tiles = recoverLevelPrefix(level.tiles, tileSize);
    if (tiles.empty()) return;

    std::vector<uint8_t> bytes;
    bytes.reserve(level.wordLayer.size() * 2);
    for (const auto word : level.wordLayer) {
        bytes.push_back(static_cast<uint8_t>(word));
        bytes.push_back(static_cast<uint8_t>(word >> 8));
    }
    auto words = recoverLevelPrefix(bytes, wordSize);
    if (words.empty()) return;

    // Both streams share one retained input buffer. Never replay just one.
    level.encodedTiles = std::move(tiles);
    level.encodedWords = std::move(words);
}

size_t checkedTileCount(const Level& level, const std::string& path, const char* kind) {
    if (level.width <= 0 || level.height <= 0 || level.width > 300 || level.height > 200) {
        throw std::runtime_error(path + " has invalid " + kind + " dimensions");
    }
    return static_cast<size_t>(level.width) * level.height;
}

void setStartingCounts(Level& level, size_t tileCount, const std::string& path, const char* kind) {
    if (level.tiles.size() != tileCount || level.wordLayer.size() != tileCount) {
        throw std::runtime_error(path + " " + kind + " arrays are inconsistent");
    }
    level.startingObjectiveTiles = static_cast<int>(std::ranges::count(level.tiles, level.objectiveTile));
    level.startingDestructibleTiles = countPhysicalDamageProgressCells(level.wordLayer);
}

// One mapping for the SCH byte offsets, exported JSON keys and in-memory fields.
void visitSpawnerFields(auto& spawner, auto field) {
    field(0, "x", spawner.x);
    field(2, "y", spawner.y);
    field(4, "tileIndex", spawner.tileIndex);
    field(6, "savedWordOrLink", spawner.savedWordOrLink);
    field(8, "enabled", spawner.enabled);
    field(9, "spawnBudget", spawner.spawnBudget);
    field(10, "liveAllowance", spawner.liveAllowance);
    field(11, "monsterKind", spawner.monsterKind);
    field(12, "param0Base", spawner.param0Base);
    field(14, "param0Range", spawner.param0Range);
    field(16, "param1Base", spawner.param1Base);
    field(18, "param1Range", spawner.param1Range);
    field(20, "param2Base", spawner.param2Base);
    field(22, "param2Range", spawner.param2Range);
    field(24, "randomBase", spawner.randomBase);
    field(25, "randomRange", spawner.randomRange);
    field(26, "spawnArg", spawner.spawnArg);
    field(27, "cooldown", spawner.cooldown);
    field(28, "cooldownReset", spawner.cooldownReset);
    field(29, "animationDelay", spawner.animationDelay);
}

}  // namespace

MonsterSpawner parseMonsterSpawner(const std::array<uint8_t, 30>& rec) {
    MonsterSpawner spawner;
    visitSpawnerFields(spawner, [&](size_t offset, const char*, auto& value) {
        if constexpr (sizeof(value) == 1) value = rec[offset];
        else value = recLe16(rec, offset);
    });
    return spawner;
}

std::array<uint8_t, 30> packMonsterSpawner(const MonsterSpawner& spawner) {
    std::array<uint8_t, 30> result{};
    visitSpawnerFields(spawner, [&](size_t offset, const char*, auto value) {
        result[offset] = static_cast<uint8_t>(value);
        if constexpr (sizeof(value) == 2) result[offset + 1] = static_cast<uint8_t>(value >> 8);
    });
    return result;
}

LevelPortal parseLevelPortal(const std::array<uint8_t, 7>& rec) {
    return {recLe16(rec, 0), recLe16(rec, 2), recLe16(rec, 4), rec[6]};
}

TileTriggerRule parseTileTriggerRule(const std::array<uint8_t, 14>& rec) {
    TileTriggerRule rule;
    rule.wordRangeFirst = recLe16(rec, 0);
    rule.wordRangeLast = recLe16(rec, 2);
    rule.triggerKey = recLe16(rec, 4);
    std::copy_n(rec.begin() + 6, 4, rule.from.begin());
    std::copy_n(rec.begin() + 10, 4, rule.to.begin());
    return rule;
}

std::vector<Level> loadRawLevels(const std::string& path) {
    std::vector<uint8_t> data = readFile(path);
    std::vector<Level> levels;
    size_t off = 0;
    while (off < data.size()) {
        Level level;
        level.fileOffset = off;
        level.width = getU16(data, off);
        level.height = getU16(data, off);
        const auto tileCount = checkedTileCount(level, path, "raw level");
        level.objectiveTile = getU8(data, off);
        level.requiredBonus = getU16(data, off);
        level.requiredDestruction = getU8(data, off);

        level.tileEncodedSize = getU16(data, off);
        level.encodedTiles = getBytes(data, off, level.tileEncodedSize);
        level.tiles = decodeLevelRle3(level.encodedTiles, tileCount);

        level.wordEncodedSize = getU16(data, off);
        level.encodedWords = getBytes(data, off, level.wordEncodedSize);
        std::vector<uint8_t> wordBytes = decodeLevelRle3(level.encodedWords, tileCount * 2);
        level.wordLayer.reserve(tileCount);
        for (size_t i = 0; i + 1 < wordBytes.size(); i += 2) {
            level.wordLayer.push_back(le16(wordBytes, i));
        }

        level.firstFreeFragmentWord = getU16(data, off);
        level.destructionDenominator = getU16(data, off);

        for (const auto& rec : getFixedRecords<30>(data, off)) {
            level.monsterSpawners.push_back(parseMonsterSpawner(rec));
        }
        for (const auto& rec : getFixedRecords<7>(data, off)) {
            level.portals.push_back(parseLevelPortal(rec));
        }
        for (const auto& rec : getFixedRecords<14>(data, off)) {
            level.tileTriggers.push_back(parseTileTriggerRule(rec));
        }

        setStartingCounts(level, tileCount, path, "raw level");
        levels.push_back(std::move(level));
    }
    return levels;
}

std::vector<Level> loadLevels(const std::string& path) {
    std::vector<Level> levels;
    for (const auto& levelJson : extractObjectArray(readTextFile(path), "levels")) {
        Level level;
        level.fileOffset = static_cast<size_t>(extractInt(levelJson, "fileOffset"));
        level.width = extractInt(levelJson, "width");
        level.height = extractInt(levelJson, "height");
        const auto tileCount = checkedTileCount(level, path, "level");
        level.objectiveTile = static_cast<uint8_t>(extractInt(levelJson, "objectiveTile"));
        level.requiredBonus = static_cast<uint16_t>(extractInt(levelJson, "requiredBonus"));
        level.requiredDestruction = static_cast<uint8_t>(extractInt(levelJson, "requiredDestruction"));
        const int tileSize = extractInt(levelJson, "tileEncodedSize");
        const int wordSize = extractInt(levelJson, "wordEncodedSize");
        level.tileEncodedSize = static_cast<uint16_t>(tileSize);
        level.wordEncodedSize = static_cast<uint16_t>(wordSize);
        level.firstFreeFragmentWord = static_cast<uint16_t>(extractInt(levelJson, "fieldA"));
        level.destructionDenominator = static_cast<uint16_t>(extractInt(levelJson, "fieldB"));

        appendHexRows(levelJson, "tiles_rows_hex", level.tiles, parseHexByteList);
        appendHexRows(levelJson, "word_rows_hex", level.wordLayer, parseHexWordList);

        for (const auto& spawnerJson : extractObjectArray(levelJson, "monsterSpawners")) {
            auto& spawner = level.monsterSpawners.emplace_back();
            visitSpawnerFields(spawner, [&]<typename T>(size_t, const char* key, T& value) {
                value = static_cast<T>(extractInt(spawnerJson, key));
            });
        }
        for (const auto& portalJson : extractObjectArray(levelJson, "portals")) {
            LevelPortal p;
            p.key = static_cast<uint16_t>(extractInt(portalJson, "key"));
            p.x = static_cast<uint16_t>(extractInt(portalJson, "x"));
            p.y = static_cast<uint16_t>(extractInt(portalJson, "y"));
            p.marker = static_cast<uint8_t>(extractInt(portalJson, "marker"));
            level.portals.push_back(p);
        }
        for (const auto& triggerJson : extractObjectArray(levelJson, "tileTriggers")) {
            TileTriggerRule rule;
            rule.wordRangeFirst = static_cast<uint16_t>(extractInt(triggerJson, "wordRangeFirst"));
            rule.wordRangeLast = static_cast<uint16_t>(extractInt(triggerJson, "wordRangeLast"));
            rule.triggerKey = static_cast<uint16_t>(extractInt(triggerJson, "triggerKey"));
            rule.from = extractU8Array4(triggerJson, "from");
            rule.to = extractU8Array4(triggerJson, "to");
            level.tileTriggers.push_back(rule);
        }

        setStartingCounts(level, tileCount, path, "level");
        if (level.destructionDenominator != static_cast<uint16_t>(level.startingDestructibleTiles)) {
            throw std::runtime_error(path + " fieldB does not match low word-layer damage count");
        }
        recoverLevelStreams(level, tileSize, wordSize);
        levels.push_back(std::move(level));
    }
    return levels;
}

}
