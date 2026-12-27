#pragma once

#include <cstddef>
#include <cstdint>

namespace lezac::gameplay::detail {

constexpr uint16_t kDamagedWordBit = 0x8000;
constexpr uint16_t kDeferredThreshold = 0x4000;
constexpr uint16_t kHighHalfBase = 0x4e20;
constexpr std::size_t kDebrisStride = 0x0b;
constexpr std::size_t kCollapseStride = 0x0f;
constexpr uint16_t kDamageForwardLookupRoutine = 0x3a7e;
constexpr uint16_t kDamageReverseLookupRoutine = 0x3b18;
constexpr uint16_t kDamageForwardPassRoutine = 0x3bb2;
constexpr uint16_t kDamageReversePassRoutine = 0x3d46;
constexpr uint16_t kExplosionEffectUpdateRoutine = 0x45fa;
constexpr uint16_t kHighDebrisTargetSample = 0x4b3f;
constexpr uint16_t kHighDebrisTargetByteGate = 0x4b61;
constexpr uint16_t kHighDebrisZeroTargetBranch = 0x4b6a;
constexpr uint16_t kHighDebrisNonzeroTargetBranch = 0x4c20;
constexpr uint16_t kHighDebrisWordLoad = 0x4c64;
constexpr uint16_t kHighDebrisWordGate = 0x4c75;
constexpr uint16_t kHighDebrisWordGateSkip = 0x4cae;
constexpr uint16_t kExplosionEffectForwardCall = 0x4c96;
constexpr uint16_t kExplosionEffectForwardReturn = 0x4c99;
constexpr uint16_t kExplosionEffectReverseCall = 0x4ca9;
constexpr uint16_t kExplosionEffectReverseReturn = 0x4cac;
constexpr uint16_t kHighDebrisLaneTargetOffsetGlobal = 0x659a;
constexpr uint16_t kHighDebrisLaneWordGlobal = 0x655e;
constexpr uint16_t kHighDebrisLaneUpdateFlag = 0x2078;
constexpr uint16_t kLaneHelperStagingWordBase = 0x655c;
constexpr uint16_t kLaneHelperStagingTargetBase = 0x6598;
constexpr uint16_t kLaneHelperStagingTagBase = 0x65d4;
constexpr uint16_t kLaneHelperSelectorGlobal = 0x2074;
constexpr uint16_t kLaneHelperDebrisCountGlobal = 0x207e;
constexpr uint16_t kLaneHelperCollapseCountGlobal = 0x2080;
constexpr uint16_t kLaneHelperNeighborLaneScratch = 0x661e;
constexpr uint16_t kLaneHelperCollapseWeightBase = 0x661f;
constexpr uint16_t kExplosionEffectForwardInputGlobal = 0x78d2;
constexpr uint16_t kExplosionEffectReverseInputGlobal = 0x78d4;
constexpr uint16_t kCollapseForwardLaneBase = 0x6617;
constexpr uint16_t kCollapseReverseLaneBase = 0x6618;
constexpr uint16_t kDebrisForwardLaneBase = 0x2097;
constexpr uint16_t kDebrisReverseLaneBase = 0x2098;
constexpr uint8_t kCollapseForwardLaneRecordOffset = 0x06;
constexpr uint8_t kCollapseReverseLaneRecordOffset = 0x07;
constexpr uint8_t kCollapseWeightRecordOffset = 0x0e;
constexpr uint8_t kDebrisForwardLaneRecordOffset = 0x04;
constexpr uint8_t kDebrisReverseLaneRecordOffset = 0x05;
constexpr uint16_t kLaneHelperBlendFarSegment = 0x0920;
constexpr uint16_t kLaneHelperBlendFarOffset = 0x0945;
constexpr uint16_t kLaneHelperBlendZeroDivisorOffset = 0x09ac;
constexpr uint16_t kLaneHelperBlendZeroDivisorError = 0x00c8;
constexpr std::size_t kDebrisCapacity = 0x640;
constexpr std::size_t kCollapseCapacity = 0x00fa;

} // namespace lezac::gameplay::detail
