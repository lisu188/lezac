#include "diagnostics/level1_trace.hpp"
#include "ui/level_flow.hpp"
#include "ui/ui_controller.hpp"

#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace {
using namespace lezac::ui;

void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

void checkLayout(bool italian, InformationScreen screen, uint32_t steps, std::string_view digest) {
    constexpr TypingDelay delay{76};
    const auto lines = LevelFlow::informationLines(italian, screen, delay);
    require(lines.size() == (screen == InformationScreen::First ? 15u : 11u), "incorrect page break");
    std::vector<uint8_t> bytes;
    int y = 20;
    uint32_t duration = 0;
    for (const auto& line : lines) {
        require(line.y == y && line.cell == 9 && line.glyphColor == 10 && line.shadowColor == 6 &&
                line.smallFont && line.delay == delay && line.player == -1, "incorrect information layout");
        bytes.insert(bytes.end(), line.text.begin(), line.text.end());
        bytes.push_back(0);
        y += 10;
        duration += line.durationMs();
    }
    require(duration == steps * delay.ms() && lezac::diagnostics::level1::fingerprint(bytes) == digest,
            "original text or typing extent differs");
    LevelFlow flow;
    constexpr uint32_t start = UINT32_MAX - 10;
    flow.beginEndText(start, lines);
    require(flow.endTextTyping(start + duration - 1) && !flow.endTextTyping(start + duration),
            "page wait did not respect the last delay");
    require(flow.skipEndLine(start + 8) && flow.endTextElapsed(start + 75) == 75 &&
            flow.endTextElapsed(start + 76) == lines.front().durationMs(),
            "a key did not skip just the first line");
}

void checkAccess(int prompts) {
    UiController ui;
    UiActions actions;
    RecordStore records;
    records.setPath("");
    records.replaceRecords(std::vector<lezac::resources::Record>(7, lezac::resources::makeRecord(100, 1, "old")));
    int clears = 0, choices = 0, levels = 0;
    std::vector<InformationScreen> pages;
    actions.prepareInformation = [&](InformationScreen screen) { pages.push_back(screen); };
    actions.resetAfterEndRun = [] {};
    actions.recordPromptSound = [] {};
    actions.recordCommitSound = [] {};
    actions.clearScores = [&] { ++clears; };
    actions.menuChoiceSound = [&] { ++choices; };
    actions.prepareNewGame = [](int players) { require(players == 1, "unexpected player count"); };
    actions.beginLevel = [&](int level) { require(level == 0, "unexpected restart level"); ++levels; };
    bool running = true;
    const auto press = [&](Key key, uint32_t now = 100) {
        ui.onKey(key, running, 6, 2, records, actions, now);
    };
    if (prompts < 0) {
        press(Key::I);
        require(choices == 1, "I did not request the menu sound");
    } else {
        ui.beginEndRun(EndReason::CompletedGame, 6, 2, prompts > 0 ? 300 : 99, prompts > 1 ? 200 : 0,
                       records, actions);
        press(Key::Return);
        for (int i = 0; i < prompts; ++i) {
            require(pages.empty() && records.hasPendingRecord() && records.pending().player == i + 1,
                    "information interrupted a record entry");
            press(Key::A);
            press(Key::Return);
            require(ui.snapshot().page == MenuPage::NameEntry && records.pending().name == "a" &&
                    pages.empty(), "failed save advanced to the information page");
            ui.cancelPendingRecord(records, actions);
        }
        require(choices == 0, "automatic information requested a menu choice sound");
    }
    require(pages == std::vector{InformationScreen::First} && ui.snapshot().page == MenuPage::Info &&
            !records.hasPendingRecord() && clears == 0, "first screen missing or score cleared");
    press(Key::Escape);
    require(running && pages == std::vector{InformationScreen::First, InformationScreen::Second} &&
            ui.snapshot().information == InformationScreen::Second, "page-break ReadKey was bypassed");
    press(Key::One);
    require(running && !ui.snapshot().information && ui.snapshot().page == MenuPage::Main &&
            !ui.mainMenuProgress(100).waitingForKey && levels == 0 && clears == 0, "title fade missing");
    press(Key::One, 20000);
    require(!ui.snapshot().menu && levels == 1 && clears == 1, "fresh choice did not start a clean game");
}
}

int main() {
    try {
        using lezac::ui::InformationScreen;
        // FNV-1a of the displayed bytes with a NUL after each line, from the DOS records.
        checkLayout(true, InformationScreen::First, 356, "a43367ed8a8bf007");
        checkLayout(true, InformationScreen::Second, 324, "7652002c6cdd8015");
        checkLayout(false, InformationScreen::First, 348, "4474ff3b5e961217");
        checkLayout(false, InformationScreen::Second, 276, "8ded5c8d880f9d58");
        for (int prompts : {-1, 0, 1, 2}) checkAccess(prompts);
        std::cout << "information_pages=ok languages=2 screens=4 paths=4\n";
    } catch (const std::exception& error) {
        std::cerr << "information pages: " << error.what() << '\n';
        return 1;
    }
}
