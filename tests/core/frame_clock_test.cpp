#include "clock_replay.hpp"

#include "core/interruptible_frame_clock.hpp"
#include "core/frame_pacing_calculation.hpp"
#include "core/frame_pacing_operation.hpp"

#include <algorithm>
#include <optional>
#include <string_view>
#include <type_traits>

using namespace lezac::core;
using namespace lezac::test::timing;

namespace {
struct Expected {
    DosGetTimeRegisters registers;
    uint32_t mask, ticks, pspStack, io;
    uint8_t motor, drive;
    std::vector<uint8_t> stack, globals, frameGlobals, displayGlobals, pacingGlobals;
};
Expected state(Reader& reader, unsigned stackLength, bool display = false, bool pacing = false) {
    const auto r = reader.registers();
    const auto mask = reader.number(4), ticks = reader.number(4), pspStack = reader.number(4);
    const auto motor = static_cast<uint8_t>(reader.number(1)), drive = static_cast<uint8_t>(reader.number(1));
    const auto io = reader.number(4);
    return {r, mask, ticks, pspStack, io, motor, drive, reader.take(stackLength), reader.take(10), reader.take(11),
        display ? reader.take(5) : std::vector<uint8_t>{}, pacing ? reader.take(9) : std::vector<uint8_t>{}};
}

template<class Operation = InterruptibleFrameClockOperation, class Clock = PicWorkClock>
std::size_t original(Reader reader, const std::conditional_t<std::is_same_v<Clock, PacingDeviceClock>, DeviceClockCases, ClockCases>& clocks = {}) {
    constexpr bool DeviceClock = std::is_same_v<Clock, PacingDeviceClock>;
    constexpr bool ThroughPacing = std::is_same_v<Operation, FramePacingOperation>;
    constexpr bool ThroughDisplay = ThroughPacing || std::is_same_v<Operation, FramePacingCalculationOperation>;
    require(reader.take(8) == (ThroughPacing ? std::vector<uint8_t>({'L','Z','F','P','A','C','0','1'}) :
        ThroughDisplay ? std::vector<uint8_t>({'L','Z','F','D','S','P','0','1'}) :
        std::vector<uint8_t>({'L','Z','F','C','L','K','0','1'})), "projection version differs");
    const auto count = reader.number(4);
    require(count > 0 && count <= 256, "case domain differs");
    require(clocks.empty() || clocks.size() == count, "CPU/clock case count differs");
    if constexpr (ThroughPacing && !DeviceClock) require(clocks.empty(), "observed-IRQ mode has no coupled clock proof");
    else require(!clocks.empty(), "independent PIC projection required");
    std::size_t comparisons = 0, delivered = 0, predicted = 0;
    for (unsigned caseIndex = 0; caseIndex < count; ++caseIndex) {
        const auto game = reader.word(), base = reader.word(), psp = reader.word(), ss = reader.word();
        const auto entrySp = reader.word(), stackBase = reader.word(), stackLength = reader.word();
        const auto bankSegment = reader.word(), bankOffset = reader.word(), bankLength = reader.word();
        const auto vectorIp = reader.word(), vectorCs = reader.word();
        const bool legacy = reader.number(1) != 0;
        const auto stateCount = reader.number(4), ioCount = reader.number(4), irqCount = reader.number(4);
        require(stateCount >= 16 && stateCount <= (ThroughPacing ? 250001u : 4097u), "CPU state domain differs");
        require(!ThroughPacing || !legacy, "full pacing requires fixed-stack evidence");
        require(stackLength == (legacy ? 64 : 128), "stack scope differs");
        std::vector<uint32_t> deliveries;
        for (unsigned i = 0; i < irqCount; ++i) deliveries.push_back(reader.number(4));
        const auto bank = reader.take(bankLength);
        std::vector<Expected> states;
        for (unsigned i = 0; i < stateCount; ++i) states.push_back(state(reader, stackLength, ThroughDisplay, ThroughPacing));
        std::vector<Io> io;
        for (unsigned i = 0; i < ioCount; ++i) {
            const bool output = reader.number(1) != 0; const auto port = reader.word();
            io.emplace_back(output, port, static_cast<uint8_t>(reader.number(1)));
        }
        for (bool restore : {false, true}) {
            std::optional<Clock> clock;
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
            const auto data = static_cast<uint16_t>(game + 0xaa2);
            memory.seed(data, 0x2074, {states[0].frameGlobals.begin(), states[0].frameGlobals.begin() + 2}, true);
            memory.seed(data, 0x79a4, {states[0].frameGlobals.begin() + 2, states[0].frameGlobals.end()}, true);
            if constexpr (ThroughDisplay) {
                memory.seed(data, 0x78c6, {states[0].displayGlobals.begin(), states[0].displayGlobals.begin() + 4});
                memory.seed(data, 0x79b5, {states[0].displayGlobals[4]}, true);
            }
            if constexpr (ThroughPacing) {
                memory.seedNumber(0, 0x84, uint32_t{base} | (uint32_t{0xf000} << 16), 4);
                const auto& bytes = states[0].pacingGlobals;
                memory.seed(data, 0x78c2, {bytes.begin(), bytes.begin()+2}, true);
                memory.seed(data, 0x78ca, {bytes.begin()+2, bytes.begin()+6}, true);
                memory.seed(data, 0x7f68, {bytes.begin()+6, bytes.begin()+8});
                memory.seedNumber(0x40, 0, bytes[8], 1);
            }
            Operation operation(states[0].registers, base, psp, game, 0x200000);
            PicWorkClock* workClock = nullptr;
            if (clock) {
                if constexpr (DeviceClock) workClock = &clock->workClock();
                else workClock = &*clock;
            }
            const auto bus = memory.bus(workClock);
            for (unsigned step = 0; step < stateCount; ++step) {
                if (!clock && std::ranges::contains(deliveries, step))
                    operation.deliverTimerInterrupt(bus);
                const auto& expected = states[step];
                auto actual = operation.registers(), wanted = expected.registers;
                const auto context = "case=" + std::to_string(caseIndex) + " state=" + std::to_string(step);
                if (clock) {
                    if constexpr (DeviceClock) {
                        const auto snapshot = clock->snapshot();
                        const auto& expectedClock = clocks[caseIndex][step];
                        compareClock(clock->workClock(), expectedClock.clock, context, ClockScope::Frame);
                        require(snapshot.devices == expectedClock.devices && snapshot.delayBits == expectedClock.delayBits &&
                            snapshot.tickers == expectedClock.tickers, context + " clock-device state differs");
                    } else compareClock(*clock, clocks[caseIndex][step], context, ClockScope::Frame);
                }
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
                for (unsigned i = 0; i < 11; ++i)
                    require(memory.read(data, static_cast<uint16_t>(i < 2 ? 0x2074 + i : 0x79a4 + i - 2), 1) ==
                            expected.frameGlobals[i], context + " foreground clock memory differs");
                if constexpr (ThroughDisplay) for (unsigned i = 0; i < 5; ++i)
                    require(memory.read(data, static_cast<uint16_t>(i < 4 ? 0x78c6 + i : 0x79b5), 1) ==
                        expected.displayGlobals[i], context + " display calculation memory differs");
                if constexpr (ThroughPacing) {
                    const auto& bytes = expected.pacingGlobals;
                    for (unsigned i = 0; i < 8; ++i)
                        require(memory.read(data, static_cast<uint16_t>(i < 2 ? 0x78c2+i : i < 6 ? 0x78ca+i-2 : 0x7f68+i-6), 1) ==
                            bytes[i], context + " pacing memory differs");
                    require(memory.read(0x40, 0, 1) == bytes[8], context + " calibration BIOS byte differs");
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
                        const bool sti = beforeRegisters.cs == 0xf000 && beforeRegisters.ip == base;
                        const bool picExit = (iret || sti) && (flags & 0x200u) && workClock->snapshot().pending;
                        auto boundary = clock->nextDispatch(callback || picExit, flags);
                        while (boundary.kind == PicClockBoundaryKind::NeedMillisecond) {
                            clock->grantMillisecond();
                            boundary = clock->nextDispatch(false, flags);
                        }
                        require(boundary.kind == PicClockBoundaryKind::Ready, context + " unsupported device or IRQ producer");
                        if (boundary.timerDelivered) {
                            operation.deliverTimerInterrupt(bus);
                            ++predicted;
                        }
                    }
                }
                if (restore) {
                    operation = Operation(operation.snapshot());
                    if (clock) *clock = Clock(clock->snapshot());
                }
            }
            require(operation.returned() && operation.advance(1, bus) == 0 && memory.io == ioCount, "terminal state differs");
            const auto& snapshot = operation.snapshot();
            if constexpr (ThroughPacing) {
                require(snapshot.calculation && snapshot.delay && snapshot.dispatchedInstructions == stateCount - 1,
                    "full pacing work or delay terminal differs");
                const auto& calculation = *snapshot.calculation;
                require(calculation.elapsed.dos.dos.dispatchedInstructions == 325 && calculation.elapsed.frame &&
                    calculation.elapsed.frame->dispatchedInstructions == 29 && calculation.display &&
                    snapshot.gateInstructions + calculation.dispatchedInstructions + snapshot.feedbackInstructions +
                        snapshot.delay->dispatchedInstructions + snapshot.timerInstructions == snapshot.dispatchedInstructions,
                    "full pacing instruction composition differs");
                require(snapshot.timerDeliveries + calculation.elapsed.timerDeliveries + calculation.display->timerDeliveries == irqCount,
                    "full pacing observed IRQ count differs");
            } else {
                const auto& elapsed = [&]() -> const InterruptibleFrameClockSnapshot& {
                    if constexpr (ThroughDisplay) return snapshot.elapsed;
                    else return snapshot;
                }();
                uint64_t timerDeliveries = elapsed.timerDeliveries;
                if constexpr (ThroughDisplay) {
                    require(snapshot.display && snapshot.display->display.outcome == FrameDisplayOutcome::Returned &&
                        elapsed.dispatchedInstructions + snapshot.display->dispatchedInstructions == snapshot.dispatchedInstructions,
                        "DOS/elapsed/display work composition differs");
                    timerDeliveries += snapshot.display->timerDeliveries;
                }
                require(elapsed.dos.dos.dispatchedInstructions == 325 &&
                    elapsed.frame && elapsed.frame->dispatchedInstructions == 29 &&
                    snapshot.dispatchedInstructions == stateCount - 1 && timerDeliveries == irqCount,
                    "shared work accounting differs");
            }
        }
        delivered += irqCount;
    }
    require(reader.cursor == reader.bytes.size(), "projection tail differs");
    std::cout << (ThroughPacing ? "frame_pacing_original=ok cases=" : ThroughDisplay ? "frame_pacing_calculation_original=ok cases=" : "frame_clock_original=ok cases=")
              << count << " comparisons=" << comparisons
              << " delivered_irqs=" << delivered << " irq_instructions_skipped=0 output_state_injected=0 scheduler_claim=0"
              << " coupled_clock=" << !clocks.empty() << " predicted_irqs=" << predicted
              << " later_cpu_flags_injected=0 whole_game_clock_claim=0\n";
    if constexpr (ThroughPacing) std::cout << "observed_irq_boundaries_external=" << !DeviceClock
        << " irq_eligibility_claim=" << DeviceClock << "\n";
    return comparisons;
}

void foregroundEdges() {
    for (unsigned boundary = 0; boundary <= 29; ++boundary) {
        Memory memory; memory.checkIo = false;
        constexpr uint16_t ss = 0x8000, sp = 0xfe00, game = 0x1000, data = 0x1aa2, psp = 0x0ff0;
        memory.seed(ss, sp - 80, std::vector<uint8_t>(128), true);
        memory.write(ss, sp, 0x791e, 2); memory.write(ss, sp + 2, game, 2); memory.write(ss, sp + 4, 0x202, 2);
        memory.seedNumber(0, 0x70, 0x10000fbe, 4);
        memory.seedNumber(0x40, 0x6c, 100, 4, true);
        memory.seedNumber(0x40, 0x40, 2, 1, true); memory.seedNumber(0x40, 0x3f, 0xa5, 1, true);
        memory.seedNumber(psp, 0x2e, 0, 4, true);
        memory.seedNumber(data, 0x79c4, 0, 1, true);
        memory.seedNumber(data, 0x2074, 0x1234, 2, true);
        memory.seed(data, 0x79a4, {37, 0, 0, 0, 99, 250, 0, 0, 0}, true);
        DosGetTimeRegisters r; r.ax = 0x2c00; r.cs = 0xf000; r.ip = 0x1001; r.ss = ss; r.sp = sp; r.ds = data;
        InterruptibleFrameClockOperation operation(r, 0x1000, psp, game, 0x200000);
        const auto bus = memory.bus();
        require(operation.advance(325, bus) == 325 && operation.registers().ip == 0x791e && !operation.returned(),
                "DOS IRET did not enter the foreground timing caller");
        require(operation.advance(boundary, bus) == boundary, "foreground boundary differs");
        operation.deliverTimerInterrupt(bus);
        const auto interrupted = operation.snapshot();
        bool rejected = false;
        try { operation.deliverTimerInterrupt(bus); } catch (const std::logic_error&) { rejected = true; }
        require(rejected && operation.snapshot() == interrupted, "nested foreground IRQ was accepted");
        while (!operation.returned()) {
            require(operation.advance(1, bus) == 1, "foreground IRQ did not advance");
            operation = InterruptibleFrameClockOperation(operation.snapshot());
        }
        const auto time = dosTimeFromBiosTicks(100);
        const auto elapsed = static_cast<uint16_t>((int32_t{time.minute} - 37) * 6000 +
            (int32_t{time.second} - 99) * 100 + int32_t{time.hundredth} - 250);
        require(operation.registers().ip == 0x7966 && operation.registers().sp == sp + 6 &&
            memory.read(data, 0x2074, 2) == elapsed && operation.registers().ax == elapsed,
            "foreground elapsed store or balanced stack differs");
        require(memory.read(0x40, 0x6c, 4) == 101 && operation.snapshot().timerDeliveries == 1 &&
            operation.snapshot().dispatchedInstructions == 390 &&
            operation.snapshot().frame->dispatchedInstructions == 29,
            "post-DOS IRQ work or shared BIOS tick differs");
    }
    std::cout << "frame_clock_edges=ok foreground_boundaries=30 post_dos_irq=1 sampled_once=1 snapshot_restore=1\n";
}
void elapsedOracle(Reader reader) {
    require(reader.take(8)==std::vector<uint8_t>({'L','Z','F','E','L','0','0','1'}), "elapsed oracle version differs");
    const auto count=reader.number(4);
    const auto cs=reader.word(),ds=reader.word(),ss=reader.word(),base=reader.word(),length=reader.word();
    require(count==3375 && cs==0x1000 && ds==0x1aa2 && ss==0x8000 && length==128,"elapsed oracle domain differs");
    for(unsigned index=0;index<count;++index) {
        const auto input=reader.registers();const auto before=reader.take(11),stack=reader.take(length);
        const auto expected=reader.registers();const auto after=reader.take(11),endStack=reader.take(length);
        for(bool restore:{false,true}) {
            Memory memory;memory.checkIo=false;
            memory.seed(ss,base,stack,true);
            memory.seed(ds,0x2074,{before.begin(),before.begin()+2},true);
            memory.seed(ds,0x79a4,{before.begin()+2,before.end()},true);
            FrameElapsedOperation operation(input,cs);
            const auto bus=memory.bus();
            while(!operation.returned()) {
                require(operation.advance(1,bus)==1,"elapsed oracle did not advance");
                if(restore) operation=FrameElapsedOperation(operation.snapshot());
            }
            require(operation.snapshot().registers==expected && operation.snapshot().dispatchedInstructions==29,
                "elapsed oracle CPU differs case="+std::to_string(index));
            for(unsigned i=0;i<11;++i)
                require(memory.read(ds,static_cast<uint16_t>(i<2?0x2074+i:0x79a4+i-2),1)==after[i],"elapsed oracle memory differs");
            for(unsigned i=0;i<length;++i)
                require(memory.read(ss,static_cast<uint16_t>(base+i),1)==endStack[i],"elapsed oracle stack differs");
        }
    }
    require(reader.cursor==reader.bytes.size(),"elapsed oracle tail differs");
    std::cout<<"frame_elapsed_oracle=ok cases="<<count<<" comparisons="<<count*2
        <<" instructions=29 original_calls_stubbed=0 cpu_flags_full_final=1 natural_gameplay_claim=0\n";
}
}
int main(int argc, char** argv) {
    try {
        dosTimeUnit();
        dosTimeEdges();
        foregroundEdges();
        if (argc == 4 && std::string_view(argv[1]) == "--device-clock-projection") {
            std::ifstream stream(argv[2], std::ios::binary), clockStream(argv[3], std::ios::binary);
            require(stream.good() && clockStream.good(), "device clock projection missing");
            const auto clocks = readClocks<PacingDeviceClockSnapshot>(Reader::read(clockStream));
            original<FramePacingOperation, PacingDeviceClock>(Reader::read(stream), clocks);
            return 0;
        }
        if (argc == 3 && std::string_view(argv[1]) == "--observed-irq-projection") {
            std::ifstream stream(argv[2], std::ios::binary); require(stream.good(), "full pacing projection missing");
            original<FramePacingOperation>(Reader::read(stream));
            return 0;
        }
        if(argc==3 && std::string_view(argv[1])=="--oracle") {
            std::ifstream stream(argv[2],std::ios::binary);require(stream.good(),"elapsed oracle missing");
            elapsedOracle(Reader::read(stream));
            return 0;
        }
        if (argc > 1) {
            auto [reader, clocks] = projections(argc, argv);
            const std::vector<uint8_t> displayMagic{'L','Z','F','D','S','P','0','1'};
            if (reader.bytes.size() >= 8 && std::equal(displayMagic.begin(), displayMagic.end(), reader.bytes.begin()))
                original<FramePacingCalculationOperation>(std::move(reader), clocks);
            else original(std::move(reader), clocks);
        }
    } catch (const std::exception& error) { std::cerr << error.what() << '\n'; return 1; }
}
