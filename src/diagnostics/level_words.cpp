#include "diagnostics/level_words.hpp"

#include "core/progress.hpp"
#include "diagnostics/hex.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <iomanip>
#include <map>
#include <ostream>
#include <ranges>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace lezac::diagnostics {
namespace {

constexpr uint16_t firstFragment = 0x4000;
constexpr uint16_t firstFragile = 0x7fbd;
constexpr uint16_t damagedBit = 0x8000;

struct ShippedLevel {
    size_t offset;
    uint16_t firstFreeFragmentWord;
    uint16_t destructionDenominator;
    int fragile;

    constexpr int ordinary() const { return firstFreeFragmentWord & 0x3fff; }
};

// Raw and JSON must agree with the stored header, not just with each other.
constexpr std::array<ShippedLevel, 7> shipped{{
    {    0, 0x4005, 0x0042, 5},
    { 1242, 0x401e, 0x0189, 2},
    { 4923, 0x4036, 0x02e3, 4},
    {10984, 0x403c, 0x01b3, 4},
    {15225, 0x4066, 0x03dc, 4},
    {21546, 0x409f, 0x0aa4, 0},
    {36128, 0x4041, 0x014a, 7},
}};

void writeList(std::ostream& out, const auto& values, auto project) {
    for (auto [i, value] : std::views::enumerate(values)) {
        if (i != 0) out << ',';
        out << project(value);
    }
}

struct SpawnerCounts {
    using Histogram = std::map<int, int>;
    Histogram kinds;
    Histogram behaviors;
    size_t total = 0;

    void add(const resources::MonsterSpawner& spawner) {
        ++kinds[spawner.monsterKind];
        ++behaviors[spawner.spawnArg];
        ++total;
    }
};

void checkStoredCell(const resources::Level& level, const resources::MonsterSpawner& spawner,
                     size_t number) {
    // In the shipped bank both Level 2 cells are exactly four rows below x/y.
    const int column = spawner.x / 8;
    const int row = spawner.y / 8 + (number == 2 ? 4 : 0);
    if (spawner.x % 8 || spawner.y % 8 || column >= level.width || row >= level.height ||
        spawner.storedCell != int64_t{row} * level.width + column ||
        spawner.storedCell >= level.wordLayer.size()) {
        throw std::runtime_error("raw level " + std::to_string(number) + " stored spawner cell changed");
    }
    if (spawner.storedMapWord != level.wordLayer[spawner.storedCell]) {
        throw std::runtime_error("raw level " + std::to_string(number) + " stored spawner word changed");
    }
}

constexpr bool isFragment(uint16_t word) {
    return word >= firstFragment && word < damagedBit;
}

int componentCount(std::span<const uint16_t> words, size_t width, bool sameWordOnly) {
    std::vector<bool> visited(words.size());
    std::vector<size_t> stack;
    int components = 0;
    for (size_t start = 0; start < words.size(); ++start) {
        if (visited[start] || !isFragment(words[start])) continue;
        ++components;
        visited[start] = true;
        stack.push_back(start);
        const auto visit = [&](size_t index) {
            if (visited[index] || !isFragment(words[index])) return;
            if (sameWordOnly && words[index] != words[start]) return;
            visited[index] = true;
            stack.push_back(index);
        };
        while (!stack.empty()) {
            const size_t index = stack.back();
            stack.pop_back();
            if (index % width != 0) visit(index - 1);
            if (index % width + 1 < width) visit(index + 1);
            if (index >= width) visit(index - width);
            if (index + width < words.size()) visit(index + width);
        }
    }
    return components;
}

struct LevelWordAnalysis {
    std::map<uint16_t, int> counts;
    int nonzero = 0;
    int lowWords = 0;
    int highWords = 0;
    int lowUnique = 0;
    int highUnique = 0;
    int highComponents = 0;
    int highSameWordComponents = 0;
    int ordinary = 0;
    int fragile = 0;

    LevelWordAnalysis(const resources::Level& level, size_t index) {
        const auto fail = [index](const char* reason) {
            throw std::runtime_error("level " + std::to_string(index + 1) + ": " + reason);
        };
        if (level.width <= 0 || level.height <= 0 ||
            level.wordLayer.size() % static_cast<size_t>(level.width) != 0 ||
            level.wordLayer.size() / static_cast<size_t>(level.width) != static_cast<size_t>(level.height)) {
            fail("word plane extent differs from map dimensions");
        }
        // Ordinary IDs advance in map order, but fragile IDs can be permuted.
        for (const uint16_t word : level.wordLayer) {
            if (word == 0) continue;
            ++nonzero;
            const bool first = ++counts[word] == 1;
            if (core::countsForPhysicalDamageProgress(word)) {
                ++lowWords;
                if (first) ++lowUnique;
            } else if (isFragment(word)) {
                ++highWords;
                if (first) ++highUnique;
                if (word < firstFragile) {
                    if (word != firstFragment + ordinary) fail("ordinary fragment sequence differs");
                    ++ordinary;
                } else {
                    if (!first) fail("duplicate fragile fragment");
                    ++fragile;
                }
            } else {
                fail("damaged word in initial plane");
            }
        }
        if (level.firstFreeFragmentWord != firstFragment + ordinary) fail("fieldA is not the next fragment word");
        if (level.destructionDenominator != lowWords) fail("fieldB is not the physical cell count");
        if (ordinary != shipped[index].ordinary() || fragile != shipped[index].fragile) {
            fail("initial fragment counts differ");
        }
        for (int i = 0; i < fragile; ++i) {
            if (!counts.contains(static_cast<uint16_t>(firstFragile + i))) fail("gap in fragile fragments");
        }
        const auto width = static_cast<size_t>(level.width);
        highComponents = componentCount(level.wordLayer, width, false);
        highSameWordComponents = componentCount(level.wordLayer, width, true);
    }

    int countWord(uint16_t word) const {
        const auto it = counts.find(word);
        return it == counts.end() ? 0 : it->second;
    }

    void print(std::ostream& out, const resources::Level& level, size_t levelIndex) const {
        const int fieldAPayload = level.firstFreeFragmentWord & 0x3fffu;
        out << "word_layer level=" << (levelIndex + 1)
            << " cells=" << level.wordLayer.size()
            << " nonzero=" << nonzero
            << " unique=" << counts.size()
            << " low_unique=" << lowUnique
            << " high_unique=" << highUnique
            << " low=" << lowWords
            << " high=" << highWords
            << " high_components=" << highComponents
            << " high_same_word_components=" << highSameWordComponents
            << " damaged=" << (nonzero - lowWords - highWords)
            << " min=" << std::showbase << std::hex << (nonzero ? counts.begin()->first : 0)
            << " max=" << (nonzero ? counts.rbegin()->first : 0)
            << std::dec << std::noshowbase
            << " fieldA_count=" << countWord(level.firstFreeFragmentWord)
            << " fieldA_mask_count=" << countWord(static_cast<uint16_t>(level.firstFreeFragmentWord & 0x7fffu))
            << " fieldA_payload=" << fieldAPayload
            << " fieldA_payload_delta_high=" << (highWords - fieldAPayload)
            << " fieldA_payload_delta_high_unique=" << (highUnique - fieldAPayload)
            << " fieldA_payload_delta_high_components=" << (highComponents - fieldAPayload)
            << " fieldA_payload_delta_high_same_word_components="
            << (highSameWordComponents - fieldAPayload)
            << " fieldB_count=" << countWord(level.destructionDenominator)
            << " fieldB_delta_low=" << (lowWords - static_cast<int>(level.destructionDenominator))
            << '\n';
        std::vector<std::pair<uint16_t, int>> top(counts.begin(), counts.end());
        std::ranges::sort(top, [](const auto& a, const auto& b) {
            return a.second != b.second ? a.second > b.second : a.first < b.first;
        });
        out << "top_words level=" << (levelIndex + 1) << ' ';
        if (top.empty()) out << "none";
        for (size_t i = 0; i < top.size() && i < 8; ++i) {
            if (i != 0) out << ',';
            out << std::showbase << std::hex << top[i].first
                << std::dec << std::noshowbase << ':' << top[i].second;
        }
        out << '\n';
    }
};

}  // namespace

void reportLevels(std::span<const resources::Level> levels, std::ostream& out) {
    for (auto [index, level] : std::views::enumerate(levels)) {
        const auto number = index + 1;
        out << "level_" << number
            << " offset=" << level.fileOffset
            << " size=" << level.width << 'x' << level.height
            << " tile_encoded=" << level.tileEncodedSize
            << " word_encoded=" << level.wordEncodedSize
            << " objective_tile=" << static_cast<int>(level.objectiveTile)
            << " required_bonus=" << level.requiredBonus
            << " required_destruction=" << static_cast<int>(level.requiredDestruction)
            << " fieldA=" << level.firstFreeFragmentWord
            << '(' << std::showbase << std::hex << level.firstFreeFragmentWord
            << std::dec << std::noshowbase << ')'
            << " fieldB=" << level.destructionDenominator
            << '(' << std::showbase << std::hex << level.destructionDenominator
            << std::dec << std::noshowbase << ')'
            << " objective_tiles=" << level.startingObjectiveTiles
            << " destructible_tiles=" << level.startingDestructibleTiles
            << " spawners=" << level.monsterSpawners.size()
            << " portals=" << level.portals.size()
            << " triggers=" << level.tileTriggers.size() << '\n';
        for (auto [i, portal] : std::views::enumerate(level.portals)) {
            out << "portal level=" << number << " index=" << (i + 1)
                << " key=" << portal.key << " xy=" << portal.x << ',' << portal.y
                << " marker=" << static_cast<int>(portal.marker) << '\n';
        }
        for (auto [i, rule] : std::views::enumerate(level.tileTriggers)) {
            out << "trigger level=" << number << " index=" << (i + 1)
                << " range=" << rule.wordRangeFirst << ".." << rule.wordRangeLast
                << " key=" << rule.triggerKey << " from=";
            const auto decimal = [](uint8_t tile) { return static_cast<int>(tile); };
            writeList(out, rule.from, decimal);
            out << " to=";
            writeList(out, rule.to, decimal);
            out << '\n';
        }
    }
}

void reportSpawners(std::span<const resources::Level> levels, std::ostream& out) {
    SpawnerCounts counts;
    for (auto [index, level] : std::views::enumerate(levels)) {
        const auto number = index + 1;
        out << "level_" << number << "_spawners=" << level.monsterSpawners.size() << '\n';
        for (auto [i, spawner] : std::views::enumerate(level.monsterSpawners)) {
            counts.add(spawner);
            out << "spawner level=" << number << " index=" << (i + 1)
                << " enabled=" << static_cast<int>(spawner.enabled)
                << " budget=" << static_cast<int>(spawner.spawnBudget)
                << " live=" << static_cast<int>(spawner.liveAllowance)
                << " kind=" << static_cast<int>(spawner.monsterKind)
                << " behavior=" << static_cast<int>(spawner.spawnArg)
                << " xy=" << spawner.x << ',' << spawner.y
                << " tile_index=" << spawner.storedCell
                << " saved=" << std::showbase << std::hex << spawner.storedMapWord << std::dec << std::noshowbase
                << " ai0=" << spawner.param0Base << '+' << spawner.param0Range
                << " ai1=" << spawner.param1Base << '+' << spawner.param1Range
                << " ai2=" << spawner.param2Base << '+' << spawner.param2Range
                << " random_hp=" << static_cast<int>(spawner.randomBase) << '+' << static_cast<int>(spawner.randomRange)
                << " cooldown=" << static_cast<int>(spawner.cooldown)
                << " reset=" << static_cast<int>(spawner.cooldownReset)
                << " anim_delay=" << static_cast<int>(spawner.animationDelay) << '\n';
        }
    }
    const auto printCounts = [&](const char* label, const SpawnerCounts::Histogram& values) {
        out << label << '=';
        if (values.empty()) out << "none";
        writeList(out, values, [](const auto& entry) {
            return std::to_string(entry.first) + ':' + std::to_string(entry.second);
        });
        out << '\n';
    };
    out << "spawner_total=" << counts.total << '\n';
    printCounts("monster_kind_counts", counts.kinds);
    printCounts("behavior_counts", counts.behaviors);
}

void reportLevelRoundtrip(std::span<const resources::Level> rawLevels,
                          std::span<const resources::Level> jsonLevels, std::ostream& out) {
    if (rawLevels.size() != jsonLevels.size() || rawLevels.size() != shipped.size()) {
        throw std::runtime_error("raw level count did not match JSON levels");
    }

    size_t cells = 0;
    SpawnerCounts spawners;
    size_t portals = 0;
    size_t triggers = 0;
    int totalDenominator = 0;
    for (size_t i = 0; i < shipped.size(); ++i) {
        const auto& raw = rawLevels[i];
        const auto& json = jsonLevels[i];
        const auto& expected = shipped[i];
        if (raw.fileOffset != expected.offset || raw != json) {
            throw std::runtime_error("raw level " + std::to_string(i + 1) +
                                     " did not match JSON level data");
        }
        if (raw.firstFreeFragmentWord != expected.firstFreeFragmentWord ||
            raw.destructionDenominator != expected.destructionDenominator ||
            (raw.firstFreeFragmentWord & 0xc000u) != firstFragment) {
            throw std::runtime_error("raw level " + std::to_string(i + 1) +
                                     " embedded field words changed");
        }
        if (raw.destructionDenominator !=
                static_cast<uint16_t>(core::countPhysicalDamageProgressCells(raw.wordLayer)) ||
            raw.startingDestructibleTiles != raw.destructionDenominator ||
            json.startingDestructibleTiles != json.destructionDenominator) {
            throw std::runtime_error("raw level physical damage count mismatch");
        }
        for (const auto& spawner : raw.monsterSpawners) {
            checkStoredCell(raw, spawner, i + 1);
            spawners.add(spawner);
        }
        cells += static_cast<size_t>(raw.width) * raw.height;
        portals += raw.portals.size();
        triggers += raw.tileTriggers.size();
        totalDenominator += raw.destructionDenominator;
    }

    if (cells != 47700 || spawners.total != 15 || portals != 21 || triggers != 3) {
        throw std::runtime_error("raw level aggregate counts changed");
    }
    if (rawLevels[0].width != 60 || rawLevels[0].height != 33 ||
        rawLevels[0].tileEncodedSize != 609 || rawLevels[0].wordEncodedSize != 570 ||
        rawLevels[5].monsterSpawners.size() != 4 || rawLevels[5].tileTriggers.size() != 2 ||
        !rawLevels[6].monsterSpawners.empty() || rawLevels[6].tileTriggers.size() != 1) {
        throw std::runtime_error("raw level fixture assertions changed");
    }
    if (spawners.kinds != SpawnerCounts::Histogram{{1, 7}, {2, 2}, {3, 3}, {4, 3}} ||
        spawners.behaviors != SpawnerCounts::Histogram{{3, 9}, {4, 6}}) {
        throw std::runtime_error("raw spawner kind/behavior counts changed");
    }

    out << "level_raw_roundtrip=ok levels=" << rawLevels.size()
        << " cells=" << cells << " spawners=" << spawners.total << " portals=" << portals
        << " triggers=" << triggers << " fieldA_prefix=0x4000 fieldA_words=";
    writeList(out, shipped, [](const auto& row) { return hex4(row.firstFreeFragmentWord); });
    out << " fieldA_payloads=";
    writeList(out, shipped, [](const auto& row) { return row.ordinary(); });
    out << " fieldB_words=";
    writeList(out, shipped, [](const auto& row) { return hex4(row.destructionDenominator); });
    out << " fieldB_total=" << totalDenominator << '\n';
}

void reportLevelWords(std::span<const resources::Level> levels, std::ostream& out) {
    if (levels.size() != shipped.size()) throw std::runtime_error("expected seven starting word planes");
    int totalOrdinary = 0;
    int totalFragile = 0;
    int levelsSeen = 0;
    int totalLowWords = 0;
    int totalHighWords = 0;
    int totalHighUnique = 0;
    int totalHighComponents = 0;
    int totalHighSameWordComponents = 0;
    int totalFieldB = 0;
    int fieldBMatchesLow = 0;
    int fieldAPayloadMatchesHigh = 0;
    int fieldAPayloadMatchesHighUnique = 0;
    int fieldAPayloadMatchesHighComponents = 0;
    int fieldAPayloadMatchesHighSameWordComponents = 0;
    for (size_t i = 0; i < levels.size(); ++i) {
        const auto& level = levels[i];
        const LevelWordAnalysis words(level, i);
        words.print(out, level, i);
        totalOrdinary += words.ordinary;
        totalFragile += words.fragile;
        const int fieldAPayload = level.firstFreeFragmentWord & 0x3fffu;
        ++levelsSeen;
        totalLowWords += words.lowWords;
        totalHighWords += words.highWords;
        totalHighUnique += words.highUnique;
        totalHighComponents += words.highComponents;
        totalHighSameWordComponents += words.highSameWordComponents;
        totalFieldB += level.destructionDenominator;
        if (static_cast<int>(level.destructionDenominator) == words.lowWords) ++fieldBMatchesLow;
        if (fieldAPayload == words.highWords) ++fieldAPayloadMatchesHigh;
        if (fieldAPayload == words.highUnique) ++fieldAPayloadMatchesHighUnique;
        if (fieldAPayload == words.highComponents) ++fieldAPayloadMatchesHighComponents;
        if (fieldAPayload == words.highSameWordComponents) {
            ++fieldAPayloadMatchesHighSameWordComponents;
        }
    }
    if (totalOrdinary != 475 || totalFragile != 26 || totalLowWords != 5675 || totalHighWords != 501 ||
        totalHighUnique != 501 || totalHighComponents != 268 ||
        totalHighSameWordComponents != 501 || totalFieldB != 5675 ||
        fieldBMatchesLow != 7 || fieldAPayloadMatchesHigh != 1 ||
        fieldAPayloadMatchesHighUnique != 1 ||
        fieldAPayloadMatchesHighComponents != 0 ||
        fieldAPayloadMatchesHighSameWordComponents != 1) {
        throw std::runtime_error("word-layer embedded field summary changed");
    }
    out << "fragment_words=ok levels=" << levelsSeen << " ordinary=" << totalOrdinary
        << " fragile=" << totalFragile << " next_matches=" << levelsSeen << '\n';
    out << "word_layer=ok levels=" << levelsSeen
        << " low=" << totalLowWords
        << " high=" << totalHighWords
        << " high_unique=" << totalHighUnique
        << " high_components=" << totalHighComponents
        << " high_same_word_components=" << totalHighSameWordComponents
        << " fieldB_total=" << totalFieldB
        << " fieldB_matches_low=" << fieldBMatchesLow
        << " fieldA_payload_matches_high=" << fieldAPayloadMatchesHigh
        << " fieldA_payload_matches_high_unique="
        << fieldAPayloadMatchesHighUnique
        << " fieldA_payload_matches_high_components="
        << fieldAPayloadMatchesHighComponents
        << " fieldA_payload_matches_high_same_word_components="
        << fieldAPayloadMatchesHighSameWordComponents << '\n';
}

}  // namespace lezac::diagnostics
