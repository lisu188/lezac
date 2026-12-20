#include "session_host.hpp"
#include "diagnostics/level1_trace.hpp"

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <stdexcept>
#include <string_view>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

namespace {
using namespace lezac;
using namespace lezac::gameplay;

void writeContext(const GameSession& game, const GameplayView& view) {
    std::clog << ' ' << view.logicTick_ << ' ' << view.randomSeed_ << ' ' << +view.level_.requiredBonus
              << ' ' << view.collected_ << ' ' << game.remainingObjectiveTiles()
              << ' ' << +view.level_.objectiveTile << ' ' << view.reentryGate_;
}

void writeSample(const GameSession& game, const test::Host& host, uint32_t makes, uint32_t breaks) {
    const auto view = game.view();
    if (view.legacyActorSeedsEnabled_) throw std::runtime_error("diagnostic actor seeds enabled");
    std::clog << "sample";
    writeContext(game, view);
    std::clog << ' ' << +view.noActivePlayerTicks_ << ' ' << view.actorSlots_.count()
              << ' ' << view.levelIndex_ + 1 << ' ' << makes << ' ' << breaks
              << ' ' << +game.originalPlayerState(1)
              << ' ' << +game.originalPlayerState(2) << ' ' << view.lives_ << ' ' << view.lives2_
              << ' ' << +host.presentation.hudEnergy()[0].cached << ' ' << +host.presentation.hudEnergy()[1].cached
              << ' ' << view.reentryFire1_ << ' ' << view.reentryFire2_;
    for (const auto* inventory : {&view.bombInventory_, &view.bombInventory2_})
        for (const int count : inventory->counts) std::clog << ' ' << count;
    std::clog << ' ' << static_cast<unsigned>(view.bombInventory_.selected) + 1
              << ' ' << static_cast<unsigned>(view.bombInventory2_.selected) + 1;
    const auto& records = view.actorSlots_.state();
    for (const auto byte : records.player1) std::clog << ' ' << +byte;
    for (const auto byte : records.visuals[0]) std::clog << ' ' << +byte;
    std::clog << '\n';
}

void replay(const diagnostics::level1::Route& route, std::ostream& rgb) {
    const auto assets = resources::AssetCatalog::load(resources::AssetFormat::Original);
    test::Host host(assets);
    GameSession game(host.services());
    // Interactive startup: no diagnostic preview and no fixture bridge.
    game.initializeAssetState(false);
    game.setRandomSeed(route.seed);
    game.startFrameClock({{81, 16, 2}, {}});
    game.startClockedSound();
    game.resetLevel(0, false);
    host.records.replaceRecords(assets.initialRecords());
    host.flow.setInteractiveEnabled(true);
    host.ui.setMenu(true);
    host.ui.beginMainMenu(host.milliseconds);
    bool running = true;
    host.milliseconds += 20000;
    game.onUiKey(ui::Key::One, running);
    host.milliseconds += 3000;
    game.onUiKey(ui::Key::Return, running);

    uint32_t makes = 0, breaks = 0;
    host.observe(game);
    const auto render = host.present;
    host.present = [&] {
        render();
        writeSample(game, host, makes, breaks);
        test::writeCanvasFrame(host, rgb);
    };
    // 30F6 occurs after this tick's presentation, before setting the death timer.
    host.death = [&](uint8_t marker) {
        std::clog << "death";
        writeContext(game, game.view());
        std::clog << ' ' << +marker << '\n';
    };

    const auto gameplayStart = host.milliseconds;
    auto next = route.events.begin();
    const auto step = std::chrono::microseconds{route.stepUs};
    for (uint32_t tick = 0; tick < route.ticks; ++tick) {
        while (next != route.events.end() && next->tick == tick) {
            if (next->key != "n") throw std::runtime_error("unexpected key in held-fire trace");
            if (next->action == "up") {
                game.setFireLatch(1, false);
                ++breaks;
            } else {
                game.onUiKey(ui::Key::N, running);
                ++makes;
            }
            ++next;
        }
        const auto elapsed = (tick + 1) * step;
        const auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(elapsed);
        host.milliseconds = gameplayStart + static_cast<uint32_t>(ms.count());
        host.subMillisecond = elapsed - ms;
        game.updateWithControls(FrameControls{.hasPhysicalDownBanks = true},
                                std::chrono::duration<float>{step}.count());
    }
    const auto copies = game.fixtureCopyCounts();
    if (!running || game.view().logicTick_ != route.ticks || copies.snapshots || copies.restores)
        throw std::runtime_error("incomplete or fixture-assisted session");
}
} // namespace

int main(int argc, char** argv) try {
    if (argc != 3 || std::string_view(argv[2]) != "--rgb-stdout")
        throw std::runtime_error("expected gameplay route and --rgb-stdout");
    const auto route = lezac::diagnostics::level1::readRoute(argv[1]);
    // The checker owns the exclusive file. Keep RGB bytes separate from the callback log.
#ifdef _WIN32
    if (_setmode(_fileno(stdout), _O_BINARY) == -1)
        throw std::runtime_error("cannot switch RGB output to binary mode");
#endif
    std::cout.exceptions(std::ios::failbit | std::ios::badbit);
    replay(route, std::cout);
    std::cout.flush();
    return 0;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
