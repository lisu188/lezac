#include "rendering/text_renderer.hpp"
#include "rendering/color.hpp"

namespace lezac::rendering {

int TextRenderer::fontGlyphIndex(char raw, bool large) const{
        char ch = raw;
        if (ch >= 'a' && ch <= 'z') ch = static_cast<char>(ch - 'a' + 'A');
        if (ch >= 'A' && ch <= 'Z') return (large ? 0 : 26) + (ch - 'A');
        if (ch >= '0' && ch <= '9') return 52 + (ch - '0');
        switch (ch) {
            case '.': return 62;
            case ':': return 63;
            case ';': return 64;
            case ',': return 65;
            case '!': return 66;
            case '\'': return 67;
            default: return -1;
        }
    }

std::array<std::string, 8> TextRenderer::fallbackGlyph(char ch) const{
        switch (ch) {
            case '/':
                return {"      # ", "     #  ", "    #   ", "   #    ",
                        "  #     ", " #      ", "#       ", "        "};
            case '-':
                return {"        ", "        ", "        ", " ###### ",
                        "        ", "        ", "        ", "        "};
            case '_':
                return {"        ", "        ", "        ", "        ",
                        "        ", "        ", " ###### ", "        "};
            case '%':
                return {"##    # ", "##   #  ", "    #   ", "   #    ",
                        "  #     ", " #   ## ", "#    ## ", "        "};
            case '&':
                return {"  ###   ", " ## ##  ", " ## #   ", "  ##    ",
                        " ## # # ", "##  ##  ", " ### ## ", "        "};
            case '+':
                return {"        ", "   ##   ", "   ##   ", " ###### ",
                        "   ##   ", "   ##   ", "        ", "        "};
            default:
                return {"        ", "        ", "        ", "        ",
                        "        ", "        ", "        ", "        "};
        }
    }

void TextRenderer::drawFallbackGlyph(int x, int y, char ch, uint32_t color){
        const auto rows = fallbackGlyph(ch);
        for (int yy = 0; yy < 8; ++yy) {
            for (int xx = 0; xx < 8; ++xx) {
                if (rows[yy][xx] != ' ') canvas_.pixel(x + xx, y + yy, color);
            }
        }
    }

void TextRenderer::drawFontSprite(int x, int y, const Sprite& glyph, uint32_t color,
                        bool preservePalette, bool nativePalette){
        for (int yy = 0; yy < glyph.height; ++yy) {
            for (int xx = 0; xx < glyph.width; ++xx) {
                uint8_t px = glyph.pixels[static_cast<size_t>(yy) * glyph.width + xx];
                if (px == 0) continue;
                // Native text keeps every nonzero index, including ink 1.
                if (nativePalette || (preservePalette && px != 1))
                    canvas_.indexedPixel(x + xx, y + yy, px, argb(palette_, px));
                else
                    canvas_.pixel(x + xx, y + yy, color);
            }
        }
    }

int TextRenderer::glyphAdvance(char raw, bool large) const{
        if (raw == ' ') return large ? 8 : 5;
        const auto* glyph = findSprite(fontSprites_, fontGlyphIndex(raw, large));
        return glyph ? glyph->width + 1 : 9;
    }

int TextRenderer::textWidth(const std::string& s, bool large) const{
        int width = 0;
        for (char raw : s) {
            width += glyphAdvance(raw, large);
        }
        return width;
    }

void TextRenderer::text(int x, int y, const std::string& s, uint32_t color, bool large,
              uint32_t shadow, int shadowDx, int shadowDy,
              bool nativePalette){
        for (char ch : s) {
            if (ch == ' ') {
                x += glyphAdvance(ch, large);
                continue;
            }
            const auto* glyph = findSprite(fontSprites_, fontGlyphIndex(ch, large));
            const auto drawOne = [&](int px, int py, uint32_t drawColor, bool preservePalette) {
                if (glyph) drawFontSprite(px, py, *glyph, drawColor, preservePalette, nativePalette);
                else drawFallbackGlyph(px, py, ch, drawColor);
            };
            if (shadow && !nativePalette) drawOne(x + shadowDx, y + shadowDy, shadow, false);
            drawOne(x, y, color, true);
            x += glyph ? glyph->width + 1 : 9;
        }
    }

void TextRenderer::drawSprite(const Sprite& sprite, int x0, int y0,
                              uint8_t background, uint8_t ink){
        for (int y = 0; y < sprite.height; ++y) {
            for (int x = 0; x < sprite.width; ++x) {
                const uint8_t source = sprite.pixels[static_cast<size_t>(y) * sprite.width + x];
                if (source == 0 && background == 0) continue;
                const uint8_t c = source == 0 ? background : source == 1 ? ink : source;
                canvas_.indexedPixel(x0 + x, y0 + y, c, argb(palette_, c));
            }
        }
    }

}
