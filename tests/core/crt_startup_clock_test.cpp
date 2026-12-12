#include "core/crt_startup_operation.hpp"

#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

namespace {
using namespace lezac::core;

void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

struct Window {
    unsigned steps;
    int remaining;
    uint64_t digest;
};

struct Capture {
    int grant;
    uint32_t bios;
    Window calibration, settle, measured;
    DosClockSample first, second;
    uint16_t characterDelay;
};

constexpr std::array captures{
    Capture{5387, 1457522, {652463, 860, 897214326641223720ull},
            {2994635, 5677, 7376754614032346316ull}, {5989261, 3433, 14389589375069120799ull},
            {14, 15, 71}, {14, 16, 70}, 81},
    Capture{5382, 1457595, {652457, 861, 10631894678935218538ull},
            {2994635, 5678, 12810722194959531048ull}, {5989261, 3434, 8793231580137203910ull},
            {14, 19, 72}, {14, 20, 71}, 81},
    Capture{5382, 1457686, {652457, 861, 12284530103547271375ull},
            {2994635, 5678, 15926709053769269447ull}, {5989261, 3434, 14130280381100167219ull},
            {14, 24, 72}, {14, 25, 71}, 81},
    Capture{5389, 1464204, {652465, 860, 5721454669781162314ull},
            {2994635, 5677, 10867998595119807718ull}, {5989261, 3433, 13194533367596563953ull},
            {20, 22, 73}, {20, 23, 71}, 82}
};

struct Memory {
    std::vector<uint8_t> bytes = std::vector<uint8_t>(1u << 20);
    uint8_t& at(uint16_t s, uint16_t p) { return bytes.at(16u * s + p); }
    uint16_t read(uint16_t s, uint16_t p) {
        return static_cast<uint16_t>(at(s, p) | (at(s, static_cast<uint16_t>(p + 1u)) << 8));
    }
    void write(uint16_t s, uint16_t p, uint16_t v) {
        at(s, p) = static_cast<uint8_t>(v);
        at(s, static_cast<uint16_t>(p + 1u)) = static_cast<uint8_t>(v >> 8);
    }
    TimerIrqBus bus() {
        return {
            [this](uint16_t s, uint16_t p) { return at(s, p); },
            [this](uint16_t s, uint16_t p) { return read(s, p); },
            [this](uint16_t s, uint16_t p) {
                return read(s, p) | (uint32_t{read(s, static_cast<uint16_t>(p + 2u))} << 16);
            },
            [this](uint16_t s, uint16_t p, uint8_t v) { at(s, p) = v; },
            [this](uint16_t s, uint16_t p, uint16_t v) { write(s, p, v); },
            [this](uint16_t s, uint16_t p, uint32_t v) {
                write(s, p, static_cast<uint16_t>(v));
                write(s, static_cast<uint16_t>(p + 2u), static_cast<uint16_t>(v >> 16));
            }, {}, {}
        };
    }
};

constexpr CrtDelayRegisters entry{1, 205, 0, 6223, 50590, 16378, 4087, 4687, 4687, 7870, 16376, 0x64};

void replay(const Capture& capture) {
    Memory memory;
    const auto bus = memory.bus();
    bus.writeDword(0, 0x70, 0xf0001260);
    bus.writeDword(0x40, 0x6c, capture.bios);
    memory.at(0x40, 0) = 248;
    CrtStartupClock clock(capture.grant);
    auto run = [&](auto op, const Window& expected, unsigned ticks, unsigned interrupts) {
        uint64_t hash = 14695981039346656037ull;
        unsigned steps = 0;
        auto observe = [&](uint16_t cs, uint16_t ip, const PicWorkClockSnapshot& pic) {
            for (auto v : {cs, ip, static_cast<uint16_t>(pic.ticks), static_cast<uint16_t>(pic.cycles),
                           static_cast<uint16_t>(pic.cycleLeft), uint16_t{memory.at(0x40, 0x6c)}}) {
                hash = (hash ^ (v & 255u)) * 1099511628211ull;
                hash = (hash ^ (v >> 8)) * 1099511628211ull;
            }
            ++steps;
        };
        while (!op.finished()) {
            require(steps < 7'000'000 && clock.advance(op, 3983, bus, observe) > 0, "CRT clock failed to advance");
            clock = CrtStartupClock(clock.snapshot());
            op = decltype(op)(op.snapshot());
        }
        const auto& pic = clock.clock();
        if (hash != expected.digest || steps != expected.steps || pic.ticks != ticks ||
            pic.cycles != expected.remaining || pic.cycleLeft != 0 || pic.timerDeliveries != interrupts ||
            bus.readDword(0x40, 0x6c) != capture.bios + interrupts) {
            std::cerr << "steps=" << steps << " ticks=" << pic.ticks << " remaining=" << pic.cycles
                      << " IRQs=" << pic.timerDeliveries << " digest=" << hash << '\n';
            throw std::runtime_error("original startup clock trajectory differs");
        }
    };
    run(CrtCalibrationOperation(entry), capture.calibration, 109, 2);
    require(memory.read(entry.ds, 0x7f68) == 544, "BIOS-calibrated value differs");

    // Caller work measured separately from the CRT. These dispatches are
    // inside one grant per gap, with no interrupts or port charges.
    clock.advanceCaller(223);
    unsigned calls = 0;
    auto delay = [&](uint16_t argument) {
        require(calls < 2 && argument == (calls ? 1000 : 500), "startup delay order differs");
        if (calls) clock.advanceCaller(5);
        auto r = entry;
        r.ip = 0x029c;
        r.sp = 16354;
        memory.write(r.ss, r.sp, calls ? 0x24ae : 0x2495);
        memory.write(r.ss, r.sp + 2, 1965);
        memory.write(r.ss, r.sp + 4, argument);
        if (!calls) run(CrtDelayOperation(r), capture.settle, 609, 11);
        else run(CrtDelayOperation(r), capture.measured, 1607, 29);
        ++calls;
    };
    auto time = [&] {
        clock.advanceCaller(328);
        const auto t = dosTimeFromBiosTicks(bus.readDword(0x40, 0x6c)).gameClockSample();
        const auto expected = calls == 1 ? capture.first : capture.second;
        require(t.minute == expected.minute && t.second == expected.second && t.hundredth == expected.hundredth,
                "computed DOS GetTime sample differs");
        return t;
    };
    require(calibrateStartupTiming(time, delay) == StartupTimingWords{capture.characterDelay, 16, 2} && calls == 2,
            "computed startup timing differs");
}

struct ConversionTrace {
    std::array<unsigned, 3> stores;
    unsigned steps, ticks;
    int cycles;
    uint64_t clockHash, stateHash;
};

struct MeasurementCapture {
    int grant;
    uint32_t bios, steps, timers, samples;
    uint64_t clockHash, stateHash;
    uint16_t elapsed;
    bool requestTimerAtSti = false;
    ConversionTrace tail{};
    uint64_t initializationHash = 0;
};

constexpr std::array measurements{
    MeasurementCapture{5386, 1480244, 8984605, 27, 712, 7101756739623704311ull, 7043932842066939919ull, 99},
    MeasurementCapture{5385, 65525, 14974558, 45, 1405, 7179201099810412689ull, 2848157197683541564ull, 99},
    MeasurementCapture{5387, 132161, 8984605, 27, 712, 11221675043397877819ull, 15492692465245452120ull, 99},
    MeasurementCapture{5385, 0, 8984605, 27, 712, 13689160478018110162ull, 2078815073422005016ull, 99},
    MeasurementCapture{5382, 222520, 8984605, 27, 712, 11334490834637990883ull, 13419857324369916309ull, 99, false,
                       {{561,1118,1687}, 1691,1607,1382,1032633713596172100ull,4972431082586939835ull}, 5631223198423385572ull},
    MeasurementCapture{5388, 327735, 8984605, 27, 712, 949907316701166218ull, 15862072943224892450ull, 98}
};

constexpr DosGetTimeRegisters caller{15852,1089,1138,55218,537,50590,16370,1965,4687,4687,7870,16364,0x247f,0x7206};
constexpr uint16_t psp = 1949;

struct Digest {
    uint64_t hash = 14695981039346656037ull;
    void word(uint64_t value) {
        hash = (hash ^ (value & 255u)) * 1099511628211ull;
        hash = (hash ^ ((value >> 8) & 255u)) * 1099511628211ull;
    }
    void dword(uint32_t value) { word(value); word(value >> 16); }
};

StartupTimingWords readTiming(Memory& memory) {
    return {memory.read(caller.ds, 0x78ce), memory.read(caller.ds, 0x78d0), memory.read(caller.ds, 0x78ca)};
}

CrtStartupConversionSnapshot conversion(const ConversionTrace& trace, DosGetTimeRegisters entryState, CrtStartupClock& clock,
                Memory& memory, Digest timeline, StartupTimingWords expected) {
    auto bus = memory.bus();
    CrtStartupConversion op(entryState);
    const auto initial = op.snapshot();
    const auto before = clock.snapshot();
    require(!op.advance(clock, 0, {}) && op.snapshot() == initial && clock.snapshot() == before,
            "empty Real48 grant consumed state");
    Digest states;
    auto sample = [&] {
        const auto& r = op.snapshot().registers;
        for (auto v : {r.cs,r.ip,r.ax,r.bx,r.cx,r.dx,r.si,r.di,r.bp,r.ds,r.es,r.ss,r.sp}) states.word(v);
        // Saved FLAGS, not the lazy get_OF() shortcut for SHR 80h,1.
        states.word(r.flags & 0x7fd7u);
        const auto words = readTiming(memory);
        states.word(words.characterDelay); states.word(words.auxiliaryDelay); states.word(words.minimumWord);
        for (uint16_t p = 0x3fda; p <= 0x3ff2; p += 2) states.word(memory.read(r.ss, p));
    };
    unsigned writes = 0;
    auto observe = [&](uint16_t cs, uint16_t ip, const PicWorkClockSnapshot& pic) {
        sample();
        timeline.word(cs); timeline.word(ip);
        timeline.word(pic.ticks); timeline.word(pic.cycles); timeline.word(pic.cycleLeft);
        timeline.word(memory.at(0x40, 0x6c));
        if (cs != caller.cs) return;
        const auto n = op.snapshot().foregroundInstructions;
        if (ip == 0x252c || ip == 0x2550 || ip == 0x2574) {
            require(writes < trace.stores.size() && n == trace.stores[writes],
                    "startup timing write at the wrong instruction");
            const StartupTimingWords partial{expected.characterDelay, writes ? expected.auxiliaryDelay : uint16_t{0},
                                             writes == 2 ? expected.minimumWord : uint16_t{0}};
            require(readTiming(memory) == partial, "startup timing write differs");
            ++writes;
        }
    };
    while (!op.finished()) {
        require(op.snapshot().foregroundInstructions < 3000 && op.advance(clock, 1, bus, observe) == 1,
                "startup conversion stalled");
        op = CrtStartupConversion(op.snapshot());
        clock = CrtStartupClock(clock.snapshot());
    }
    sample();
    const auto& r = op.snapshot().registers;
    require(op.returned() && r.sp == 0x3ff0 && r.bp == caller.bp && writes == 3 && readTiming(memory) == expected,
            "startup return frame or timing differs");
    if (op.snapshot().foregroundInstructions != trace.steps || timeline.hash != trace.clockHash ||
        states.hash != trace.stateHash || clock.clock().ticks != trace.ticks || clock.clock().cycles != trace.cycles) {
        std::cerr << "Real48 steps=" << op.snapshot().foregroundInstructions << " clock=" << timeline.hash
                  << " CPU=" << states.hash << " ms=" << clock.clock().ticks << " cycles=" << clock.clock().cycles << '\n';
        throw std::runtime_error("original startup conversion trajectory differs");
    }
    return op.snapshot();
}

// Before CRT:0064, the Pascal system unit has already opened both files.
// The CRT replaces their handlers. Do not initialize anything at 247F.
void initialize(Memory& memory) {
    constexpr std::array<uint16_t, 20> stack{
        0,0,0x654,0x10cd,0x7202,0x124f,0x611,0xff7,0x611,0xff7,
        0x7246,0x124f,0x3ffa,0xc59e,0x219,0x4b,6,0,0x7792,0x7ad};
    for (unsigned i = 0; i < stack.size(); ++i)
        memory.write(entry.ss, static_cast<uint16_t>(0x3fd8 + 2 * i), stack[i]);
    const auto bus = memory.bus();
    bus.writeDword(psp, 0x2e, 0x1ebe3fca);
    bus.writeDword(0, 0x6c, 0xf0001060);
    for (uint16_t handle : std::array<uint16_t,2>{0,1}) {
        const auto base = static_cast<uint16_t>(0xc49e + 256 * handle);
        const uint16_t handler = handle ? 0x73f : 0x6ea;
        const std::array<uint16_t,16> fields{
            handle, static_cast<uint16_t>(0xd7b1 + handle),128,0,0,0,
            static_cast<uint16_t>(base + 128),entry.ds,0x60e,0x10cd,handler,0x10cd,
            uint16_t(handle ? handler : 0),uint16_t(handle ? 0x10cd : 0),0x75f,0x10cd};
        for (unsigned i = 0; i < fields.size(); ++i)
            memory.write(entry.ds, static_cast<uint16_t>(base + 2 * i), fields[i]);
    }
}

DosGetTimeRegisters handoff(CrtStartupClock& clock, Memory& memory, uint64_t expectedHash) {
    const auto bus = memory.bus();
    constexpr uint16_t si = 0x219;
    auto start = entry;
    start.flags = 0x7202;
    Digest digest;
    auto sample = [&](const DosGetTimeRegisters& r) {
        const auto& pic = clock.clock();
        for (auto v : {r.cs,r.ip,r.ax,r.bx,r.cx,r.dx,r.si,r.di,r.bp,r.ds,r.es,r.ss,r.sp}) digest.word(v);
        digest.word(r.flags & 0x7fd7u);
        digest.word(pic.ticks); digest.word(pic.cycles); digest.word(pic.cycleLeft);
        digest.dword(bus.readDword(0x40, 0x6c));
        digest.word(psp);
        for (uint16_t p = 0x3fd8; p <= 0x3ffe; p += 2) digest.word(memory.read(entry.ss, p));
        for (uint16_t base : std::array<uint16_t,2>{0xc49e,0xc59e})
            for (uint16_t i = 0; i <= 48; i += 2) digest.word(memory.read(entry.ds, static_cast<uint16_t>(base + i)));
        digest.dword(bus.readDword(psp, 0x2e));
        digest.dword(bus.readDword(0, 0x6c));
        for (auto p : std::array<uint16_t,7>{0x6616,0x6618,0x661a,0x661c,0x2074,0x1afa,0x7f68})
            digest.word(memory.read(entry.ds, p));
    };
    sample({start.ax,start.bx,start.cx,start.dx,si,start.di,start.bp,start.cs,start.ds,
            start.es,start.ss,start.sp,start.ip,start.flags});
    CrtCalibrationOperation calibration(start);
    clock.advance(calibration, 1'000'000, bus);
    require(calibration.finished() && memory.read(entry.ds, 0x7f68) == 544, "startup calibration differs");
    CrtStartupHandoff op(calibration, si, psp);
    const auto initial = op.snapshot();
    const auto before = clock.snapshot();
    require(!op.advance(clock, 0, {}) && op.snapshot() == initial && clock.snapshot() == before,
            "empty initialization grant consumed state");
    while (!op.finished()) {
        sample(op.snapshot().registers);
        require(op.snapshot().foregroundInstructions < 300 && op.advance(clock, 1, bus) == 1,
                "startup initialization stalled");
        op = CrtStartupHandoff(op.snapshot());
        clock = CrtStartupClock(clock.snapshot());
    }
    const auto& r = op.snapshot().registers;
    sample(r);
    if (expectedHash && digest.hash != expectedHash) {
        std::cerr << "initialization=" << digest.hash << " expected=" << expectedHash << '\n';
        throw std::runtime_error("original CRT initialization trace differs");
    }
    require(op.snapshot().foregroundInstructions == 208 && r == caller, "CRT initialization handoff differs");
    return r;
}

Memory bootMemory(uint32_t bios) {
    Memory memory;
    const auto bus = memory.bus();
    bus.writeDword(0, 0x70, 0xf0001260);
    bus.writeDword(0, 0x84, 0xf00014a0);
    bus.writeDword(0x40, 0x6c, bios);
    memory.at(0x40, 0) = 248;
    initialize(memory);
    return memory;
}

void composed(const MeasurementCapture& capture, const CrtStartupConversionSnapshot& tail,
              const CrtStartupClock& expectedClock, const Memory& expectedMemory) {
    uint64_t full = 0;
    for (uint64_t grant : {17'000'000u, 3983u}) {
        auto memory = bootMemory(capture.bios);
        const auto bus = memory.bus();
        CrtStartupClock clock(capture.grant);
        auto start = entry;
        start.flags = 0x7202;
        CrtStartupOperation op(start, 0x219, psp);
        uint64_t total = 0;
        const auto before = op.snapshot();
        require(!op.advance(clock, 0, {}) && op.snapshot() == before, "zero startup grant changed state");
        while (!op.finished()) {
            const auto used = op.advance(clock, grant, bus);
            total += used;
            require(used && (used == grant || op.finished()) && total < 17'000'000 &&
                    total == op.snapshot().foregroundInstructions, "composed startup grant differs");
            op = CrtStartupOperation(op.snapshot());
            clock = CrtStartupClock(clock.snapshot());
        }
        if (!full) full = total;
        require(op.returned() && total == full && !op.advance(clock, 1, {}) &&
                std::get<CrtStartupConversionSnapshot>(op.snapshot().phase) == tail &&
                clock.snapshot() == expectedClock.snapshot() && memory.bytes == expectedMemory.bytes,
                "composed startup differs from single-step original comparison");
    }
}

void initializationBoundaries() {
    auto memory = bootMemory(327735);
    const auto bus = memory.bus();
    CrtStartupClock clock(5387);
    auto start = entry;
    start.flags = 0x7202;
    CrtCalibrationOperation calibration(start);
    clock.advance(calibration, 1'000'000, bus);
    for (auto p : std::array<uint16_t,5>{0x6616,0x6618,0x661a,0x661c,0x2074})
        memory.write(entry.ds, p, 0xffff);
    for (uint16_t base : std::array<uint16_t,2>{0xc49e,0xc59e})
        for (auto offset : {4,8,10,12,14,48})
            memory.write(entry.ds, static_cast<uint16_t>(base + offset), 0xaaaa);

    CrtStartupHandoff op(calibration, 0x9876, psp);
    require(op.advance(clock, 55, bus) == 55 && op.snapshot().registers.ip == 0x601,
            "indirect Pascal open not reached");
    const auto pointer = bus.readDword(entry.ds, 0xc4ae);
    bus.writeDword(entry.ds, 0xc4ae, pointer ^ 0x10000u);
    bool rejected = false;
    try {
        auto altered = op;
        altered.advance(clock, 1, bus);
    } catch (const std::domain_error&) {
        rejected = true;
    }
    require(rejected, "ignored modified file record");
    bus.writeDword(entry.ds, 0xc4ae, pointer);
    require(op.advance(clock, 300, bus) == 153 && op.finished() && op.snapshot().registers.si == 0x9876,
            "CRT initialization lost caller SI");
    for (auto p : std::array<uint16_t,5>{0x6616,0x6618,0x661a,0x661c,0x2074})
        require(!memory.read(entry.ds, p), "startup left stale game globals");
    for (uint16_t base : std::array<uint16_t,2>{0xc49e,0xc59e}) {
        const auto field = [&](uint16_t offset) { return memory.read(entry.ds, static_cast<uint16_t>(base + offset)); };
        require(field(4) == 128 && !field(8) && !field(10) && field(12) == base + 128 &&
                field(14) == entry.ds && field(48) == 0xaa00, "Pascal file field width or initialization differs");
    }
}

void measurement(const MeasurementCapture& capture) {
    auto memory = bootMemory(capture.bios);
    const auto bus = memory.bus();
    CrtStartupClock clock(capture.grant);
    CrtStartupMeasurement op(handoff(clock, memory, capture.initializationHash), psp);
    Digest timeline, states;
    uint32_t steps = 0, samples = 0;
    auto sample = [&](const PicWorkClockSnapshot& pic) {
        const auto& r = op.snapshot().registers;
        states.dword(steps);
        states.word(r.cs); states.word(r.ip);
        states.word(pic.ticks); states.word(pic.cycles); states.word(pic.cycleLeft);
        states.dword(bus.readDword(0x40, 0x6c));
        for (auto v : {r.ax,r.bx,r.cx,r.dx,r.si,r.di,r.bp,r.ds,r.es,r.ss,r.sp}) states.word(v);
        states.word(r.flags & 0x7fd7u);
        states.word(memory.read(r.ds, 0x1afa));
        states.dword(bus.readDword(psp, 0x2e));
        for (uint16_t p : std::array<uint16_t,4>{0x79a4,0x79a8,0x79aa,0x79ac}) states.word(memory.read(r.ds, p));
        for (uint16_t p = 0x3fe0; p <= 0x3fec; p += 2) states.word(memory.read(r.ss, p));
        ++samples;
    };
    auto observe = [&](uint16_t cs, uint16_t ip, const PicWorkClockSnapshot& pic) {
        if (cs == caller.cs || cs == caller.cs + 0x920 || (cs == entry.cs && ip == 0x29c) ||
            (cs == 0xf000 && ip >= 0x14a0 && ip <= 0x14af))
            sample(pic);
        timeline.word(cs); timeline.word(ip);
        timeline.word(pic.ticks); timeline.word(pic.cycles); timeline.word(pic.cycleLeft);
        timeline.word(memory.at(0x40, 0x6c));
        ++steps;
    };
    unsigned requests = 0;
    while (!op.finished()) {
        const auto& cursor = op.snapshot().registers;
        if (capture.requestTimerAtSti && cursor.cs == 0xf000 && cursor.ip == 0x14a0) {
            auto state = clock.snapshot();
            require(!state.clock.pending && !state.clock.activeLines && !(cursor.flags & 0x200u),
                    "controlled IRQ0 not at a clear INT 21h boundary");
            state.clock.pending = state.clock.activeLines = 1;
            clock = CrtStartupClock(std::move(state));
            ++requests;
        }
        const auto& delay = op.snapshot().delay;
        const unsigned budget = delay && delay->registers.dx > 1 ? 3983u : 1u;
        require(steps < 16'000'000 && op.advance(clock, budget, bus, observe) > 0, "measurement stalled");
        op = CrtStartupMeasurement(op.snapshot());
        clock = CrtStartupClock(clock.snapshot());
    }
    sample(clock.clock());
    const auto& r = op.snapshot().registers;
    if (steps != capture.steps || samples != capture.samples || timeline.hash != capture.clockHash ||
        states.hash != capture.stateHash || clock.clock().timerDeliveries != 2 + capture.timers) {
        std::cerr << "grant=" << capture.grant << " steps=" << steps << " samples=" << samples
                  << " clock=" << timeline.hash << " states=" << states.hash << '\n';
        throw std::runtime_error("original startup caller trajectory differs");
    }
    require(memory.read(r.ss, r.sp) == capture.elapsed && r.sp == r.bp - 2 && r.ax == capture.elapsed,
            "startup elapsed local differs");
    require(requests == (capture.requestTimerAtSti ? 2u : 0u), "controlled IRQ count differs");
    const auto expected = capture.requestTimerAtSti ? StartupTimingWords{77, 15, 2}
        : StartupTimingWords{uint16_t(capture.elapsed == 98 ? 82 : 81), 16, 2};
    require(startupTimingFromElapsed(r.ax) == expected,
            "timing words from measured caller differ");
    if (capture.tail.steps) {
        const auto tail = conversion(capture.tail, r, clock, memory, timeline, expected);
        if (capture.initializationHash) composed(capture, tail, clock, memory);
    }
}

void conversionDomain() {
    // startup_timing_original independently checks this high-level rule
    // against all 299 entries of the executable-derived six-byte table.
    Memory memory;
    const auto bus = memory.bus();
    auto r = caller;
    r.ip = 0x2508;
    r.bp = 0x3fea;
    r.sp = 0x3fe8;
    r.ax = 0xffff; // The machine must load the live stack word, not rely on AX.
    memory.write(r.ss, r.bp, caller.bp);
    memory.write(r.ss, caller.sp, 0x26fa);
    unsigned clamps = 0;
    for (uint16_t elapsed = 1; elapsed < 300; ++elapsed) {
        memory.write(r.ss, r.sp, elapsed);
        for (auto p : std::array<uint16_t,3>{0x78ce,0x78d0,0x78ca}) memory.write(r.ds, p, 0xdead);
        CrtStartupClock clock(5000);
        CrtStartupConversion op(r);
        unsigned visits = 0;
        auto observe = [&](uint16_t cs, uint16_t ip, const PicWorkClockSnapshot&) {
            if (cs == r.cs && ip == 0x257b) ++visits;
        };
        op.advance(clock, 4000, bus, observe);
        const auto& end = op.snapshot().registers;
        if (!op.returned() || end.bp != caller.bp || end.sp != 0x3ff0 ||
            startupTimingFromElapsed(elapsed) != readTiming(memory) || visits != unsigned(elapsed >= 134)) {
            std::cerr << "elapsed=" << elapsed << " CS=" << end.cs << " IP=" << end.ip << '\n';
            throw std::runtime_error("Pascal timing conversion differs");
        }
        clamps += visits;
    }
    require(clamps == 166, "minimum timing clamp coverage differs");

    // Change the local between the three calls and resume from snapshots.
    CrtStartupClock clock(5000);
    CrtStartupConversion op(r);
    memory.write(r.ss, r.sp, 128);
    while (!op.finished() && op.snapshot().foregroundInstructions < 4000) {
        const auto& cursor = op.snapshot().registers;
        if (cursor.cs == r.cs && cursor.ip == 0x252c) memory.write(r.ss, r.sp, 10);
        if (cursor.cs == r.cs && cursor.ip == 0x2550) memory.write(r.ss, r.sp, 20);
        op.advance(clock, 1, bus);
        op = CrtStartupConversion(op.snapshot());
    }
    require(op.returned() && readTiming(memory) == StartupTimingWords{63,160,10},
            "conversion cached elapsed or truncated the half case");
    memory.write(r.ss, r.sp, 0);
    CrtStartupConversion fault(r);
    fault.advance(clock, 500, bus);
    require(fault.finished() && !fault.returned() && fault.snapshot().registers.ax == 200,
            "Pascal zero-divisor runtime boundary differs");
}

void callerBoundaries() {
    Memory memory;
    const auto bus = memory.bus();
    CrtStartupClock clock(5000);
    CrtStartupMeasurement op(caller, psp);
    const auto cursor = op.snapshot();
    const auto initial = clock.snapshot();
    require(op.advance(clock, 0, {}) == 0 && clock.snapshot() == initial && op.snapshot() == cursor,
            "zero caller grant touched state");

    auto rejected = [&](CrtStartupMeasurement attempt) {
        try {
            attempt.advance(clock, 16, bus);
        } catch (const std::domain_error&) {
            return;
        }
        throw std::runtime_error("invalid startup caller accepted");
    };
    memory.write(caller.ds, 0x1afa, 0x3de5);
    rejected(op);
    memory.write(caller.ds, 0x1afa, 0x3de4);
    require(op.advance(clock, 13, bus) == 13 && op.snapshot().registers.ip == 0x248d,
            "stack check rejected exact available space");
    auto local = op.snapshot();
    local.registers.ip = 0x2495;
    rejected(CrtStartupMeasurement(local));

    local.registers.ip = 0x24fb;
    for (auto elapsed : std::array<uint16_t, 7>{0, 1, 299, 300, 32767, 32768, 65535}) {
        memory.write(caller.ss, local.registers.sp, elapsed);
        CrtStartupMeasurement trial(local);
        trial.advance(clock, 2, bus);
        if (trial.snapshot().registers.ip == 0x2501) trial.advance(clock, 2, bus);
        require(trial.snapshot().registers.ip == (elapsed >= 1 && elapsed < 300 ? 0x2508 : 0x2495),
                "startup signed retry bounds differ");
    }

    // Synthetic edge: expire PIT0 after GetTime has sampled the BIOS but
    // before LOOP finishes. IRET must still return the pre-interrupt time.
    auto edge = CrtStartupClock(3).snapshot();
    edge.clock.queue.front() = {1.01f, PicClockEventKind::Pit0, 0};
    edge.clock.queue.pop_back();
    CrtStartupClock interrupted(edge);
    bus.writeDword(0, 0x70, 0xf0001260);
    bus.writeDword(0, 0x84, 0xf00014a0);
    local.registers.ip = 0x2495;
    CrtStartupMeasurement dos(local);
    for (unsigned i = 0; i < 328; ++i) {
        require(dos.advance(interrupted, 1, bus) == 1, "GetTime stalled");
        dos = CrtStartupMeasurement(dos.snapshot());
        interrupted = CrtStartupClock(interrupted.snapshot());
    }
    const auto& r = dos.snapshot().registers;
    require(r.ip == 0x249a && r.cs == caller.cs && r.sp == local.registers.sp && !r.cx && !r.dx &&
            bus.readDword(0x40, 0x6c) == 1 && interrupted.clock().timerDeliveries == 1,
            "DOS callback resampled the BIOS after the interrupt");
}

// PIT0 is due at the end of INT 21h while IF is clear. The normal
// core checks pending IRQs at STI, before the GetTime callback.
void pendingTimer(uint16_t ip, uint16_t expectedReturn) {
    Memory original;
    const auto bus = original.bus();
    bus.writeDword(0, 0x70, 0xf0001260);
    bus.writeDword(0, 0x84, 0xf00014a0);
    auto entryState = CrtStartupMeasurement(caller, psp).snapshot();
    auto& r = entryState.registers;
    r.ip = ip;
    r.ax = 0x2c00;
    r.bp = 0x3fea;
    r.sp = 0x3fe8;
    auto edge = CrtStartupClock(0).snapshot();
    edge.clock.queue.front() = {1.0f, PicClockEventKind::Pit0, 0};
    edge.clock.queue.pop_back();

    Memory resumed = original;
    CrtStartupClock uninterrupted(edge);
    CrtStartupMeasurement full(entryState);
    require(full.advance(uninterrupted, 327, bus) == 327, "uninterrupted INT 21h stalled");

    const auto replayBus = resumed.bus();
    CrtStartupClock clock(edge);
    CrtStartupMeasurement op(entryState);
    require(op.advance(clock, 1, replayBus) == 1 && clock.clock().activeLines == 1 &&
            clock.clock().pending == 1 && clock.clock().timerDeliveries == 0 &&
            op.snapshot().registers.ip == 0x14a0 && !(op.snapshot().registers.flags & 0x200u),
            "INT 21h did not preserve the pending timer");
    clock = CrtStartupClock(clock.snapshot());
    op = CrtStartupMeasurement(op.snapshot());
    require(op.advance(clock, 1, replayBus) == 1 && clock.clock().timerDeliveries == 1 &&
            !clock.clock().pending && !clock.clock().activeLines && op.snapshot().registers.ip == 0x14a1 &&
            replayBus.readDword(0x40, 0x6c) == 1, "STI failed to deliver pending IRQ before GetTime");
    require(op.advance(clock, 325, replayBus) == 325 && op.snapshot().registers.ip == expectedReturn &&
            op.snapshot().registers.dx == 5 && op.snapshot().registers.cx == 0 &&
            op.snapshot() == full.snapshot() && clock.snapshot() == uninterrupted.snapshot() &&
            resumed.bytes == original.bytes, "restored INT-to-STI boundary differs");
}

void boundaries() {
    auto reject = [](auto action) {
        try {
            action();
        } catch (const std::logic_error&) {
            return;
        }
        throw std::runtime_error("invalid startup clock accepted");
    };
    reject([] { CrtStartupClock invalid(-1); });
    reject([] { CrtStartupClock invalid(6000); });
    CrtStartupClock clock(2);
    CrtCalibrationOperation op(entry);
    const auto initial = clock.snapshot();
    const auto cursor = op.snapshot();
    require(clock.advance(op, 0, {}) == 0 && clock.snapshot() == initial && op.snapshot() == cursor,
            "zero grant touched CRT clock or memory");
    reject([&] { clock.advanceCaller(3); });
    require(clock.snapshot() == initial, "rejected caller interval consumed time");
    reject([&] { PacingDeviceClock wrongMode(initial); });
    auto missing = initial;
    missing.clock.queue.pop_back();
    reject([&] { CrtStartupClock noTimer(missing); });
    auto pending = initial;
    pending.clock.pending = 1;
    reject([&] { CrtStartupClock missingLine(pending); });
    pending.clock.activeLines = 1;
    pending.clock.pending = 0;
    reject([&] { CrtStartupClock missingRequest(pending); });
    pending.clock.pending = pending.clock.activeLines = 2;
    reject([&] { CrtStartupClock wrongLine(pending); });
    auto inService = initial;
    inService.clock.activeIrq = 0;
    inService.clock.inserviceLines = 1;
    reject([&] { CrtStartupClock suspended(inService); });
}
}

int main() {
    try {
        boundaries();
        conversionDomain();
        initializationBoundaries();
        callerBoundaries();
        pendingTimer(0x2498, 0x249a);
        pendingTimer(0x24b1, 0x24b3);
        for (const auto& capture : captures) replay(capture);
        for (const auto& capture : measurements) measurement(capture);
        measurement({5386, 132179, 8984605, 27, 712, 11575603692450002006ull, 281836533238396347ull, 98, false,
                     {{564,1126,1700}, 1704,1607,1369,3843625337011691335ull,13196268163793333783ull}});
        measurement({5387, 327735, 8984605, 27, 712, 1282404820995483473ull, 591354632989638027ull, 98, false,
                     {{564,1126,1700}, 1704,1607,1368,5687946870042428035ull,11249875658358894442ull}, 13703789616531599142ull});
        measurement({5387, 65525, 14974558, 45, 1405, 7179201099810412689ull, 2848157197683541564ull, 99, false,
                     {{561,1118,1687}, 1691,2606,4779,6060358052011775068ull,9689750703799640674ull}, 8080491007806455924ull});
        measurement({5386, 132161, 8984605, 27, 712, 12917561002220464420ull, 8345884566195541909ull, 99, false,
                     {{561,1118,1687}, 1691,1607,1382,1579200774227007644ull,2746469888513996524ull}, 12860687042291072107ull});
        measurement({5385, 131086, 8984633, 29, 712, 14635239866689465097ull, 10701779752043522883ull, 104, true,
                     {{559,1130,1718}, 1722,1607,1314,10953889948089973481ull,9171972313117685461ull}});
        std::cout << "crt_startup_clock=ok starts=14 caller_traces=10 controlled_irq_traces=1 "
                     "initialization_traces=4 composed_replays=8 real48_returns=6 elapsed_words=299 recorded_tick_changes=0\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "crt_startup_clock=failed " << e.what() << '\n';
        return 1;
    }
}
