#include "core/crt_startup_clock.hpp"
#include "core/dos_time.hpp"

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
    auto inService = initial;
    inService.clock.activeIrq = 0;
    inService.clock.inserviceLines = 1;
    reject([&] { CrtStartupClock suspended(inService); });
}
}

int main() {
    try {
        boundaries();
        for (const auto& capture : captures) replay(capture);
        std::cout << "crt_startup_clock=ok starts=4 timers=116 recorded_tick_changes=0\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "crt_startup_clock=failed " << e.what() << '\n';
        return 1;
    }
}
