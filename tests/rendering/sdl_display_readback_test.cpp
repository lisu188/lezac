// Only the test build of sdl_display.cpp redirects the final present call.
#undef SDL_RenderPresent
#include "app/sdl_runtime.hpp"
#include "rendering/canvas.hpp"
#include "rendering/sdl_display.hpp"

#include <SDL3/SDL.h>
#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace {
constexpr int width = 320, height = 200, scale = 3;
constexpr int pitch = width * scale * 3;
std::array<uint8_t, pitch * height * scale> submitted;
int presents = 0;

std::vector<uint8_t> original(const char* name) {
    std::ifstream file(name, std::ios::binary);
    constexpr std::string_view header = "P6\n320 200\n255\n";
    std::string prefix(header.size(), '\0');
    std::vector<uint8_t> rgb(width * height * 3);
    if (!file.read(prefix.data(), static_cast<std::streamsize>(prefix.size())) || prefix != header ||
        !file.read(reinterpret_cast<char*>(rgb.data()), static_cast<std::streamsize>(rgb.size())) ||
        file.peek() != std::char_traits<char>::eof()) {
        throw std::runtime_error(std::string("Invalid original frame: ") + name);
    }
    return rgb;
}

void checkFrame(lezac::rendering::SdlDisplay& display, const char* name, uint32_t alpha) {
    const auto rgb = original(name);
    lezac::rendering::Canvas canvas;
    static_assert(lezac::rendering::kScreenW == width && lezac::rendering::kScreenH == height);
    for (size_t i = 0; i < canvas.pixels().size(); ++i) {
        canvas.pixels()[i] = alpha | (rgb[3 * i] << 16) | (rgb[3 * i + 1] << 8) | rgb[3 * i + 2];
    }
    const int before = presents;
    display.present(canvas);
    if (presents != before + 1) throw std::runtime_error("Expected exactly one SDL3 presentation");
    for (int y = 0; y < height * scale; ++y) {
        for (int x = 0; x < width * scale; ++x) {
            const auto* expected = rgb.data() + 3 * ((y / scale) * width + x / scale);
            const auto* actual = submitted.data() + y * pitch + 3 * x;
            if (!std::equal(expected, expected + 3, actual)) {
                throw std::runtime_error(std::string(name) + " RGB mismatch at " +
                                         std::to_string(x) + "," + std::to_string(y));
            }
        }
    }
}
}

// The backbuffer is invalid after SDL_RenderPresent. Read it before forwarding.
extern "C" bool SDLCALL lezacTestPresent(SDL_Renderer* renderer) {
    const char* driver = SDL_GetRendererName(renderer);
    int w = 0, h = 0;
    SDL_RendererLogicalPresentation mode{};
    if (!driver || std::string_view{driver} != SDL_SOFTWARE_RENDERER ||
        !SDL_GetRenderLogicalPresentation(renderer, &w, &h, &mode) ||
        w != width || h != height || mode != SDL_LOGICAL_PRESENTATION_LETTERBOX ||
        !SDL_GetRenderOutputSize(renderer, &w, &h) || w != width * scale || h != height * scale) {
        return SDL_SetError("Unexpected SDL3 software display geometry or renderer");
    }
    std::unique_ptr<SDL_Surface, decltype(&SDL_DestroySurface)> frame(
        SDL_RenderReadPixels(renderer, nullptr), SDL_DestroySurface);
    if (!frame) return false;
    if (frame->w != w || frame->h != h) return SDL_SetError("Incomplete SDL3 readback");
    if (!SDL_ConvertPixels(w, h, frame->format, frame->pixels, frame->pitch,
                           SDL_PIXELFORMAT_RGB24, submitted.data(), pitch) ||
        !SDL_RenderPresent(renderer)) return false;
    ++presents;
    return true;
}

int main() {
    try {
        lezac::app::SdlRuntime runtime;
        const char* driver = SDL_GetHint(SDL_HINT_VIDEO_DRIVER);
        if (!driver || std::string_view{driver} != "dummy") throw std::runtime_error("Dummy video required");
        runtime.initialize();
        driver = SDL_GetCurrentVideoDriver();
        if (!driver || std::string_view{driver} != "dummy") throw std::runtime_error("Unexpected video driver");
        lezac::rendering::SdlDisplay display;
        display.initialize();
        checkFrame(display, "intro.ppm", 0xff000000u);
        checkFrame(display, "first-present.ppm", 0xff000000u);
        display.initialize();
        // Non-opaque source pixels must still replace the background without blending.
        checkFrame(display, "intro.ppm", 0u);
        std::cout << "sdl_display_readback=ok frames=" << presents
                  << " rgb_pixels=" << presents * width * height * scale * scale << '\n';
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
