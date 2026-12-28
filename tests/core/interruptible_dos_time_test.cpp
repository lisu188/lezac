#include "clock_replay.hpp"

#include <algorithm>
#include <optional>
#include <string_view>

using namespace lezac::core;
using namespace lezac::test::timing;

namespace {
struct Expected {
    DosGetTimeRegisters registers;
    uint32_t mask, ticks, pspStack, io;
    uint8_t motor, drive;
    std::vector<uint8_t> stack, globals;
};
Expected state(Reader& reader, unsigned stackLength) {
    const auto r = reader.registers();
    const auto mask = reader.number(4), ticks = reader.number(4), pspStack = reader.number(4);
    const auto motor = static_cast<uint8_t>(reader.number(1)), drive = static_cast<uint8_t>(reader.number(1));
    const auto io = reader.number(4);
    return {r, mask, ticks, pspStack, io, motor, drive, reader.take(stackLength), reader.take(10)};
}

std::size_t original(Reader reader, const ClockCases& clocks = {}) {
    require(reader.take(8) == std::vector<uint8_t>({'L','Z','D','T','I','R','0','1'}), "projection version differs");
    const auto count = reader.number(4);
    require(count > 0 && count <= 256, "case domain differs");
    require(clocks.empty() || clocks.size() == count, "CPU/clock case count differs");
    std::size_t comparisons = 0, delivered = 0, predicted = 0;
    for (unsigned caseIndex = 0; caseIndex < count; ++caseIndex) {
        const auto game = reader.word(), base = reader.word(), psp = reader.word(), ss = reader.word();
        const auto entrySp = reader.word(), stackBase = reader.word(), stackLength = reader.word();
        const auto bankSegment = reader.word(), bankOffset = reader.word(), bankLength = reader.word();
        const auto vectorIp = reader.word(), vectorCs = reader.word();
        const bool legacy = reader.number(1) != 0;
        const auto stateCount = reader.number(4), ioCount = reader.number(4), irqCount = reader.number(4);
        require(stateCount != 0, "empty CPU projection");
        require(stackLength == (legacy ? 64 : 128), "stack scope differs");
        std::vector<uint32_t> deliveries;
        for (unsigned i = 0; i < irqCount; ++i) deliveries.push_back(reader.number(4));
        const auto bank = reader.take(bankLength);
        std::vector<Expected> states;
        for (unsigned i = 0; i < stateCount; ++i) states.push_back(state(reader, stackLength));
        std::vector<Io> io;
        for (unsigned i = 0; i < ioCount; ++i) {
            const bool output = reader.number(1) != 0; const auto port = reader.word();
            io.emplace_back(output, port, static_cast<uint8_t>(reader.number(1)));
        }
        for (bool restore : {false, true}) {
            std::optional<PicWorkClock> clock;
            if (!clocks.empty()) {
                require(clocks[caseIndex].size() == stateCount, "CPU/clock state count differs");
                clock.emplace(clocks[caseIndex].front());
            }
            Memory memory; memory.script = io;
            memory.seed(bankSegment, bankOffset, bank);
            memory.seed(ss, legacy ? entrySp : stackBase, states[0].stack, true);
            if (legacy) for (unsigned i = 0; i < 80; ++i)
                memory.writable[Memory::address(ss, static_cast<uint16_t>(entrySp - 80 + i))] = 1;
            seedGlobals(memory, static_cast<uint16_t>(game + 0xaa2), states[0].globals, legacy);
            memory.seedNumber(0, 0x70, uint32_t{vectorIp} | (uint32_t{vectorCs} << 16), 4);
            memory.seedNumber(0x40, 0x6c, states[0].ticks, 4, true);
            memory.seedNumber(0x40, 0x40, states[0].motor, 1, true);
            memory.seedNumber(0x40, 0x3f, states[0].drive, 1, true);
            memory.seedNumber(psp, 0x2e, states[0].pspStack, 4, true);
            InterruptibleDosTimeOperation operation(states[0].registers, base, psp, game, 0x200000);
            const auto bus = memory.bus(clock ? &*clock : nullptr);
            for (unsigned step = 0; step < stateCount; ++step) {
                if (!clock && std::ranges::contains(deliveries, step))
                    operation.deliverTimerInterrupt(bus);
                const auto& expected = states[step];
                auto actual = operation.registers(), wanted = expected.registers;
                const auto context = "case=" + std::to_string(caseIndex) + " state=" + std::to_string(step);
                if (clock) compareClock(*clock, clocks[caseIndex][step], context, ClockScope::DosTime);
                require(((actual.flags ^ wanted.flags) & expected.mask) == 0, context + " defined flags differ");
                actual.flags = wanted.flags = 0;
                require(actual == wanted, context + " registers differ");
                require(memory.read(0x40, 0x6c, 4) == expected.ticks && memory.read(psp, 0x2e, 4) == expected.pspStack,
                        context + " shared clock or PSP differs");
                require(memory.io == expected.io, context + " I/O count differs");
                if (!legacy) require(memory.read(0x40, 0x40, 1) == expected.motor &&
                    memory.read(0x40, 0x3f, 1) == expected.drive, context + " BIOS disk bytes differ");
                for (unsigned i = 0; i < stackLength; ++i) {
                    const auto at = Memory::address(ss, legacy ? expected.registers.sp : stackBase, i);
                    if (memory.known[at]) require(memory.bytes[at] == expected.stack[i], context + " stack differs");
                }
                if (!legacy) {
                    unsigned index = 0;
                    for (auto [offset, length] : {std::pair{0x78c0,2}, std::pair{0x79a0,3}, std::pair{0x79c0,5}})
                        for (int i = 0; i < length; ++i) require(memory.read(static_cast<uint16_t>(game + 0xaa2),
                            static_cast<uint16_t>(offset + i), 1) == expected.globals[index++], context + " sound memory differs");
                }
                ++comparisons;
                const auto before = operation.snapshot();
                require(operation.advance(0, bus) == 0 && operation.snapshot() == before, "zero budget changed state");
                if (step + 1 < stateCount) {
                    const auto beforeRegisters = operation.registers();
                    const bool callback = beforeRegisters.cs == 0xf000 &&
                        (operation.interruptInProgress() ? beforeRegisters.ip == 0xfea5 : beforeRegisters.ip == base + 1u);
                    const bool iret = operation.interruptInProgress() ?
                        (beforeRegisters.cs == 0xf000 && beforeRegisters.ip == 0xfeb6) ||
                        (beforeRegisters.cs == game && beforeRegisters.ip == 0x1090) :
                        beforeRegisters.ip == base + 14u;
                    require(operation.advance(1, bus) == 1, "dispatch budget differs");
                    if (clock) {
                        const auto flags = operation.registers().flags;
                        const bool picExit = iret && (flags & 0x200u) && clock->snapshot().pending;
                        auto boundary = clock->nextDispatch(callback || picExit, flags);
                        while (boundary.kind == PicClockBoundaryKind::NeedMillisecond) {
                            clock->grantMillisecond();
                            boundary = clock->nextDispatch(false, flags);
                        }
                        require(boundary.kind == PicClockBoundaryKind::Ready, context + " unsupported device or IRQ producer");
                        if (boundary.timerDelivered) {
                            require(!operation.returned(), context + " IRQ reached caller after DOS return");
                            operation.deliverTimerInterrupt(bus);
                            ++predicted;
                        }
                    }
                }
                if (restore) {
                    operation = InterruptibleDosTimeOperation(operation.snapshot());
                    if (clock) *clock = PicWorkClock(clock->snapshot());
                }
            }
            require(operation.returned() && operation.advance(1, bus) == 0 && memory.io == ioCount, "terminal state differs");
            require(operation.snapshot().dos.dispatchedInstructions == 325 &&
                operation.snapshot().dispatchedInstructions == stateCount - 1 &&
                operation.snapshot().timerDeliveries == irqCount, "shared work accounting differs");
        }
        delivered += irqCount;
    }
    require(reader.cursor == reader.bytes.size(), "projection tail differs");
    std::cout << "interruptible_dos_time_original=ok cases=" << count << " comparisons=" << comparisons
              << " delivered_irqs=" << delivered << " irq_instructions_skipped=0 output_state_injected=0 scheduler_claim=0"
              << " coupled_clock=" << !clocks.empty() << " predicted_irqs=" << predicted
              << " later_cpu_flags_injected=0 whole_game_clock_claim=0\n";
    return comparisons;
}

void rejectEmptyProjection() {
    Reader reader{{'L','Z','D','T','I','R','0','1', 1,0,0,0}};
    // One fixed-stack case, with no CPU states, I/O events or interrupt deliveries.
    reader.bytes.resize(12 + 12 * 2 + 1 + 3 * 4);
    reader.bytes[12 + 6 * 2] = 128;
    try {
        original(std::move(reader));
    } catch (const std::runtime_error& error) {
        if (std::string_view(error.what()) == "empty CPU projection") return;
        throw;
    }
    throw std::runtime_error("accepted an empty CPU projection");
}
}
int main(int argc, char** argv) {
    try {
        rejectEmptyProjection();
        dosTimeUnit();
        dosTimeEdges();
        if (argc > 1) {
            auto [reader, clocks] = projections(argc, argv);
            original(std::move(reader), clocks);
        }
    } catch (const std::exception& error) { std::cerr << error.what() << '\n'; return 1; }
}
