#pragma once

#include "core/crt_startup_operation.hpp"

#include <array>
#include <vector>

namespace lezac::core {

// Private real-mode address space for the startup routine. Neither the
// original executable nor a recording is needed to run it.
struct CrtStartupMemory {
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

    // At CRT:0064 the system unit has already opened both Pascal files.
    // The resident-assisted tests and ordinary launches relocate differently.
    void initialize(const CrtDelayRegisters& start, uint16_t psp, uint32_t bios) {
        const auto game = static_cast<uint16_t>(start.cs - 0x84a);
        const auto library = static_cast<uint16_t>(game + 0x920);
        const std::array<uint16_t, 20> stack{
            0,0,0x654,library,0x7202,start.ds,0x611,start.cs,0x611,start.cs,
            0x7246,start.ds,0x3ffa,0xc59e,0x219,0x4b,6,0,0x7792,game};
        for (unsigned i = 0; i < stack.size(); ++i)
            write(start.ss, static_cast<uint16_t>(0x3fd8 + 2 * i), stack[i]);
        const auto io = bus();
        io.writeDword(psp, 0x2e, (uint32_t{start.ss} << 16) | 0x3fcau);
        io.writeDword(0, 0x6c, 0xf0001060);
        io.writeDword(0, 0x70, 0xf0001260);
        io.writeDword(0, 0x84, 0xf00014a0);
        io.writeDword(0x40, 0x6c, bios);
        at(0x40, 0) = 248;
        for (uint16_t handle : std::array<uint16_t,2>{0,1}) {
            const auto base = static_cast<uint16_t>(0xc49e + 256 * handle);
            const uint16_t handler = handle ? 0x73f : 0x6ea;
            const std::array<uint16_t,16> fields{
                handle, static_cast<uint16_t>(0xd7b1 + handle),128,0,0,0,
                static_cast<uint16_t>(base + 128),start.ds,0x60e,library,handler,library,
                uint16_t(handle ? handler : 0),uint16_t(handle ? library : 0),0x75f,library};
            for (unsigned i = 0; i < fields.size(); ++i)
                write(start.ds, static_cast<uint16_t>(base + 2 * i), fields[i]);
        }
    }
};

// DOSBox 0.74-3 initializes the BIOS count from whole local seconds.
// The multiplication is single precision in DOS_Init, before truncation.
constexpr uint32_t startupBiosTicks(DosTimeFields local) {
    if (local.hour >= 24 || local.minute >= 60 || local.second >= 60)
        throw std::invalid_argument("Invalid startup time of day");
    const auto seconds = local.hour * 3600u + local.minute * 60u + local.second;
    return static_cast<uint32_t>(static_cast<float>(seconds) * 1193182.0f / 65536.0f);
}

// Direct LEZAC.EXE launch, without a resident, normal core at 6000 cycles/ms.
// Fix the initial predecode grant, not any subsequent delay or sample.
inline StartupCalibration runStartupCalibration(DosTimeFields local) {
    constexpr CrtDelayRegisters start{1,0xc2,0,0x184f,0xc59e,0x3ffa,0x09ec,0x0c44,
                                      0x0c44,0x18b3,0x3ff8,0x64,0x7202};
    constexpr uint16_t psp = 0x0192;
    CrtStartupMemory memory;
    memory.initialize(start, psp, startupBiosTicks(local));
    CrtStartupClock clock(5386);
    CrtStartupOperation op(start, 0x219, psp);
    // One rejected hour crossing adds a second measurement, not another settle.
    op.advance(clock, 17'000'000, memory.bus());
    if (!op.returned()) throw std::runtime_error("CRT startup did not return");
    return {{memory.read(start.ds, 0x78ce), memory.read(start.ds, 0x78d0), memory.read(start.ds, 0x78ca)},
            {memory.at(start.ds, 0x79a4), memory.at(start.ds, 0x79a8), memory.at(start.ds, 0x79a9)}};
}

}
