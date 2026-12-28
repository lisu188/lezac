#include "diagnostics/level_words.hpp"

#include <algorithm>
#include <cstdint>
#include <iostream>
#include <span>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace {
using lezac::resources::Level;

std::string report(std::span<const Level> levels) {
    std::ostringstream out;
    lezac::diagnostics::reportLevelWords(levels, out);
    return out.str();
}

uint16_t& cell(Level& level, uint16_t word) {
    const auto it = std::ranges::find(level.wordLayer, word);
    if (it == level.wordLayer.end()) throw std::runtime_error("missing reference word");
    return *it;
}

void rejects(std::vector<Level> levels, auto change, std::string_view reason) {
    change(levels.front());
    try {
        (void)report(levels);
    } catch (const std::runtime_error& error) {
        if (std::string_view(error.what()).find(reason) != std::string_view::npos) return;
        throw;
    }
    throw std::runtime_error("accepted invalid plane: " + std::string(reason));
}
}  // namespace

int main() {
    try {
        auto levels = lezac::resources::loadRawLevels("LIVELS.SCH");
        const auto text = report(levels);
        if (text != report(lezac::resources::loadLevels("LIVELS.SCH.json")) ||
            !text.contains("fragment_words=ok levels=7 ordinary=475 fragile=26 next_matches=7\n") ||
            !text.contains("word_layer=ok levels=7 low=5675 high=501 high_unique=501 high_components=268 ")) {
            throw std::runtime_error("shipped word-layer reports differ");
        }

        // These preserve the ordinary count. Neither the old aggregate comparison
        // nor masking the prefix of fieldA is sufficient to check map order.
        rejects(levels, [](Level& l) { l.firstFreeFragmentWord &= 0x3fff; }, "fieldA");
        rejects(levels, [](Level& l) { l.firstFreeFragmentWord |= 0x8000; }, "fieldA");
        rejects(levels, [](Level& l) { ++l.firstFreeFragmentWord; }, "fieldA");
        rejects(levels, [](Level& l) { ++l.destructionDenominator; }, "fieldB");
        rejects(levels, [](Level& l) { std::swap(cell(l, 0x4000), cell(l, 0x4001)); }, "ordinary");
        rejects(levels, [](Level& l) { cell(l, 0x4001) = 0x4000; }, "ordinary");
        rejects(levels, [](Level& l) { cell(l, 0x7fbd) = 0x7fbe; }, "duplicate fragile");
        rejects(levels, [](Level& l) { cell(l, 0x7fbd) = 0x7fff; }, "gap in fragile");
        rejects(levels, [](Level& l) { cell(l, 0x4004) = 0; --l.firstFreeFragmentWord; }, "fragment counts");
        rejects(levels, [](Level& l) { cell(l, 0x7fbd) |= 0x8000; }, "damaged");
        rejects(levels, [](Level& l) { l.width = 0; }, "extent");
        rejects(levels, [](Level& l) { l.wordLayer.pop_back(); }, "extent");

        std::swap(cell(levels.front(), 0x7fbd), cell(levels.front(), 0x7fbe));
        if (report(levels) != text) throw std::runtime_error("fragile order changed the report");
        std::cout << "level_fragment_words=ok formats=2 levels=7 ordinary=475 fragile=26 guards=12\n";
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
