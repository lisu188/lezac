#include "diagnostics/level_words.hpp"

#include "core/progress.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <iomanip>
#include <map>
#include <ostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace lezac::diagnostics {
namespace {

constexpr uint16_t firstFragment = 0x4000;
constexpr uint16_t firstFragile = 0x7fbd;
constexpr uint16_t damagedBit = 0x8000;

struct FragmentCounts {
    int ordinary;
    int fragile;
};
constexpr std::array<FragmentCounts, 7> shipped{{{5, 5}, {30, 2}, {54, 4}, {60, 4},
                                                 {102, 4}, {159, 0}, {65, 7}}};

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
        if (ordinary != shipped[index].ordinary || fragile != shipped[index].fragile) {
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
