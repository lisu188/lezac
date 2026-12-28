#include "resources/io.hpp"
#include "resources/levels.hpp"

#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace {
void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

// Invert the layout using only the parsed JSON fields, including record counts
// and the little-endian sizes. Never splice bytes from the reference bank.
std::vector<uint8_t> rebuild(const std::vector<lezac::resources::Level>& levels) {
    std::vector<uint8_t> bytes;
    const auto byte = [&](size_t v) {
        require(v <= 255, "level byte overflow");
        bytes.push_back(static_cast<uint8_t>(v));
    };
    const auto word = [&](size_t v) { byte(v & 255); byte(v >> 8); };
    const auto append = [&](const auto& data) { bytes.insert(bytes.end(), data.begin(), data.end()); };
    for (const auto& level : levels) {
        require(bytes.size() == level.fileOffset, "level offset mismatch");
        require(!level.encodedTiles.empty() && level.encodedTiles.size() == level.tileEncodedSize &&
                !level.encodedWords.empty() && level.encodedWords.size() == level.wordEncodedSize,
                "missing compressed planes");
        word(level.width);
        word(level.height);
        byte(level.objectiveTile);
        word(level.requiredBonus);
        byte(level.requiredDestruction);
        word(level.encodedTiles.size());
        append(level.encodedTiles);
        word(level.encodedWords.size());
        append(level.encodedWords);
        word(level.firstFreeFragmentWord);
        word(level.destructionDenominator);
        byte(level.monsterSpawners.size());
        for (const auto& spawner : level.monsterSpawners) append(packMonsterSpawner(spawner));
        byte(level.portals.size());
        for (const auto& portal : level.portals) {
            word(portal.key);
            word(portal.x);
            word(portal.y);
            byte(portal.marker);
        }
        byte(level.tileTriggers.size());
        for (const auto& trigger : level.tileTriggers) {
            word(trigger.wordRangeFirst);
            word(trigger.wordRangeLast);
            word(trigger.triggerKey);
            append(trigger.from);
            append(trigger.to);
        }
    }
    return bytes;
}
}  // namespace

int main(int argc, char** argv) {
    try {
        using namespace lezac::resources;
        const auto levels = loadLevels("LIVELS.SCH.json");
        require(levels.size() == 7, "level count mismatch");
        const auto bytes = rebuild(levels);
        require(bytes.size() == 41047, "level bank extent mismatch");
        if (argc == 3 && std::string_view(argv[1]) == "--emit") {
            std::ofstream out(argv[2], std::ios::binary);
            out.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
            out.close();
            require(out.good(), "level bank write failed");
            std::cout << "level_bank_emitted=ok bytes=" << bytes.size() << '\n';
            return 0;
        }
        require(argc == 1, "unexpected level bank test arguments");
        require(bytes == readFile("LIVELS.SCH"), "JSON reconstruction differs from original bank");
        require(levels == loadRawLevels("LIVELS.SCH"), "decoded level models differ");
        std::cout << "level_bank_roundtrip=ok levels=7 planes=14 bytes=" << bytes.size() << '\n';
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
