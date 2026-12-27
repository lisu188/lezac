#pragma once
#include "ui/input.hpp"
#include "gameplay/frame_controls.hpp"
#include <SDL3/SDL.h>
#include <bitset>
#include <optional>
namespace lezac::app {
class InputMapper {
public:
    static ui::Key key(SDL_Keycode key);
    static ui::Key mainMenuKey(SDL_Keycode key, uint16_t modifiers);
    static bool isBufferedMenuKey(SDL_Keycode key, uint16_t modifiers = SDL_KMOD_NONE);
    std::optional<ui::Key> bufferedMenuKeyDown(SDL_Keycode key, uint16_t modifiers);
    std::optional<ui::Key> bufferedMenuKeyUp(SDL_Keycode key);
    void clearHeldGameplayKeys(const bool* keys);
    void observeKeyMake(SDL_Scancode code);
    gameplay::FrameControls controlsFromKeyboard(const bool* keys, int playerCount) const;
private:
    std::bitset<SDL_SCANCODE_COUNT> clearedAtLevelStart_;
    bool altStateObserved_ = false;
    bool altHeld_ = false;
    uint8_t altAccumulator_ = 0;
};
}
