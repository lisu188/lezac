#pragma once

#include "core/crt_startup_clock.hpp"
#include "core/crt_startup_frame.hpp"

namespace lezac::core {

struct CrtStartupHandoffSnapshot {
    DosGetTimeRegisters registers;
    uint16_t gameSegment = 0, pspSegment = 0;
    uint16_t checkCs = 0, checkIp = 0;
    uint64_t foregroundInstructions = 0;
    bool operator==(const CrtStartupHandoffSnapshot&) const = default;
};

// Starts at CRT:008A on the calibration stack. SI is untouched by the poll
// routine, so it comes from the caller at CRT:0064, not a later observation.
class CrtStartupHandoff {
public:
    using Snapshot = CrtStartupHandoffSnapshot;

    CrtStartupHandoff(const CrtCalibrationOperation& calibration, uint16_t si, uint16_t psp) {
        const auto& d = calibration.snapshot().registers;
        if (!calibration.finished() || d.ip != 0x008a || d.ds != static_cast<uint16_t>(d.cs + 0x258))
            throw std::invalid_argument("Invalid CRT initialization entry");
        state_.registers = {d.ax,d.bx,d.cx,d.dx,si,d.di,d.bp,d.cs,d.ds,d.es,d.ss,d.sp,d.ip,d.flags};
        state_.gameSegment = static_cast<uint16_t>(d.cs - 0x84a);
        state_.pspSegment = psp;
    }
    explicit CrtStartupHandoff(Snapshot state) : state_(state) {}

    const Snapshot& snapshot() const noexcept { return state_; }
    bool finished() const noexcept {
        return state_.registers.cs == state_.gameSegment && state_.registers.ip == 0x247f;
    }

    template<class Observer>
    uint64_t advance(CrtStartupClock& clock, uint64_t budget, const TimerIrqBus& bus, Observer&& observe) {
        uint64_t used = 0;
        auto& r = state_.registers;
        while (used < budget && !finished()) {
            observe(r.cs, r.ip, clock.clock());
            const bool callback = r.cs == 0xf000 && r.ip == CrtStartupFrame::DosEntry + 1;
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
    uint16_t crt() const noexcept { return static_cast<uint16_t>(state_.gameSegment + 0x84a); }
    uint16_t library() const noexcept { return static_cast<uint16_t>(state_.gameSegment + 0x920); }
    uint16_t unit() const noexcept { return static_cast<uint16_t>(state_.gameSegment + 0x82d); }

    void setVector(CrtStartupFrame& frame, const TimerIrqBus& bus) {
        auto& r = state_.registers;
        switch (r.ip) {
        case 0x14a0: r.flags |= 0x200; ++r.ip; break;
        case 0x14a1:
            if (r.ax != 0x251b) throw std::domain_error("Unexpected CRT DOS function");
            bus.writeDword(state_.pspSegment, 0x2e, (uint32_t{r.ss} << 16) | static_cast<uint16_t>(r.sp - 18u));
            bus.writeDword(0, 0x6c, (uint32_t{r.ds} << 16) | r.dx);
            r.ip = 0x14a5;
            break;
        case 0x14a5:
            frame.farReturn();
            r.flags = (r.flags & ~uint32_t{0x7fd5}) | (frame.pop() & 0x7fd5u) | 2u;
            if (r.cs != crt() || r.ip != 0x95) throw std::domain_error("CRT vector return differs");
            break;
        default: throw std::domain_error("Unexpected DOS vector callback");
        }
    }

    void initializeFiles(CrtStartupFrame& frame, const TimerIrqBus& bus) {
        auto& r = state_.registers;
        const auto field = [&](unsigned offset) { return static_cast<uint16_t>(r.di + offset); };
        const auto store = [&](unsigned offset, uint16_t word) { bus.writeWord(r.ds, field(offset), word); };
        switch (r.ip) {
        case 0x008a: frame.push(r.ds); ++r.ip; break;
        case 0x008b: frame.push(r.cs); ++r.ip; break;
        case 0x008c: r.ds = frame.pop(); ++r.ip; break;
        case 0x008d: r.dx = 0x12d; r.ip = 0x90; break;
        case 0x0090: r.ax = 0x251b; r.ip = 0x93; break;
        case 0x0093: frame.interrupt21(0x95); break;
        case 0x0095: r.ds = frame.pop(); ++r.ip; break;
        case 0x0096: r.ip = frame.pop(); break;
        case 0x0006: case 0x000f: r.di = 0xc49e; r.ip += 3; break;
        case 0x0019: case 0x0022: r.di = 0xc59e; r.ip += 3; break;
        case 0x0009: case 0x0012: case 0x001c: case 0x0025: frame.push(r.ds); ++r.ip; break;
        case 0x000a: case 0x0013: case 0x001d: case 0x0026: frame.push(r.di); ++r.ip; break;
        case 0x000b: case 0x001e: frame.push(r.cs); ++r.ip; break;
        case 0x000c: case 0x001f: frame.push(static_cast<uint16_t>(r.ip + 3u)); r.ip = 0x331; break;
        case 0x0014: frame.farCall(library(), 0x567, 0x19); break;
        case 0x0027: frame.farCall(library(), 0x56c, 0x2c); break;
        case 0x002c: r.bp = frame.pop(); ++r.ip; break;
        case 0x002d: frame.farReturn(); break;
        case 0x0331: case 0x035c: r.bx = r.sp; r.ip += 2; break;
        case 0x0333: case 0x035e: frame.push(r.ds); ++r.ip; break;
        case 0x0334: case 0x035f:
            r.di = bus.readWord(r.ss, static_cast<uint16_t>(r.bx + 4u));
            r.ds = bus.readWord(r.ss, static_cast<uint16_t>(r.bx + 6u));
            r.ip += 4;
            break;
        case 0x0338: store(2, 0xd7b0); r.ip = 0x33d; break;
        case 0x033d: store(4, 128); r.ip = 0x342; break;
        case 0x0342: r.ax = field(128); r.ip = 0x346; break;
        case 0x0346: store(12, r.ax); r.ip = 0x349; break;
        case 0x0349: store(14, r.ds); r.ip = 0x34c; break;
        case 0x034c: store(16, 0x35c); r.ip = 0x351; break;
        case 0x0351: store(18, r.cs); r.ip = 0x354; break;
        case 0x0354: bus.writeByte(r.ds, field(48), 0); r.ip = 0x358; break;
        case 0x0358: case 0x0390: r.ds = frame.pop(); ++r.ip; break;
        case 0x0359: case 0x0391: frame.farReturn(4); break;
        case 0x0363: r.ax = 0x394; r.ip = 0x366; break;
        case 0x0366: r.bx = 0x472; r.ip = 0x369; break;
        case 0x0369: r.cx = r.bx; r.ip = 0x36b; break;
        case 0x036b: ElapsedInstructions(r).arithmetic(bus.readWord(r.ds, field(2)), 0xd7b1, true); r.ip = 0x370; break;
        case 0x0370: r.ip = (r.flags & 0x40u) ? 0x37c : 0x372; break;
        case 0x0372: store(2, 0xd7b2); r.ip = 0x377; break;
        case 0x0377: r.ax = 0x441; r.ip = 0x37a; break;
        case 0x037a: r.bx = r.ax; r.ip = 0x37c; break;
        case 0x037c: store(20, r.ax); r.ip = 0x37f; break;
        case 0x037f: store(22, r.cs); r.ip = 0x382; break;
        case 0x0382: store(24, r.bx); r.ip = 0x385; break;
        case 0x0385: store(26, r.cs); r.ip = 0x388; break;
        case 0x0388: store(28, r.cx); r.ip = 0x38b; break;
        case 0x038b: store(30, r.cs); r.ip = 0x38e; break;
        case 0x038e: zeroAx(); r.ip = 0x390; break;
        default: throw std::domain_error("Unrecovered CRT file initialization instruction");
        }
    }

    void zeroAx() {
        auto& r = state_.registers;
        r.ax = 0;
        r.flags = (r.flags & ~uint32_t{0x8d5}) | 0x44u;
    }

    void openFile(CrtStartupFrame& frame, const TimerIrqBus& bus) {
        auto& r = state_.registers;
        const auto field = [&](unsigned offset) { return static_cast<uint16_t>(r.di + offset); };
        const bool zero = (r.flags & 0x40u) != 0;
        switch (r.ip) {
        case 0x0567: r.dx = 0xd7b1; r.ip = 0x56a; break;
        case 0x056c: r.dx = 0xd7b2; r.ip = 0x56f; break;
        case 0x056a: case 0x056f: r.ip = 0x574; break;
        case 0x0574: frame.push(r.bp); ++r.ip; break;
        case 0x0575: r.bp = r.sp; r.ip = 0x577; break;
        case 0x0577:
            r.di = bus.readWord(r.ss, static_cast<uint16_t>(r.bp + 6u));
            r.es = bus.readWord(r.ss, static_cast<uint16_t>(r.bp + 8u));
            r.ip = 0x57a;
            break;
        case 0x057a: r.ax = bus.readWord(r.es, field(2)); r.ip = 0x57e; break;
        case 0x057e: ElapsedInstructions(r).arithmetic(r.ax, 0xd7b1, true); r.ip = 0x581; break;
        case 0x0581: r.ip = zero ? 0x595 : 0x583; break;
        case 0x0583: ElapsedInstructions(r).arithmetic(r.ax, 0xd7b2, true); r.ip = 0x586; break;
        case 0x0586: r.ip = zero ? 0x595 : 0x588; break;
        case 0x0588: ElapsedInstructions(r).arithmetic(r.ax, 0xd7b0, true); r.ip = 0x58b; break;
        case 0x058b: r.ip = zero ? 0x59d : 0x58d; break;
        case 0x059d: zeroAx(); r.ip = 0x59f; break;
        case 0x059f: bus.writeWord(r.es, field(2), r.dx); r.ip = 0x5a3; break;
        case 0x05a3: bus.writeWord(r.es, field(8), r.ax); r.ip = 0x5a7; break;
        case 0x05a7: bus.writeWord(r.es, field(10), r.ax); r.ip = 0x5ab; break;
        case 0x05ab: r.bx = 16; r.ip = 0x5ae; break;
        case 0x05ae: frame.push(0x5b1); r.ip = 0x5fd; break;
        case 0x05fd: case 0x05ff: frame.push(r.es); ++r.ip; break;
        case 0x05fe: case 0x0600: frame.push(r.di); ++r.ip; break;
        case 0x0601: {
            const auto open = bus.readDword(r.es, field(r.bx));
            if (open != ((uint32_t{crt()} << 16) | 0x35cu))
                throw std::domain_error("Unrecovered Pascal file open target");
            frame.farCall(static_cast<uint16_t>(open >> 16), static_cast<uint16_t>(open), 0x604);
            break;
        }
        case 0x0604:
            // OR AX,AX sets the same arithmetic flags as AX + 0 on this host.
            ElapsedInstructions(r).arithmetic(r.ax, 0, false);
            r.ip = 0x606;
            break;
        case 0x0606: r.ip = zero ? 0x60b : 0x608; break;
        case 0x060b: r.di = frame.pop(); ++r.ip; break;
        case 0x060c: r.es = frame.pop(); ++r.ip; break;
        case 0x060d: r.ip = frame.pop(); break;
        case 0x05b1: r.ip = zero ? 0x5b9 : 0x5b3; break;
        case 0x05b9: r.bp = frame.pop(); ++r.ip; break;
        case 0x05ba: frame.farReturn(4); break;
        default: throw std::domain_error("Unrecovered Pascal file state");
        }
    }

    void check(CrtStartupFrame& frame, uint16_t returnIp) {
        state_.checkCs = state_.registers.cs;
        state_.checkIp = returnIp;
        frame.farCall(library(), 0x4df, returnIp);
    }

    void step(const TimerIrqBus& bus) {
        auto& r = state_.registers;
        CrtStartupFrame frame(r, bus);
        if (r.cs == 0xf000) return setVector(frame, bus);
        if (r.cs == crt()) return initializeFiles(frame, bus);
        if (r.cs == library()) {
            if (r.ip >= 0x4df && r.ip <= 0x4f1) return frame.stackCheck(state_.checkCs, state_.checkIp);
            return openFile(frame, bus);
        }
        if (r.cs == unit()) {
            switch (r.ip) {
            case 0x0111: frame.push(r.bp); ++r.ip; return;
            case 0x0112: r.bp = r.sp; r.ip = 0x114; return;
            case 0x0114: zeroAx(); r.ip = 0x116; return;
            case 0x0116: return check(frame, 0x11b);
            case 0x011b: r.bp = frame.pop(); ++r.ip; return;
            case 0x011c: frame.farReturn(); return;
            default: throw std::domain_error("Unrecovered Pascal unit instruction");
            }
        }
        if (r.cs != state_.gameSegment) throw std::domain_error("CRT initialization left game code");
        switch (r.ip) {
        case 0x7792: frame.farCall(unit(), 0x111, 0x7797); break;
        case 0x7797: case 0x26e8: frame.push(r.bp); ++r.ip; break;
        case 0x7798: case 0x26e9: r.bp = r.sp; r.ip += 2; break;
        case 0x779a: r.ax = 8; r.ip = 0x779d; break;
        case 0x779d: return check(frame, 0x77a2);
        case 0x77a2: r.sp = ElapsedInstructions(r).arithmetic(r.sp, 8, true); r.ip = 0x77a5; break;
        case 0x77a5: case 0x77ad: case 0x77b5: zeroAx(); r.ip += 2; break;
        case 0x77a7: bus.writeWord(r.ds, 0x6616, r.ax); r.ip = 0x77aa; break;
        case 0x77aa: bus.writeWord(r.ds, 0x6618, r.ax); r.ip = 0x77ad; break;
        case 0x77af: bus.writeWord(r.ds, 0x661a, r.ax); r.ip = 0x77b2; break;
        case 0x77b2: bus.writeWord(r.ds, 0x661c, r.ax); r.ip = 0x77b5; break;
        case 0x77b7: bus.writeWord(r.ds, 0x2074, r.ax); r.ip = 0x77ba; break;
        case 0x77ba: frame.push(0x77bd); r.ip = 0x26e8; break;
        case 0x26eb: r.ax = 2; r.ip = 0x26ee; break;
        case 0x26ee: return check(frame, 0x26f3);
        case 0x26f3: r.sp = ElapsedInstructions(r).arithmetic(r.sp, 2, true); r.ip = 0x26f6; break;
        case 0x26f6: frame.push(r.bp); ++r.ip; break;
        case 0x26f7: frame.push(0x26fa); r.ip = 0x247f; break;
        default: throw std::domain_error("Unrecovered game initialization instruction");
        }
    }

    Snapshot state_{};
};

}
