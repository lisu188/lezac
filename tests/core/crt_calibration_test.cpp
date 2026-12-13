#include "core/crt_delay.hpp"
#include "core/startup_timing.hpp"

#include <array>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>

namespace {
using namespace lezac::core;

void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

// BIOS inputs are transitions at zero-based read indices. The digest covers
// every pre-dispatch IP, AX, BX, CX, DX, DI, ES and SP, as little-endian words.
struct Capture {
    uint8_t tick;
    unsigned firstChange, secondChange;
    unsigned dispatches, reads;
    uint64_t digest;
    uint16_t calibration, remainder;
    std::array<unsigned, 2> delaySteps;
    DosClockSample first, second;
    StartupTimingWords timing;
};

constexpr unsigned noChange = std::numeric_limits<unsigned>::max();
constexpr std::array captures{
    Capture{71, 161458, 191414, 652435, 191415, 11542729575414715916ull, 544, 35,
            {2994509, 5989009}, {0, 9, 70}, {0, 10, 69}, {81, 16, 2}},
    Capture{162, 81102, 96078, 326943, 96079, 7456295328487241218ull, 272, 15,
            {1498509, 2997009}, {0, 14, 69}, {0, 15, 68}, {81, 16, 2}},
    Capture{253, 242350, 287285, 978988, 287286, 9087369158241769421ull, 816, 54,
            {4490509, 8981009}, {0, 19, 69}, {0, 20, 68}, {81, 16, 2}},
    Capture{88, 431082, noChange, 1583063, 496619, 11736331720712217580ull, 1191, 30,
            {6553009, 13106009}, {0, 24, 58}, {0, 25, 41}, {96, 19, 2}},
    Capture{198, 161458, 191414, 652435, 191415, 15341415492893328906ull, 544, 35,
            {2994509, 5989009}, {0, 30, 73}, {0, 31, 72}, {81, 16, 2}}
};

constexpr CrtDelayRegisters entry{1, 205, 0, 6223, 50590, 16378, 4087, 4687, 4687, 7870, 16376, 0x64};

void replay(const Capture& capture) {
    CrtCalibrationOperation operation(entry);
    unsigned reads = 0, writes = 0;
    uint16_t savedIp = 75, calibration = 0;
    CrtDelayBus bus{
        [&](uint16_t segment, uint16_t offset) {
            require(segment == 0x40 && offset == 0x6c, "wrong BIOS tick address");
            const auto index = reads++;
            return static_cast<uint8_t>(capture.tick + (index >= capture.firstChange) +
                                        (index >= capture.secondChange));
        },
        [&](uint16_t segment, uint16_t offset) {
            require(segment == entry.ss && offset == entry.sp - 2, "wrong calibration stack read");
            return savedIp;
        },
        [&](uint16_t segment, uint16_t offset, uint16_t value) {
            if (++writes == 1) {
                require(segment == entry.ss && offset == entry.sp - 2 && value == 0x007d, "wrong poll return");
                savedIp = value;
            } else {
                require(writes == 2 && segment == entry.ds && offset == 0x7f68, "wrong calibration store");
                calibration = value;
            }
        }
    };
    uint64_t digest = 14695981039346656037ull;
    for (unsigned i = 0; i < capture.dispatches; ++i) {
        const auto& r = operation.snapshot().registers;
        for (auto word : {r.ip, r.ax, r.bx, r.cx, r.dx, r.di, r.es, r.sp}) {
            digest = (digest ^ (word & 255u)) * 1099511628211ull;
            digest = (digest ^ (word >> 8)) * 1099511628211ull;
        }
        require(operation.advance(1, bus) == 1, "calibration ended early");
        operation = CrtCalibrationOperation(operation.snapshot());
    }
    const auto final = operation.snapshot();
    const auto& r = final.registers;
    require(operation.finished() && final.dispatchedInstructions == capture.dispatches &&
            reads == capture.reads && digest == capture.digest, "calibration trace differs");
    require(writes == 2 && calibration == capture.calibration && r.ax == calibration && r.dx == capture.remainder &&
            r.ip == 0x8a && r.sp == entry.sp && r.cx == 55 && r.bx == 0 &&
            r.cs == entry.cs && r.ds == entry.ds && r.ss == entry.ss && r.bp == entry.bp &&
            r.es == 0x40 && r.di == 0x6c && final.definedFlags == ~uint32_t{0x8d5}, "calibration endpoint differs");
    require(operation.advance(1, {}) == 0 && operation.snapshot() == final, "completed calibration changed");

    // Feed the computed word, never the expected field, to both actual delay calls.
    unsigned calls = 0, samples = 0;
    auto readClock = [&] {
        require(samples < 2 && calls == samples + 1, "DOS clock sample out of order");
        return ++samples == 1 ? capture.first : capture.second;
    };
    auto delay = [&](uint16_t argument) {
        require(calls < 2 && calls == samples && argument == (calls ? 1000 : 500), "startup delay order differs");
        auto input = entry;
        input.ip = 0x029c;
        input.sp = 16354;
        unsigned wordReads = 0, byteReads = 0;
        CrtDelayBus delayBus{
            [&](uint16_t segment, uint16_t offset) -> uint8_t {
                require(segment == 0x40 && offset == 0, "delay polled BIOS ticks instead of COM1");
                ++byteReads;
                return 248;
            },
            [&](uint16_t segment, uint16_t offset) -> uint16_t {
                if (segment == entry.ds && offset == 0x7f68) {
                    ++wordReads;
                    return calibration;
                }
                require(segment == entry.ss, "wrong delay stack segment");
                if (offset == input.sp - 2) return savedIp;
                if (offset == input.sp) return calls ? 0x24ae : 0x2495;
                if (offset == input.sp + 2) return 1965;
                require(offset == input.sp + 4, "wrong argument address");
                return argument;
            },
            [&](uint16_t segment, uint16_t offset, uint16_t value) {
                require(segment == entry.ss && offset == input.sp - 2, "wrong delay stack write");
                savedIp = value;
            }
        };
        CrtDelayOperation wait(input);
        const auto steps = wait.advance(14'000'000, delayBus);
        require(wait.returned() && steps == capture.delaySteps[calls] && wordReads == argument &&
                byteReads == 1u + uint32_t{argument} * calibration, "calibrated delay differs");
        ++calls;
    };
    require(calibrateStartupTiming(readClock, delay) == capture.timing && calls == 2 && samples == 2,
            "startup timing words differ");
}

void boundaries() {
    CrtCalibrationOperation op(entry);
    const auto original = op.snapshot();
    require(op.advance(0, {}) == 0 && op.snapshot() == original, "zero budget changed calibration");
    CrtDelayBus bus;
    bus.readByte = [](uint16_t, uint16_t) -> uint8_t { return 255; };
    require(op.advance(2048, bus) == 2048 && op.snapshot().registers.ip == 0x006f, "stationary clock advanced");
    // A wrapping tick ends synchronization, then the code rereads the byte
    // before counting. A changed byte on the first poll yields a zero quotient.
    unsigned reads = 0;
    uint16_t stack = 0, result = 1;
    bus.readByte = [&](uint16_t, uint16_t) { return static_cast<uint8_t>(reads++); };
    bus.writeWord = [&](uint16_t segment, uint16_t, uint16_t value) {
        (segment == entry.ss ? stack : result) = value;
    };
    bus.readWord = [&](uint16_t, uint16_t) { return stack; };
    require(op.advance(100, bus) == 23 && op.finished() && reads == 3 && result == 0 &&
            op.snapshot().registers.dx == 1, "wrap or early tick changed calibration");
}
}

int main() {
    try {
        for (const auto& capture : captures) replay(capture);
        boundaries();
        std::cout << "crt_calibration=ok captures=5 delays=10 clock_inputs=recorded\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "crt_calibration=failed " << e.what() << '\n';
        return 1;
    }
}
