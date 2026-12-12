#pragma once

#include "core/pascal_real48.hpp"

#include <cstdint>
#include <stdexcept>

namespace lezac::core {

enum class FrameDisplayOutcome { Running, Returned, RuntimeError };
struct FrameDisplaySnapshot {
    DosGetTimeRegisters registers;
    uint16_t gameSegment = 0;
    uint64_t dispatchedInstructions = 0;
    FrameDisplayOutcome outcome = FrameDisplayOutcome::Running;
    bool operator==(const FrameDisplaySnapshot&) const = default;
};

// Original game:7966..799A and its software Real48 calls, not a general floating-point API.
class FrameDisplayOperation {
public:
    FrameDisplayOperation(DosGetTimeRegisters registers, uint16_t gameSegment) : state_{registers, gameSegment} {
        if (registers.cs != gameSegment || registers.ip != 0x7966 ||
            registers.ds != static_cast<uint16_t>(gameSegment + 0xaa2))
            throw std::invalid_argument("Frame display caller entry differs");
    }
    explicit FrameDisplayOperation(FrameDisplaySnapshot state) : state_(state) {}
    const FrameDisplaySnapshot& snapshot() const noexcept { return state_; }
    bool finished() const noexcept { return state_.outcome != FrameDisplayOutcome::Running; }
    bool returned() const noexcept { return state_.outcome == FrameDisplayOutcome::Returned; }
    uint64_t advance(uint64_t budget, const TimerIrqBus& bus) {
        uint64_t consumed = 0;
        while (consumed < budget && !finished()) {
            advanceOne(bus);
            ++state_.dispatchedInstructions;
            ++consumed;
            if (state_.registers.cs == state_.gameSegment && state_.registers.ip == 0x799a)
                state_.outcome = FrameDisplayOutcome::Returned;
            if (state_.registers.cs == library() && state_.registers.ip == 0x00e2)
                state_.outcome = FrameDisplayOutcome::RuntimeError;
        }
        return consumed;
    }

private:
    uint16_t library() const { return static_cast<uint16_t>(state_.gameSegment + 0x920); }
    void advanceOne(const TimerIrqBus& bus) {
        auto& r = state_.registers;
        PascalReal48 rtl(r, state_.gameSegment, bus);
        if (r.cs != state_.gameSegment) return rtl.step();
        switch (r.ip) {
        case 0x7966: r.ax = bus.readWord(r.ds, 0x78c6); r.ip = 0x7969; break;
        case 0x7969: r.dx = rtl.xorZero(); r.ip = 0x796b; break;
        case 0x796b: rtl.farCall(0x0f0f, 0x7970); break;
        case 0x7970: rtl.push(r.dx); r.ip = 0x7971; break;
        case 0x7971: rtl.push(r.bx); r.ip = 0x7972; break;
        case 0x7972: rtl.push(r.ax); r.ip = 0x7973; break;
        case 0x7973: r.ax = bus.readWord(r.ds, 0x78c8); r.ip = 0x7976; break;
        case 0x7976: r.dx = rtl.xorZero(); r.ip = 0x7978; break;
        case 0x7978: rtl.farCall(0x0f0f, 0x797d); break;
        case 0x797d: r.cx = rtl.pop(); r.ip = 0x797e; break;
        case 0x797e: r.si = rtl.pop(); r.ip = 0x797f; break;
        case 0x797f: r.di = rtl.pop(); r.ip = 0x7980; break;
        case 0x7980: rtl.farCall(0x0f01, 0x7985); break;
        case 0x7985: r.cx = 0x0087; r.ip = 0x7988; break;
        case 0x7988: r.si = rtl.xorZero(); r.ip = 0x798a; break;
        case 0x798a: r.di = 0x4800; r.ip = 0x798d; break;
        case 0x798d: rtl.farCall(0x0efb, 0x7992); break;
        case 0x7992: rtl.farCall(0x0f13, 0x7997); break;
        case 0x7997: bus.writeByte(r.ds, 0x79b5, static_cast<uint8_t>(r.ax)); r.ip = 0x799a; break;
        default: throw std::domain_error("Frame display caller reached an unrecovered instruction");
        }
    }
    FrameDisplaySnapshot state_;
};

}
