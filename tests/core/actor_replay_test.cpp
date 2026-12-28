#include "actor_replay.hpp"

#include <iostream>
#include <string_view>

using namespace lezac::test::replay;

namespace {
constexpr IrqPolicy basic{Ports::Basic, "input", "output"};
constexpr IrqPolicy timer{Ports::WithTimer, "timer input", "timer output"};

void rejects(std::string_view expected, auto check) {
    try {
        check();
    } catch (const std::runtime_error& error) {
        if (error.what() == expected) return;
        throw;
    }
    throw std::runtime_error("expected replay rejection");
}

void registersAndTraces() {
    Reader input{{}, "truncated"};
    for (uint8_t i = 0; i < 13; ++i) input.bytes.insert(input.bytes.end(), {i, 1, i, 2});
    input.bytes.insert(input.bytes.end(), {1, 2, 3, 4, 5, 6, 7, 8});
    const auto columns = input.columns(2);
    require(columns[0].ax == 0x100 && columns[0].bp == 0x106 && columns[1].cs == 0x207 &&
            columns[1].ip == 0x20c && columns[0].flags == 0x04030201 && columns[1].flags == 0x08070605,
            "wrong column order");
    rejects("truncated", [&] { input.number(1); });

    Reader changes{{2, 0, 0, 0, 0xff, 0x3f}, "truncated"};
    for (uint8_t i = 0; i < 13; ++i) changes.bytes.insert(changes.bytes.end(), {i, 1});
    changes.bytes.insert(changes.bytes.end(), {1, 2, 3, 4, 1, 0x10, 0x34, 0x12, 0x78, 0x56});
    const auto rows = changes.countedDeltas("count", "mask");
    require(rows[0] == columns[0] && rows[1].ax == 0x1234 && rows[1].ip == 0x5678 &&
            rows[1].cs == 0x107 && rows[1].flags == 0x04030201, "wrong delta inheritance");
    changes.at = 6;
    require(changes.registers() == columns[0], "wrong register order");
    changes.at = 4;
    changes.bytes[5] = 0x7f;
    rejects("mask", [&] { changes.deltas(1, "mask"); });
    changes.at = 0;
    changes.bytes[0] = 1;
    rejects("count", [&] { changes.countedDeltas("count", "mask"); });
    changes.at = 0;
    rejects("mask", [&] { changes.deltas(1, "mask"); });
}

void busAndImage() {
    Memory<basic> memory;
    const auto bus = memory.bus();
    memory.store(0xfffff, 0x1234);
    require(memory.bytes[0] == 0x12 && bus.readWord(0xffff, 15) == 0x1234 && memory.writes.empty(),
            "setup write was traced or did not wrap");
    bus.writeDword(0xffff, 15, 0xabcdf00d);
    require(memory.writes == std::vector<Write>{{0xfffff, 2, 0xf00d}, {1, 2, 0xabcd}}, "wrong dword split");
    memory.store(0x10, 0x1234);
    bus.writeDword(1, 0xfffe, 0xdeadbeef);
    require(bus.readDword(1, 0xfffe) == 0x1234beef && memory.word(0x1001, 0) == 0xdead,
            "read offset and linear write wrapping differ");
    bus.outByte(0x20, 1);
    require(bus.inByte(0x61) == 0, "wrong port value");
    rejects("output", [&] { bus.outByte(0x42, 0); });
    rejects("input", [&] { bus.inByte(0x20); });
    Memory<timer> timed;
    timed.bus().outByte(0x42, 0);
    timed.bus().outByte(0x43, 0);
    rejects("timer output", [&] { timed.bus().outByte(0x44, 0); });

    Reader exe{Bytes(34), "truncated"};
    exe.bytes[6] = 1;
    exe.bytes[8] = 2;
    exe.bytes[24] = 28;
    exe.bytes[33] = 0xff;
    auto relocate = [&] { return Memory<basic>::relocate(exe, "layout", "relocation"); };
    auto image = relocate();
    require(image.word(0x1000, 0) == 0x0f00 && image.writes.empty(), "wrong relocation");
    exe.bytes[31] = 0xf0;
    rejects("relocation", relocate);
    exe.bytes[24] = 29;
    rejects("layout", relocate);
    exe.bytes[24] = 28;
    exe.bytes.resize(32 + 0xf0001);
    rejects("layout", relocate);
}
}

int main() try {
    registersAndTraces();
    busAndImage();
    std::cout << "actor_replay=ok\n";
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
