#include "diagnostics/sound/sound_diagnostics.hpp"
#include "diagnostics/evidence_fields.hpp"
#include "diagnostics/hex.hpp"
#include "diagnostics/original_image.hpp"
#include "resources/io.hpp"
#include <algorithm>
#include <array>
#include <fstream>
#include <iostream>
#include <map>
#include <optional>
#include <ranges>
#include <sstream>
#include <string_view>
#include <stdexcept>
#include <utility>

namespace lezac::diagnostics {
using namespace sound;
using resources::SoundEffectRecord;
using resources::parseHexByteList;

namespace {
int latchCallCount(const OriginalImage& image, size_t offset, size_t length) {
    return static_cast<int>(std::ranges::count_if(std::views::iota(offset, offset + length),
        [&](size_t p) { return image.nearCall(p) == 0x165a; }));
}

std::optional<uint8_t> priorityWrite(const OriginalImage& image, size_t offset) {
    constexpr uint8_t prefix[]{0xc6, 0x06, 0x9f, 0x79};
    const auto data = image.bytes();
    if (offset >= data.size() || data.size() - offset < 5 ||
        !std::ranges::equal(data.subspan(offset, std::size(prefix)), prefix)) return std::nullopt;
    return data[offset + 4];
}
}

void SoundDiagnostics::debugStaticSoundRequests() {
    struct StaticSoundWrite {
        uint16_t offset;
        uint16_t cursor;
        bool operator==(const StaticSoundWrite&) const = default;
    };
    struct MappedStaticSoundWrite {
        uint16_t offset;
        const char* label;
    };
    struct UnresolvedStaticSoundWrite {
        uint16_t offset;
        const char* label;
    };
    static const std::array<StaticSoundWrite, 27> kExpectedWrites{{
        {0x1857, 0x0078}, {0x1a44, 0x0008}, {0x1d9c, 0x003d},
        {0x202d, 0x0021}, {0x2083, 0x0024}, {0x2c04, 0x0078},
        {0x30b1, 0x0056}, {0x41a9, 0xea74}, {0x41ed, 0xea7e},
        {0x4231, 0xea88}, {0x431d, 0xeace}, {0x49bd, 0x0027},
        {0x4b2c, 0x0021}, {0x4d3c, 0x2710}, {0x4dd3, 0x2710},
        {0x557b, 0xea74}, {0x575d, 0x0027}, {0x5a0e, 0x001a},
        {0x5c9e, 0x003d}, {0x5e81, 0x0069}, {0x6844, 0x0024},
        {0x6924, 0x0035}, {0x6e34, 0x0012}, {0x6f82, 0x0008},
        {0x7386, 0x0021}, {0x789c, 0x0001}, {0x7f84, 0x002d},
    }};
    static const std::array<MappedStaticSoundWrite, 18> kMappedWrites{{
        {0x1857, "record_name_prompt"},
        {0x1a44, "record_name_commit"},
        {0x2083, "records_page"},
        {0x2c04, "level_intro"},
        {0x30b1, "player_death"},
        {0x41a9, "explosion_small"},
        {0x41ed, "explosion_medium"},
        {0x4231, "explosion_large"},
        {0x431d, "explosion_super"},
        {0x557b, "collapse_fracture"},
        {0x575d, "tile_trigger"},
        {0x5a0e, "portal_teleport"},
        {0x5c9e, "monster_death"},
        {0x6844, "weapon_switch"},
        {0x6924, "launch_pad"},
        {0x6e34, "bomb_object_high"},
        {0x6f82, "bonus_pickup"},
        {0x7f84, "player_damage"},
    }};
    static const std::array<UnresolvedStaticSoundWrite, 9> kUnresolvedWrites{{
        {0x1d9c, "post_end_flow_record_region"},
        {0x202d, "record_table_cursor_only"},
        {0x49bd, "cursor_0027_priority5"},
        {0x4b2c, "collapse_playback_rejected"},
        {0x4d3c, "cursor_2710"},
        {0x4dd3, "cursor_2710"},
        {0x5e81, "cursor_0069_priority4"},
        {0x7386, "cursor_0021_priority1"},
        {0x789c, "cursor_0001_no_latch"},
    }};

    const OriginalImage image("sound scan");
    constexpr uint8_t request[]{0xc7, 0x06, 0x74, 0x20};
    std::vector<StaticSoundWrite> writes;
    for (const auto [off, window] : image.bytes() | std::views::slide(6) | std::views::enumerate) {
        if (std::ranges::equal(window | std::views::take(std::ssize(request)), request))
            writes.push_back({static_cast<uint16_t>(off), image.word(off + 4)});
    }
    if (writes.size() != kExpectedWrites.size())
        throw std::runtime_error("static sound request write count changed");
    if (!std::ranges::equal(writes, kExpectedWrites))
        throw std::runtime_error("static sound request table changed");

    const auto nearLatchCallCount = [&](size_t offset) { return latchCallCount(image, offset, 160); };
    const auto nearPriorityWrite = [&](size_t offset) {
        return std::ranges::any_of(std::views::iota(offset, offset + 160),
            [&](size_t p) { return priorityWrite(image, p).has_value(); });
    };
    const auto priorityAt = [&](size_t offset) {
        auto value = priorityWrite(image, offset);
        if (!value) throw std::runtime_error("expected static priority write missing");
        return *value;
    };

    const auto requireRequest = [&](size_t offset, const char* bytes) {
        const auto expected = parseHexByteList(bytes);
        if (offset > image.bytes().size() ||
            !std::ranges::equal(image.bytes().subspan(offset) | std::views::take(std::ssize(expected)), expected))
            throw std::runtime_error("level intro or collapse sound instructions changed");
    };
    requireRequest(0x2c04, "c7 06 74 20 78 00 c6 06 9f 79 0b e8 48 ea");
    requireRequest(0x5571, "83 3e 72 20 3f 77 03 e9 87 00 c7 06 74 20 74 ea c6 06 9f 79 03 e8 d1 c0");

    int latchCandidates = 0;
    int latchRefs = 0;
    int priorityCandidates = 0;
    int directSweepWrites = 0;
    int mappedWrites = 0;
    std::ostringstream list;
    std::ostringstream mappedLabels;
    std::ostringstream unresolvedCandidates;
    std::ostringstream unresolvedLabels;
    for (size_t i = 0; i < writes.size(); ++i) {
        int calls = nearLatchCallCount(writes[i].offset);
        if (calls > 0) ++latchCandidates;
        latchRefs += calls;
        if (nearPriorityWrite(writes[i].offset)) ++priorityCandidates;
        if (sound_.isDirectSoundSweep(writes[i].cursor)) ++directSweepWrites;
        auto mappedIt = std::ranges::find(kMappedWrites, writes[i].offset, &MappedStaticSoundWrite::offset);
        if (mappedIt != kMappedWrites.end()) {
            ++mappedWrites;
            if (mappedLabels.tellp() > 0) mappedLabels << ',';
            mappedLabels << hex4(mappedIt->offset) << ':' << mappedIt->label;
        } else {
            auto unresolvedIt = std::ranges::find(kUnresolvedWrites, writes[i].offset,
                                                  &UnresolvedStaticSoundWrite::offset);
            if (unresolvedIt == kUnresolvedWrites.end()) {
                throw std::runtime_error("unclassified static sound write");
            }
            if (unresolvedCandidates.tellp() > 0) unresolvedCandidates << ',';
            unresolvedCandidates << hex4(writes[i].offset);
            if (unresolvedLabels.tellp() > 0) unresolvedLabels << ',';
            unresolvedLabels << hex4(unresolvedIt->offset) << ':'
                             << unresolvedIt->label;
        }
        if (i != 0) list << ',';
        list << hex4(writes[i].offset) << ':' << hex4(writes[i].cursor);
    }
    if (latchCandidates != 21 || latchRefs != 22 ||
        priorityCandidates != 21 || directSweepWrites != 5 ||
        mappedWrites != static_cast<int>(kMappedWrites.size()) ||
        priorityAt(0x185d) != kRecordNamePromptSoundPriority ||
        nearLatchCallCount(0x1857) != 1 ||
        priorityAt(0x1a4a) != kRecordNameCommitSoundPriority ||
        nearLatchCallCount(0x1a44) != 1 ||
        priorityAt(0x2089) != kMenuChoiceSoundPriority ||
        nearLatchCallCount(0x2083) != 1 ||
        priorityAt(0x2c0a) != kLevelIntroSoundPriority ||
        nearLatchCallCount(0x2c04) != 1 ||
        priorityAt(0x5581) != kCollapseFractureSoundPriority ||
        nearLatchCallCount(0x557b) != 1 ||
        priorityAt(0x5ca4) != kMonsterDeathSoundPriority ||
        nearLatchCallCount(0x5c9e) != 1) {
        throw std::runtime_error("static sound request summary changed");
    }
    auto remainingHookList = [] {
        std::ostringstream out;
        for (size_t i = 0; i < kRemainingSoundCompatibilityHooks.size(); ++i) {
            if (i != 0) out << ',';
            out << kRemainingSoundCompatibilityHooks[i].hook;
        }
        return out.str();
    };
    auto rejectedObjectiveCandidateList = [] {
        std::ostringstream out;
        for (size_t i = 0; i < kRejectedObjectiveSoundCandidates.size(); ++i) {
            if (i != 0) out << ',';
            const RejectedSoundCandidate& candidate =
                kRejectedObjectiveSoundCandidates[i];
            out << hex4(candidate.offset) << ':' << candidate.reason;
        }
        return out.str();
    };
    auto remainingCaptureBlockerList = [] {
        std::ostringstream out;
        for (size_t i = 0; i < kRemainingSoundCompatibilityHooks.size(); ++i) {
            if (i != 0) out << ',';
            const RemainingSoundCompatibilityHook& hook =
                kRemainingSoundCompatibilityHooks[i];
            out << hook.hook << ':' << hook.captureBlocker;
        }
        return out.str();
    };
    std::string remainingHooks = remainingHookList();
    std::string rejectedObjectiveCandidates = rejectedObjectiveCandidateList();
    std::string remainingCaptureBlockers = remainingCaptureBlockerList();
    std::string mappedLabelList = mappedLabels.str();
    std::string unresolvedCandidateList = unresolvedCandidates.str();
    std::string unresolvedLabelList = unresolvedLabels.str();
    if (remainingHooks != "objective_pickup,level_complete" ||
        rejectedObjectiveCandidates !=
            "0x4b2c:collapse_playback,0x6d75:bomb_object_high_gate,"
            "0x6924:non_objective_tile_gate" ||
        remainingCaptureBlockers !=
            "objective_pickup:rejected_static_candidates,"
            "level_complete:no_static_candidate") {
        throw std::runtime_error("sound compatibility recovery notes changed");
    }
    if (mappedLabelList !=
            "0x1857:record_name_prompt,0x1a44:record_name_commit,"
            "0x2083:records_page,0x2c04:level_intro,0x30b1:player_death,"
            "0x41a9:explosion_small,0x41ed:explosion_medium,"
            "0x4231:explosion_large,0x431d:explosion_super,"
            "0x557b:collapse_fracture,0x575d:tile_trigger,"
            "0x5a0e:portal_teleport,0x5c9e:monster_death,"
            "0x6844:weapon_switch,0x6924:launch_pad,"
            "0x6e34:bomb_object_high,0x6f82:bonus_pickup,"
            "0x7f84:player_damage" ||
        unresolvedCandidateList !=
            "0x1d9c,0x202d,0x49bd,0x4b2c,0x4d3c,"
            "0x4dd3,0x5e81,0x7386,0x789c") {
        throw std::runtime_error("static sound mapping ledger changed");
    }
    if (unresolvedLabelList !=
            "0x1d9c:post_end_flow_record_region,"
            "0x202d:record_table_cursor_only,"
            "0x49bd:cursor_0027_priority5,"
            "0x4b2c:collapse_playback_rejected,"
            "0x4d3c:cursor_2710,"
            "0x4dd3:cursor_2710,"
            "0x5e81:cursor_0069_priority4,"
            "0x7386:cursor_0021_priority1,"
            "0x789c:cursor_0001_no_latch") {
        throw std::runtime_error("static sound unresolved labels changed");
    }

    std::cout << "static_sound_requests=ok writes=" << writes.size()
              << " image_base=0x0770"
              << " latch=0x165a"
              << " latch_candidates=" << latchCandidates
              << " latch_refs=" << latchRefs
              << " priority_candidates=" << priorityCandidates
              << " direct_sweep=" << directSweepWrites
              << " mapped=" << mappedWrites
              << " unresolved=" << (static_cast<int>(writes.size()) - mappedWrites)
              << " record_prompt=" << hex4(0x1857) << ':'
              << hex4(kRecordNamePromptSoundCursor)
              << "/p" << static_cast<int>(kRecordNamePromptSoundPriority)
              << " record_commit=" << hex4(0x1a44) << ':'
              << hex4(kRecordNameCommitSoundCursor)
              << "/p" << static_cast<int>(kRecordNameCommitSoundPriority)
              << " records_page=" << hex4(0x2083) << ':'
              << hex4(kMenuChoiceSoundCursor)
              << "/p" << static_cast<int>(kMenuChoiceSoundPriority)
              << " level_intro=" << hex4(0x2c04) << ':' << hex4(kLevelIntroSoundCursor)
              << "/p" << static_cast<int>(kLevelIntroSoundPriority)
              << " collapse_fracture=" << hex4(0x557b) << ':' << hex4(kCollapseFractureSoundCursor)
              << "/p" << static_cast<int>(kCollapseFractureSoundPriority)
              << " monster_death=" << hex4(0x5c9e) << ':'
              << hex4(kMonsterDeathSoundCursor)
              << "/p" << static_cast<int>(kMonsterDeathSoundPriority)
              << " weapon_switch=" << hex4(0x6844) << ':'
              << hex4(kWeaponSwitchSoundCursor)
              << "/p" << static_cast<int>(kWeaponSwitchSoundPriority)
              << " launch_pad=" << hex4(0x6924) << ':'
              << hex4(kLaunchPadSoundCursor)
              << "/p" << static_cast<int>(kLaunchPadSoundPriority)
              << " mapped_labels=" << mappedLabelList
              << " unresolved_candidates=" << unresolvedCandidateList
              << " unresolved_labels=" << unresolvedLabelList
              << " remaining_compat_hooks=" << remainingHooks
              << " capture_blockers=" << remainingCaptureBlockers
              << " rejected_objective_candidates="
              << rejectedObjectiveCandidates
              << " cursor_writes=" << list.str() << '\n';
}

void SoundDiagnostics::debugStaticSoundContexts() {
    const OriginalImage image("sound context scan");
    const auto requireBytes = [&](uint16_t offset, const std::string& hex, const std::string& label) {
        image.require(offset, hex, label + " context");
    };
    const auto imageContainsAscii = [&](std::string_view text) {
        return std::ranges::contains_subrange(image.bytes(), text);
    };
    auto priorityString = [](uint8_t priority) {
        if (priority == 0) return std::string("deferred");
        return std::string("p") + std::to_string(static_cast<int>(priority));
    };

    requireBytes(0x1857, "c7 06 74 20 78 00 c6 06 9f 79 0b e8 f5 fd",
                 "name-entry 0x1857 sound write");
    requireBytes(0x1a44, "c7 06 74 20 08 00 c6 06 9f 79 0b e8 08 fc",
                 "name-entry 0x1a44 sound write");
    requireBytes(0x1d42, "c2 02 00", "end-flow dispatcher return");
    requireBytes(0x1d45, "09 66 6f 6e 74 73 2e 73 70 72 0b 62 6f 6d 62 61 20 62 6f 6e 75 73",
                 "post-end-flow font/bonus strings");
    requireBytes(0x1d9c, "c7 06 74 20 3d 00 c6 06 9f 79 0a e8 b0 f8",
                 "post-end-flow 0x1d9c sound write");
    requireBytes(0x202d, "c7 06 74 20 21 00 e8 24 f6",
                 "record-table 0x202d sound write");
    requireBytes(0x2083, "c7 06 74 20 24 00 c6 06 9f 79 02 e8 c9 f5",
                 "record-table 0x2083 sound write");

    if (!imageContainsAscii("inserisci il tuo nome;") ||
        !imageContainsAscii("punteggi migliori") ||
        !imageContainsAscii("bomba bonus")) {
        throw std::runtime_error("record/menu sound context strings changed");
    }
    for (const StaticSoundContext& context : kRecordUiSoundContexts) {
        if (context.offset >= kEndFlowDispatcherStart &&
            context.offset <= kEndFlowDispatcherRet) {
            throw std::runtime_error("record UI sound context overlaps end-flow dispatcher");
        }
    }
    if (!(0x1d9c > kEndFlowDispatcherRet && 0x1d9c < 0x202d)) {
        throw std::runtime_error("post-end-flow sound context ordering changed");
    }

    std::ostringstream recordContexts;
    for (size_t i = 0; i < kRecordUiSoundContexts.size(); ++i) {
        if (i != 0) recordContexts << ',';
        const StaticSoundContext& context = kRecordUiSoundContexts[i];
        recordContexts << hex4(context.offset) << ':' << hex4(context.cursor)
                       << '/' << priorityString(context.priority) << ':'
                       << context.context;
    }

    std::cout << "static_sound_contexts=ok"
              << " image_base=0x0770"
              << " end_flow_dispatcher=" << hex4(kEndFlowDispatcherStart)
              << ".." << hex4(kEndFlowDispatcherRet)
              << " first_post_end_flow_sound=" << hex4(0x1d9c)
              << " level_complete_static_candidate=none"
              << " record_ui_writes=" << recordContexts.str()
              << " strings=inserisci_il_tuo_nome,punteggi_migliori,bomba_bonus"
              << " remaining_compat_hooks=objective_pickup,level_complete"
              << '\n';
}

void SoundDiagnostics::debugStaticSoundUnresolvedContexts() {
    struct UnresolvedContext {
        uint16_t offset;
        uint16_t cursor;
        int priority;
        uint16_t priorityOffset;
        const char* priorityPlacement;
        int expectedLocalLatchCalls;
        const char* region;
        const char* captureClass;
        const char* label;
        const char* bytes;
    };
    static const std::array<UnresolvedContext, 9> kContexts{{
        {0x1d9c, 0x003d, 10, 0x1da2, "inline", 1,
         "record_ui", "record_ui_static", "post_end_flow_record_region",
         "c7 06 74 20 3d 00 c6 06 9f 79 0a e8 b0 f8"},
        {0x202d, 0x0021, -1, 0x0000, "none", 1,
         "record_ui", "record_ui_static", "record_table_cursor_only",
         "c7 06 74 20 21 00 e8 24 f6"},
        {0x49bd, 0x0027, 5, 0x49c3, "inline", 1,
         "explosion_playback", "explosion_static", "cursor_0027_priority5",
         "c7 06 74 20 27 00 c6 06 9f 79 05 e8 8f cc"},
        {0x4b2c, 0x0021, 2, 0x4b27, "preceding", 1,
         "explosion_playback", "explosion_static", "collapse_playback_rejected",
         "c7 06 74 20 21 00 e8 25 cb"},
        {0x4d3c, 0x2710, -1, 0x0000, "none", 0,
         "effect_extent_scan", "effect_extent_static", "cursor_2710",
         "c7 06 74 20 10 27 c7 06 72 20 00 00 c6 06 1e 66 00"},
        {0x4dd3, 0x2710, -1, 0x0000, "none", 0,
         "effect_extent_scan", "effect_extent_static", "cursor_2710",
         "c7 06 74 20 10 27 c7 06 72 20 00 00 c6 06 1e 66 00"},
        {0x5e81, 0x0069, 4, 0x5e87, "inline", 1,
         "contact_scanner", "actor_contact_runtime", "cursor_0069_priority4",
         "c7 06 74 20 69 00 c6 06 9f 79 04 e8 cb b7"},
        {0x7386, 0x0021, 1, 0x7381, "preceding", 1,
         "actor_update", "actor_contact_runtime", "cursor_0021_priority1",
         "c7 06 74 20 21 00 e8 cb a2"},
        {0x789c, 0x0001, -1, 0x0000, "none", 0,
         "post_actor_update_no_latch", "post_actor_update_no_latch",
         "cursor_0001_no_latch",
         "c7 06 74 20 01 00 eb 04 ff 06 74 20"},
    }};

    const OriginalImage image("unresolved sound scan");
    const auto requirePriority = [&](const UnresolvedContext& context) {
        if (context.priority >= 0 &&
            priorityWrite(image, context.priorityOffset) != static_cast<uint8_t>(context.priority))
            throw std::runtime_error(std::string(context.label) + " priority bytes changed");
    };

    int localLatch = 0;
    int localLatchRefs = 0;
    int inlinePriority = 0;
    int precedingPriority = 0;
    int noPriority = 0;
    int noLatch = 0;
    int directSweep = 0;
    int cursor2710 = 0;
    std::map<std::string, int> regionCounts;
    std::map<std::string, int> captureClassCounts;
    std::ostringstream contexts;
    std::ostringstream actorContactCaptureCandidates;
    for (size_t i = 0; i < kContexts.size(); ++i) {
        const UnresolvedContext& context = kContexts[i];
        image.require(context.offset, context.bytes, context.label);
        requirePriority(context);
        ++regionCounts[context.region];
        ++captureClassCounts[context.captureClass];
        int calls = latchCallCount(image, context.offset, 24);
        if (calls != context.expectedLocalLatchCalls) {
            throw std::runtime_error(std::string(context.label) +
                                     " local latch call count changed");
        }
        if (calls > 0) ++localLatch;
        else ++noLatch;
        localLatchRefs += calls;
        if (std::string(context.priorityPlacement) == "inline") {
            ++inlinePriority;
        } else if (std::string(context.priorityPlacement) == "preceding") {
            ++precedingPriority;
        } else {
            ++noPriority;
        }
        if (sound_.isDirectSoundSweep(context.cursor)) ++directSweep;
        if (context.cursor == 0x2710) ++cursor2710;
        if (std::string(context.captureClass) == "actor_contact_runtime") {
            if (actorContactCaptureCandidates.tellp() > 0) {
                actorContactCaptureCandidates << ',';
            }
            actorContactCaptureCandidates << hex4(context.offset) << ':'
                                          << context.region;
        }

        if (i != 0) contexts << ',';
        contexts << hex4(context.offset) << ':' << hex4(context.cursor) << '/';
        if (context.priority >= 0) {
            contexts << 'p' << context.priority;
        } else {
            contexts << "no_priority";
        }
        contexts << ':' << context.priorityPlacement
                 << ":latch" << calls << ':' << context.region << ':'
                 << context.label;
    }

    auto regionCountText = [&] {
        std::ostringstream out;
        bool first = true;
        for (const auto& entry : regionCounts) {
            if (!first) out << ',';
            first = false;
            out << entry.first << ':' << entry.second;
        }
        return out.str();
    };
    auto captureClassCountText = [&] {
        std::ostringstream out;
        bool first = true;
        for (const auto& entry : captureClassCounts) {
            if (!first) out << ',';
            first = false;
            out << entry.first << ':' << entry.second;
        }
        return out.str();
    };
    std::string contextList = contexts.str();
    std::string regionCountsList = regionCountText();
    std::string captureClassCountsList = captureClassCountText();
    std::string actorContactCaptureCandidateList =
        actorContactCaptureCandidates.str();
    if (localLatch != 6 || localLatchRefs != 6 || inlinePriority != 3 ||
        precedingPriority != 2 || noPriority != 4 || noLatch != 3 ||
        directSweep != 0 || cursor2710 != 2) {
        throw std::runtime_error("unresolved static sound context summary changed");
    }
    if (regionCountsList !=
            "actor_update:1,contact_scanner:1,effect_extent_scan:2,"
            "explosion_playback:2,post_actor_update_no_latch:1,"
            "record_ui:2") {
        throw std::runtime_error("unresolved static sound region counts changed");
    }
    if (captureClassCountsList !=
            "actor_contact_runtime:2,effect_extent_static:2,"
            "explosion_static:2,post_actor_update_no_latch:1,"
            "record_ui_static:2") {
        throw std::runtime_error("unresolved static sound capture classes changed");
    }
    if (actorContactCaptureCandidateList !=
            "0x5e81:contact_scanner,0x7386:actor_update") {
        throw std::runtime_error(
            "unresolved static sound actor/contact capture list changed");
    }
    if (contextList !=
            "0x1d9c:0x003d/p10:inline:latch1:record_ui:post_end_flow_record_region,"
            "0x202d:0x0021/no_priority:none:latch1:record_ui:record_table_cursor_only,"
            "0x49bd:0x0027/p5:inline:latch1:explosion_playback:cursor_0027_priority5,"
            "0x4b2c:0x0021/p2:preceding:latch1:explosion_playback:collapse_playback_rejected,"
            "0x4d3c:0x2710/no_priority:none:latch0:effect_extent_scan:cursor_2710,"
            "0x4dd3:0x2710/no_priority:none:latch0:effect_extent_scan:cursor_2710,"
            "0x5e81:0x0069/p4:inline:latch1:contact_scanner:cursor_0069_priority4,"
            "0x7386:0x0021/p1:preceding:latch1:actor_update:cursor_0021_priority1,"
            "0x789c:0x0001/no_priority:none:latch0:post_actor_update_no_latch:cursor_0001_no_latch") {
        throw std::runtime_error("unresolved static sound context list changed");
    }

    std::cout << "static_sound_unresolved_contexts=ok"
              << " writes=" << kContexts.size()
              << " image_base=0x0770"
              << " latch=0x165a"
              << " local_latch=" << localLatch
              << " local_latch_refs=" << localLatchRefs
              << " inline_priority=" << inlinePriority
              << " preceding_priority=" << precedingPriority
              << " no_priority=" << noPriority
              << " no_latch=" << noLatch
              << " direct_sweep=" << directSweep
              << " cursor_2710=" << cursor2710
              << " region_counts=" << regionCountsList
              << " capture_classes=" << captureClassCountsList
              << " actor_contact_capture_candidates="
              << actorContactCaptureCandidateList
              << " contexts=" << contextList
              << '\n';
}

void SoundDiagnostics::debugSoundRuntimeCaptureQueue() {
    const OriginalImage image("sound runtime queue");

    std::ostringstream targets;
    std::map<std::string, int> regionCounts;
    std::map<std::string, int> routeClassCounts;
    for (size_t i = 0; i < kActorContactSoundCaptureTargets.size(); ++i) {
        const RuntimeSoundCaptureTarget& target =
            kActorContactSoundCaptureTargets[i];
        const auto expected = parseHexByteList(target.bytes);
        if (target.offset + expected.size() > image.bytes().size())
            throw std::runtime_error(std::string(target.scenario) + " bytes extend past LEZAC.EXE");
        image.require(target.offset, expected, target.scenario);
        ++regionCounts[target.region];
        ++routeClassCounts[target.routeClass];
        if (i != 0) targets << ',';
        targets << target.scenario << ':' << hex4(target.offset) << ':'
                << hex4(target.cursor) << "/p"
                << static_cast<int>(target.priority) << ':' << target.region
                << ':' << target.label << ':' << target.status << ':'
                << target.routeClass << ':' << target.captureBlocker;
    }

    std::ostringstream regionText;
    bool first = true;
    for (const auto& entry : regionCounts) {
        if (!first) regionText << ',';
        first = false;
        regionText << entry.first << ':' << entry.second;
    }

    std::ostringstream routeClassText;
    first = true;
    for (const auto& entry : routeClassCounts) {
        if (!first) routeClassText << ',';
        first = false;
        routeClassText << entry.first << ':' << entry.second;
    }

    const std::string targetText = targets.str();
    const std::string regionList = regionText.str();
    const std::string routeClassList = routeClassText.str();
    if (targetText !=
            "actor_update_runtime_cursor_0024_sound:0x6844:0x0024/p2:actor_update:cursor_0024_priority2:staged:natural:normalized_fixture_required,"
            "actor_update_runtime_cursor_0035_sound:0x6924:0x0035/p5:actor_update:launch_pad:staged:natural:level6_route_required,"
            "actor_update_runtime_cursor_0021_sound:0x7386:0x0021/p1:actor_update:cursor_0021_priority1:staged:natural:semantic_event_unknown,"
            "contact_scanner_runtime_sound:0x5e81:0x0069/p4:contact_scanner:cursor_0069_priority4:seeded_only:runtime_seeded:shipped_actor_modes_exclude_6") {
        throw std::runtime_error("sound runtime capture target queue changed");
    }
    if (regionList != "actor_update:3,contact_scanner:1") {
        throw std::runtime_error("sound runtime capture region summary changed");
    }
    if (routeClassList != "natural:3,runtime_seeded:1") {
        throw std::runtime_error("sound runtime capture route classes changed");
    }

    std::cout << "sound_runtime_capture_queue=ok"
              << " capture_class=actor_contact_runtime"
              << " targets=" << kActorContactSoundCaptureTargets.size()
              << " first_target=actor_update_runtime_cursor_0024_sound"
              << " helper=tools/capture_original_sound_callsite_procmem.sh"
              << " route_sweep=tools/sweep_original_sound_callsite_routes.py"
              << " oracle=--debug-sound-callsite-oracle"
              << " fixture_prefix=sound_callsite_oracle_original"
              << " promotion_status=runtime_fixture_required"
              << " approval_flags=LEZAC_SOUND_CALLSITE_APPROVE_PROCMEM,"
              << "LEZAC_SOUND_CALLSITE_APPROVE_RUNTIME_INSTRUMENTATION"
              << " original_cursor_priority_claim=0"
              << " regions=" << regionList
              << " route_classes=" << routeClassList
              << " state6_capture_blocker=shipped_actor_modes_exclude_6"
              << " target_queue=" << targetText
              << '\n';
}

void SoundDiagnostics::debugSoundHookEvidence(const std::string& fixturePath) {
    std::map<std::string, std::pair<uint16_t, int>> hooks;
    const EvidenceFields req(fixturePath, [&](const std::string& line) {
        if (!line.starts_with("hook ")) return false;
        std::istringstream hs(line.substr(5));
        std::string name, curTok, priTok;
        hs >> name >> curTok >> priTok;
        if (!curTok.starts_with("cursor=") ||
            !priTok.starts_with("priority=")) {
            throw std::runtime_error("malformed hook row: " + line);
        }
        hooks[name] = {static_cast<uint16_t>(
                           std::stoul(curTok.substr(7), nullptr, 16)),
                       std::stoi(priTok.substr(9))};
        return true;
    });
    if (req("sound_callsite_original") != "level1" ||
        req("runtime_ds") != "0c8f" || req("visual_claim") != "0" ||
        req("accepted_cursor_offset") != "0x78c0" ||
        req("accepted_priority_offset") != "0x799e") {
        throw std::runtime_error("sound hook fixture header mismatch");
    }
    // Every live compatibility hook must carry the captured cursor and
    // priority; a mismatch means the port would play a different sound
    // than the original.
    for (const RemainingSoundCompatibilityHook& hook :
         kRemainingSoundCompatibilityHooks) {
        auto it = hooks.find(hook.hook);
        if (it == hooks.end()) {
            throw std::runtime_error(std::string("fixture lacks hook ") +
                                     hook.hook);
        }
        if (hook.capturedCursor != it->second.first ||
            static_cast<int>(hook.capturedPriority) != it->second.second) {
            throw std::runtime_error(std::string("hook ") + hook.hook +
                                     " diverges from captured evidence");
        }
        // The synthesized audio must come from the captured cursor.
        if (sound_.synthesizeSoundCursor(hook.capturedCursor).empty() &&
            hook.capturedCursor != 0) {
            throw std::runtime_error(std::string("hook ") + hook.hook +
                                     " captured cursor yields no audio");
        }
    }
    std::cout << "sound_hook_evidence=ok hooks="
              << kRemainingSoundCompatibilityHooks.size()
              << " objective_pickup=" << hex4(hooks["objective_pickup"].first)
              << "/p" << hooks["objective_pickup"].second
              << " level_complete=" << hex4(hooks["level_complete"].first)
              << "/p" << hooks["level_complete"].second
              << " accepted_pair=0x78c0/0x799e visual_claim=0\n";
}

}  // namespace lezac::diagnostics
