#pragma once

#include "core/crt_startup_clock.hpp"
#include "core/frame_elapsed.hpp"

#include <optional>

namespace lezac::core {

struct CrtStartupMeasurementSnapshot {
    DosGetTimeRegisters registers;
    uint16_t gameSegment = 0, pspSegment = 0;
    uint16_t returnIp = 0;
    std::optional<CrtDelaySnapshot> delay = std::nullopt;
    std::optional<DosGetTimeSnapshot> dos = std::nullopt;
    uint64_t foregroundInstructions = 0;
    bool operator==(const CrtStartupMeasurementSnapshot&) const = default;
};

// Original 247F..2508. The caller owns memory and the predecode device clock.
// Stop before Real48 conversion, with the accepted elapsed word at SS:BP-2.
class CrtStartupMeasurement {
public:
    using Snapshot = CrtStartupMeasurementSnapshot;
    explicit CrtStartupMeasurement(DosGetTimeRegisters r, uint16_t psp)
        : state_{r, r.cs, psp} {
        if (r.ip != 0x247f || r.ds != static_cast<uint16_t>(r.cs + 0xaa2) || !(r.flags & 0x200u))
            throw std::invalid_argument("Invalid startup measurement entry");
    }
    explicit CrtStartupMeasurement(Snapshot state) : state_(std::move(state)) {}

    const Snapshot& snapshot() const noexcept { return state_; }
    bool finished() const noexcept {
        return state_.registers.cs == state_.gameSegment && state_.registers.ip == 0x2508;
    }

    template<class Observer>
    uint64_t advance(CrtStartupClock& clock, uint64_t budget, const TimerIrqBus& bus, Observer&& observe) {
        uint64_t used = 0;
        auto& r = state_.registers;
        while (used < budget && !finished()) {
            if (state_.delay) {
                CrtDelayOperation delay(*state_.delay);
                const auto work = clock.advance(delay, budget - used, bus, observe);
                const auto& d = delay.snapshot().registers;
                r = {d.ax,d.bx,d.cx,d.dx,r.si,d.di,d.bp,d.cs,d.ds,d.es,d.ss,d.sp,d.ip,d.flags};
                if (delay.returned()) {
                    if (r.cs != state_.gameSegment || r.ip != state_.returnIp)
                        throw std::domain_error("Startup delay returned outside measurement");
                    state_.delay.reset();
                } else state_.delay = delay.snapshot();
                used += work;
                state_.foregroundInstructions += work;
                continue;
            }

            observe(r.cs, r.ip, clock.clock());
            const bool callback = r.cs == 0xf000 && r.ip == Callback + 1;
            step(bus);
            ++used;
            ++state_.foregroundInstructions;
            clock.finishCallerInstruction(r, state_.gameSegment, callback, bus, observe);
        }
        return used;
    }
    uint64_t advance(CrtStartupClock& clock, uint64_t budget, const TimerIrqBus& bus) {
        return advance(clock, budget, bus, [](uint16_t, uint16_t, const PicWorkClockSnapshot&) {});
    }

private:
    static constexpr uint16_t Callback = 0x14a0;

    void push(const TimerIrqBus& bus, uint16_t word) {
        auto& r = state_.registers;
        r.sp = static_cast<uint16_t>(r.sp - 2u);
        bus.writeWord(r.ss, r.sp, word);
    }
    void farCall(const TimerIrqBus& bus, uint16_t segment, uint16_t ip, uint16_t returnIp) {
        auto& r = state_.registers;
        push(bus, r.cs);
        push(bus, returnIp);
        r.cs = segment;
        r.ip = ip;
    }
    void dosTime(const TimerIrqBus& bus) {
        auto& r = state_.registers;
        if (r.ip == Callback) {
            r.flags |= 0x200;
            ++r.ip;
            state_.dos = DosGetTimeOperation(r, Callback, state_.pspSegment, 0).snapshot();
            return;
        }
        if (!state_.dos) throw std::domain_error("Unexpected startup DOS callback");
        DosGetTimeOperation op(*state_.dos);
        op.advance(1, {[&] { return bus.readDword(0x40, 0x6c); }, bus.readWord, bus.writeWord, bus.writeDword});
        r = op.snapshot().registers;
        if (op.returned()) {
            if (r.cs != state_.gameSegment || r.ip != state_.returnIp)
                throw std::domain_error("Startup GetTime returned outside measurement");
            state_.dos.reset();
        } else state_.dos = op.snapshot();
    }
    void stackCheck(const TimerIrqBus& bus) {
        auto& r = state_.registers;
        ElapsedInstructions cpu(r);
        switch (r.ip) {
        case 0x04df: r.ax = cpu.arithmetic(r.ax, 0x200, false); r.ip = 0x04e2; break;
        case 0x04e2: r.ip = (r.flags & 1u) ? 0x04f1 : 0x04e4; break;
        case 0x04e4: r.ax = cpu.arithmetic(r.ax, r.sp, true); r.ip = 0x04e6; break;
        case 0x04e6: r.ip = (r.flags & 1u) ? 0x04e8 : 0x04f1; break;
        case 0x04e8: r.ax = cpu.arithmetic(0, r.ax, true); r.ip = 0x04ea; break;
        case 0x04ea: cpu.arithmetic(r.ax, bus.readWord(r.ds, 0x1afa), true); r.ip = 0x04ee; break;
        case 0x04ee: r.ip = (r.flags & 1u) ? 0x04f1 : 0x04f0; break;
        case 0x04f0:
            r.ip = bus.readWord(r.ss, r.sp);
            r.cs = bus.readWord(r.ss, static_cast<uint16_t>(r.sp + 2u));
            r.sp = static_cast<uint16_t>(r.sp + 4u);
            if (r.cs != state_.gameSegment || r.ip != 0x248a)
                throw std::domain_error("Startup stack check return differs");
            break;
        case 0x04f1: throw std::domain_error("Pascal startup stack limit exceeded");
        default: throw std::domain_error("Unrecovered startup stack instruction");
        }
    }

    void step(const TimerIrqBus& bus) {
        auto& r = state_.registers;
        if (r.cs == 0xf000) return dosTime(bus);
        if (r.cs == static_cast<uint16_t>(state_.gameSegment + 0x920)) return stackCheck(bus);
        if (r.cs != state_.gameSegment) throw std::domain_error("Measurement left game code");

        ElapsedInstructions cpu(r);
        if (r.ip >= 0x24b3 && r.ip <= 0x24f8)
            return cpu.step<ElapsedInstructions::Site::Startup>(bus);

        const auto elapsed = [&] { return bus.readWord(r.ss, static_cast<uint16_t>(r.bp - 2u)); };
        const auto less = [&] { return bool(r.flags & 0x80u) != bool(r.flags & 0x800u); };
        switch (r.ip) {
        case 0x247f: push(bus, r.bp); r.ip = 0x2480; break;
        case 0x2480: r.bp = r.sp; r.ip = 0x2482; break;
        case 0x2482: r.ax = 2; r.ip = 0x2485; break;
        case 0x2485: farCall(bus, static_cast<uint16_t>(r.cs + 0x920), 0x04df, 0x248a); break;
        case 0x248a: r.sp = cpu.arithmetic(r.sp, 2, true); r.ip = 0x248d; break;
        case 0x248d: push(bus, 500); r.ip = 0x2490; break;
        case 0x2490:
        case 0x24a9:
            state_.returnIp = static_cast<uint16_t>(r.ip + 5u);
            farCall(bus, static_cast<uint16_t>(r.cs + 0x84a), 0x029c, state_.returnIp);
            state_.delay = CrtDelayOperation(CrtDelayRegisters{
                r.ax,r.bx,r.cx,r.dx,r.di,r.bp,r.cs,r.ds,r.es,r.ss,r.sp,r.ip,r.flags}).snapshot();
            break;
        case 0x2495:
        case 0x24ae: r.ax = 0x2c00; r.ip = static_cast<uint16_t>(r.ip + 3u); break;
        case 0x2498:
        case 0x24b1:
            if (bus.readDword(0, 0x84) != (0xf0000000u | Callback))
                throw std::domain_error("Startup INT 21h vector differs");
            push(bus, static_cast<uint16_t>(r.flags));
            state_.returnIp = static_cast<uint16_t>(r.ip + 2u);
            farCall(bus, 0xf000, Callback, state_.returnIp);
            r.flags &= ~uint32_t{0x300};
            break;
        case 0x249a: bus.writeByte(r.ds, 0x79a8, static_cast<uint8_t>(r.dx >> 8)); r.ip = 0x249e; break;
        case 0x249e: bus.writeByte(r.ds, 0x79a9, static_cast<uint8_t>(r.dx)); r.ip = 0x24a2; break;
        case 0x24a2: bus.writeByte(r.ds, 0x79a4, static_cast<uint8_t>(r.cx)); r.ip = 0x24a6; break;
        case 0x24a6: push(bus, 1000); r.ip = 0x24a9; break;
        case 0x24fb: cpu.arithmetic(elapsed(), 0, true); r.ip = 0x24ff; break;
        case 0x24ff: r.ip = ((r.flags & 0x40u) || less()) ? 0x2495 : 0x2501; break;
        case 0x2501: cpu.arithmetic(elapsed(), 300, true); r.ip = 0x2506; break;
        case 0x2506: r.ip = less() ? 0x2508 : 0x2495; break;
        default: throw std::domain_error("Unrecovered startup measurement instruction");
        }
    }
    Snapshot state_;
};

}
