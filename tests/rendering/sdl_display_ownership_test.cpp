#include "rendering/canvas.hpp"
#include "rendering/sdl_display.hpp"
#include <SDL3/SDL.h>
#include <array>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <type_traits>

struct SDL_Window { bool alive = false; };
struct SDL_Renderer { bool alive = false; SDL_Window* window = nullptr; };
struct TrackedTexture : SDL_Texture { bool alive = false; SDL_Renderer* renderer = nullptr; };

namespace {
enum class Failure { None, Window, BothRenderers, DefaultRenderer, LogicalSize, Texture, Scale, Blend, Update, Clear, Copy, Present };
Failure failure = Failure::None;
std::array<SDL_Window, 64> windows;
std::array<SDL_Renderer, 64> renderers;
std::array<TrackedTexture, 64> textures;
size_t nextWindow = 0, nextRenderer = 0, nextTexture = 0;
TrackedTexture* presentedTexture = nullptr;
int fallbackCalls = 0, clears = 0, presents = 0;

void require(bool value) {
    if (!value) throw std::runtime_error("SDL ownership test failed");
}

void releaseCheck(bool value) {
    if (!value) std::abort();
}

void liveCounts(size_t expected) {
    size_t w = 0, r = 0, t = 0;
    for (const auto& item : windows) w += item.alive;
    for (const auto& item : renderers) r += item.alive;
    for (const auto& item : textures) t += item.alive;
    require(w == expected && r == expected && t == expected);
}

template <typename Action>
void rejects(Action action) {
    try { action(); }
    catch (const std::runtime_error& error) {
        require(std::string_view{error.what()}.contains("test-error"));
        return;
    }
    throw std::runtime_error("SDL failure was accepted");
}
}

SDL_Window* SDL_CreateWindow(const char*, int width, int height, SDL_WindowFlags flags) {
    require(width == 960 && height == 600 && flags == 0);
    if (failure == Failure::Window) return nullptr;
    require(nextWindow < windows.size());
    auto* window = &windows[nextWindow++];
    window->alive = true;
    return window;
}

SDL_Renderer* SDL_CreateRenderer(SDL_Window* window, const char* name) {
    require(window && window->alive);
    if (name) {
        require(std::string_view{name} == SDL_SOFTWARE_RENDERER);
        ++fallbackCalls;
    }
    if (failure == Failure::BothRenderers || (failure == Failure::DefaultRenderer && !name)) return nullptr;
    require(nextRenderer < renderers.size());
    auto* renderer = &renderers[nextRenderer++];
    *renderer = {true, window};
    return renderer;
}

SDL_Texture* SDL_CreateTexture(SDL_Renderer* renderer, SDL_PixelFormat format, SDL_TextureAccess access, int width, int height) {
    require(renderer && renderer->alive && renderer->window->alive);
    require(format == SDL_PIXELFORMAT_ARGB8888 && access == SDL_TEXTUREACCESS_STREAMING);
    require(width == 320 && height == 200);
    if (failure == Failure::Texture) return nullptr;
    require(nextTexture < textures.size());
    auto* texture = &textures[nextTexture++];
    *texture = {{}, true, renderer};
    return texture;
}

void SDL_DestroyWindow(SDL_Window* window) {
    releaseCheck(window && window->alive);
    for (const auto& renderer : renderers) releaseCheck(!renderer.alive || renderer.window != window);
    window->alive = false;
}
void SDL_DestroyRenderer(SDL_Renderer* renderer) {
    releaseCheck(renderer && renderer->alive && renderer->window->alive);
    for (const auto& texture : textures) releaseCheck(!texture.alive || texture.renderer != renderer);
    renderer->alive = false;
}
void SDL_DestroyTexture(SDL_Texture* handle) {
    auto* texture = static_cast<TrackedTexture*>(handle);
    releaseCheck(texture && texture->alive && texture->renderer->alive && texture->renderer->window->alive);
    texture->alive = false;
}
bool SDL_SetRenderLogicalPresentation(SDL_Renderer* renderer, int width, int height, SDL_RendererLogicalPresentation mode) {
    require(renderer && renderer->alive && width == 320 && height == 200);
    require(mode == SDL_LOGICAL_PRESENTATION_LETTERBOX);
    return failure != Failure::LogicalSize;
}
bool SDL_SetTextureScaleMode(SDL_Texture* handle, SDL_ScaleMode mode) {
    require(handle && static_cast<TrackedTexture*>(handle)->alive && mode == SDL_SCALEMODE_NEAREST);
    return failure != Failure::Scale;
}
bool SDL_SetTextureBlendMode(SDL_Texture* handle, SDL_BlendMode mode) {
    require(handle && static_cast<TrackedTexture*>(handle)->alive && mode == SDL_BLENDMODE_NONE);
    return failure != Failure::Blend;
}
bool SDL_UpdateTexture(SDL_Texture* handle, const SDL_Rect*, const void* pixels, int pitch) {
    auto* texture = static_cast<TrackedTexture*>(handle);
    require(texture && texture->alive && pixels && pitch == 320 * sizeof(uint32_t));
    presentedTexture = texture;
    return failure != Failure::Update;
}
bool SDL_RenderClear(SDL_Renderer* renderer) {
    require(renderer && renderer->alive);
    return failure != Failure::Clear;
}
bool SDL_RenderTexture(SDL_Renderer* renderer, SDL_Texture* handle, const SDL_FRect*, const SDL_FRect*) {
    auto* texture = static_cast<TrackedTexture*>(handle);
    require(renderer && renderer->alive && texture && texture->alive && texture->renderer == renderer);
    return failure != Failure::Copy;
}
bool SDL_RenderPresent(SDL_Renderer* renderer) {
    require(renderer && renderer->alive);
    if (failure == Failure::Present) return false;
    ++presents;
    return true;
}
const char* SDL_GetError() { return "test-error"; }
bool SDL_ClearError() { ++clears; return true; }

static_assert(!std::is_copy_constructible_v<lezac::rendering::SdlDisplay>);
static_assert(!std::is_move_constructible_v<lezac::rendering::SdlDisplay>);

int main(int argc, char** argv) {
    const lezac::rendering::Canvas canvas;
    if (argc == 2 && std::string_view{argv[1]} == "--repeat-only") {
        {
            lezac::rendering::SdlDisplay display;
            display.initialize();
            display.initialize();
            display.present(canvas);
            liveCounts(1);
        }
        liveCounts(0);
        std::cout << "sdl_display_repeated_initialization=ok child_before_parent=1\n";
        return 0;
    }
    require(argc == 1);
    constexpr std::array constructionFailures{Failure::Window, Failure::BothRenderers,
        Failure::LogicalSize, Failure::Texture, Failure::Scale, Failure::Blend};
    for (const auto mode : constructionFailures) {
        lezac::rendering::SdlDisplay display;
        failure = mode;
        rejects([&] { display.initialize(); });
        liveCounts(0);
    }
    failure = Failure::None;
    {
        lezac::rendering::SdlDisplay display;
        display.initialize();
        display.present(canvas);
        liveCounts(1);
        for (const auto mode : constructionFailures) {
            auto* previous = presentedTexture;
            failure = mode;
            rejects([&] { display.initialize(); });
            liveCounts(1);
            failure = Failure::None;
            display.present(canvas);
            require(presentedTexture == previous);
        }
        for (int repeat = 0; repeat < 8; ++repeat) {
            auto* previous = presentedTexture;
            display.initialize();
            liveCounts(1);
            display.present(canvas);
            require(presentedTexture != previous && !previous->alive);
        }
        const int fallbackBefore = fallbackCalls, clearsBefore = clears;
        failure = Failure::DefaultRenderer;
        display.initialize();
        display.present(canvas);
        require(fallbackCalls == fallbackBefore + 1 && clears == clearsBefore + 1);
        liveCounts(1);
        for (const auto mode : {Failure::Update, Failure::Clear, Failure::Copy, Failure::Present}) {
            const int before = presents;
            failure = mode;
            rejects([&] { display.present(canvas); });
            require(presents == before);
            liveCounts(1);
        }
        failure = Failure::None;
        display.present(canvas);
    }
    liveCounts(0);
    std::cout << "sdl_display_ownership=ok initial_failures=6 replacement_failures=6 repeated_success=8 "
                 "presentation_failures=4 fallback=1 child_before_parent=1 production_app=0\n";
}
