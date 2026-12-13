#include "diagnostics/damage_storage_trace.hpp"

#include <iostream>
#include <stdexcept>
#include <string>

int main() {
    using namespace lezac::gameplay;
    RetainedRecordQueue<FlameRecord> flames;
    RetainedRecordQueue<DebrisRecord> debris;
    RetainedRecordQueue<CollapseRecord> collapse;
    const auto snapshot = [&] { return lezac::diagnostics::damageStorageHex(flames, debris, collapse); };
    const std::string blank = '"' + std::string(21560 * 2, '0') + '"';
    if (snapshot() != blank || flames.retainedSize() || debris.retainedSize() || collapse.retainedSize())
        throw std::runtime_error("observing empty storage allocated records");

    FlameRecord ray;
    ray.cell = 0x1234;
    ray.retainedWord = 0xabcd;
    ray.vx = -2;
    ray.mass = 9;
    flames.push_back(ray);
    flames.clear();
    debris.retainedSlot(1401).aux = 0xde;
    collapse.retainedSlot(249).affectedBytes = 0xad;
    const auto oldFlames = flames;
    const auto oldDebris = debris;
    const auto oldCollapse = collapse;
    auto expected = blank;
    expected.replace(1, 22, "3412cdabfe000000007500");
    expected.replace(1 + 2 * (0x6568 - 0x209e), 2, "de");
    expected.replace(1 + 2 * (0x6569 - 0x209e + 3750 - 1), 4, "ad09");
    if (snapshot() != expected || flames != oldFlames || debris != oldDebris || collapse != oldCollapse)
        throw std::runtime_error("retired damage record or storage extent changed");

    flames.retainedSlot(198).mass = 0x7f;
    if (!snapshot().ends_with("7f\"")) throw std::runtime_error("flame guard missing");
    std::cout << "damage_storage_trace=ok bytes=21560 read_only=1\n";
}
