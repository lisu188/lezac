#pragma once

#include "core/crt_startup_conversion.hpp"
#include "core/crt_startup_handoff.hpp"
#include "core/crt_startup_measurement.hpp"

#include <variant>

namespace lezac::core {

struct CrtStartupSnapshot {
    std::variant<CrtCalibrationOperation::Snapshot, CrtStartupHandoffSnapshot,
                 CrtStartupMeasurementSnapshot, CrtStartupConversionSnapshot> phase;
    uint16_t si, psp;
    uint64_t foregroundInstructions = 0;
    bool operator==(const CrtStartupSnapshot&) const = default;
};

// CRT:0064 to game:26FA. All four phases consume a single foreground
// budget against the same external clock and memory, even across a retry.
class CrtStartupOperation {
public:
    using Snapshot = CrtStartupSnapshot;

    CrtStartupOperation(CrtDelayRegisters entry, uint16_t si, uint16_t psp)
        : state_{CrtCalibrationOperation(entry).snapshot(), si, psp} {}
    explicit CrtStartupOperation(Snapshot state) : state_(std::move(state)) {}

    const Snapshot& snapshot() const noexcept { return state_; }
    bool finished() const noexcept {
        const auto* tail = std::get_if<CrtStartupConversionSnapshot>(&state_.phase);
        return tail && CrtStartupConversion(*tail).finished();
    }
    bool returned() const noexcept {
        const auto* tail = std::get_if<CrtStartupConversionSnapshot>(&state_.phase);
        return tail && CrtStartupConversion(*tail).returned();
    }

    template<class Observer>
    uint64_t advance(CrtStartupClock& clock, uint64_t budget, const TimerIrqBus& bus, Observer&& observe) {
        uint64_t used = 0;
        auto& phase = state_.phase;
        while (used < budget && !finished()) {
            const auto remaining = budget - used;
            if (const auto* start = std::get_if<CrtCalibrationOperation::Snapshot>(&phase)) {
                CrtCalibrationOperation op(*start);
                used += clock.advance(op, remaining, bus, observe);
                if (op.finished()) phase = CrtStartupHandoff(op, state_.si, state_.psp).snapshot();
                else phase = op.snapshot();
            } else if (const auto* setup = std::get_if<CrtStartupHandoffSnapshot>(&phase)) {
                CrtStartupHandoff op(*setup);
                used += op.advance(clock, remaining, bus, observe);
                if (op.finished()) phase = CrtStartupMeasurement(op.snapshot().registers, state_.psp).snapshot();
                else phase = op.snapshot();
            } else if (const auto* measurementState = std::get_if<CrtStartupMeasurementSnapshot>(&phase)) {
                CrtStartupMeasurement op(*measurementState);
                used += op.advance(clock, remaining, bus, observe);
                if (op.finished()) phase = CrtStartupConversion(op.snapshot().registers).snapshot();
                else phase = op.snapshot();
            } else {
                CrtStartupConversion op(std::get<CrtStartupConversionSnapshot>(phase));
                used += op.advance(clock, remaining, bus, observe);
                phase = op.snapshot();
            }
        }
        state_.foregroundInstructions += used;
        return used;
    }
    uint64_t advance(CrtStartupClock& clock, uint64_t budget, const TimerIrqBus& bus) {
        return advance(clock, budget, bus, [](uint16_t, uint16_t, const PicWorkClockSnapshot&) {});
    }

private:
    Snapshot state_;
};

}
