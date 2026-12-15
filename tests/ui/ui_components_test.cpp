#include "ui/ui_controller.hpp"
#include "ui/level_flow.hpp"

#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
void require(bool value, const char* message) {
    if (!value) throw std::runtime_error(message);
}
}

int main() {
    using namespace lezac::ui;
    try {
        UiController ui;
        RecordStore records;
        std::vector<std::string> events;
        UiActions actions;
        actions.clearScores = [&] { events.push_back("clear"); };
        actions.prepareNewGame = [&](int players) { events.push_back("prepare" + std::to_string(players)); };
        actions.beginLevel = [&](int index) {
            require(ui.snapshot().menu, "new-game callback must precede leaving menu");
            events.push_back("level" + std::to_string(index));
        };
        actions.resetAfterEndRun = [&] {
            require(ui.snapshot().menu && ui.snapshot().lastEndReason == EndReason::GameOver,
                    "end-run callback must observe the new menu state");
            events.push_back("reset");
        };
        actions.recordPromptSound = [&] { events.push_back("prompt"); };
        actions.recordCommitSound = [&] { events.push_back("commit"); };
        actions.menuChoiceSound = [&] { events.push_back("choice"); };
        actions.firePlayer = [&](int player) { events.push_back("fire" + std::to_string(player)); };
        actions.adjustViewWidth = [&](int delta) { events.push_back("width" + std::to_string(delta)); };
        bool running = true;
        ui.onKey(Key::Two, running, 4, 1, records, actions);
        require(events == std::vector<std::string>({"choice", "prepare2", "clear", "level0"}),
                "new-game callback order changed");
        require(!ui.snapshot().menu, "new game must leave menu");
        ui.onKey(Key::P, running, 0, 2, records, actions);
        ui.onKey(Key::Space, running, 0, 2, records, actions);
        require(events.size() == 4, "pause leaked a fire key");
        ui.onKey(Key::P, running, 0, 2, records, actions);
        ui.onKey(Key::Insert, running, 0, 2, records, actions);
        require(events.back() == "fire2", "player-two fire mapping changed");
        UiController widthUi;
        widthUi.setMenu(false);
        const size_t beforeWidth = events.size();
        widthUi.onKey(Key::E, running, 0, 1, records, actions);
        widthUi.onKey(Key::R, running, 0, 1, records, actions);
        require(events.size() == beforeWidth + 2 && events[beforeWidth] == "width-8" && events.back() == "width8",
                "original E/R direction or tile step changed");
        widthUi.onKey(Key::E, running, 0, 2, records, actions);
        widthUi.onKey(Key::R, running, 0, 2, records, actions);
        widthUi.onKey(Key::P, running, 0, 1, records, actions);
        widthUi.onKey(Key::E, running, 0, 1, records, actions);
        widthUi.onKey(Key::R, running, 0, 1, records, actions);
        require(events.size() == beforeWidth + 2, "width control escaped two-player or pause gating");
        widthUi.onKey(Key::P, running, 0, 2, records, actions);
        actions.canAdjustViewWidth = [] { return true; };
        widthUi.onKey(Key::E, running, 0, 2, records, actions);
        widthUi.onKey(Key::R, running, 0, 2, records, actions);
        require(events.size() == beforeWidth + 4 && events.back() == "width8",
                "configured two-player mode blocked its remaining player's width controls");
        widthUi.onKey(Key::Insert, running, 0, 2, records, actions);
        require(events.back() == "fire2", "survivor width capability stole player-two fire ownership");
        actions.canAdjustViewWidth = [] { return false; };
        widthUi.onKey(Key::E, running, 0, 1, records, actions);
        require(events.size() == beforeWidth + 5, "disabled original width capability was ignored");
        ui.beginEndRun(EndReason::GameOver, 2, 2, 100, 200, records, actions);
        require(ui.snapshot().page == MenuPage::GameOver && !records.hasPendingRecord() && events.back() == "reset",
                "name entry bypassed the end-screen acknowledgement");
        ui.onKey(Key::One, running, 2, 2, records, actions);
        require(events[events.size() - 2] == "reset" && events.back() == "prompt",
                "record prompt preceded reset");
        require(records.pending().player == 1 && records.pending().level == 3,
                "pending record order or level changed");
        require(ui.shouldAcceptRepeatedNameEntryKey(Key::A) &&
                ui.shouldAcceptRepeatedNameEntryKey(Key::Backspace) &&
                !ui.shouldAcceptRepeatedNameEntryKey(Key::Return) &&
                !ui.shouldAcceptRepeatedNameEntryKey(Key::Escape), "repeat policy changed");
        for (int i = 0; i < 10; ++i) ui.handleNameEntryKey(Key::A, records, actions);
        require(records.pending().name == "aaaaaaaa", "name entry cap changed");
        ui.handleNameEntryKey(Key::Backspace, records, actions);
        ui.handleNameEntryKey(Key::Space, records, actions);
        require(records.pending().name == "aaaaaaa ", "name editing changed");
        ui.cancelPendingRecord(records, actions);
        require(records.pending().player == 2 && records.pending().name.empty(),
                "cancellation did not advance to the next player");

        std::vector<lezac::resources::Record> rows(8);
        rows[0].encodedName = "a:secret";
        rows[0].nameLength = 2;
        rows[0].score = 0x80000000u;
        rows[1].nameLength = 0;
        rows[1].score = 0xffffffffu;
        const auto recordLines = LevelFlow::recordsPageLines(rows, TypingDelay{76});
        require(recordLines.size() == 8 && recordLines.front().text == "PUNTEGGI MIGLIORI" &&
                recordLines.front().y == 10 && recordLines.front().durationMs() == 22 * 76 &&
                recordLines[1].text == "a.    -2147483648" && recordLines[1].y == 72 &&
                recordLines[1].durationMs() == 22 * 76 && recordLines[2].text == "    -1" &&
                recordLines[2].durationMs() == 11 * 76 && recordLines.back().y == 138,
                "records must type only the declared name, four spaces and signed score for seven rows");

        LevelFlow flow;
        std::vector<std::pair<int, int>> randomCalls;
        const auto pattern = LevelFlow::makeLevelIntroPattern([&](int low, int high) {
            randomCalls.emplace_back(low, high); return low;
        });
        require(randomCalls == std::vector<std::pair<int, int>>({
            {1, 80}, {1, 80}, {0, 19}, {0, 19}, {0, 19}, {0, 29}, {0, 29}, {0, 29}}),
            "intro shared RNG draw order changed");
        for (const bool italian : {true, false}) {
            const uint32_t start = UINT32_MAX - 40;
            flow.beginIntro(0, pattern, start, italian);
            const auto& intro = flow.intro();
            const uint32_t steps = italian ? 31 : 25;
            require(intro.caption.text == (italian ? "PREPARATI PER IL LIVELLO 1" : "NOW ENTERING LEVEL 1"),
                    "caption did not follow the selected language");
            for (uint32_t i = 0; i < steps; ++i) {
                const uint32_t now = start + i * 81;
                require(intro.typingSteps(now) == i + 1 && intro.typingSteps(now + 80) == i + 1 &&
                        !flow.introWaitingForKey(now + 80), "intro trail or rollover boundary changed");
            }
            require(flow.introWaitingForKey(start + steps * 81), "intro final delay boundary changed");
            flow.beginIntro(0, pattern, start, italian);
            flow.skipIntroTyping(start + 8);
            flow.skipIntroTyping(start + 9);
            require(intro.active && !flow.introWaitingForKey(start + 9) &&
                    !flow.introWaitingForKey(start + 80) && intro.typingSteps(start + 80) == 1,
                    "second key acknowledged a pending skip");
            require(flow.introWaitingForKey(start + 81) && intro.typingSteps(start + 81) == steps,
                    "intro skip did not settle the caption and retain the blocking wait");
            flow.beginIntro(0, pattern, start, italian, TypingDelay{76});
            flow.skipIntroTyping(start + 2 * 76 + 65);
            require(intro.typingSteps(start + 3 * 76 - 1) == 3 && intro.typingSteps(start + 3 * 76) == steps &&
                    !flow.introWaitingForKey(start + 3 * 76 - 1) && flow.introWaitingForKey(start + 3 * 76),
                    "intro skip ignored the calibrated delay");
            for (const uint32_t offset : {0u, 404u, 405u, 406u}) {
                flow.beginIntro(0, pattern, start, italian);
                flow.skipIntroTyping(start + offset);
                const uint32_t settle = offset == 0 ? 81 : (offset <= 405 ? 405 : 486);
                require(intro.typingSteps(start + settle - 1) == settle / 81 &&
                        intro.typingSteps(start + settle) == steps &&
                        !flow.introWaitingForKey(start + settle - 1) && flow.introWaitingForKey(start + settle),
                        "skip did not land on the first eligible poll");
            }
        }
        flow.beginIntro(1, pattern, 100, true);
        require(!flow.intro().typingSkipped && !flow.introWaitingForKey(100), "intro skip leaked to next level");
        flow.beginOutro(0, 10, {{true, true}}, {{{{0, 2, 0, 0}}, {{0, 3, 0, 0}}}}, {{0, 0}}, {});
        const auto schedule = flow.levelOutroSchedule(true);
        events.clear();
        std::array<uint32_t, 2> scores{};
        auto award = [&](size_t player, uint32_t amount) {
            scores[player] += amount; events.push_back("score" + std::to_string(player));
        };
        flow.updateOutro(schedule.back().end, true, [] {}, award,
                         [&](size_t player) { events.push_back("reel" + std::to_string(player)); },
                         [&](size_t) { events.push_back("rng"); });
        std::vector<std::string> expected;
        for (size_t player = 0; player < 2; ++player) {
            expected.push_back("score" + std::to_string(player));
            for (uint32_t step = 0; step < flow.outro().reelSteps[player]; ++step) {
                expected.push_back("reel" + std::to_string(player));
                expected.push_back("rng");
            }
        }
        require(scores == std::array<uint32_t, 2>{{300, 400}} && events == expected,
                "outro award/RNG callback sequence changed");
        flow.finishOutro(award);
        require(events == expected && !flow.outro().active, "outro awarded twice");
        std::cout << "ui_components=ok input=1 records=1 timing=1 callback_order=1 rng_order=1\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
