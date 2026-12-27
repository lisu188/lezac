#include "rendering/game_renderer.hpp"
#include "rendering/color.hpp"
#include <stdexcept>

namespace lezac::rendering {
using namespace gameplay;
using namespace resources;
using namespace ui;

namespace {
constexpr int kHudScoreY = kScreenH - 24;
constexpr int hudColumnX(size_t player) { return player == 0 ? 0 : 180; }
// CARO.CAR tile index used by the reconstructed bottom HUD: the fixed
// destruction-target star (verified from the original HUD icon renderer, which
// blits 8x8 CARO tiles, not BOMOMIMK sprites, for the objective icons).
constexpr int kHudDestructionStarTile = 117;
constexpr int kHudLifeMarkerTile = 115;  // green walking figure
struct HudPainter {
    Canvas& canvas_;
    TextRenderer& text_;
    const AssetCatalog& assets_;
    const PresentationState& presentation_;
    const GameRenderer& renderer_;
    const HudView& hud_;

    // Only objective icons are masked. 1156 copies index zero for digits and reserves.
    void drawHudTile8(int x, int y, const uint8_t* tile, bool transparentZero = false) {
        for (int row = 0; row < core::kTileSize; ++row) {
            for (int column = 0; column < core::kTileSize; ++column) {
                const auto index = tile[row * core::kTileSize + column];
                if (transparentZero && !index) continue;
                canvas_.indexedPixel(x + column, y + row, index, argb(presentation_.palette(), index));
            }
        }
    }

    void drawHudObjectiveNumber(int x, int y, int value) {
        // 313D paints exactly two low decimal positions, right to left;
        // 1156 copies every glyph byte, including palette index zero.
        for (int digit = 1; digit >= 0; --digit) {
            const auto* tile = assets_.tiles().tile(core::HudDigitAtlas::firstTile + value % 10);
            if (!tile) throw std::runtime_error("HUD objective digit atlas overread");
            value /= 10;
            drawHudTile8(x + digit * 9, y, tile);
        }
    }

    void drawHudScore(size_t player) {
        const auto& score = hud_.scoreReels[player];
        const int x = hudColumnX(player);
        for (int digit = static_cast<int>(score.highestVisibleDigit()); digit >= 0; --digit) {
            const auto offset = score.current[static_cast<size_t>(digit)];
            const size_t source = core::HudDigitAtlas::payloadOffset + offset;
            if (source + core::HudDigitAtlas::tileBytes > assets_.tiles().pixels.size())
                throw std::runtime_error("HUD score atlas overread");
            drawHudTile8(x + (8 - digit) * 9, kHudScoreY, assets_.tiles().pixels.data() + source);
        }
    }

    void drawReserveSlots(int x, int y, int lives) {
        // Original 29DB paints three opaque slots via 1156, including tile zero.
        const auto reserve = static_cast<uint8_t>(lives);
        for (int slot = 0; slot < 3; ++slot) {
            const auto* tile = assets_.tiles().tile(slot < reserve ? kHudLifeMarkerTile : 0);
            if (!tile) throw std::runtime_error("HUD reserve atlas overread");
            drawHudTile8(x + slot * 9, y, tile);
        }
    }

    // One player's HUD column: energy bar, score panel and life figures at
    // `xoff`, plus the bomb-selector box and its count panel at `xoff + 119`.
    // The original two-player HUD is exactly the single-player left column
    // drawn twice -- player 2's copy at xoff 180 (energy track x180..281,
    // score panel x180..267, bomb box x299..318, lives at x180..196), all
    // measured from an original two-player capture.
    void drawPlayerHudColumn(size_t player) {
        const int xoff = hudColumnX(player);
        const auto& column = hud_.players[player];
        const auto& energy = column.energy;
        const auto& ammo = column.ammo;
        constexpr uint32_t kGrey = 0xffb6b6b6u;
        constexpr uint32_t kYellow = 0xffffff55u;
        constexpr uint32_t kBlue = 0xff0018dbu;
        constexpr uint32_t kCyan = 0xff00aaaau;
        constexpr uint32_t kBoxGrey = 0xffa2a2a2u;
        const int y0 = kScreenH - 46;

        // Energy bar: a 102x3 grey-framed track (x0..101, spanning y0+10..y0+12)
        // with a 1px-tall yellow fill on the middle row, its width proportional
        // to the cached painted value, not necessarily the actor's energy.
        // Measured pixel-for-pixel from the original level-1 frame: the grey
        // frame (182,182,182) surrounds the yellow (255,255,85) on all sides.
        canvas_.rect(xoff, y0 + 10, 102, 3, kGrey);
        if (energy.painted) {
            canvas_.indexedRect(xoff + 1, y0 + 11, 100, 1, 1, argb(presentation_.palette(), 1));
            canvas_.rect(xoff + 1, y0 + 11, energy.fill, 1, kYellow);
        }

        // Score panel: an 88x17 cyan-framed box (x0..87, y0+18..y0+34) with a
        // blue interior and a right-aligned green score value. The original
        // frames the blue panel with a 1px cyan (0,170,170) border on all four
        // sides -- not just the left edge -- measured from the level-1 frame.
        canvas_.rect(xoff, y0 + 18, 88, 17, kCyan);
        canvas_.rect(xoff + 1, y0 + 19, 86, 15, kBlue);
        drawHudScore(player);

        // The stored count is already the original reserve byte: two at a
        // fresh start, zero on the last playable life, and -1 when out.
        drawReserveSlots(xoff, y0 + 38, column.lives);

        // The painted icon and count are retained independently by the HUD
        // dirty-byte helper; a reentry refill need not repaint either one.
        // Measured against the original: a 20x20 beveled grey box at (119, y0+7)
        // -- a light 1px outer ring (162), a darker 1px inner ring (130), then a
        // 16x16 near-black well (the pixel counts 76/68 match the two rings).
        const int bx0 = xoff + 119;
        canvas_.rect(bx0, y0 + 7, 20, 20, kBoxGrey);
        canvas_.rect(bx0 + 1, y0 + 8, 18, 18, 0xff828282u);
        if (!hud_.columnReady[player]) {
            canvas_.rect(bx0, y0 + 27, 20, 9, kBlue);
            return;
        }
        canvas_.indexedRect(bx0 + 2, y0 + 9, 16, 16, 18, argb(presentation_.palette(), 18));
        // 1000:326E uses the active sprite bank, including PROVA.SPR on Level 7.
        const auto& bank = hud_.useAlternateSprites ? assets_.altSprites() : assets_.sprites();
        const size_t bombSprite = bombProfile(ammo.icon).spriteBase;
        if (bombSprite < bank.sprites.size()) {
            const Sprite& sprite = bank.sprites[bombSprite];
            const int bx = bx0 + 2 + (16 - sprite.width) / 2;
            const int by = y0 + 9 + (16 - sprite.height) / 2;
            canvas_.setClip(bx0 + 2, y0 + 9, bx0 + 2 + 16, y0 + 9 + 16);
            text_.drawSprite(sprite, bx, by, 18, hud_.spriteInk);
            canvas_.resetClip();
        } else {
            canvas_.rect(bx0 + 2, y0 + 9, 16, 16, renderer_.bombColor(ammo.icon));
        }
        // Blue count panel beneath the bomb box (x119-138, matching the box
        // width), with the ammo count drawn on it.
        canvas_.rect(bx0, y0 + 27, 20, 9, kBlue);
        drawHudObjectiveNumber(bx0 + 1, y0 + 28, ammo.count);
    }

    void drawHudObjectivePanel() {
        const auto background = argb(presentation_.palette(), 0);
        constexpr uint32_t kYellow = 0xffffff55u;
        constexpr uint32_t kCyan = 0xff00aaaau;
        const int y0 = kScreenH - 46;
        // Centre panel: bomb-count and objective (destruction target) tallies.
        // The original panel spans y0+6..y0+44 (measured 160-198 on level 1),
        // taller than the earlier 34px box.
        canvas_.indexedRect(141, y0 + 6, 37, 39, 224, argb(presentation_.palette(), 224));
        canvas_.rect(141, y0 + 6, 37, 1, kCyan);
        canvas_.rect(141, y0 + 44, 37, 1, kCyan);
        canvas_.rect(141, y0 + 6, 1, 39, kCyan);
        canvas_.rect(177, y0 + 6, 1, 39, kCyan);
        // Top row: bonus-objective icon + the level's required bonus count.
        // Bottom row: destruction-target icon + the required destruction count.
        // These two numbers were verified pixel-for-pixel against the original
        // HUD across every level (L1 1/50, L2 3/60, L3 7/20, L4 3/70, L5 8/65,
        // L7 1/10), so they must read from the level's objective data.
        //
        // The top icon is the level's bonus-collectible graphic: the original
        // draws the level objectiveTile (verified because levels 1 and 3 share
        // objectiveTile 108 and show the identical lemon; L2=grapes, L5=melon).
        // Each tally icon sits in its own small black inset box on the panel.
        // Rows use the original's 16px spacing: top at y0+13, bottom at y0+29
        // (measured against the original level-1 frame).
        // Each icon sits in an 8x8 black well framed by a 1px darker-blue border
        // (4,4,166) against the panel blue (measured: 36px frame per box).
        canvas_.indexedRect(143, y0 + 11, 10, 10, 245, argb(presentation_.palette(), 245));
        canvas_.indexedRect(144, y0 + 12, 8, 8, 0, background);
        canvas_.indexedRect(143, y0 + 27, 10, 10, 246, argb(presentation_.palette(), 246));
        canvas_.indexedRect(144, y0 + 28, 8, 8, 0, background);
        // The original displays the REMAINING objective (required - current),
        // counting down to zero as bonuses are collected / tiles destroyed.
        const auto drawRow = [&](int y, int icon, int remaining) {
            if (const auto* tile = assets_.tiles().tile(icon)) drawHudTile8(144, y, tile, true);
            else canvas_.rect(144, y, 8, 8, kYellow);
            drawHudObjectiveNumber(159, y, remaining);
        };
        drawRow(y0 + 12, hud_.objectiveTile, core::hudBonusRemaining(
            hud_.requiredBonus, static_cast<uint16_t>(hud_.collected)));
        drawRow(y0 + 28, kHudDestructionStarTile, core::hudDestructionRemaining(
            hud_.requiredDestruction, static_cast<uint8_t>(hud_.destructionPercent)));
    }

    void drawHud() {
        // The original HUD is a bottom status band (the top of the screen is
        // gameplay sky). Two-player mode doubles the per-player column (player
        // 2's copy shifted 180px right) around the shared centre objective
        // panel, exactly as measured from the original two-player capture.
        // Index zero is normally black but follows the super flash.
        canvas_.indexedRect(0, 160, kScreenW, 40, 0, argb(presentation_.palette(), 0));
        drawPlayerHudColumn(0);
        if (hud_.playerCount == 2) drawPlayerHudColumn(1);
        drawHudObjectivePanel();
        if (hud_.complete && !hud_.outroActive) {
            canvas_.rect(76, 84, 168, 24, 0xee000000u);
            text_.text(92, 92, "LEVEL COMPLETED", 0xffffe060u, false, 0xff301800u);
        }
    }
};
}

void GameRenderer::drawHud(const HudView& hud) {
    HudPainter{canvas_, text_, assets_, presentation_, *this, hud}.drawHud();
}

void GameRenderer::drawResultScores(const HudView& hud, const std::array<bool, 2>& awarded) {
    HudPainter painter{canvas_, text_, assets_, presentation_, *this, hud};
    for (int player = 0; player < hud.playerCount; ++player) {
        if (awarded[player]) painter.drawHudScore(player);
    }
}

}
