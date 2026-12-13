#include "gameplay/collapse_seed.hpp"
#include "gameplay/map_plane_memory.hpp"

#include <iostream>
#include <stdexcept>
#include <vector>

static void require(bool condition) {
    if (!condition) throw std::runtime_error("physical collapse seed differs");
}

int main() {
    try {
        for (bool shared : {false, true}) {
            lezac::gameplay::MapPlaneMemory memory;
            if (shared) memory.beginLevel({}, {}, 1980);
            std::vector<uint8_t> tiles(1980);
            std::vector<uint16_t> words(1980);
            auto read = [&](uint16_t cell) {
                require(cell < 32768);
                return memory.readWord(cell, tiles, words);
            };
            auto write = [&](uint16_t cell, uint16_t word) {
                require(cell < 32768);
                memory.writeWord(cell, word, tiles, words);
            };
            for (uint16_t seed : {uint16_t{2013}, uint16_t{32748}}) {
                write(seed, 0x12);
                const auto result = lezac::gameplay::seedCollapseWordGroupPhysical(60, seed, read, write);
                require(result.cells == std::vector<size_t>{seed});
                require(result.firstOffsetBytes == static_cast<uint16_t>(2u * seed));
                require(result.lastOffsetBytes == result.firstOffsetBytes && read(seed) == 0x8012);
                require(lezac::gameplay::seedCollapseWordGroupPhysical(60, seed, read, write).cells.empty());
                write(seed, 0);
            }
            write(32748, 0x12);
            const auto wrapped = lezac::gameplay::seedCollapseWordGroupPhysical(60, 65516, read, write);
            require(wrapped.cells == std::vector<size_t>{32748});
            write(32748, 0);
            write(1979, 0x12);
            write(1980, 0x12);
            const auto crossing = lezac::gameplay::seedCollapseWordGroupPhysical(60, 1979, read, write);
            require(crossing.cells == std::vector<size_t>({1979, 1980}));
            require(read(1979) == 0x8012 && read(1980) == 0x8012);
            require(lezac::gameplay::seedCollapseWordGroupPhysical(0, 2013, read, write).cells.empty());
            // A pair crossing byte 0xfffe has a nonzero perimeter on both
            // sides of the physical segment boundary.
            for (int row = -1; row <= 1; ++row)
                for (int col = -2; col <= 1; ++col)
                    write(static_cast<uint16_t>((row * 60 + col) & 0x7fff), 0x1234);
            write(32767, 0);
            write(0, 0);
            const auto pair = lezac::gameplay::seedCollapseWordGroupPhysical(60, 65535, read, write);
            require(pair.cells == std::vector<size_t>({32767, 0}));
            require(pair.firstOffsetBytes == 65534 && pair.lastOffsetBytes == 0);
            require(read(32767) == 0x8000 && read(0) == 0x8000);
        }
        std::vector<uint16_t> logical(1980, 0x1234);
        logical[120] = 0;  // Bounded: removing the logical empty-cell filter would mark this word.
        require(lezac::gameplay::seedCollapseWordGroup(logical, 60, 2013).cells.empty());
        require(lezac::gameplay::seedCollapseWordGroup(logical, 60, 120).cells.empty());
        require(logical[120] == 0);
        const auto noWrite = [](uint16_t, uint16_t) { throw std::runtime_error("unbounded seed wrote a word"); };
        for (auto width : {1, 60, 64}) {
            const auto emptyPlane = [](uint16_t) -> uint16_t { return 0; };
            require(lezac::gameplay::seedCollapseWordGroupPhysical(width, 120, emptyPlane, noWrite).cells.empty());
        }
        // Row 1 ends at 0x7ffe and admits every signed even DI. Row 2
        // ends at 0x8076 so the vertical step itself would terminate.
        const auto lastColumn = [](uint16_t cell) -> uint16_t {
            return cell == 16383 || cell == 16443 ? 0 : 1;
        };
        require(lezac::gameplay::seedCollapseWordGroupPhysical(60, 16383, lastColumn, noWrite).cells.empty());
        // With a stride of 120, 0x7ff8 is the greatest signed offset
        // reachable in its row cycle, even though no DI reaches 0x7ffe.
        const auto lastRow = [](uint16_t cell) -> uint16_t { return cell == 16380 ? 0 : 1; };
        require(lezac::gameplay::seedCollapseWordGroupPhysical(60, 16380, lastRow, noWrite).cells.empty());
        for (const size_t seed : {size_t{32768}, size_t{65535}, size_t{65536}}) {
            std::vector<uint16_t> wide(seed + 1);
            const size_t alias = seed & 0x7fff;
            wide[alias] = 0x34;
            wide[seed] = 0x12;
            const auto before = wide;
            require(lezac::gameplay::seedCollapseWordGroup(wide, 60, seed).cells.empty());
            require(wide == before);
        }
        std::cout << "physical_collapse_seed=ok layouts=2 wrapped=1 crossing=1 logical_adapter=1\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
