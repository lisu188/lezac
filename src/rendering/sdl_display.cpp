#include "rendering/sdl_display.hpp"
#include "rendering/canvas.hpp"

#include <SDL3/SDL.h>
#include <stdexcept>
#include <string>
#include <utility>

namespace lezac::rendering {

void SdlDisplay::WindowDeleter::operator()(SDL_Window* value) const noexcept { SDL_DestroyWindow(value); }
void SdlDisplay::RendererDeleter::operator()(SDL_Renderer* value) const noexcept { SDL_DestroyRenderer(value); }
void SdlDisplay::TextureDeleter::operator()(SDL_Texture* value) const noexcept { SDL_DestroyTexture(value); }
SdlDisplay::~SdlDisplay() = default;

void SdlDisplay::initialize() {
    std::unique_ptr<SDL_Window, WindowDeleter> window(SDL_CreateWindow(
        "Larax & Zaco C++ reconstruction", kScreenW * 3, kScreenH * 3, 0));
    if (!window) throw std::runtime_error(SDL_GetError());
    std::unique_ptr<SDL_Renderer, RendererDeleter> renderer(
        SDL_CreateRenderer(window.get(), nullptr));
    if (!renderer) {
        const std::string defaultError = SDL_GetError();
        SDL_ClearError();
        renderer.reset(SDL_CreateRenderer(window.get(), SDL_SOFTWARE_RENDERER));
        if (!renderer) {
            throw std::runtime_error(std::string(SDL_GetError()) +
                                     " (default renderer failed: " + defaultError + ")");
        }
    }
    if (!SDL_SetRenderLogicalPresentation(renderer.get(), kScreenW, kScreenH, SDL_LOGICAL_PRESENTATION_LETTERBOX)) {
        throw std::runtime_error(SDL_GetError());
    }
    std::unique_ptr<SDL_Texture, TextureDeleter> texture(SDL_CreateTexture(
        renderer.get(), SDL_PIXELFORMAT_ARGB8888, SDL_TEXTUREACCESS_STREAMING, kScreenW, kScreenH));
    if (!texture || !SDL_SetTextureScaleMode(texture.get(), SDL_SCALEMODE_NEAREST) ||
        !SDL_SetTextureBlendMode(texture.get(), SDL_BLENDMODE_NONE)) {
        throw std::runtime_error(SDL_GetError());
    }

    // Replace a complete display, releasing old children before their SDL parents.
    texture_ = std::move(texture);
    renderer_ = std::move(renderer);
    window_ = std::move(window);
}

void SdlDisplay::present(const Canvas& canvas) {
    if (!SDL_UpdateTexture(texture_.get(), nullptr, canvas.pixels().data(), kScreenW * sizeof(uint32_t)) ||
        !SDL_RenderClear(renderer_.get()) ||
        !SDL_RenderTexture(renderer_.get(), texture_.get(), nullptr, nullptr) ||
        !SDL_RenderPresent(renderer_.get())) {
        throw std::runtime_error(SDL_GetError());
    }
}

}
