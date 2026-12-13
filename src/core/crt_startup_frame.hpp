#pragma once

#include "core/frame_elapsed.hpp"

namespace lezac::core {

// The Pascal startup procedures share a live stack, including the operands
// of their indirect file calls and the DOS callback return frame.
class CrtStartupFrame {
public:
    static constexpr uint16_t DosEntry = 0x14a0;

    CrtStartupFrame(DosGetTimeRegisters& registers, const TimerIrqBus& memory)
        : r(registers), bus(memory) {}

    void push(uint16_t word) {
        r.sp = static_cast<uint16_t>(r.sp - 2u);
        bus.writeWord(r.ss, r.sp, word);
    }
    uint16_t pop() {
        const auto word = bus.readWord(r.ss, r.sp);
        r.sp = static_cast<uint16_t>(r.sp + 2u);
        return word;
    }
    void farCall(uint16_t segment, uint16_t ip, uint16_t returnIp) {
        push(r.cs);
        push(returnIp);
        r.cs = segment;
        r.ip = ip;
    }
    void farReturn(uint16_t arguments = 0) {
        r.ip = pop();
        r.cs = pop();
        r.sp = static_cast<uint16_t>(r.sp + arguments);
    }
    void interrupt21(uint16_t returnIp) {
        if (bus.readDword(0, 0x84) != (0xf0000000u | DosEntry))
            throw std::domain_error("Startup INT 21h vector differs");
        push(static_cast<uint16_t>(r.flags));
        farCall(0xf000, DosEntry, returnIp);
        r.flags &= ~uint32_t{0x300};
    }

    // CS+0920:04DF reserves AX bytes plus the Pascal 512-byte guard.
    void stackCheck(uint16_t returnCs, uint16_t returnIp) {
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
            farReturn();
            if (r.cs != returnCs || r.ip != returnIp)
                throw std::domain_error("Startup stack check return differs");
            break;
        case 0x04f1: throw std::domain_error("Pascal startup stack limit exceeded");
        default: throw std::domain_error("Unrecovered startup stack instruction");
        }
    }

private:
    DosGetTimeRegisters& r;
    const TimerIrqBus& bus;
};

}
