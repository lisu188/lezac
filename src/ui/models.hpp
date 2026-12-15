#pragma once

#include "resources/types.hpp"
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>

namespace lezac::ui {
using resources::Rgb;

inline constexpr int kNameEntryLabelX = 124;
inline constexpr int kNameEntrySlotY = 60;
inline constexpr int kNameEntrySlotCount = 8;
inline constexpr int kNameEntrySlotAdvance = 9;
inline constexpr int kNameEntryCursorBoxW = 8;
inline constexpr int kNameEntryCursorBoxH = 10;
inline constexpr uint32_t kNameEntryCursorBackground = 0xff555555u;
inline constexpr uint32_t kNameEntryCursorForeground = 0xff000000u;
inline constexpr uint32_t kLevelIntroCharacterDelayMs = 81;
inline constexpr size_t kTypingColorSpan = 5;
inline constexpr int kLevelIntroCellAdvance = 11;
inline constexpr int kLevelIntroTextY = 94;
inline constexpr uint8_t kLevelIntroPaletteFirst = 176;
inline constexpr size_t kLevelIntroPaletteCount = 7;
inline constexpr uint32_t kMainMenuFadeStepMs = 22;
inline constexpr uint32_t kMainMenuFadeDurationMs = 64 * kMainMenuFadeStepMs;
// Fixed menu fixture. Interactive sessions use the calibrated DS:78CE.
inline constexpr uint32_t kMainMenuCharacterDelayMs = 80;
inline constexpr int kMainMenuCellAdvance = 9;
inline constexpr int kMainMenuTextY = 77;
inline constexpr int kMainMenuLinePitch = 10;
inline constexpr size_t kMainMenuTrailSteps = 5;

inline const std::array<std::string_view, 7>& mainMenuLines(bool italian) {
    static constexpr std::array<std::string_view, 7> italianLines{{
        "PREMI 1 PER UN GIOCATORE.", "PREMI 2 PER DUE GIOCATORI.",
        "I: INFORMAZIONI.", "Z: ISTRUZIONI.", "R: VEDI RECORDS.",
        "L: ENGLISH.", "ESC PER USCIRE."}};
    static constexpr std::array<std::string_view, 7> englishLines{{
        "PRESS 1 FOR ONE PLAYER GAME.", "PRESS 2 FOR TWO PLAYERS GAME.",
        "I: INFOS.", "Z: INSTRUCTIONS.", "R: SHOW RECORDS.",
        "L: ITALIANO.", "ESC EXITS."}};
    return italian ? italianLines : englishLines;
}

inline size_t mainMenuStepCount(bool italian) {
    size_t count = 0;
    for (const auto line : mainMenuLines(italian)) count += line.size() + kMainMenuTrailSteps;
    return count;
}

// The DOS typing routine always receives a positive word. Keep the
// existing fixed captures as defaults for isolated presentation fixtures.
class TypingDelay {
public:
    explicit constexpr TypingDelay(uint16_t milliseconds) : value_(milliseconds) {
        if (!value_) throw std::invalid_argument("Zero character delay");
    }
    constexpr uint32_t ms() const { return value_; }
    constexpr size_t stepsAt(uint32_t elapsed, size_t count) const {
        return std::min(count, static_cast<size_t>(elapsed / value_) + 1);
    }
    constexpr bool operator==(const TypingDelay&) const = default;
private:
    uint16_t value_;
};

struct MainMenuState {
    bool active = false;
    uint32_t startedAt = 0;
    uint32_t fadeEnd = kMainMenuFadeDurationMs;
    bool textSkipped = false;
};

struct MainMenuProgress {
    uint8_t fade = 63;
    size_t steps = 0;
    bool waitingForKey = true;
};

inline MainMenuProgress mainMenuProgress(const MainMenuState& state, uint32_t now, bool italian,
                                         TypingDelay delay = TypingDelay{kMainMenuCharacterDelayMs}) {
    const size_t count = mainMenuStepCount(italian);
    if (!state.active) return {63, count, true};
    const uint32_t elapsed = now - state.startedAt;
    if (elapsed < state.fadeEnd) {
        if (state.fadeEnd != kMainMenuFadeDurationMs && elapsed >= state.fadeEnd - kMainMenuFadeStepMs)
            return {63, 0, false};
        const auto fade = static_cast<uint8_t>(elapsed / kMainMenuFadeStepMs);
        return {static_cast<uint8_t>(fade > 63 ? 63 : fade), 0, false};
    }
    if (state.textSkipped) return {63, count, true};
    const uint32_t textElapsed = elapsed - state.fadeEnd;
    return {63, delay.stepsAt(textElapsed, count), textElapsed >= count * delay.ms()};
}

struct LevelIntroPattern {
    int horizontalStep = 1;
    int verticalStep = 1;
    std::array<Rgb, kLevelIntroPaletteCount> colors{};
};

enum class MenuPage {
    Main,
    Info,
    Instructions,
    Records,
    NameEntry,
    GameOver,
    CompletedGame,
};

enum class InformationScreen { First, Second };

// FONTS.SPR slots 62..67 are contiguous in the DOS text encoding.
constexpr char displayPunctuation(char ch) {
    constexpr std::string_view punctuation = ".:;,!'";
    return ch >= ':' && ch <= '?' ? punctuation[static_cast<size_t>(ch - ':')] : ch;
}

enum class EndReason {
    GameOver,
    CompletedGame,
};

struct TypingLine {
    std::string text;
    int cell;
    uint8_t glyphColor;
    uint8_t shadowColor;
    int y;
    int player;  // -1 for shared lines; 0/1 for the per-player lines
    bool smallFont = false;
    TypingDelay delay{kLevelIntroCharacterDelayMs};

    // 1000:146A pads both ends of the string, then sweeps a five-cell window.
    size_t stepCount() const { return text.size() + kTypingColorSpan; }
    uint32_t durationMs() const { return static_cast<uint32_t>(stepCount()) * delay.ms(); }
    size_t stepsAt(uint32_t elapsedMs) const { return delay.stepsAt(elapsedMs, stepCount()); }
};

struct OutroSegment {
    uint32_t start;
    uint32_t end;
    int line;    // index into levelOutroLines(), -1 for pauses/count-ups
    int player;  // count-up player index, -1 otherwise
    bool typing;
};

inline TypingLine levelIntroCaption(int levelIndex, bool italian) {
    // 1000:2C49 selects the Pascal string at DS:088A + language * 0D00.
    return {(italian ? "PREPARATI PER IL LIVELLO " : "NOW ENTERING LEVEL ") +
                std::to_string(levelIndex + 1),
            kLevelIntroCellAdvance, 31, 1, kLevelIntroTextY, -1, true};
}

struct LevelIntroState {
    bool active = false;
    uint32_t startedAt = 0;
    int levelIndex = 0;
    LevelIntroPattern pattern;
    bool typingSkipped = false;
    TypingLine caption{};
    uint32_t settleAfter = 0;

    bool waitingForKey(uint32_t now) const {
        return active && now - startedAt >= (typingSkipped ? settleAfter : caption.durationMs());
    }

    size_t typingSteps(uint32_t now) const {
        if (!active) return 0;
        return waitingForKey(now) ? caption.stepCount() : caption.stepsAt(now - startedAt);
    }
};

// Level-completion banner sequence (original routine at file 0x24d3):
// typed lines over the retained gameplay frame, a digit-reel loop per player, then
// a blocking key wait before the level byte increments.
struct LevelOutroState {
    bool active = false;
    uint32_t startedAt = 0;
    int destBonus = 0;
    std::array<int, 2> bombBonus{{0, 0}};
    std::array<bool, 2> playerActive{{false, false}};
    std::array<int, 2> awarded{{0, 0}};
    std::array<bool, 2> awardStarted{{false, false}};
    std::array<uint32_t, 2> reelSteps{{0, 0}};
    std::array<uint32_t, 2> advancedSteps{{0, 0}};
    std::array<uint32_t, 2> completedDelays{{0, 0}};
    std::array<uint32_t, 5> typingSteps{};
    bool preludeApplied = false;
    bool typingSkipped = false;
    uint32_t typingSkipAt = 0;
    bool awaitKey = false;
    TypingDelay delay{kLevelIntroCharacterDelayMs};
};

struct PendingRecordEntry {
    uint32_t score = 0;
    uint8_t level = 0;
    uint8_t player = 1;
    EndReason reason = EndReason::GameOver;
};

struct PendingRecordState : PendingRecordEntry {
    std::string name;
};

struct UiState {
    bool menu = true;
    MenuPage page = MenuPage::Main;
    bool paused = false;
    bool showBackground = true;
    bool italian = true;
    EndReason lastEndReason = EndReason::GameOver;
    MainMenuState mainMenu;
    std::optional<TypingDelay> calibratedDelay{};
    std::optional<InformationScreen> information{};
};

}
