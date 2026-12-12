#include "gameplay/game_session.hpp"
#include "diagnostics/gameplay/gameplay_replay.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <type_traits>

using namespace lezac;
using namespace lezac::gameplay;

namespace {
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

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
    core::DosClockSample now{};
    int clockReads = 0;
    std::vector<std::string> phases;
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

    explicit Host(const resources::AssetCatalog& catalog)
        : assets(catalog), sound(assets.sounds()), text(canvas, presentation.palette(), assets.fontSprites()),
          renderer(canvas, text, assets, presentation) {
        presentation.setPalette(assets.palette());
        presentation.captureInitialPalette();
        ui.setMenu(false);
    }

    GameplayServices services() {
        return {assets, sound, audio, presentation, ui, records, flow, endPattern, canvas, renderer,
                viewport, width, configuredPlayers, [this] { return milliseconds; }, [] {},
                [this] { ++clockReads; return now; },
                present, presentPalette, resultReel, resultTyping, actorPass, bombExpiry,
                animation, death, health, reentry};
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

void hiddenStateEquality() {
    MapPlaneMemory first, second;
    first.beginLevel({}, {}, 64);
    second.beginLevel({}, {}, 65);
    require(first != second, "map comparison omitted retained allocation metadata");

    RetainedRecordQueue<FlameRecord> a, b;
    FlameRecord record{};
    a.push_back(record);
    b.push_back(record);
    a.pop_back();
    b.pop_back();
    b.retainedSlot(0).cell = 7;
    require(a.empty() && b.empty() && a != b, "queue comparison omitted inactive tail records");

    ActorSlots actorA, actorB;
    auto state = actorA.state();
    std::array<uint64_t, ActorStorage::capacity + 1> orders{};
    state.actors.back()[17] = 9;
    actorB.restoreForFixture(state, orders);
    require(actorA != actorB, "actor comparison omitted inactive physical records");
    state.count = 1;
    state.visualCount = 3;
    state.actors[1][1] = 2;
    orders[1] = 41;
    actorA.restoreForFixture(state, orders);
    orders[1] = 42;
    actorB.restoreForFixture(state, orders);
    require(actorA != actorB, "actor comparison omitted physical identity bindings");
}

void compareSessionAndReplay(const resources::AssetCatalog& assets, int level, int players) {
    Host liveHost(assets), replayHost(assets);
    GameSession live(liveHost.services());
    diagnostics::GameplayReplay replay(replayHost.services());
    live.uiActions().prepareNewGame(players);
    replay.uiActions().prepareNewGame(players);
    live.setRandomSeed(0x1234abcd);
    replay.setRandomSeed(0x1234abcd);
    live.resetLevel(level);
    replay.resetLevel(level);
    live.buildBackdropBuffer();
    replay.buildBackdropBuffer();
    require(*live.snapshotOwned() == replay.fixture(), "initial recovered session state differs");
    const auto initial = live.snapshotOwned();
    for (const auto player : std::array<uint8_t, 2>{1, 2}) {
        replay.setFireLatch(player, true);
        require(*initial != replay.fixture(), "fixture equality omitted a player fire latch");
        replay.setFireLatch(player, false);
        require(*initial == replay.fixture(), "released fire latch changed another fixture field");
    }

    replay.fixture().player_.x += 32;
    replay.fixture().level_.tiles[0] ^= 1;
    replay.fixture().damageLaneData_[100] ^= 1;
    require(live.view().player_.x == initial->player_.x &&
            live.view().level_.tiles == initial->level_.tiles &&
            live.view().damageLaneData_ == initial->damageLaneData_,
            "detached diagnostic writes reached the live state");
    replay.replaceFixture(*initial);

    liveHost.observe(live);
    replayHost.observe(replay);
    for (int tick = 0; tick < 180; ++tick) {
        const auto copies = live.fixtureCopyCounts();
        FrameControls controls{};
        controls.p1Right = tick < 50;
        controls.p1Left = tick >= 80 && tick < 110;
        controls.p1Jump = tick % 31 == 0;
        controls.p2Left = players == 2 && tick < 40;
        controls.p2Right = players == 2 && tick >= 70 && tick < 110;
        controls.p2Jump = players == 2 && tick % 37 == 0;
        if (tick % 29 == 0) {
            live.setFireLatch(1, true);
            replay.setFireLatch(1, true);
            const auto state = live.view();
            live.fireAtPlayer(1, static_cast<int>(state.player_.x), static_cast<int>(state.player_.y));
            replay.fireAtPlayer(1, static_cast<int>(state.player_.x), static_cast<int>(state.player_.y));
        }
        live.updateWithControls(controls, 1.0f / 60.0f);
        replay.updateWithControls(controls, 1.0f / 60.0f);
        require(live.fixtureCopyCounts().snapshots == copies.snapshots &&
                live.fixtureCopyCounts().restores == copies.restores,
                "live input, tick, callbacks or rendering copied a diagnostic fixture");
        require(*live.snapshotOwned() == replay.fixture(), "complete live/replay state or RNG differs");
        require(liveHost.phases == replayHost.phases, "callback phase ordering or observations differ");
        require(liveHost.canvas.pixels() == replayHost.canvas.pixels(), "rendered live/replay pixels differ");
        if (tick == 90) {
            live.beginLevelForPlay(level);
            replay.beginLevelForPlay(level);
            require(*live.snapshotOwned() == replay.fixture(), "reload changed map ownership, callbacks or RNG");
        }
    }
}

void checkCalibratedSession(const resources::AssetCatalog& assets) {
    Host host(assets);
    GameSession game(host.services());
    game.initializeAssetState(false);
    game.resetLevel(0, false);
    game.uiActions().prepareNewGame(1);
    host.flow.setInteractiveEnabled(true);
    host.milliseconds = 0xfffffff0u;
    // Distinct pacing words expose accidental fallback to the 16/2 profile.
    constexpr core::StartupCalibration calibration{{82,17,3},{3,30,69}};
    game.startFrameClock(calibration);
    const auto clock = game.snapshotOwned()->frameClock_;
    require(!host.clockReads && clock.previous == calibration.previous && clock.delay == 17 && clock.step == 3,
            "calibrated gameplay clock was replaced by a fresh host read");
    bool running = true;
    for (bool italian : {true,false}) {
        host.ui.setItalian(italian);
        host.ui.beginMainMenu(host.milliseconds);
        const uint32_t text = host.milliseconds + ui::kMainMenuFadeDurationMs;
        const auto done = text + static_cast<uint32_t>(ui::mainMenuStepCount(italian)) * 82u;
        require(host.ui.mainMenuProgress(text + 81).steps == 1 && host.ui.mainMenuProgress(text + 82).steps == 2 &&
                !host.ui.mainMenuProgress(done - 1).waitingForKey && host.ui.mainMenuProgress(done).waitingForKey,
                "calibrated menu timing or rollover differs");
        game.beginLevelForPlay(0);
        const uint32_t count = italian ? 31 : 25;
        const uint32_t end = host.milliseconds + count * 82;
        const auto& intro = host.flow.intro();
        require(intro.typingSteps(host.milliseconds + 81) == 1 && intro.typingSteps(host.milliseconds + 82) == 2 &&
                intro.typingSteps(end - 1) == count && !host.flow.introWaitingForKey(end - 1) &&
                host.flow.introWaitingForKey(end), "calibrated intro or last delay differs");
        host.milliseconds = end - 1;
        game.onUiKey(ui::Key::Return, running);
        require(intro.active && intro.typingSkipped, "last intro delay leaked a choice");
        game.onUiKey(ui::Key::Return, running);
        require(!intro.active && game.snapshotOwned()->frameClock_.previous.hundredth == 69,
                "skyline replaced the startup hundredths byte");
        host.milliseconds = 0xfffffff0u;
    }
    game.beginLevelOutro();
    const auto lines = game.levelOutroLines();
    const auto schedule = game.levelOutroSchedule();
    require(lines.front().stepsAt(81) == 1 && lines.front().stepsAt(82) == 2 &&
            schedule.front().end == 500 + lines.front().stepCount() * 82,
            "result rendering and schedule disagree");
    std::vector<uint32_t> boundaries;
    host.resultTyping = [&](size_t, uint32_t, uint32_t at) { boundaries.push_back(at); };
    game.updateLevelOutro(host.milliseconds + 581);
    require(boundaries == std::vector<uint32_t>{500}, "early result text advance");
    game.updateLevelOutro(host.milliseconds + 582);
    require(boundaries == std::vector<uint32_t>{500,582}, "late result text advance");
}

void checkFrameClock(const resources::AssetCatalog& assets) {
    // Measured DOS GetTime inputs and 7963/79DF outputs from the two-player
    // recording. A clean HUD lets us inspect even the four elapsed writes
    // that the original route immediately replaced with digit addresses.
    struct Measurement {
        uint16_t frame;
        core::DosClockSample time;
        uint16_t elapsed;
        uint16_t delay;
    };
    constexpr Measurement samples[]{
        {30, {56, 29, 81}, 27515, 14},
        {60, {56, 34, 81}, 500, 12},
        {90, {56, 39, 70}, 489, 10},
        {120, {56, 44, 53}, 483, 8},
        {150, {56, 49, 31}, 478, 6},
        {180, {56, 54, 9}, 478, 4},
        {210, {56, 58, 70}, 461, 2},
        {240, {57, 3, 70}, 500, 0},
        {270, {57, 9, 30}, 560, 0},
        {300, {57, 16, 17}, 687, 0},
        {330, {57, 22, 98}, 681, 0},
        {360, {57, 29, 79}, 681, 0},
        {390, {57, 50, 33}, 31106, 0},
        {420, {57, 55, 6}, 473, 0},
        {450, {57, 59, 78}, 472, 0},
        {480, {58, 4, 56}, 478, 0},
        {510, {58, 9, 34}, 478, 0},
        {540, {58, 14, 17}, 483, 0},
        {570, {58, 19, 88}, 571, 0},
    };
    Host host(assets);
    GameSession game(host.services());
    game.uiActions().prepareNewGame(2);
    host.now = {0, 0, 46};
    game.startFrameClock();
    const auto clockState = [&] { return game.snapshotOwned()->frameClock_; };
    uint16_t cursor = 0;
    host.present = [&] { cursor = host.sound.requestCursor(); };
    const auto skyline = [&](int level, uint32_t seed, uint32_t finalSeed,
                             core::DosClockSample baseline, uint16_t delay) {
        game.resetLevel(level);
        game.setRandomSeed(seed);
        game.buildBackdropBuffer();
        const auto view = game.view();
        require(view.randomSeed_ == finalSeed && clockState().previous == baseline &&
                clockState().delay == delay, "skyline lost prior hundredth, delay or last building");
        host.sound.writeSharedCursor(0x55aa);
        game.updateWithControls({}, 0);
        require(clockState().previous == baseline, "ordinary frame advanced DOS clock");
    };
    skyline(0, 0xface338f, 0xb6e3eec9, {106, 31, 46}, 16);
    int reads = 1;
    const auto advance = [&](uint32_t previousTick) {
        const auto state = game.snapshotOwned();
        state->logicTick_ = previousTick;
        game.restoreFixture(*state);
        host.sound.writeSharedCursor(0xa55a);
        cursor = 0;
        game.updateWithControls({}, 0);
    };
    for (const auto& sample : samples) {
        if (sample.frame == 390) skyline(1, 0x0a5effba, 0x653e314c, {128, 66, 79}, 0);
        host.now = sample.time;
        advance(sample.frame - 1u);
        const auto clock = clockState();
        ++reads;
        require(host.clockReads == reads && cursor == sample.elapsed && clock.delay == sample.delay &&
                clock.previous == sample.time, "original elapsed word, clock gate or adaptive delay differs");
    }

    host.now = {58, 21, 7};
    host.ui.setPaused(true);
    advance(0xffff);
    require(host.clockReads == reads && game.view().logicTick_ == 0xffff, "pause consumed clock input");
    host.ui.setPaused(false);
    advance(0xffff);
    require(host.clockReads == reads + 1 && cursor == 119 && clockState().delay == 2,
            "wrapped zero frame did not sample and increase delay");
    advance(0x1000d);
    require(host.clockReads == reads + 1 && cursor == 0xa55a, "off-cycle frame sampled the clock");
    const auto state = game.snapshotOwned();
    state->playerDead_ = true;
    state->lives_ = 0;
    state->reentryTimer_ = 1;
    game.restoreFixture(*state);
    game.updateWithControls({}, 0);
    require(game.view().lives_ == -1 && clockState().delay == 8,
            "player elimination did not add the independent six-unit delay");
}

void checkEndAcknowledgement(const resources::AssetCatalog& assets, ui::EndReason reason) {
    Host host(assets);
    GameSession game(host.services());
    game.initializeAssetState(false);
    game.resetLevel(0, false);
    game.uiActions().prepareNewGame(1);
    host.flow.setInteractiveEnabled(true);
    host.ui.setItalian(true);
    host.records.replaceRecords(std::vector<resources::Record>(7)); // Zero qualifies at equality.
    game.startFrameClock({{82, 16, 2}, {}});
    constexpr uint32_t start = UINT32_MAX - 100;
    host.milliseconds = start;
    game.beginEndRun(reason);
    const bool victory = reason == ui::EndReason::CompletedGame;
    const auto page = victory ? ui::MenuPage::CompletedGame : ui::MenuPage::GameOver;
    const auto draw = [&](uint32_t elapsed) {
        host.milliseconds = start + elapsed;
        const auto view = game.menuRenderView();
        require(view.page == page && view.endTextElapsed == elapsed, "wrong timed end page");
        host.renderer.drawMenu(view);
    };
    draw(0);
    const auto initial = host.canvas.pixels();
    draw(81);
    require(initial == host.canvas.pixels(), "end text rendered on the old 81 ms cadence");
    draw(82);
    require(initial != host.canvas.pixels(), "first ending glyph did not appear at 82 ms");
    const auto duration = (victory ? 67u : 35u) * 82u;
    draw(duration - 1);
    bool running = true;
    game.onUiKey(ui::Key::One, running);
    require(running && host.ui.snapshot().page == page && !host.records.hasPendingRecord(),
            "last typing delay leaked a choice to record entry");
    host.milliseconds = start + duration;
    game.onUiKey(ui::Key::One, running);
    require(running && host.ui.snapshot().page == ui::MenuPage::NameEntry &&
            host.records.hasPendingRecord() && host.records.pending().name.empty() &&
            host.flow.endTextElapsed(host.milliseconds) == 0u, "acknowledgement did not start prompt typing");
}

void writeMenuFrame(Host& host, const rendering::MenuView& view, std::ofstream& output) {
    host.renderer.drawMenu(view);
    std::vector<char> rgb;
    rgb.reserve(192000);
    for (const auto pixel : host.canvas.pixels()) {
        rgb.push_back(static_cast<char>(pixel >> 16));
        rgb.push_back(static_cast<char>(pixel >> 8));
        rgb.push_back(static_cast<char>(pixel));
    }
    output.write(rgb.data(), static_cast<std::streamsize>(rgb.size()));
}

void checkEndText(const resources::AssetCatalog& assets, const std::filesystem::path& out) {
    // At 1B23 only the RNG seed and language vary between the zero-score captures.
    struct Replay {
        const char* file;
        uint32_t before;
        uint32_t after;
        bool italian;
        bool skip;
    };
    constexpr std::array captures{
        Replay{"it.rgb", 2875940510u, 1920830550u, true, false},
        Replay{"en.rgb", 4013598320u, 3127305704u, false, false},
        Replay{"skip.rgb", 1626702471u, 3972315423u, true, true}
    };
    require(std::filesystem::create_directory(out), "end text output already exists");
    for (const auto& test : captures) {
        Host host(assets);
        GameSession game(host.services());
        game.initializeAssetState(false);
        game.resetLevel(0, false);
        game.uiActions().prepareNewGame(1);
        host.flow.setInteractiveEnabled(true);
        host.ui.setItalian(test.italian);
        resources::Record cutoff{};
        cutoff.score = 1;
        host.records.replaceRecords(std::vector<resources::Record>(7, cutoff));
        constexpr uint32_t start = UINT32_MAX - 100;
        host.milliseconds = start;
        game.startFrameClock({{81, 16, 2}, {}});
        game.setRandomSeed(test.before);
        bool running = true;
        game.onUiKey(ui::Key::Escape, running);
        require(game.view().randomSeed_ == test.after, "wrong ending pattern draw count");
        std::ofstream output(out / test.file, std::ios::binary);
        output.exceptions(std::ios::failbit | std::ios::badbit);
        const uint32_t steps = (test.skip ? 5u : 14u) + (test.italian ? 21u : 16u);
        for (uint32_t i = 0; i <= steps; ++i) {
            host.milliseconds = start + i * 81;
            const auto view = game.menuRenderView();
            require(view.page == ui::MenuPage::GameOver && view.endTextElapsed == (i +
                    (test.skip && i >= 5 ? 9u : 0u)) * 81, "Game Over line timing differs");
            writeMenuFrame(host, view, output);
            if (test.skip && i == 4) {
                ++host.milliseconds;
                game.onUiKey(ui::Key::Return, running);
                host.milliseconds = start + 405 - 1;
                require(game.menuRenderView().endTextElapsed == 404u, "mid-delay key changed the frame early");
            }
        }
        output.close();
        require(game.view().randomSeed_ == test.after, "redraw changed the ending RNG");
        game.onUiKey(ui::Key::Return, running);
        require(running && host.ui.snapshot().page == ui::MenuPage::Main &&
                !host.flow.endTextElapsed(host.milliseconds), "end-page acknowledgement failed");
    }
}

void checkRecordPrompt(const resources::AssetCatalog& assets, const std::filesystem::path& out) {
    using ui::Key;
    struct Capture {
        const char* name;
        uint32_t before;
        std::array<uint32_t, 2> after;
        uint16_t delay;
        bool skip;
    };
    constexpr std::array captures{
        Capture{"it", 1822206929u, {3207468329u, 4008960897u}, 82, false},
        Capture{"en", 1376245914u, {1669885650u, 264441354u}, 81, true}
    };
    require(std::filesystem::create_directory(out), "record prompt output already exists");
    for (const auto& test : captures) {
        const auto dir = out / test.name;
        require(std::filesystem::create_directory(dir), "prompt case already exists");
        const auto saved = dir / "records.dat";
        std::ofstream output(dir / "frames.rgb", std::ios::binary);
        output.exceptions(std::ios::failbit | std::ios::badbit);
        Host host(assets);
        GameSession game(host.services());
        game.initializeAssetState(false);
        game.resetLevel(0, false);
        game.uiActions().prepareNewGame(1);
        host.flow.setInteractiveEnabled(true);
        host.ui.setItalian(!test.skip);
        host.records.setPath(saved.string());
        host.records.replaceRecords(resources::loadRawRecords("tests/fixtures/record_entry_negative-cutoff-fixture.dat"));
        game.startFrameClock({{test.delay, 16, 2}, {}});
        bool running = true;
        host.milliseconds = UINT32_MAX - 4500;
        game.onUiKey(Key::Escape, running);
        host.milliseconds += 4000;
        // Seed only at the first 1854. Player 2 must inherit the RNG after Player 1.
        game.setRandomSeed(test.before);
        host.sound.setRequestAttemptCounting(true);
        const auto press = [&](Key key, uint64_t count, uint16_t cursor, uint8_t selector) {
            host.sound.clearRequestAttemptCount();
            game.onUiKey(key, running);
            require(running && host.sound.requestAttemptCount() == count, "record sound count differs");
            if (count) require(host.sound.requestCursor() == cursor && host.sound.requestSelector() == selector,
                               "record sound pair differs");
        };
        press(Key::Return, 1, 0x78, 11);
        for (size_t p = 0; p < test.after.size(); ++p) {
            const auto start = host.milliseconds;
            const bool skip = test.skip && p == 0;
            const uint32_t steps = skip ? 80u : 91u;
            for (uint32_t i = 0; i <= steps; ++i) {
                host.milliseconds = start + i * test.delay;
                const auto view = game.menuRenderView();
                const auto scheduled = i + (skip && i >= 5 ? 11u : 0u);
                require(view.page == ui::MenuPage::NameEntry && view.pendingPlayer == p + 1 &&
                        view.pendingName.empty() && view.endTextElapsed == scheduled * test.delay &&
                        host.flow.endTextTyping(host.milliseconds) == (i < steps), "record prompt timing differs");
                writeMenuFrame(host, view, output);
                if (skip && i == 4) {
                    ++host.milliseconds;
                    press(Key::X, 0, 0, 0);
                    host.milliseconds = start + 5u * test.delay - 1;
                    require(game.menuRenderView().endTextElapsed == 5u * test.delay - 1,
                            "record skip ended the active delay early");
                }
            }
            const auto edit = [&](Key key, std::string_view expected, uint8_t selector) {
                press(key, selector ? 1u : 0u, 0, selector);
                const auto view = game.menuRenderView();
                require(view.page == ui::MenuPage::NameEntry && view.pendingName == expected &&
                        !view.endTextElapsed, "record edit or key consumption differs");
                writeMenuFrame(host, view, output);
            };
            if (p == 0) {
                edit(Key::Escape, "", 0);
                edit(Key::One, "", 0);
                edit(Key::A, "a", 2);
                edit(Key::Space, "a ", 3);
                edit(Key::B, "a b", 4);
                edit(Key::Backspace, "a ", 0);
                edit(Key::C, "a c", 4);
            } else {
                edit(Key::Z, "z", 2);
            }
            require(game.view().randomSeed_ == test.after[p], "record pattern RNG differs");
            if (p == 0) {
                // Commit followed immediately by the second prompt request.
                press(Key::Return, 2, 0x78, 11);
                std::filesystem::copy_file(saved, dir / "first.dat");
            } else {
                press(Key::Return, 1, 8, 11);
            }
        }
        output.close();
        require(host.ui.snapshot().page == ui::MenuPage::Main && !host.records.hasPendingRecord(),
                "second commit did not finish record entry");
    }
}
}

int main(int argc, char** argv) {
    static_assert(!std::is_copy_constructible_v<GameSession>);
    static_assert(!std::is_move_constructible_v<GameSession>);
    static_assert(!std::is_copy_assignable_v<GameSession>);
    static_assert(!std::is_move_assignable_v<GameSession>);
    static_assert(!std::is_copy_constructible_v<diagnostics::GameplayReplay>);
    static_assert(!std::is_move_constructible_v<diagnostics::GameplayReplay>);
    static_assert(!std::is_convertible_v<GameSession*, detail::GameplayOperations*>);
    static_assert(!std::is_convertible_v<diagnostics::GameplayReplay*, detail::GameplayOperations*>);
    static_assert(std::is_const_v<std::remove_reference_t<decltype(GameplayView::monsters_)>>);
    static_assert(std::is_const_v<std::remove_reference_t<decltype(GameplayView::actorSlots_)>>);
    static_assert(std::is_const_v<std::remove_reference_t<decltype(GameplayView::mapPlaneMemory_)>>);
    hiddenStateEquality();
    const auto assets = resources::AssetCatalog::load(resources::AssetFormat::Original);
    if (argc == 3 && std::string_view(argv[1]) == "--end-text") {
        checkEndText(assets, argv[2]);
        return 0;
    }
    if (argc == 3 && std::string_view(argv[1]) == "--record-prompt") {
        checkRecordPrompt(assets, argv[2]);
        return 0;
    }
    require(argc == 1, "unexpected gameplay test arguments");
    compareSessionAndReplay(assets, 0, 1);
    compareSessionAndReplay(assets, 1, 2);
    compareSessionAndReplay(assets, 6, 1);
    checkFrameClock(assets);
    checkCalibratedSession(assets);
    checkEndAcknowledgement(assets, ui::EndReason::GameOver);
    checkEndAcknowledgement(assets, ui::EndReason::CompletedGame);
    std::cout << "gameplay_owned_fixture_api=ok complete_state_ticks=540 inactive_tails=1 rng=1 phase_order=1 live_fixture_copies=0\n";
}
