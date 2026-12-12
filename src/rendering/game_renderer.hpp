#pragma once

#include "rendering/canvas.hpp"
#include "rendering/presentation_state.hpp"
#include "rendering/pattern_fill.hpp"
#include "rendering/render_views.hpp"
#include "rendering/text_renderer.hpp"
#include "rendering/world_raster.hpp"
#include "resources/asset_catalog.hpp"

namespace lezac::rendering {

class GameRenderer {
public:
    GameRenderer(Canvas& canvas, TextRenderer& text, const resources::AssetCatalog& assets,
                 const PresentationState& presentation)
        : canvas_(canvas), text_(text), assets_(assets), presentation_(presentation), worldRaster_(assets) {}
    void drawGame(const WorldRenderView& world, const HudView& hud);
    const WorldRasterWork& lastCompletedWorldRasterWork() const noexcept { return worldRaster_.lastCompletedWork(); }
    void initializePlayfield(int playerCount, int viewWidth);
    void resizePlayfield(int viewWidth);
    void clearEliminatedViewport(int playerIndex);
    void drawWorldView(const WorldRenderView& world, const gameplay::Player& cameraPlayer,
                       int viewX, int viewY, int viewW, int viewH);
    void drawHud(const HudView& hud);
    void drawResultScores(const HudView& hud, const std::array<bool, 2>& awarded);
    void drawMenu(const MenuView& menu);
    void drawLevelIntro(const ui::LevelIntroPattern& pattern, const ui::TypingLine& caption, size_t steps);
    void drawLevelOutro(const OutroView& outro);
    void drawPauseOverlay();
    void beginPatternBackground(const ui::LevelIntroPattern& pattern) { patternFill_.begin(pattern); }
    size_t advancePatternBackground(size_t pixels) { return patternFill_.advancePixels(canvas_, pixels); }
    size_t advancePatternBackgroundStages(size_t stages) { return patternFill_.advanceStages(canvas_, stages); }
    PatternFillCursor patternBackgroundCursor() const { return patternFill_.cursor(); }
    bool isBossActor(const gameplay::ActiveMonster& monster) const;
    const resources::SpriteBank& monsterSpriteBank(const gameplay::ActiveMonster& monster) const;
    int monsterSpriteIndex(const gameplay::ActiveMonster& monster) const;
    int monsterVisualY(const gameplay::ActiveMonster& monster) const;
    uint32_t bombColor(gameplay::BombType type) const;
    int nameEntryCursorSlot(const std::string& name) const;
    int nameEntrySlotX(int slot) const;
private:
    void drawPatternBackground(const ui::LevelIntroPattern& pattern);
    void drawTypedLine(const ui::TypingLine& line, size_t steps);
    PatternFill patternFill_;
    Canvas& canvas_;
    TextRenderer& text_;
    const resources::AssetCatalog& assets_;
    const PresentationState& presentation_;
    WorldRaster worldRaster_;
};

}
