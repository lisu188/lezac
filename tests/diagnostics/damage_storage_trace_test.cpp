#include "diagnostics/damage_storage_trace.hpp"
#include "diagnostics/fracture_storage_trace.hpp"

#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>

int main() {
    using namespace lezac::gameplay;
    RetainedRecordQueue<FlameRecord> flames;
    RetainedRecordQueue<DebrisRecord> debris;
    RetainedRecordQueue<CollapseRecord> collapse;
    const auto snapshot = [&] { return lezac::diagnostics::damageStorageHex(flames, debris, collapse); };
    const auto fracture = [&](bool post) {
        std::ostringstream stream;
        lezac::diagnostics::writeFractureStorage(stream, 0x89abcdef, post, flames, debris, collapse);
        return stream.str();
    };
    std::string binary("\xef\xcd\xab\x89\x00", 5);
    binary.append(21560, '\0');
    const std::string blank = '"' + std::string(21560 * 2, '0') + '"';
    if (snapshot() != blank || fracture(false) != binary ||
        flames.retainedSize() || debris.retainedSize() || collapse.retainedSize())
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
    // The binary sidecar puts masses between the 199 rays and the debris.
    binary[4] = 1;
    binary.replace(5, 11, "\x34\x12\xcd\xab\xfe\0\0\0\0\x75\0", 11);
    binary[5 + 199 * 11] = 9;
    binary[5 + 199 * 12 + 1402 * 11 - 1] = static_cast<char>(0xde);
    binary.back() = static_cast<char>(0xad);
    if (snapshot() != expected || fracture(true) != binary ||
        flames != oldFlames || debris != oldDebris || collapse != oldCollapse)
        throw std::runtime_error("retired damage record or storage extent changed");

    flames.retainedSlot(198).mass = 0x7f;
    if (!snapshot().ends_with("7f\"") || fracture(false).at(5 + 199 * 12 - 1) != 0x7f)
        throw std::runtime_error("flame guard missing");
    std::cout << "damage_storage_trace=ok bytes=21560 read_only=1\n";
}
