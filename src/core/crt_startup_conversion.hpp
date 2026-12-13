#pragma once

#include "core/crt_startup_clock.hpp"
#include "core/frame_elapsed.hpp"
#include "core/pascal_real48.hpp"

#include <array>
#include <cstdint>
#include <stdexcept>

namespace lezac::core {

struct CrtStartupConversionSnapshot {
    DosGetTimeRegisters registers;
    uint16_t gameSegment = 0;
    uint64_t foregroundInstructions = 0;
    bool operator==(const CrtStartupConversionSnapshot&) const = default;
};

// Original 2508..2582, entered after the signed measurement gate. Use the
// caller's memory and clock unchanged, including the live SS:BP-2 local.
class CrtStartupConversion {
public:
    using Snapshot = CrtStartupConversionSnapshot;

    explicit CrtStartupConversion(DosGetTimeRegisters r) : state_{r, r.cs} {
        if (r.ip != 0x2508 || r.ds != static_cast<uint16_t>(r.cs + 0xaa2) ||
            r.sp != static_cast<uint16_t>(r.bp - 2u))
            throw std::invalid_argument("Invalid Pascal startup conversion entry");
    }
    explicit CrtStartupConversion(Snapshot state) : state_(state) {}

    const Snapshot& snapshot() const noexcept { return state_; }
    bool returned() const noexcept {
        return state_.registers.cs == state_.gameSegment && state_.registers.ip == 0x26fa;
    }
    bool finished() const noexcept {
        const auto& r = state_.registers;
        return returned() || (r.cs == library() && r.ip == 0x00e2);
    }

    template<class Observer>
    uint64_t advance(CrtStartupClock& clock, uint64_t budget, const TimerIrqBus& bus, Observer&& observe) {
        uint64_t used = 0;
        auto& r = state_.registers;
        while (used < budget && !finished()) {
            observe(r.cs, r.ip, clock.clock());
            step(bus);
            ++used;
            ++state_.foregroundInstructions;
            clock.finishCallerInstruction(r, state_.gameSegment, false, bus, observe);
        }
        return used;
    }
    uint64_t advance(CrtStartupClock& clock, uint64_t budget, const TimerIrqBus& bus) {
        return advance(clock, budget, bus, [](uint16_t, uint16_t, const PicWorkClockSnapshot&) {});
    }

private:
    uint16_t library() const noexcept { return static_cast<uint16_t>(state_.gameSegment + 0x920); }

    // Startup uses Round (CH=1), whereas frame display uses Trunc (CH=0).
    // Both wrappers call the same Real48-to-integer routine at 0E8D.
    void runtime(PascalReal48& rtl) {
        auto& r = state_.registers;
        switch (r.ip) {
        case 0x0f1b: r.cx = static_cast<uint16_t>((r.cx & 0xffu) | 0x0100u); r.ip = 0x0f1d; break;
        case 0x0f1d: rtl.push(0x0f20); r.ip = 0x0e8d; break;
        case 0x0f20: r.ip = (r.flags & 1u) ? 0x0f23 : 0x0f22; break;
        case 0x0f22: r.ip = rtl.pop(); r.cs = rtl.pop(); break;
        default: rtl.step(); break;
        }
    }

    void step(const TimerIrqBus& bus) {
        auto& r = state_.registers;
        PascalReal48 rtl(r, state_.gameSegment, bus);
        if (r.cs == library()) return runtime(rtl);
        if (r.cs != state_.gameSegment) throw std::domain_error("Startup conversion left game code");

        if (r.ip >= 0x2508 && r.ip < 0x2574) {
            // Three 36-byte instruction sequences, different numerators and stores.
            struct Ratio { uint16_t ax, dx, destination; };
            static constexpr std::array ratios{
                Ratio{0x008d, 0x7a00, 0x78ce}, // 8000
                Ratio{0x008b, 0x4800, 0x78d0}, // 1600
                Ratio{0x0088, 0x4800, 0x78ca}  // 200
            };
            const auto offset = r.ip - 0x2508u;
            const auto ratio = ratios[offset / 0x24u];
            const auto next = [&](unsigned size) { return static_cast<uint16_t>(r.ip + size); };
            switch (offset % 0x24u) {
            case 0x00: r.ax = bus.readWord(r.ss, static_cast<uint16_t>(r.bp - 2u)); r.ip = next(3); break;
            case 0x03: r.dx = (r.ax & 0x8000u) ? 0xffff : 0; r.ip = next(1); break;
            case 0x04: rtl.farCall(0x0f0f, next(5)); break;
            case 0x09: rtl.push(r.dx); r.ip = next(1); break;
            case 0x0a: rtl.push(r.bx); r.ip = next(1); break;
            case 0x0b: rtl.push(r.ax); r.ip = next(1); break;
            case 0x0c: r.ax = ratio.ax; r.ip = next(3); break;
            case 0x0f: r.bx = rtl.xorZero(); r.ip = next(2); break;
            case 0x11: r.dx = ratio.dx; r.ip = next(3); break;
            case 0x14: r.cx = rtl.pop(); r.ip = next(1); break;
            case 0x15: r.si = rtl.pop(); r.ip = next(1); break;
            case 0x16: r.di = rtl.pop(); r.ip = next(1); break;
            case 0x17: rtl.farCall(0x0f01, next(5)); break;
            case 0x1c: rtl.farCall(0x0f1b, next(5)); break;
            case 0x21: bus.writeWord(r.ds, ratio.destination, r.ax); r.ip = next(3); break;
            default: throw std::domain_error("Invalid Real48 startup caller IP");
            }
            return;
        }

        switch (r.ip) {
        case 0x2574:
            ElapsedInstructions(r).arithmetic(bus.readWord(r.ds, 0x78ca), 2, true);
            r.ip = 0x2579;
            break;
        case 0x2579: r.ip = (r.flags & 1u) ? 0x257b : 0x2581; break;
        case 0x257b: bus.writeWord(r.ds, 0x78ca, 2); r.ip = 0x2581; break;
        case 0x2581: r.sp = r.bp; r.bp = rtl.pop(); r.ip = 0x2582; break;
        case 0x2582:
            r.ip = rtl.pop();
            r.sp = static_cast<uint16_t>(r.sp + 2u);
            if (!returned()) throw std::domain_error("Unexpected startup return address");
            break;
        default: throw std::domain_error("Unrecovered startup conversion instruction");
        }
    }

    Snapshot state_;
};

}
