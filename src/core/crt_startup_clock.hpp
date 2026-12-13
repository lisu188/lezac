#pragma once

#include "core/crt_delay.hpp"
#include "core/dos_time.hpp"
#include "core/pacing_device_clock.hpp"
#include "core/timer_irq.hpp"

#include <algorithm>
#include <bit>
#include <cstdint>
#include <stdexcept>
#include <utility>

namespace lezac::core {

// DOSBox 0.74-3, normal core at 6000 cycles/ms, before LEZAC installs INT 1Ch.
// A foreground grant includes completion of any IRQ it triggers. Snapshots are
// therefore taken at foreground boundaries, with memory owned by the caller.
class CrtStartupClock {
public:
    explicit CrtStartupClock(int cyclesRemaining)
        : devices_(boot(cyclesRemaining), PacingDeviceClock::Video::StartupText) {}

    explicit CrtStartupClock(PacingDeviceClockSnapshot state)
        : devices_(std::move(state), PacingDeviceClock::Video::StartupText) {
        const auto& pic = clock();
        // INT 21h clears IF. PIT0 can become pending before the callback
        // stub's STI without an IRQ handler being in service yet.
        if (pic.phase != PicClockPhase::Predecode || pic.cycles < 0 || pic.cycleLeft < 0 ||
            pic.activeIrq != 0xff || pic.inserviceLines || pic.pending > 1 || pic.activeLines != pic.pending ||
            pic.maskedLines != 60664 || std::ranges::count(pic.queue, PicClockEventKind::Pit0,
                                                          &PicClockEvent::kind) != 1)
            throw std::invalid_argument("Not a foreground CRT clock boundary");
    }

    PacingDeviceClockSnapshot snapshot() const { return devices_.snapshot(); }
    const PicWorkClockSnapshot& clock() const noexcept { return devices_.workClock().snapshot(); }

    // Only for intervening caller instructions known to stay in the same
    // normal-core grant, with no port charges or pending event delivery.
    void advanceCaller(unsigned instructions) {
        if (clock().phase != PicClockPhase::Predecode || clock().cycles < instructions || clock().pending)
            throw std::domain_error("CRT caller interval crosses a device boundary");
        for (unsigned i = 0; i < instructions; ++i) devices_.nextDispatch(false, 0x202);
    }

    template<CrtRoutine Routine>
    uint64_t advance(CrtOperation<Routine>& op, uint64_t budget, const TimerIrqBus& bus) {
        return advance(op, budget, bus, [](uint16_t, uint16_t, const PicWorkClockSnapshot&) {});
    }

    template<CrtRoutine Routine, class Observer>
    uint64_t advance(CrtOperation<Routine>& op, uint64_t budget, const TimerIrqBus& bus, Observer&& observe) {
        if (!budget || op.finished()) return 0;
        const CrtDelayBus memory{bus.readByte, bus.readWord, bus.writeWord};
        uint64_t used = 0;
        while (used < budget && !op.finished()) {
            const auto& r = op.snapshot().registers;
            observe(r.cs, r.ip, clock());
            op.advance(1, memory);
            ++used;
            if (next(false, r.flags))
                serviceTimer(r, static_cast<uint16_t>(op.snapshot().routineSegment - 0x084a), 0, bus, observe);
        }
        return used;
    }

    // DOSBox callbacks and a pending IRQ at STI both end the normal core
    // slice. Recheck IF after the caller instruction, before the next fetch.
    template<class Observer>
    void finishCallerInstruction(const DosGetTimeRegisters& r, uint16_t game, bool callback,
                                 const TimerIrqBus& bus, Observer& observe) {
        const bool checkIrq = (r.flags & 0x200u) && clock().pending;
        if (next(callback || checkIrq, r.flags)) serviceTimer(r, game, r.si, bus, observe);
    }

private:
    static PacingDeviceClockSnapshot boot(int cyclesRemaining) {
        if (cyclesRemaining < 0 || cyclesRemaining >= 6000)
            throw std::invalid_argument("Invalid initial CRT predecode grant");
        PacingDeviceClockSnapshot s;
        auto& pic = s.clock;
        pic.ticks = 1;
        pic.cycles = cyclesRemaining;
        pic.maskedLines = 60664;
        pic.pitDelay = 1000.0f / (1193182.0f / 65536.0f);
        // Setup starts the text-mode vertical timer. Four 100-line parts
        // are drawn only on subsequent frames.
        pic.queue = {{4.5f, PicClockEventKind::VgaSetupDrawing, 0},
                     {pic.pitDelay - 1.0f, PicClockEventKind::Pit0, 0}};
        s.devices = {5, 9, 0, 0, 4, 100, 0, 400, 0, 0, 0, 1};
        s.devices[21] = 1;
        s.tickers = {11, 10};
        // 9-dot characters, 100 characters/line. The VGA clock divisor
        // truncates before conversion to milliseconds, as in VGA_SetupDrawing.
        constexpr unsigned characterHz = 28'322'000u / 9u;
        constexpr double line = 100'000.0 / characterHz;
        constexpr auto bits = [](double ms) { return std::bit_cast<uint64_t>(ms); };
        s.delayBits = {bits(100 * line), bits(449 * line), bits(412 * line),
                       bits(414 * line), bits(400 * line), bits(line)};
        return s;
    }

    bool next(bool callback, uint32_t flags) {
        auto boundary = devices_.nextDispatch(callback, flags);
        while (boundary.kind == PicClockBoundaryKind::NeedMillisecond) {
            devices_.grantMillisecond();
            boundary = devices_.nextDispatch(false, flags);
        }
        if (boundary.kind != PicClockBoundaryKind::Ready)
            throw std::domain_error("Unexpected CRT startup device boundary");
        return boundary.timerDelivered;
    }

    template<class Registers, class Observer>
    void serviceTimer(const Registers& r, uint16_t game, uint16_t si, const TimerIrqBus& bus, Observer& observe) {
        if (bus.readDword(0, 0x70) != 0xf0001260u)
            throw std::domain_error("Startup requires the original BIOS INT 1Ch vector");
        uint16_t sp = r.sp;
        for (const uint16_t value : {static_cast<uint16_t>(r.flags), r.cs, r.ip}) {
            sp = static_cast<uint16_t>(sp - 2u);
            bus.writeWord(r.ss, sp, value);
        }
        TimerIrqOperation timer({r.ax, r.bx, r.cx, r.dx, si, r.di, r.bp, 0xf000, r.ds, r.es, r.ss,
                                 sp, 0xfea5, r.flags & ~uint32_t{0x300}}, game, 0);
        auto irq = bus;
        irq.outByte = [&](uint16_t port, uint8_t value) {
            if (port != 0x20 || value != 0x20) throw std::domain_error("Unexpected BIOS port write");
            auto& pic = devices_.workClock();
            pic.chargePortWrite();
            pic.nonspecificMasterEoi();
        };
        while (!timer.returned()) {
            const auto& t = timer.snapshot().registers;
            observe(t.cs, t.ip, clock());
            const bool callback = t.ip == 0xfea5 || t.ip == 0x1260;
            timer.advance(1, irq);
            if (next(callback, t.flags)) throw std::domain_error("Nested CRT timer IRQ");
        }
        const auto& t = timer.snapshot().registers;
        if (t.cs != r.cs || t.ip != r.ip || t.ss != r.ss || t.sp != r.sp ||
            t.si != si || t.ax != r.ax || t.dx != r.dx || t.ds != r.ds || ((t.flags ^ r.flags) & 0x7fd5u))
            throw std::domain_error("BIOS timer failed to restore the suspended CRT call");
    }

    PacingDeviceClock devices_;
};

}
