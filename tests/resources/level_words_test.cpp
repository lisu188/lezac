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

void checkLevelListing() {
    Level level;
    level.objectiveTile = 255;
    level.firstFreeFragmentWord = 0x401a;
    level.portals.push_back({10, 4, 8, 255});
    level.tileTriggers.push_back({3, 5, 6, {0, 7, 10, 255}, {240, 1, 0, 255}});
    std::ostringstream out;
    lezac::diagnostics::reportLevels(std::span{&level, 1}, out);
    if (out.view() != "level_1 offset=0 size=0x0 tile_encoded=0 word_encoded=0 objective_tile=255"
                      " required_bonus=0 required_destruction=0 fieldA=16410(0x401a) fieldB=0(0)"
                      " objective_tiles=0 destructible_tiles=0 spawners=0 portals=1 triggers=1\n"
                      "portal level=1 index=1 key=10 xy=4,8 marker=255\n"
                      "trigger level=1 index=1 range=3..5 key=6 from=0,7,10,255 to=240,1,0,255\n") {
        throw std::runtime_error("level listing changed");
    }
}

void checkSpawnerListing() {
    Level level;
    std::ostringstream out;
    const auto list = [&] {
        out.str("");
        lezac::diagnostics::reportSpawners(std::span{&level, 1}, out);
        return out.view();
    };
    if (list() != "level_1_spawners=0\nspawner_total=0\nmonster_kind_counts=none\nbehavior_counts=none\n") {
        throw std::runtime_error("empty spawner listing changed");
    }
    // A custom row need not satisfy the shipped map relationships.
    level.monsterSpawners.push_back({.x = 8, .y = 24, .storedCell = 77, .storedMapWord = 0xabcd,
                                    .monsterKind = 255, .spawnArg = 4});
    if (list() != "level_1_spawners=1\n"
                  "spawner level=1 index=1 enabled=0 budget=0 live=0 kind=255 behavior=4"
                  " xy=8,24 tile_index=77 saved=0xabcd ai0=0+0 ai1=0+0 ai2=0+0 random_hp=0+0"
                  " cooldown=0 reset=0 anim_delay=0\n"
                  "spawner_total=1\nmonster_kind_counts=255:1\nbehavior_counts=4:1\n") {
        throw std::runtime_error("stored spawner listing changed");
    }
}

void rejectsBank(std::span<const Level> raw, std::span<const Level> json, std::string_view reason) {
    std::ostringstream out;
    try {
        lezac::diagnostics::reportLevelRoundtrip(raw, json, out);
    } catch (const std::runtime_error& error) {
        if (error.what() == reason && out.view().empty()) return;
        throw;
    }
    throw std::runtime_error("accepted invalid bank: " + std::string(reason));
}

void checkRoundtrip(const std::vector<Level>& raw, const std::vector<Level>& json) {
    std::ostringstream out;
    lezac::diagnostics::reportLevelRoundtrip(raw, json, out);
    if (out.view() != "level_raw_roundtrip=ok levels=7 cells=47700 spawners=15 portals=21 triggers=3"
                      " fieldA_prefix=0x4000 fieldA_words=0x4005,0x401e,0x4036,0x403c,0x4066,0x409f,0x4041"
                      " fieldA_payloads=5,30,54,60,102,159,65"
                      " fieldB_words=0x0042,0x0189,0x02e3,0x01b3,0x03dc,0x0aa4,0x014a fieldB_total=5675\n") {
        throw std::runtime_error("level roundtrip summary changed");
    }

    rejectsBank(raw, {}, "raw level count did not match JSON levels");
    auto different = json;
    ++different.back().firstFreeFragmentWord;
    rejectsBank(raw, different, "raw level 7 did not match JSON level data");

    const auto rejectsBoth = [&](auto change, std::string_view reason) {
        auto wrong = raw;
        change(wrong);
        rejectsBank(wrong, wrong, reason);
    };
    rejectsBoth([](auto& bank) { ++bank.back().fileOffset; }, "raw level 7 did not match JSON level data");
    rejectsBoth([](auto& bank) { ++bank.back().firstFreeFragmentWord; }, "raw level 7 embedded field words changed");
    rejectsBoth([](auto& bank) { ++bank.front().destructionDenominator; }, "raw level 1 embedded field words changed");
    rejectsBoth([](auto& bank) { cell(bank.front(), 0x4000) = 1; }, "raw level physical damage count mismatch");
    // Identical decoders can both lose the SCH record's stored cell or word.
    rejectsBoth([](auto& bank) { bank[1].monsterSpawners.at(0).storedCell = 4571; },
                "raw level 2 stored spawner cell changed");
    rejectsBoth([](auto& bank) { bank[1].monsterSpawners.at(1).storedCell = 2850; },
                "raw level 2 stored spawner cell changed");
    rejectsBoth([](auto& bank) { bank.front().monsterSpawners.at(0).storedCell = 0xffff; },
                "raw level 1 stored spawner cell changed");
    rejectsBoth([](auto& bank) { bank[3].monsterSpawners.at(0).storedMapWord = 0; },
                "raw level 4 stored spawner word changed");
    rejectsBoth([](auto& bank) { bank.front().monsterSpawners.at(0).storedMapWord = 1; },
                "raw level 1 stored spawner word changed");
    rejectsBoth([](auto& bank) { bank.front().portals.clear(); }, "raw level aggregate counts changed");
    rejectsBoth([](auto& bank) { ++bank.front().tileEncodedSize; }, "raw level fixture assertions changed");
    rejectsBoth([](auto& bank) { bank.front().monsterSpawners.at(0).spawnArg = 255; },
                "raw spawner kind/behavior counts changed");
}
}  // namespace

int main() {
    try {
        auto levels = lezac::resources::loadRawLevels("LIVELS.SCH");
        const auto json = lezac::resources::loadLevels("LIVELS.SCH.json");
        checkLevelListing();
        checkSpawnerListing();
        checkRoundtrip(levels, json);
        const auto text = report(levels);
        if (text != report(json) ||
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
