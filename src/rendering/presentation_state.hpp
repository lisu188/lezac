#pragma once

#include "core/random.hpp"
#include "core/hud.hpp"
#include "gameplay/actor_models.hpp"
#include "rendering/hud_ammo.hpp"
#include "rendering/hud_objectives.hpp"
#include "resources/types.hpp"
#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace lezac::resources {
struct DecodedLevelPlane;
}
namespace lezac::gameplay { class MapPlaneMemory; }

namespace lezac::rendering {
class Canvas;

struct PresentationSnapshot {
    resources::Palette palette{};
    std::vector<uint8_t> backdrop;
    int pitch = 320;
    uint8_t redPhase = 0;
    std::array<uint8_t, 8> heapPadding{};
    size_t mapTileCount = 0;
    resources::Palette initialPalette{};
    std::array<core::HudScoreReel, 2> hudScores{};
    std::array<core::HudEnergyBar, 2> hudEnergy{};
    std::array<HudAmmoPanel, 2> hudAmmoPanels{};
    core::HudPaletteQueue hudPaletteQueue{};
    std::array<bool, 2> hudColumnReady{};
    int hudPreviousCollected = HudObjectives::initialCollected;
    int hudPreviousDestruction = HudObjectives::initialDestruction;
    int hudDestructionPercent = 0;
    bool originalPlayInitialized = false;
    bool hudBonusComplete = false;
    bool hudDestructionComplete = false;
    std::vector<uint32_t> outroBackdrop;
    std::vector<uint8_t> outroIndices;
    std::vector<uint8_t> outroIndexedPixels;
};

class PresentationState {
public:
    const resources::Palette& palette() const { return palette_; }
    const std::vector<uint8_t>& backdropBuffer() const { return backdropBuffer_; }
    int backdropPitch() const { return backdropPitch_; }
    uint8_t redPalettePhase() const { return redPalettePhase_; }
    void setPalette(const resources::Palette& palette) { palette_ = palette; }
    void initializeBackdropBuffer(int playerCount);
    void buildBackdropBuffer(int playerCount, core::TurboRandom& random);
    void initializeBackdropBufferForPitch(int pitch);
    struct SkylinePosition {
        uint8_t top;
        uint8_t left;
    };
    SkylinePosition buildBackdropBufferForPitch(int pitch, core::TurboRandom& random);
    void beginLevel(size_t mapTileCount);
    std::vector<uint8_t> decodeLevelPlane(const std::vector<uint8_t>& encoded, size_t outputSize);
    resources::DecodedLevelPlane decodeLevelPlaneWithTail(const std::vector<uint8_t>& encoded, size_t outputSize);
    void updateRedPalette(uint16_t frame);
    void captureInitialPalette() { initialPalette_ = palette_; }
    void resetHudObjectivesForLevel();
    void resetHudForLevel();
    void clearHudScores() { hudScores_ = {}; }
    void beginOriginalPlay(bool fromMenu);
    void prepareHudObjectives(uint16_t frame, int collected, int destructionPercent,
                              int requiredBonus, int requiredDestruction, const HudWordWriter& writeShared = {},
                              const HudWordWriter& writeSource = {});
    void updateHudScore(size_t player, uint32_t score, bool active, uint16_t hudX,
                        const HudWordWriter& writeShared = {}, const HudWordWriter& writeSource = {});
    void updateHudEnergy(size_t player, uint16_t value, uint8_t globalState);
    void updateHudEnergy(size_t player, uint16_t value, uint8_t globalState, uint8_t& physicalCache);
    void sampleHudInventory(size_t player, gameplay::BombInventory& inventory, uint8_t globalState,
                            uint16_t hudX = 0, const HudWordWriter& writeShared = {},
                            const HudWordWriter& writeSource = {});
    void requestSuperFlash();
    core::HudPaletteQueue::Progress advanceHudPalette();
    void beginResultScore(size_t player, uint32_t value);
    void advanceScoreReel(size_t player, uint16_t hudX, const HudWordWriter& writeShared,
                          const HudWordWriter& writeSource = {});
    void freezeOutroBackdrop(const Canvas& canvas);
    std::vector<uint32_t> resolveOutroBackdrop() const;
    const std::vector<uint32_t>& outroBackdrop() const { return outroBackdrop_; }
    const std::array<core::HudScoreReel, 2>& hudScores() const { return hudScores_; }
    const std::array<core::HudEnergyBar, 2>& hudEnergy() const { return hudEnergy_; }
    const std::array<HudAmmoPanel, 2>& hudAmmoPanels() const { return hudAmmoPanels_; }
    const core::HudPaletteQueue& hudPaletteQueue() const { return hudPaletteQueue_; }
    const std::array<bool, 2>& hudColumnReady() const { return hudColumnReady_; }
    int hudPreviousCollected() const { return objectives_.previousCollected; }
    int hudPreviousDestruction() const { return objectives_.previousDestruction; }
    int hudDestructionPercent() const { return objectives_.destructionPercent; }
    bool hudBonusComplete() const { return objectives_.bonusComplete; }
    bool hudDestructionComplete() const { return objectives_.destructionComplete; }
    uint32_t backdropColor(uint8_t index) const;
    uint8_t backdropByte(size_t offset, const std::vector<uint8_t>& liveTiles) const;
    uint8_t backdropAddress(size_t address, const std::vector<uint8_t>& liveTiles,
                            const std::vector<uint16_t>& liveWords,
                            const gameplay::MapPlaneMemory* memory) const;
    PresentationSnapshot snapshot() const;
    void restore(const PresentationSnapshot& snapshot);
    void restoreBackdrop(const std::vector<uint8_t>& bytes) { backdropBuffer_ = bytes; }
    void restoreRedPalettePhase(uint8_t phase) { redPalettePhase_ = phase; }
    void writeBackdropPrefix(const std::vector<uint8_t>& bytes);
private:
    resources::Palette palette_{};
    resources::Palette initialPalette_{};
    std::array<core::HudScoreReel, 2> hudScores_{};
    std::array<core::HudEnergyBar, 2> hudEnergy_{};
    std::array<HudAmmoPanel, 2> hudAmmoPanels_{};
    core::HudPaletteQueue hudPaletteQueue_{};
    std::array<bool, 2> hudColumnReady_{};
    HudObjectives objectives_{};
    bool originalPlayInitialized_ = false;
    std::vector<uint32_t> outroBackdrop_;
    std::vector<uint8_t> outroIndices_;
    std::vector<uint8_t> outroIndexedPixels_;
    std::vector<uint8_t> backdropBuffer_;
    int backdropPitch_ = 320;
    uint8_t redPalettePhase_ = 0;
    std::array<uint8_t, 8> backdropHeapPadding_{};
    size_t backdropMapTileCount_ = 0;
};

}
