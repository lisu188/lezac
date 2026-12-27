#include "ui/level_flow.hpp"
#include "ui/record_store.hpp"
#include "resources/palette.hpp"
#include <algorithm>
#include <bit>
#include <format>
#include <ranges>
#include <stdexcept>
#include <utility>

namespace lezac::ui {
using resources::vga6To8;

std::vector<TypingLine> LevelFlow::endRunLines(EndReason reason, bool italian,
                                              const std::array<uint32_t, 2>& scores, TypingDelay delay) {
    std::vector<TypingLine> lines;
    if (reason == EndReason::CompletedGame) {
        // 1B8C..1BC1 uses two fixed Italian strings, then the localized score block.
        lines.push_back({"ECCELLENTE!!!", 11, 31, 25, 55, -1, true});
        lines.push_back({"HAI COMPLETATO IL GIOCO", 11, 31, 25, 66, -1});
    } else {
        lines.push_back({"GAME OVER", 11, 31, 25, 77, -1});
    }
    lines.push_back({italian ? "PUNTEGGIO FINALE" : "FINAL SCORE", 11, 244, 25, 97, -1});
    int y = 121;
    for (const auto [p, score] : std::views::enumerate(scores)) {
        // 1C4B treats the stored score as a signed long and omits nonpositive values.
        if (std::bit_cast<int32_t>(score) <= 0) continue;
        lines.push_back({std::format("{}{}: {}", italian ? "GIOCATORE" : "PLAYER", p + 1, score),
                         9, 244, 25, y, static_cast<int>(p)});
        y += 11;
    }
    for (auto& line : lines) line.delay = delay;
    return lines;
}

std::vector<TypingLine> LevelFlow::informationLines(MenuPage page, bool italian, InformationScreen screen,
                                                     TypingDelay delay) {
    static constexpr std::string_view records[2][7]{
#include "information_text.inc"
    };

    // 241B selects slots 1..3 for I; 2436 selects 4..7 for Z.
    if (page != MenuPage::Info && page != MenuPage::Instructions)
        throw std::invalid_argument("Not a typed information page");
    const std::span<const std::string_view> bank = records[italian ? 0 : 1];
    const auto chapter = page == MenuPage::Info ? bank.first(3) : bank.subspan(3);
    std::vector<TypingLine> lines;
    auto current = InformationScreen::First;
    int y = 20;
    for (auto record : chapter) {
        // 216C advances past each delimiter. A trailing one does not add a line.
        while (!record.empty()) {
            const auto end = record.find('\\');
            const auto part = record.substr(0, end);
            record.remove_prefix(end == record.npos ? record.size() : end + 1);
            if (part == "*") {
                current = InformationScreen::Second;
                continue;
            }
            if (current != screen) continue;
            std::string text(part);
            for (char& ch : text) ch = displayPunctuation(ch);
            lines.push_back({std::move(text), 9, 10, 6, y, -1, true, delay});
            y += 10;
        }
    }
    return lines;
}

std::vector<TypingLine> LevelFlow::recordsPageLines(std::span<const resources::Record> records, TypingDelay delay) {
    // 20AC always uses the Italian heading, followed by up to seven Pascal names.
    std::vector<TypingLine> lines{{"PUNTEGGI MIGLIORI", 9, 10, 6, 10, -1, true, delay}};
    for (const auto [i, record] : records | std::views::take(7) | std::views::enumerate) {
        auto name = resources::encodedRecordName(record).substr(0, record.nameLength);
        for (char& ch : name) ch = displayPunctuation(ch);
        const auto score = std::bit_cast<int32_t>(record.score);
        lines.push_back({name + "    " + std::to_string(score), 9, 10, 6,
                         72 + static_cast<int>(i) * 11, -1, true, delay});
    }
    return lines;
}

std::vector<TypingLine> LevelFlow::recordPromptLines(uint8_t player, uint32_t score,
        std::span<const resources::Record> records, TypingDelay delay) {
    const auto rank = RecordStore::insertionIndex(records, score) + 1;
    // 18E6..1959 uses the same four Italian strings in both languages.
    return {{"GIOCATORE " + std::to_string(player), 11, 31, 25, 10, -1, true, delay},
            {"HAI OTTENUTO IL " + std::to_string(rank) + " POSTO", 11, 31, 25, 21, -1, true, delay},
            {"NEI RECORDS !!!", 11, 31, 25, 32, -1, true, delay},
            {"INSERISCI IL TUO NOME:", 11, 31, 25, 43, -1, true, delay}};
}

void LevelFlow::beginEndText(uint32_t now, std::span<const TypingLine> lines) {
    endText_.reset();
    if (lines.empty()) return;
    auto& text = endText_.emplace(EndText{now, lines.front().delay});
    uint32_t elapsed = 0;
    for (const auto& line : lines) {
        elapsed += line.durationMs();
        text.lineEnds.push_back(elapsed);
    }
}

bool LevelFlow::endTextTyping(uint32_t now) const {
    const auto elapsed = endTextElapsed(now);
    return elapsed && *elapsed < endText_->lineEnds.back();
}

std::optional<uint32_t> LevelFlow::endTextElapsed(uint32_t now) const {
    if (!endText_) return std::nullopt;
    const auto& text = *endText_;
    const uint32_t elapsed = now - text.startedAt;
    return elapsed < text.skipAt ? elapsed : text.skipTo + (elapsed - text.skipAt);
}

bool LevelFlow::skipEndLine(uint32_t now) {
    const auto elapsed = endTextElapsed(now);
    if (!elapsed) return false;
    auto& text = *endText_;
    if (*elapsed < text.skipAt) return true;
    for (const auto end : text.lineEnds) {
        if (*elapsed < end) {
            // 1619 polls after Delay. 1622 zeroes this call's remaining delays
            // only; the next line gets a fresh delay and 1CF8 still reads a key.
            text.startedAt = now - *elapsed;
            const auto delay = text.delay.ms();
            text.skipAt = *elapsed + (delay - *elapsed % delay);
            text.skipTo = end;
            return true;
        }
    }
    endText_.reset();
    return false;
}

namespace {
void fillIntroColors(LevelIntroPattern& pattern, std::array<int, 3> starts, std::array<int, 3> deltas) {
    for (auto [i, color] : std::views::enumerate(pattern.colors)) {
        const auto component = [&](size_t channel) {
            const int step = deltas[channel] * static_cast<int>(i) / static_cast<int>(kLevelIntroPaletteCount);
            return vga6To8(static_cast<uint8_t>(starts[channel] + step));
        };
        color = {component(0), component(1), component(2)};
    }
}
}

LevelIntroPattern LevelFlow::makeLevelIntroPattern(const std::function<int(int, int)>& randomInclusive) {
    LevelIntroPattern pattern{randomInclusive(1, 80), randomInclusive(1, 80)};
    std::array<int, 3> starts{}, deltas{};
    for (int& start : starts) start = randomInclusive(0, 19);
    for (int& delta : deltas) delta = randomInclusive(0, 29);
    fillIntroColors(pattern, starts, deltas);
    return pattern;
}

LevelIntroPattern LevelFlow::capturedLevelIntroPattern() {
    LevelIntroPattern pattern{37, 77};
    fillIntroColors(pattern, {17, 18, 16}, {21, 23, 9});
    return pattern;
}

void LevelFlow::updateLevelIntro(uint32_t now) {
    // Text typing is time-based; original 1000:2C72 then blocks for a key.
    (void)now;
}

bool LevelFlow::introWaitingForKey(uint32_t now) const {
    return levelIntro_.waitingForKey(now);
}

void LevelFlow::skipIntroTyping(uint32_t now) {
    if (!levelIntro_.active || levelIntro_.typingSkipped || introWaitingForKey(now)) return;
    // 1619 reads the buffered key after the current 1611 delay. Latch it
    // now, but do not paint the remaining zero-delay steps prematurely.
    const auto elapsed = now - levelIntro_.startedAt;
    const auto delay = levelIntro_.caption.delay.ms();
    // A key exactly on a poll belongs to that poll; there is no poll at time zero.
    const auto polls = elapsed == 0 ? 1u : 1u + (elapsed - 1) / delay;
    levelIntro_.settleAfter = polls * delay;
    levelIntro_.typingSkipped = true;
}

std::vector<TypingLine> LevelFlow::levelOutroLines(bool italian) const {
    const auto destruction = italian ? "BONUS DISTRUZIONE" : "DESTRUCTION BONUS";
    std::vector<TypingLine> lines{
        {italian ? "LIVELLO COMPLETATO" : "LEVEL COMPLETED", 11, 31, 25, 60, -1},
        {std::format("{}: {}", destruction, levelOutro_.destBonus), 9, 244, 241, 81, -1},
        {"BOMBA BONUS", 9, 244, 25, 99, -1}};
    int y = 120;
    for (const auto [i, bonus] : std::views::enumerate(levelOutro_.bombBonus)) {
        if (!levelOutro_.playerActive[i]) continue;
        lines.push_back({std::format("{} {}   {}", italian ? "GIOCATORE" : "PLAYER", i + 1, bonus),
                         9, 31, 13, y, static_cast<int>(i)});
        y += 11;
    }
    for (auto& line : lines) line.delay = levelOutro_.delay;
    return lines;
}

std::vector<OutroSegment> LevelFlow::levelOutroSchedule(bool italian) const {
    std::vector<OutroSegment> segs;
    const auto lines = levelOutroLines(italian);
    uint32_t t = 500;
    const auto append = [&](uint32_t duration, int line, int player) {
        segs.push_back({t, t + duration, line, player, line >= 0});
        t += duration;
    };
    for (const auto [i, line] : std::views::enumerate(lines)) {
        append(line.durationMs(), static_cast<int>(i), -1);
        if (line.player >= 0) {
            append(levelOutro_.reelSteps[line.player] * 15u, -1, line.player);
            append(200, -1, -1);
        }
    }
    return segs;
}

void LevelFlow::beginIntro(int levelIndex, LevelIntroPattern pattern, uint32_t now, bool italian, TypingDelay delay) {
    levelIntro_ = {};
    levelIntro_.active = true;
    levelIntro_.startedAt = now;
    levelIntro_.levelIndex = levelIndex;
    levelIntro_.pattern = std::move(pattern);
    levelIntro_.caption = levelIntroCaption(levelIndex, italian);
    levelIntro_.caption.delay = delay;
}

void LevelFlow::beginOutro(uint32_t now, int destroyedCount,
                          std::array<bool, 2> active,
                          std::array<std::array<int, 4>, 2> bombCounts,
                          const std::array<uint32_t, 2>& scores,
                          const std::array<core::HudScoreReel, 2>& reels, TypingDelay delay) {
    levelOutro_ = {};
    levelOutro_.active = true;
    levelOutro_.startedAt = now;
    levelOutro_.delay = delay;
    levelOutro_.destBonus = static_cast<uint16_t>(static_cast<uint32_t>(destroyedCount) * 10u);
    levelOutro_.playerActive = active;
    for (size_t p = 0; p < 2; ++p) {
        const uint16_t bombWord = static_cast<uint16_t>(
            static_cast<uint8_t>(bombCounts[p][1]) * 100 +
            static_cast<uint8_t>(bombCounts[p][2]) * 500 +
            static_cast<uint8_t>(bombCounts[p][3]) * 2000);
        // 1F5B sign-extends the wrapped 16-bit unused-bomb sum.
        levelOutro_.bombBonus[p] = std::bit_cast<int16_t>(bombWord);
        core::HudScoreReel next = reels[p];
        next.setValue(scores[p] + static_cast<uint32_t>(levelOutro_.destBonus + levelOutro_.bombBonus[p]));
        next.prepareTargets();
        levelOutro_.reelSteps[p] = next.stepsUntilSettled();
    }
}

void LevelFlow::skipOutroTyping(uint32_t now, bool italian) {
    const uint32_t elapsed = now - levelOutro_.startedAt;
    for (const OutroSegment& seg : levelOutroSchedule(italian)) {
        if (seg.typing && elapsed >= seg.start && elapsed < seg.end) {
            levelOutro_.startedAt -= (seg.end - elapsed);
            break;
        }
    }
}

void LevelFlow::updateOutro(uint32_t now, bool italian,
                           const std::function<void()>& preparePrelude,
                           const std::function<void(size_t, uint32_t)>& awardScore,
                           const std::function<void(size_t)>& advanceScore,
                           const std::function<void(size_t)>& awardTick,
                           const std::function<void(size_t, uint32_t, uint32_t)>& typingBoundary) {
    if (!levelOutro_.active || levelOutro_.awaitKey) return;
    const uint32_t elapsed = now - levelOutro_.startedAt;
    if (elapsed >= 500 && !levelOutro_.preludeApplied) {
        levelOutro_.preludeApplied = true;
        preparePrelude();
    }
    const std::vector<OutroSegment> segs = levelOutroSchedule(italian);
    for (const OutroSegment& seg : segs) {
        if (elapsed < seg.start) continue;
        if (seg.typing) {
            const size_t line = static_cast<size_t>(seg.line);
            const uint32_t delay = levelOutro_.delay.ms();
            const uint32_t steps = std::min((seg.end - seg.start) / delay, (elapsed - seg.start) / delay + 1);
            while (levelOutro_.typingSteps[line] < steps) {
                const uint32_t step = ++levelOutro_.typingSteps[line];
                if (typingBoundary) typingBoundary(line, step, seg.start + (step - 1) * delay);
            }
            continue;
        }
        if (seg.player < 0) continue;
        const size_t p = static_cast<size_t>(seg.player);
        const int total = levelOutro_.destBonus + levelOutro_.bombBonus[p];
        if (!levelOutro_.awardStarted[p]) {
            levelOutro_.awardStarted[p] = true;
            levelOutro_.awarded[p] = total;
            awardScore(p, static_cast<uint32_t>(total));
        }
        const uint32_t delays = std::min(levelOutro_.reelSteps[p], (elapsed - seg.start) / 15u);
        const uint32_t advances = std::min(levelOutro_.reelSteps[p], delays + 1);
        // 2007 advances/draws first; 201A delays 15ms, then 2021 draws RNG.
        while (levelOutro_.completedDelays[p] < delays || levelOutro_.advancedSteps[p] < advances) {
            if (levelOutro_.completedDelays[p] < delays &&
                levelOutro_.completedDelays[p] < levelOutro_.advancedSteps[p]) {
                awardTick(p);
                ++levelOutro_.completedDelays[p];
            } else {
                advanceScore(p);
                ++levelOutro_.advancedSteps[p];
            }
        }
    }
    if (!segs.empty() && elapsed >= segs.back().end) levelOutro_.awaitKey = true;
}

void LevelFlow::finishOutro(const std::function<void(size_t, uint32_t)>& awardScore) {
    for (size_t p = 0; p < 2; ++p) {
        if (!levelOutro_.playerActive[p]) continue;
        const int total = levelOutro_.destBonus + levelOutro_.bombBonus[p];
        if (!levelOutro_.awardStarted[p]) awardScore(p, static_cast<uint32_t>(total));
    }
    levelOutro_ = {};
}
}
