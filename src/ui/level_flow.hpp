#pragma once

#include "ui/models.hpp"
#include "core/hud.hpp"
#include "resources/records.hpp"
#include <functional>
#include <optional>
#include <span>
#include <utility>
#include <vector>

namespace lezac::ui {
class LevelFlow {
public:
    const LevelIntroState& intro() const { return levelIntro_; }
    const LevelOutroState& outro() const { return levelOutro_; }
    bool interactiveEnabled() const { return interactiveEnabled_; }
    void setInteractiveEnabled(bool value) { interactiveEnabled_ = value; }
    void restoreIntro(LevelIntroState state) { levelIntro_ = std::move(state); }
    void restoreOutro(LevelOutroState state) { levelOutro_ = std::move(state); }
    void setIntroActiveForFixture(bool value) { levelIntro_.active = value; }
    void setOutroStartForFixture(uint32_t value) { levelOutro_.startedAt = value; }
    void reset() { levelIntro_ = {}; levelOutro_ = {}; endText_.reset(); }
    static LevelIntroPattern makeLevelIntroPattern(const std::function<int(int, int)>& randomInclusive);
    static LevelIntroPattern capturedLevelIntroPattern();
    static std::vector<TypingLine> endRunLines(EndReason reason, bool italian,
                                              const std::array<uint32_t, 2>& scores,
                                              TypingDelay delay = TypingDelay{kLevelIntroCharacterDelayMs});
    static std::vector<TypingLine> informationLines(MenuPage page, bool italian, InformationScreen screen,
                                                     TypingDelay delay);
    static std::vector<TypingLine> recordsPageLines(std::span<const resources::Record> records, TypingDelay delay);
    static std::vector<TypingLine> recordPromptLines(uint8_t player, uint32_t score,
        std::span<const resources::Record> records, TypingDelay delay);
    void beginEndText(uint32_t now, std::span<const TypingLine> lines);
    std::optional<uint32_t> endTextElapsed(uint32_t now) const;
    bool endTextTyping(uint32_t now) const;
    bool skipEndLine(uint32_t now);
    void beginIntro(int levelIndex, LevelIntroPattern pattern, uint32_t now, bool italian,
                    TypingDelay delay = TypingDelay{kLevelIntroCharacterDelayMs});
    bool introWaitingForKey(uint32_t now) const;
    void skipIntroTyping(uint32_t now);
    void updateLevelIntro(uint32_t now);
    std::vector<TypingLine> levelOutroLines(bool italian) const;
    std::vector<OutroSegment> levelOutroSchedule(bool italian) const;
    void beginOutro(uint32_t now, int destroyedCount,
                    std::array<bool, 2> active, std::array<std::array<int, 4>, 2> bombCounts,
                    const std::array<uint32_t, 2>& scores,
                    const std::array<core::HudScoreReel, 2>& reels,
                    TypingDelay delay = TypingDelay{kLevelIntroCharacterDelayMs});
    void skipOutroTyping(uint32_t now, bool italian);
    void updateOutro(uint32_t now, bool italian,
                     const std::function<void()>& preparePrelude,
                     const std::function<void(size_t, uint32_t)>& awardScore,
                     const std::function<void(size_t)>& advanceScore,
                     const std::function<void(size_t)>& awardTick,
                     const std::function<void(size_t, uint32_t, uint32_t)>& typingBoundary = {});
    void finishOutro(const std::function<void(size_t, uint32_t)>& awardScore);
private:
    bool interactiveEnabled_ = false;
    LevelIntroState levelIntro_;
    LevelOutroState levelOutro_;
    struct EndText {
        uint32_t startedAt;
        TypingDelay delay;
        std::vector<uint32_t> lineEnds{};
        uint32_t skipAt = 0;
        uint32_t skipTo = 0;
    };
    std::optional<EndText> endText_;
};
}
