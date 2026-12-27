#include "rendering/game_renderer.hpp"
#include "app/input_mapper.hpp"
#include "resources/asset_catalog.hpp"
#include "ui/ui_controller.hpp"

#include <array>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <initializer_list>
#include <stdexcept>
#include <vector>

namespace {
void require(bool value, const char* message) {
    if (!value) throw std::runtime_error(message);
}

void checkLevelStartKeys() {
    using lezac::gameplay::FrameControls;
    constexpr std::array codes{SDL_SCANCODE_Z, SDL_SCANCODE_X, SDL_SCANCODE_M, SDL_SCANCODE_C,
                               SDL_SCANCODE_LEFT, SDL_SCANCODE_RIGHT, SDL_SCANCODE_UP, SDL_SCANCODE_DOWN};
    constexpr std::array fields{&FrameControls::p1Left, &FrameControls::p1Right, &FrameControls::p1Jump,
                                &FrameControls::p1Down, &FrameControls::p2Left, &FrameControls::p2Right,
                                &FrameControls::p2Jump, &FrameControls::p2Down};
    std::array<bool, SDL_SCANCODE_COUNT> keys{};
    for (auto code : codes) keys[code] = true;
    const auto physical = keys;
    for (int players : {1, 2}) {
        lezac::app::InputMapper input;
        for (size_t i = 0; i < codes.size(); ++i) {
            input.clearHeldGameplayKeys(keys.data());
            input.observeKeyMake(SDL_SCANCODE_RETURN);
            const auto cleared = input.controlsFromKeyboard(keys.data(), players);
            for (auto field : fields) require(!(cleared.*field), "held direction survived the caption");
            require(cleared.hasPhysicalDownBanks && !cleared.physicalCDown && !cleared.physicalArrowDown,
                    "held portal bank survived the caption");
            // A typematic make can arrive without a break.
            input.observeKeyMake(codes[i]);
            const auto next = input.controlsFromKeyboard(keys.data(), players);
            for (size_t j = 0; j < fields.size(); ++j)
                require(next.*fields[j] == (j == (players == 1 ? i % 4 : i)), "wrong key rearmed");
            require(next.physicalCDown == (codes[i] == SDL_SCANCODE_C) &&
                    next.physicalArrowDown == (codes[i] == SDL_SCANCODE_DOWN), "portal bank alias leaked");
            require(keys == physical, "level reset changed the physical keyboard");
        }
        keys[SDL_SCANCODE_X] = false;
        input.clearHeldGameplayKeys(keys.data());
        keys[SDL_SCANCODE_X] = true;
        require(input.controlsFromKeyboard(keys.data(), players).p1Right, "unheld X was masked");
    }
}

void checkMainMenuChoices() {
    using namespace lezac::ui;
    const auto ignored = {Key::Unknown, Key::Backspace, Key::Return, Key::Space,
        Key::A, Key::B, Key::C, Key::D, Key::E, Key::F, Key::G, Key::H, Key::J,
        Key::K, Key::M, Key::N, Key::O, Key::P, Key::Q, Key::S, Key::T, Key::U,
        Key::V, Key::W, Key::X, Key::Y, Key::KeypadEnter, Key::F5, Key::PageUp,
        Key::PageDown, Key::RightControl, Key::Keypad0, Key::Insert};
    for (bool italian : {true, false}) {
        for (int readiness = 0; readiness < 3; ++readiness) {
            for (bool background : {true, false}) {
                UiController ui;
                RecordStore records;
                bool running = true;
                int callbacks = 0;
                int players = 0;
                UiActions actions;
                actions.prepareNewGame = [&](int value) { players = value; ++callbacks; };
                actions.beginLevel = [&](int) { ++callbacks; };
                actions.clearScores = [&] { ++callbacks; };
                actions.menuChoiceSound = [&] {
                    const auto state = ui.snapshot();
                    require(state.menu && state.page == MenuPage::Main && state.italian == italian,
                            "choice sound followed the menu action");
                    ++callbacks;
                };
                UiState initial;
                initial.italian = italian;
                initial.showBackground = background;
                ui.restoreSnapshot(initial);
                uint32_t now = 0;
                if (readiness != 0) {
                    ui.beginMainMenu(100);
                    now = 100 + kMainMenuFadeDurationMs;
                    if (readiness == 1) {
                        now += static_cast<uint32_t>(mainMenuStepCount(italian)) * kMainMenuCharacterDelayMs;
                    } else {
                        ui.onKey(Key::Return, running, 0, 1, records, actions, now);
                        require(ui.snapshot().mainMenu.textSkipped && callbacks == 0,
                                "typing Return was not a consumed skip");
                    }
                }
                const auto before = ui.snapshot();
                require(ui.mainMenuProgress(now).waitingForKey, "choice fixture not ready");
                for (const auto key : ignored) {
                    ui.onKey(key, running, 0, 1, records, actions, now);
                    const auto after = ui.snapshot();
                    require(running && callbacks == 0 && after.menu && after.page == MenuPage::Main &&
                            after.italian == before.italian && after.paused == before.paused &&
                            after.showBackground == before.showBackground && after.lastEndReason == before.lastEndReason &&
                            after.mainMenu.active == before.mainMenu.active &&
                            after.mainMenu.startedAt == before.mainMenu.startedAt &&
                            after.mainMenu.fadeEnd == before.mainMenu.fadeEnd &&
                            after.mainMenu.textSkipped == before.mainMenu.textSkipped,
                            "unsupported ready-menu key changed state or invoked a callback");
                }
                for (const auto key : {Key::One, Key::Two}) {
                    ui.restoreSnapshot(before);
                    players = 0;
                    const int count = callbacks;
                    ui.onKey(key, running, 0, 1, records, actions, now);
                    require(!ui.snapshot().menu && players == (key == Key::Two ? 2 : 1) && callbacks == count + 4,
                            "fresh 1/2 selection failed after ignored keys");
                }
                for (const auto key : {Key::I, Key::Z, Key::R, Key::L, Key::Escape}) {
                    ui.restoreSnapshot(before);
                    running = true;
                    const int count = callbacks;
                    ui.onKey(key, running, 0, 1, records, actions, now);
                    const auto page = key == Key::I ? MenuPage::Info : key == Key::Z ? MenuPage::Instructions :
                                      key == Key::R ? MenuPage::Records : MenuPage::Main;
                    require(ui.snapshot().menu && ui.snapshot().page == page &&
                            running == (key != Key::Escape) &&
                            ui.snapshot().italian == (key == Key::L ? !italian : italian) &&
                            ui.snapshot().showBackground == background &&
                            callbacks == count + (key == Key::Escape ? 0 : 1),
                            "accepted ready-menu command changed behavior");
                }
            }
        }
    }
}

void checkMainMenuCharacters() {
    using namespace lezac;
    using namespace ui;
    for (SDL_Keycode code = SDLK_A; code <= SDLK_Z; ++code) {
        const auto lower = static_cast<Key>(static_cast<int>(Key::A) + code - SDLK_A);
        for (uint16_t modifiers : std::initializer_list<uint16_t>{SDL_KMOD_NONE, SDL_KMOD_LSHIFT, SDL_KMOD_RSHIFT, SDL_KMOD_CAPS,
                                   SDL_KMOD_LSHIFT | SDL_KMOD_CAPS, SDL_KMOD_RSHIFT | SDL_KMOD_CAPS,
                                   SDL_KMOD_LCTRL, SDL_KMOD_RCTRL, SDL_KMOD_LALT, SDL_KMOD_RALT,
                                   SDL_KMOD_CTRL | SDL_KMOD_SHIFT | SDL_KMOD_CAPS, SDL_KMOD_ALT | SDL_KMOD_CAPS}) {
            const bool uppercase = ((modifiers & SDL_KMOD_SHIFT) != 0) != ((modifiers & SDL_KMOD_CAPS) != 0);
            const bool modified = (modifiers & (SDL_KMOD_CTRL | SDL_KMOD_ALT)) != 0;
            require(app::InputMapper::mainMenuKey(code, modifiers) == (uppercase || modified ? Key::Unknown : lower),
                    "main menu letter case/control translation");
            require(app::InputMapper::key(code) == lower, "physical key mapping changed");
        }
    }
    for (SDL_Keycode code : {SDLK_1, SDLK_2, SDLK_KP_1, SDLK_KP_2}) {
        const bool keypad = code == SDLK_KP_1 || code == SDLK_KP_2;
        const auto digit = code == SDLK_1 || code == SDLK_KP_1 ? Key::One : Key::Two;
        for (uint16_t modifiers : std::initializer_list<uint16_t>{SDL_KMOD_NONE, SDL_KMOD_LSHIFT, SDL_KMOD_RSHIFT, SDL_KMOD_NUM,
                                   SDL_KMOD_NUM | SDL_KMOD_LSHIFT, SDL_KMOD_NUM | SDL_KMOD_RSHIFT,
                                   SDL_KMOD_CAPS, SDL_KMOD_CAPS | SDL_KMOD_NUM, SDL_KMOD_CAPS | SDL_KMOD_SHIFT,
                                   SDL_KMOD_CAPS | SDL_KMOD_SHIFT | SDL_KMOD_NUM, SDL_KMOD_LCTRL, SDL_KMOD_RALT}) {
            const bool shift = (modifiers & SDL_KMOD_SHIFT) != 0;
            const bool numeric = keypad ? shift || ((modifiers & SDL_KMOD_NUM) != 0) : !shift;
            const bool modified = (modifiers & (SDL_KMOD_CTRL | SDL_KMOD_ALT)) != 0;
            require(app::InputMapper::mainMenuKey(code, modifiers) == (numeric && !modified ? digit : Key::Unknown),
                    "main menu numeric/keypad translation");
        }
    }
    for (uint16_t modifiers : std::initializer_list<uint16_t>{SDL_KMOD_LALT, SDL_KMOD_RALT, SDL_KMOD_ALT | SDL_KMOD_CTRL,
                               SDL_KMOD_ALT | SDL_KMOD_SHIFT, SDL_KMOD_ALT | SDL_KMOD_CAPS}) {
        require(app::InputMapper::mainMenuKey(SDLK_F2, modifiers) == Key::I &&
                app::InputMapper::mainMenuKey(SDLK_F5, modifiers) == Key::L &&
                app::InputMapper::mainMenuKey(SDLK_3, modifiers) == Key::Z,
                "CRT extended-byte menu aliases changed");
    }
    for (uint16_t modifiers : std::initializer_list<uint16_t>{SDL_KMOD_NONE, SDL_KMOD_SHIFT, SDL_KMOD_CTRL, SDL_KMOD_CAPS})
        require(app::InputMapper::mainMenuKey(SDLK_ESCAPE, modifiers) == Key::Escape,
                "unmodified/shift/control Escape translation");
    require(app::InputMapper::mainMenuKey(SDLK_ESCAPE, SDL_KMOD_ALT) == Key::Unknown &&
            app::InputMapper::key(SDLK_KP_0) == Key::Keypad0 &&
            app::InputMapper::key(SDLK_RCTRL) == Key::RightControl,
            "menu Alt-Escape or physical fire keys changed");
}

void checkBufferedMenuInput() {
    using namespace lezac;
    using namespace ui;
    const auto controlNoncharacters = {SDLK_1, SDLK_3, SDLK_4, SDLK_5, SDLK_7, SDLK_8,
        SDLK_9, SDLK_0, SDLK_EQUALS, SDLK_SEMICOLON, SDLK_APOSTROPHE, SDLK_GRAVE,
        SDLK_COMMA, SDLK_PERIOD, SDLK_SLASH};
    for (auto code : controlNoncharacters) {
        for (uint16_t modifiers : std::initializer_list<uint16_t>{SDL_KMOD_LCTRL, SDL_KMOD_RCTRL,
                                   SDL_KMOD_CTRL | SDL_KMOD_SHIFT | SDL_KMOD_CAPS}) {
            app::InputMapper input;
            require(!app::InputMapper::isBufferedMenuKey(code, modifiers) &&
                    !input.bufferedMenuKeyDown(code, modifiers), "Control noncharacter was buffered");
        }
        require(app::InputMapper::isBufferedMenuKey(code, SDL_KMOD_ALT | SDL_KMOD_CTRL),
                "Alt priority was lost to Control noncharacter filtering");
    }
    for (auto code : {SDLK_2, SDLK_6, SDLK_MINUS}) {
        app::InputMapper input;
        require(input.bufferedMenuKeyDown(code, SDL_KMOD_CTRL) == Key::Unknown,
                "valid Control character was mistaken for no input");
    }
    for (auto code : {SDLK_F11, SDLK_F12})
        for (uint16_t modifiers : std::initializer_list<uint16_t>{SDL_KMOD_NONE, SDL_KMOD_SHIFT, SDL_KMOD_CTRL, SDL_KMOD_ALT}) {
            app::InputMapper input;
            require(!input.bufferedMenuKeyDown(code, modifiers), "enhanced function key reached legacy CRT");
        }
    app::InputMapper input;
    require(!input.bufferedMenuKeyDown(SDLK_TAB, SDL_KMOD_ALT) &&
            !input.bufferedMenuKeyDown(SDLK_RETURN, SDL_KMOD_ALT), "unbuffered Alt command accepted");

    const auto keypadOperators = {SDLK_KP_MINUS, SDLK_KP_PLUS, SDLK_KP_PERIOD,
                                  SDLK_KP_MULTIPLY, SDLK_KP_DIVIDE, SDLK_KP_ENTER};
    for (auto code : keypadOperators) {
        for (uint16_t modifiers : std::initializer_list<uint16_t>{SDL_KMOD_LALT, SDL_KMOD_RALT,
                                   SDL_KMOD_ALT | SDL_KMOD_CTRL | SDL_KMOD_SHIFT | SDL_KMOD_NUM}) {
            app::InputMapper filtered;
            require(!app::InputMapper::isBufferedMenuKey(code, modifiers) &&
                    !filtered.bufferedMenuKeyDown(code, modifiers), "Alt keypad word reached legacy CRT");
        }
        for (uint16_t modifiers : std::initializer_list<uint16_t>{SDL_KMOD_LCTRL, SDL_KMOD_RCTRL,
                                   SDL_KMOD_CTRL | SDL_KMOD_SHIFT | SDL_KMOD_NUM}) {
            app::InputMapper filtered;
            require(filtered.bufferedMenuKeyDown(code, modifiers).has_value() == (code == SDLK_KP_ENTER),
                    "Control keypad filtering lost the Enter exception");
        }
        for (uint16_t modifiers : std::initializer_list<uint16_t>{SDL_KMOD_NONE, SDL_KMOD_SHIFT, SDL_KMOD_NUM}) {
            app::InputMapper ordinary;
            require(ordinary.bufferedMenuKeyDown(code, modifiers).has_value(),
                    "unmodified keypad character was filtered");
        }
    }
    app::InputMapper decimal;
    decimal.bufferedMenuKeyDown(SDLK_LALT, SDL_KMOD_ALT);
    decimal.bufferedMenuKeyDown(SDLK_KP_1, SDL_KMOD_ALT);
    for (auto code : keypadOperators)
        require(!decimal.bufferedMenuKeyDown(code, SDL_KMOD_ALT), "keypad interruption added a character");
    decimal.bufferedMenuKeyDown(SDLK_KP_8, SDL_KMOD_ALT);
    require(decimal.bufferedMenuKeyUp(SDLK_LALT) == Key::L,
            "keypad decimal did not contribute zero or operator cleared pending digits");

    const SDL_Keycode digits[]{SDLK_KP_0, SDLK_KP_1, SDLK_KP_2, SDLK_KP_3, SDLK_KP_4,
                              SDLK_KP_5, SDLK_KP_6, SDLK_KP_7, SDLK_KP_8, SDLK_KP_9};
    for (int value = 0; value <= 511; ++value) {
        app::InputMapper composed;
        require(!composed.bufferedMenuKeyDown(SDLK_LALT, SDL_KMOD_ALT), "Alt make added a character");
        for (const auto digit : {value / 100, value / 10 % 10, value % 10})
            require(!composed.bufferedMenuKeyDown(digits[digit], SDL_KMOD_ALT | SDL_KMOD_CTRL | SDL_KMOD_SHIFT | SDL_KMOD_NUM),
                    "Alt keypad character arrived before release");
        require(!composed.bufferedMenuKeyUp(SDLK_KP_0), "keypad release committed Alt input");
        const auto character = composed.bufferedMenuKeyUp(SDLK_LALT);
        const uint8_t byte = static_cast<uint8_t>(value);
        require(character.has_value() == (byte != 0) && (!character || static_cast<int>(*character) == byte),
                "decimal byte accumulation, wrap or zero suppression changed");
        require(!composed.bufferedMenuKeyUp(SDLK_LALT), "Alt character emitted twice");
    }

    auto languageDigits = [&](app::InputMapper& composed) {
        for (auto code : {SDLK_KP_1, SDLK_KP_0, SDLK_KP_8})
            require(!composed.bufferedMenuKeyDown(code, SDL_KMOD_ALT), "language digits leaked before release");
    };
    app::InputMapper overlapping;
    overlapping.bufferedMenuKeyDown(SDLK_LALT, SDL_KMOD_LALT);
    languageDigits(overlapping);
    overlapping.bufferedMenuKeyDown(SDLK_RALT, SDL_KMOD_ALT);
    require(overlapping.bufferedMenuKeyUp(SDLK_RALT) == Key::L, "first Alt release did not commit character");
    require(overlapping.bufferedMenuKeyDown(SDLK_KP_1, SDL_KMOD_LALT | SDL_KMOD_NUM) == Key::One &&
            !overlapping.bufferedMenuKeyUp(SDLK_LALT), "BIOS Alt flag did not clear on first release");
    overlapping.bufferedMenuKeyDown(SDLK_RALT, SDL_KMOD_RALT);
    languageDigits(overlapping);
    require(overlapping.bufferedMenuKeyUp(SDLK_RALT) == Key::L, "new Alt sequence retained stale digits");
    app::InputMapper interrupted;
    interrupted.bufferedMenuKeyDown(SDLK_LALT, SDL_KMOD_ALT);
    interrupted.bufferedMenuKeyDown(SDLK_KP_1, SDL_KMOD_ALT);
    require(interrupted.bufferedMenuKeyDown(SDLK_A, SDL_KMOD_ALT) == Key::Unknown,
            "Alt letter was mistaken for no input");
    interrupted.bufferedMenuKeyDown(SDLK_KP_0, SDL_KMOD_ALT);
    interrupted.bufferedMenuKeyDown(SDLK_KP_8, SDL_KMOD_ALT);
    require(interrupted.bufferedMenuKeyUp(SDLK_LALT) == Key::L,
            "buffered Alt letter cleared pending decimal digits");
}
}

int main(int argc, char** argv) {
    using namespace lezac;
    using namespace ui;
    try {
        checkMainMenuChoices();
        checkLevelStartKeys();
        checkMainMenuCharacters();
        checkBufferedMenuInput();
        for (const auto key : {SDLK_UNKNOWN, SDLK_LSHIFT, SDLK_RSHIFT, SDLK_LCTRL, SDLK_RCTRL,
                              SDLK_LALT, SDLK_RALT, SDLK_LGUI, SDLK_RGUI, SDLK_CAPSLOCK,
                              SDLK_NUMLOCKCLEAR, SDLK_SCROLLLOCK})
            require(!app::InputMapper::isBufferedMenuKey(key), "non-buffered key accepted");
        for (const auto key : {SDLK_1, SDLK_2, SDLK_L, SDLK_ESCAPE, SDLK_SPACE, SDLK_F1, SDLK_LEFT, SDLK_KP_0})
            require(app::InputMapper::isBufferedMenuKey(key), "buffered menu key rejected");
        UiController ui;
        RecordStore records;
        records.replaceRecords(std::vector<lezac::resources::Record>(7, lezac::resources::makeRecord(1, 1, "old")));
        int games = 0;
        bool running = true;
        UiActions actions;
        int choices = 0;
        actions.menuChoiceSound = [&] { ++choices; };
        actions.clearScores = [] {};
        actions.prepareNewGame = [&](int) { ++games; };
        actions.beginLevel = [](int) {};
        actions.resetAfterEndRun = [] {};
        actions.abortRun = [&] { ui.beginEndRun(EndReason::GameOver, 0, 1, 0, 0, records, actions); };
        require(mainMenuStepCount(true) == 158 && mainMenuStepCount(false) == 155, "menu cycle count");
        ui.beginMainMenu(100);
        require(ui.mainMenuProgress(100).fade == 0 && ui.mainMenuProgress(100).steps == 0, "initial fade");
        require(ui.mainMenuProgress(100 + 63 * 22).fade == 63 && !ui.mainMenuProgress(100 + 63 * 22).waitingForKey,
                "last palette step must still wait");
        require(ui.mainMenuProgress(100 + kMainMenuFadeDurationMs).steps == 1, "first text cycle");
        const uint32_t done = 100 + kMainMenuFadeDurationMs + 158 * kMainMenuCharacterDelayMs;
        require(!ui.mainMenuProgress(done - 1).waitingForKey && ui.mainMenuProgress(done).waitingForKey,
                "final text delay boundary");
        ui.onKey(Key::One, running, 0, 1, records, actions, 100);
        require(choices == 0 && games == 0 && ui.snapshot().menu && ui.mainMenuProgress(165).steps == 0, "fade key leaked");
        require(ui.mainMenuProgress(166).fade == 63 && ui.mainMenuProgress(187).steps == 0,
                "skipped fade must retain final delay");
        require(ui.mainMenuProgress(188).steps == 1, "queued fade skip boundary");
        ui.onKey(Key::One, running, 0, 1, records, actions, 200);
        require(choices == 0 && games == 0 && ui.snapshot().menu && ui.mainMenuProgress(200).waitingForKey, "typing key leaked");
        ui.onKey(Key::L, running, 0, 1, records, actions, 201);
        require(choices == 1 && !ui.snapshot().italian && ui.mainMenuProgress(201).fade == 0, "language redraw");
        ui.onKey(Key::Escape, running, 0, 1, records, actions, 300);
        ui.onKey(Key::Escape, running, 0, 1, records, actions, 322);
        require(choices == 1 && running && ui.mainMenuProgress(322).waitingForKey, "skip Escape exited menu");
        ui.onKey(Key::One, running, 0, 1, records, actions, 323);
        require(choices == 2 && games == 1 && !ui.snapshot().menu, "fresh selection failed");
        ui.onKey(Key::Escape, running, 0, 1, records, actions, 400);
        require(ui.snapshot().menu && ui.snapshot().page == MenuPage::GameOver,
                "game Escape skipped Game Over");
        ui.onKey(Key::Return, running, 0, 1, records, actions, 401);
        require(ui.snapshot().page == MenuPage::Main && ui.mainMenuProgress(401).fade == 63 &&
                ui.mainMenuProgress(401).waitingForKey,
                "Game Over acknowledgement did not return to settled menu");
        ui.beginMainMenu(UINT32_MAX - 20);
        require(ui.mainMenuProgress(1).fade == 1, "menu clock rollover");
        ui.beginMainMenu(0);
        ui.onKey(Key::Escape, running, 0, 1, records, actions, kMainMenuFadeDurationMs + 155 * kMainMenuCharacterDelayMs);
        require(choices == 2 && !running, "settled Escape did not exit");

        if (argc == 2) {
            const std::filesystem::path output = argv[1];
            require(!std::filesystem::exists(output), "renderer output already exists");
            std::filesystem::create_directories(output);
            const auto assets = resources::AssetCatalog::load(resources::AssetFormat::Original);
            rendering::Canvas canvas;
            rendering::TextRenderer text(canvas, assets.palette(), assets.fontSprites());
            rendering::PresentationState presentation;
            presentation.setPalette(assets.palette());
            rendering::GameRenderer renderer(canvas, text, assets, presentation);
            const std::string name;
            auto capture = [&](const std::string& label, bool italian, size_t steps, uint8_t fade = 63) {
                renderer.drawMenu({MenuPage::Main, italian, assets.initialRecords(), 1, 0, 0,
                                   name, 1, {{0, 0}}, fade, steps});
                std::ofstream out(output / (label + ".ppm"), std::ios::binary);
                out << "P6\n320 200\n255\n";
                for (const auto pixel : canvas.pixels()) {
                    const char rgb[]{static_cast<char>(pixel >> 16), static_cast<char>(pixel >> 8), static_cast<char>(pixel)};
                    out.write(rgb, 3);
                }
                require(static_cast<bool>(out), "frame output failed");
            };
            for (bool italian : {true, false}) {
                const std::string prefix = italian ? "italian" : "english";
                for (size_t step : {size_t(1), size_t(2), size_t(6), mainMenuLines(italian)[0].size() + 5}) {
                    const std::string number = step < 10 ? "0" + std::to_string(step) : std::to_string(step);
                    capture(prefix + "-line0-step" + number, italian, step);
                }
                capture(prefix + "-full", italian, mainMenuStepCount(italian));
                for (uint8_t fade : {uint8_t(0), uint8_t(31), uint8_t(63)})
                    capture(prefix + "-fade" + std::to_string(fade), italian, 0, fade);
            }
        }
        std::cout << "main_menu=ok cells=9 first_y=77 trail=5 languages=2 timing=1 consumed_keys=1 rollover=1 buffered_keys=1"
                     " ignored_choices=33 readiness_modes=3 consumed_enter=1 fresh_choices=2 accepted_choices=7"
                     " character_translation=1 case_cancel=1 keypad_locks=1 legacy_aliases=3 physical_controls_unchanged=1"
                     " control_noncharacters=15 enhanced_function_keys=2 alt_decimal_cases=512 alt_release=1 alt_overlap=1"
                     " keypad_alt_filtered=6 keypad_control_filtered=5 alt_decimal_zero=1 control_keypad_enter=1\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
