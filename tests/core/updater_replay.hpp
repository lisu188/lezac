#pragma once

#include "actor_replay.hpp"

namespace lezac::test::updater {

inline constexpr replay::Input files{"Missing updater input", "Truncated updater fixture"};
inline constexpr replay::IrqPolicy irq{replay::Ports::WithTimer,
    "Unexpected updater IRQ input", "Unexpected updater IRQ output"};
using Memory = replay::Memory<irq>;

inline Memory image(const replay::Bytes& raw) {
    replay::Reader exe{raw, files.truncated};
    replay::require(exe.number(2) == 0x5a4d, "Updater MZ differs");
    return Memory::relocate(exe, "Updater MZ layout differs", "Updater relocation exceeds memory");
}

} // namespace lezac::test::updater
