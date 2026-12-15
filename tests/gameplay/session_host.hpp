#pragma once

#include "gameplay/game_session.hpp"

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <ostream>
#include <string>
#include <vector>

namespace lezac::gameplay::test {
struct Host {
    const resources::AssetCatalog& assets;
    rendering::Canvas canvas;
    rendering::PresentationState presentation;
    ui::UiController ui;
    ui::RecordStore records;
    ui::LevelFlow flow;
    ui::LevelIntroPattern endPattern{};
    sound::SoundEngine sound;
    sound::SdlAudioOutput audio;
    rendering::TextRenderer text;
    rendering::GameRenderer renderer;
    rendering::ViewportLayout viewport;
    int width = 320;
    int configuredPlayers = 0;
    uint32_t milliseconds = 1000;
    std::chrono::microseconds subMillisecond{};
    std::chrono::microseconds soundTime() const {
        return std::chrono::milliseconds{milliseconds} + subMillisecond;
    }
    core::DosClockSample now{};
    int clockReads = 0;
    std::vector<std::string> phases;
    FragmentObserver fragments;
    std::function<void()> present;
    std::function<void()> presentPalette;
    std::function<void(size_t)> resultReel;
    std::function<void(size_t, uint32_t, uint32_t)> resultTyping;
    std::function<void()> actorPass;
    std::function<void(const Bomb&, const char*)> bombExpiry;
    std::function<void(const ActiveMonster&, bool)> animation;
    std::function<void(uint8_t)> death;
    std::function<void(uint8_t, uint8_t)> health;
    std::function<void(const char*)> reentry;
    DamageLaneObserver damageLane;

    explicit Host(const resources::AssetCatalog& catalog)
        : assets(catalog), sound(assets.sounds()), text(canvas, presentation.palette(), assets.fontSprites()),
          renderer(canvas, text, assets, presentation) {
        presentation.setPalette(assets.palette());
        presentation.captureInitialPalette();
        ui.setMenu(false);
    }

    GameplayServices services() {
        return {assets, sound, audio, presentation, ui, records, flow, endPattern, canvas, renderer,
                viewport, width, configuredPlayers, fragments, [this] { return milliseconds; },
                [this] { return soundTime(); }, [] {},
                [this] { ++clockReads; return now; },
                present, presentPalette, resultReel, resultTyping, actorPass, bombExpiry,
                animation, death, health, reentry, damageLane};
    }

    template<class Game>
    void observe(Game& game) {
        const auto record = [this, &game](const std::string& phase) {
            const auto view = game.view();
            phases.push_back(phase + ":" + std::to_string(view.logicTick_) + ":" +
                             std::to_string(view.randomSeed_) + ":" +
                             std::to_string(view.actorSlots_.count()) + ":" +
                             std::to_string(view.levelResetGeneration_));
        };
        present = [this, &game, record] {
            record("frame");
            const auto order = game.prepareRenderState();
            const auto world = game.worldRenderView(order);
            renderer.drawGame(world, game.hudView());
        };
        presentPalette = [this, record] {
            record("palette");
            canvas.resolvePalette(presentation.palette());
        };
        actorPass = [record] { record("actors"); };
        death = [record](uint8_t player) { record("death-" + std::to_string(player)); };
        health = [record](uint8_t player, uint8_t value) {
            record("health-" + std::to_string(player) + "-" + std::to_string(value));
        };
        reentry = [record](const char* phase) { record(phase); };
        bombExpiry = [record](const Bomb&, const char* phase) { record(phase); };
    }
};

inline void writeCanvasFrame(Host& host, std::ostream& output) {
    std::vector<char> rgb;
    rgb.reserve(192000);
    for (const auto pixel : host.canvas.pixels()) {
        rgb.push_back(static_cast<char>(pixel >> 16));
        rgb.push_back(static_cast<char>(pixel >> 8));
        rgb.push_back(static_cast<char>(pixel));
    }
    output.write(rgb.data(), static_cast<std::streamsize>(rgb.size()));
}
} // namespace lezac::gameplay::test
