#include "ui/ui_controller.hpp"

namespace lezac::ui {
char UiController::recordCharForKey(Key key) {
    if (key >= Key::A && key <= Key::Z) return static_cast<char>('a' + static_cast<int>(key) - static_cast<int>(Key::A));
    if (key == Key::Space) return ' ';
    return '\0';
}
bool UiController::shouldAcceptRepeatedNameEntryKey(Key key) const {
    if (!state_.menu || state_.page != MenuPage::NameEntry) return false;
    return key == Key::Backspace || recordCharForKey(key) != '\0';
}
bool UiController::isPlayer1FireKey(Key key) {
    return key == Key::N || key == Key::Space || key == Key::RightControl;
}
bool UiController::isPlayer2FireKey(Key key) { return key == Key::Keypad0 || key == Key::Insert; }
MenuPage UiController::endMenuPage(EndReason reason) {
    return reason == EndReason::CompletedGame ? MenuPage::CompletedGame : MenuPage::GameOver;
}

bool UiController::startNextPendingRecord(RecordStore& records, const UiActions& actions) {
    if (!records.startNextPendingRecord()) return false;
    state_.page = MenuPage::NameEntry;
    if (actions.prepareNameEntryPage) actions.prepareNameEntryPage();
    actions.recordPromptSound();
    return true;
}
void UiController::enterRecordsPage(const UiActions& actions) {
    // R also reaches this action from the port's Info and Instructions pages.
    actions.menuChoiceSound();
    state_.page = MenuPage::Records;
    if (actions.prepareRecordsPage) actions.prepareRecordsPage();
}
void UiController::finalizePendingRecord(RecordStore& records, const UiActions& actions) {
    const auto result = records.finalizePendingRecord();
    if (result == RecordStore::CommitResult::NoPending) { finishEndRun(actions); return; }
    if (result == RecordStore::CommitResult::SaveFailed) { state_.page = MenuPage::NameEntry; return; }
    if (startNextPendingRecord(records, actions)) return;
    finishEndRun(actions);
}
void UiController::cancelPendingRecord(RecordStore& records, const UiActions& actions) {
    records.clearPendingRecord();
    if (startNextPendingRecord(records, actions)) return;
    finishEndRun(actions);
}
void UiController::showInformation(MenuPage page, InformationScreen screen, const UiActions& actions) {
    state_.page = page;
    state_.information = screen;
    actions.prepareInformation(page, screen);
}
void UiController::finishEndRun(const UiActions& actions) {
    // 1BC4 sets DS:208C. After any record prompts, 2393 selects the same
    // information pages as I. A new game, not this return, clears both scores.
    if (state_.lastEndReason == EndReason::CompletedGame && actions.prepareInformation) {
        showInformation(MenuPage::Info, InformationScreen::First, actions);
        return;
    }
    actions.clearScores();
    // After 1D42 the caller jumps through 77C2 to the 23A8 title fade.
    // Controller-only fixtures have no presentation clock and stay settled.
    if (actions.menuClock) {
        beginMainMenu(actions.menuClock());
        return;
    }
    state_.page = MenuPage::Main;
    state_.mainMenu = {true, state_.mainMenu.startedAt, 0, true};
}
void UiController::handleNameEntryKey(Key key, RecordStore& records, const UiActions& actions) {
    if (key == Key::Return || key == Key::KeypadEnter) {
        actions.recordCommitSound();
        finalizePendingRecord(records, actions);
        return;
    }
    if (key == Key::Backspace) { records.eraseNameCharacter(); return; }
    // 19F4..1A05 requests cursor zero with the advanced one-based position.
    if (records.appendNameCharacter(recordCharForKey(key)) && actions.recordCharacterSound)
        actions.recordCharacterSound(static_cast<uint8_t>(records.pending().name.size() + 1));
}
void UiController::beginEndRun(EndReason reason, int levelIndex, int playerCount,
                              uint32_t score, uint32_t score2, RecordStore& records,
                              const UiActions& actions) {
    records.beginEndRun(reason, levelIndex, playerCount, score, score2);
    state_.menu = true;
    state_.lastEndReason = reason;
    setPage(endMenuPage(reason));
    actions.resetAfterEndRun();
}
void UiController::onKey(Key key, bool& running, int levelIndex, int playerCount,
                         RecordStore& records, const UiActions& actions, uint32_t now) {
    const bool wasMenu = state_.menu;
    const MenuPage wasPage = state_.page;
    const bool wasItalian = state_.italian;
    if (state_.menu && state_.information) {
        // 22CD reads a character even for Escape at the page break.
        if (*state_.information == InformationScreen::First)
            showInformation(state_.page, InformationScreen::Second, actions);
        else
            beginMainMenu(now);
        return;
    }
    if (state_.menu && state_.page == MenuPage::Main && !mainMenuProgress(now).waitingForKey) {
        const uint32_t elapsed = now - state_.mainMenu.startedAt;
        if (elapsed < state_.mainMenu.fadeEnd) {
            // The title fade first consumes a queued key after palette step 2.
            if (state_.mainMenu.fadeEnd == kMainMenuFadeDurationMs)
                state_.mainMenu.fadeEnd = (elapsed < 3 * kMainMenuFadeStepMs ? 3 * kMainMenuFadeStepMs : elapsed) +
                                         kMainMenuFadeStepMs;
        } else {
            state_.mainMenu.textSkipped = true;
        }
        return;
    }
    if (state_.menu && state_.page == MenuPage::Main) {
        // 1000:23d5 dispatches only these characters after draining queued keys.
        switch (key) {
            case Key::One: case Key::Two: case Key::I: case Key::Z:
            case Key::L:
                // 1000:23e5..2456 call 2079 before the selected action.
                actions.menuChoiceSound();
                break;
            case Key::R: case Key::Escape: break;
            default: return;
        }
    }
    if (state_.menu) {
        if (state_.page == MenuPage::NameEntry) {
            handleNameEntryKey(key, records, actions);
        } else if (state_.page == MenuPage::Records) {
            // Settled controller fixtures omit the interactive title animation.
            state_.page = MenuPage::Main;
            state_.mainMenu = {true, now, 0, true};
            return;
        } else if (state_.page == MenuPage::GameOver || state_.page == MenuPage::CompletedGame) {
            if (!startNextPendingRecord(records, actions)) finishEndRun(actions);
        } else if (key == Key::Escape) {
            if (state_.page == MenuPage::Main) running = false;
            else state_.page = MenuPage::Main;
        } else if (key == Key::Return || key == Key::One || key == Key::Two) {
            actions.prepareNewGame(key == Key::Two ? 2 : 1);
            actions.clearScores(); records.clearQueue(); records.clearPendingRecord();
            actions.beginLevel(0);
            state_.menu = false; state_.page = MenuPage::Main;
        } else if (key == Key::I || key == Key::Z) {
            const auto page = key == Key::I ? MenuPage::Info : MenuPage::Instructions;
            if (actions.prepareInformation) showInformation(page, InformationScreen::First, actions);
            else setPage(page);
        } else if (key == Key::R) enterRecordsPage(actions);
        else if (key == Key::S) state_.showBackground = !state_.showBackground;
        else if (key == Key::L) state_.italian = !state_.italian;
    } else if (key == Key::P) state_.paused = !state_.paused;
    else if (key == Key::Escape) { state_.paused = false; actions.abortRun(); }
    else if (key == Key::F5) { state_.paused = false; actions.beginLevel(levelIndex); }
    else if (key == Key::PageUp) { state_.paused = false; actions.beginLevel(levelIndex + 1); }
    else if (key == Key::PageDown) { state_.paused = false; actions.beginLevel(levelIndex - 1); }
    else if (state_.paused) return;
    else if (isPlayer1FireKey(key)) actions.firePlayer(1);
    else if (playerCount > 1 && isPlayer2FireKey(key)) actions.firePlayer(2);
    else if (key == Key::S) state_.showBackground = !state_.showBackground;
    else if ((key == Key::E || key == Key::R) &&
             (actions.canAdjustViewWidth ? actions.canAdjustViewWidth() : playerCount == 1))
        actions.adjustViewWidth(key == Key::E ? -8 : 8);
    if (state_.menu && state_.page == MenuPage::Main &&
        (wasPage == MenuPage::NameEntry || wasPage == MenuPage::GameOver || wasPage == MenuPage::CompletedGame)) {
        return;
    }
    if (state_.mainMenu.active && state_.menu && state_.page == MenuPage::Main &&
        (!wasMenu || wasPage != MenuPage::Main || wasItalian != state_.italian)) {
        beginMainMenu(now);
    }
}
}
