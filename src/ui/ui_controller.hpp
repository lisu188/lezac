#pragma once

#include "ui/input.hpp"
#include "ui/models.hpp"
#include "ui/record_store.hpp"
#include <functional>

namespace lezac::ui {
// Actions are invoked synchronously and are never retained by the controller.
// Their order preserves the recovered reset, prompt, and score transitions.
struct UiActions {
    std::function<void()> clearScores;
    std::function<void(int)> prepareNewGame;
    std::function<void(int)> beginLevel;
    std::function<void()> resetAfterEndRun;
    std::function<void()> recordPromptSound;
    std::function<void()> recordCommitSound;
    std::function<void()> menuChoiceSound;
    std::function<void(int)> firePlayer;
    std::function<void(int)> adjustViewWidth;
    std::function<void()> abortRun;
    std::function<void()> prepareRecordsPage;
    std::function<void()> prepareNameEntryPage;
    std::function<bool()> canAdjustViewWidth;
    std::function<void(uint8_t)> recordCharacterSound{};
    std::function<void(MenuPage, InformationScreen)> prepareInformation{};
    std::function<uint32_t()> menuClock{};
};

class UiController {
public:
    const UiState& snapshot() const { return state_; }
    void restoreSnapshot(UiState state) { state_ = state; }
    void setMenu(bool value) { state_.menu = value; }
    void setPage(MenuPage value) { state_.page = value; state_.information.reset(); }
    void setPaused(bool value) { state_.paused = value; }
    void setShowBackground(bool value) { state_.showBackground = value; }
    void setItalian(bool value) { state_.italian = value; }
    void beginMainMenu(uint32_t now) {
        setPage(MenuPage::Main);
        state_.mainMenu = {true, now, kMainMenuFadeDurationMs, false};
    }
    void setTypingDelay(TypingDelay delay) { state_.calibratedDelay = delay; }
    TypingDelay levelTypingDelay() const {
        return state_.calibratedDelay.value_or(TypingDelay{kLevelIntroCharacterDelayMs});
    }
    MainMenuProgress mainMenuProgress(uint32_t now) const {
        return ui::mainMenuProgress(state_.mainMenu, now, state_.italian,
                                    state_.calibratedDelay.value_or(TypingDelay{kMainMenuCharacterDelayMs}));
    }
    void onKey(Key key, bool& running, int levelIndex, int playerCount,
               RecordStore& records, const UiActions& actions, uint32_t now = 0);
    bool shouldAcceptRepeatedNameEntryKey(Key key) const;
    static char recordCharForKey(Key key);
    static bool isPlayer1FireKey(Key key);
    static bool isPlayer2FireKey(Key key);
    static MenuPage endMenuPage(EndReason reason);
    void handleNameEntryKey(Key key, RecordStore& records, const UiActions& actions);
    void beginEndRun(EndReason reason, int levelIndex, int playerCount,
                     uint32_t score, uint32_t score2, RecordStore& records,
                     const UiActions& actions);
    void finalizePendingRecord(RecordStore& records, const UiActions& actions);
    void cancelPendingRecord(RecordStore& records, const UiActions& actions);
    bool startNextPendingRecord(RecordStore& records, const UiActions& actions);
private:
    void finishEndRun(const UiActions& actions);
    void enterRecordsPage(const UiActions& actions);
    void showInformation(MenuPage page, InformationScreen screen, const UiActions& actions);
    UiState state_;
};
}
