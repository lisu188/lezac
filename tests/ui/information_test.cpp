#include "diagnostics/level1_trace.hpp"
#include "ui/level_flow.hpp"
#include "ui/ui_controller.hpp"

#include <cstddef>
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

void checkLayout(MenuPage page, bool italian, InformationScreen screen, std::size_t count,
                 uint32_t steps, std::string_view digest) {
    constexpr TypingDelay delay{76};
    const auto lines = LevelFlow::informationLines(page, italian, screen, delay);
    require(lines.size() == count, "incorrect page break");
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

void checkAccess(int prompts, Key direct = Key::I) {
    const auto expected = direct == Key::Z ? MenuPage::Instructions : MenuPage::Info;
    UiController ui;
    UiActions actions;
    RecordStore records;
    records.setPath("");
    records.replaceRecords(std::vector<lezac::resources::Record>(7, lezac::resources::makeRecord(100, 1, "old")));
    int clears = 0, choices = 0, levels = 0;
    std::vector<InformationScreen> pages;
    actions.prepareInformation = [&](MenuPage page, InformationScreen screen) {
        require(page == expected && ui.snapshot().page == page, "wrong text bank selected");
        pages.push_back(screen);
    };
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
        press(direct);
        require(choices == 1, "typed menu choice did not request the menu sound");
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
    require(pages == std::vector{InformationScreen::First} && ui.snapshot().page == expected &&
            !records.hasPendingRecord() && clears == 0, "first screen missing or score cleared");
    press(Key::Escape);
    require(running && pages == std::vector{InformationScreen::First, InformationScreen::Second} &&
            ui.snapshot().information == InformationScreen::Second && ui.snapshot().page == expected,
            "page-break ReadKey was bypassed or changed the bank");
    press(Key::One);
    require(running && !ui.snapshot().information && ui.snapshot().page == MenuPage::Main &&
            !ui.mainMenuProgress(100).waitingForKey && levels == 0 && clears == 0, "title fade missing");
    press(Key::One, 20000);
    require(!ui.snapshot().menu && levels == 1 && clears == 1, "fresh choice did not start a clean game");
}
}

int main() {
    try {
        using enum lezac::ui::InformationScreen;
        using enum lezac::ui::MenuPage;
        // FNV-1a of the displayed bytes with a NUL after each line, from the DOS records.
        checkLayout(Info, true, First, 15, 356, "a43367ed8a8bf007");
        checkLayout(Info, true, Second, 11, 324, "7652002c6cdd8015");
        checkLayout(Info, false, First, 15, 348, "4474ff3b5e961217");
        checkLayout(Info, false, Second, 11, 276, "8ded5c8d880f9d58");
        checkLayout(Instructions, true, First, 18, 498, "4d8ff77f31d24aae");
        checkLayout(Instructions, true, Second, 17, 566, "64591a96b34af52f");
        checkLayout(Instructions, false, First, 18, 485, "d302eb3dc078ae48");
        checkLayout(Instructions, false, Second, 16, 507, "8988de152e1f169e");
        for (int prompts : {-1, 0, 1, 2}) checkAccess(prompts);
        checkAccess(-1, lezac::ui::Key::Z);
        std::cout << "information_pages=ok languages=2 screens=8 paths=5\n";
    } catch (const std::exception& error) {
        std::cerr << "information pages: " << error.what() << '\n';
        return 1;
    }
}
