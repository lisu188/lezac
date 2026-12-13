#!/usr/bin/env python3
"""Guard remaining playSound(index) compatibility hooks.

These routes intentionally remain compatibility hooks until original
cursor/priority writes are recovered. The guard keeps that debt explicit,
requires gameplay to use named hook slots, and prevents new direct
playSound(index) callers from drifting in silently.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from gameplay_source import gameplay_source_text
from source_guardrails import source_text, diagnostic_text, mask_cpp


EXPECTED_LIVE_HOOKS = {
    "level_complete": (
        "playCompatibilitySound(kLevelCompleteCompatibilityHookSlot);"
    ),
    "objective_pickup": (
        "playCompatibilitySound(kObjectivePickupCompatibilityHookSlot);"
    ),
}

EXPECTED_HELPER_SNIPPETS = [
    "constexpr size_t kCompatibilityObjectivePickupSound = 0;",
    "constexpr size_t kCompatibilityLevelCompleteSound = 5;",
    "constexpr size_t kObjectivePickupCompatibilityHookSlot = 0;",
    "constexpr size_t kLevelCompleteCompatibilityHookSlot = 1;",
    "struct RemainingSoundCompatibilityHook",
    "const char* captureBlocker;",
    # The hook carries the cursor/priority captured from the original's
    # accepted sound pair (DS:0x78C0 / DS:0x799E) and submits BOTH through the
    # recovered priority latch, the route every other in-game callsite uses;
    # the shared index table's level-complete entry (0x0027) is a different
    # genuine sound start, so the index path played the wrong sound. See
    # tests/fixtures/sound_callsite_original_hooks.txt.
    "uint16_t capturedCursor;",
    "uint8_t capturedPriority;",
    "std::vector<int16_t> playSound(size_t index, bool outputEnabled) {",
    "bool playCompatibilitySound(size_t hookSlot)",
    "return requestSoundCursor(hook.capturedCursor, hook.capturedPriority);",
    ("if (!outputEnabled || sounds_.records.empty()) return {};\n"
     "    std::vector<int16_t> samples = synthesizeSound(index % sounds_.records.size());"),
]

EXPECTED_RECOVERED_HOOK_SNIPPETS = [
    "constexpr uint16_t kCollapseFractureSoundCursor = 0xea74;",
    "constexpr uint8_t kCollapseFractureSoundPriority = 3;",
    "requestSoundOffset(kCollapseFractureSoundCursor, kCollapseFractureSoundPriority);",
    "constexpr uint16_t kLevelIntroSoundCursor = 0x0078;",
    "constexpr uint8_t kLevelIntroSoundPriority = 11;",
    "requestSoundCursor(kLevelIntroSoundCursor, kLevelIntroSoundPriority);",
    "constexpr uint16_t kMonsterDeathSoundCursor = 0x003d;",
    "constexpr uint8_t kMonsterDeathSoundPriority = 12;",
    "bool requestMonsterDeathSound()",
    "requestMonsterDeathSound();",
    "constexpr uint16_t kRecordNamePromptSoundCursor = 0x0078;",
    "constexpr uint8_t kRecordNamePromptSoundPriority = 11;",
    "bool requestRecordNamePromptSound()",
    "requestRecordNamePromptSound();",
    "constexpr uint16_t kRecordNameCommitSoundCursor = 0x0008;",
    "constexpr uint8_t kRecordNameCommitSoundPriority = 11;",
    "bool requestRecordNameCommitSound()",
    "requestRecordNameCommitSound();",
    "constexpr uint16_t kRecordsPageSoundCursor = 0x0024;",
    "constexpr uint8_t kRecordsPageSoundPriority = 2;",
    "bool requestRecordsPageSound()",
    "requestRecordsPageSound();",
    "constexpr uint16_t kWeaponSwitchSoundCursor = 0x0024;",
    "constexpr uint8_t kWeaponSwitchSoundPriority = 2;",
    "bool requestWeaponSwitchSound()",
    "requestWeaponSwitchSound();",
    "constexpr uint16_t kLaunchPadSoundCursor = 0x0035;",
    "constexpr uint8_t kLaunchPadSoundPriority = 5;",
    "bool requestLaunchPadSound()",
    "requestLaunchPadSound();",
]

EXPECTED_REJECTED_OBJECTIVE_CANDIDATES = [
    "0x4b2c:collapse_playback",
    "0x6d75:bomb_object_high_gate",
    "0x6924:non_objective_tile_gate",
]

EXPECTED_CAPTURE_BLOCKERS = [
    "objective_pickup:rejected_static_candidates",
    "level_complete:no_static_candidate",
]

EXPECTED_ACTOR_CONTACT_CAPTURE_CANDIDATES = (
    "actor_contact_capture_candidates=0x5e81:contact_scanner,"
    "0x7386:actor_update"
)

EXPECTED_RUNTIME_CAPTURE_HANDOFFS = [
    "tools/capture_original_sound_callsite_procmem.sh",
    "tools/sweep_original_sound_callsite_routes.py",
    "LEZAC_SOUND_CALLSITE_APPROVE_PROCMEM",
    "LEZAC_SOUND_CALLSITE_APPROVE_RUNTIME_INSTRUMENTATION",
]

EXPECTED_RUNTIME_ROUTE_CLASSIFICATION = [
    "first_target=actor_update_runtime_cursor_0024_sound",
    "route_classes=natural:3,runtime_seeded:1",
    "state6_capture_blocker=shipped_actor_modes_exclude_6",
]


def default_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def require(text: str, snippet: str, label: str) -> None:
    if snippet not in text:
        raise RuntimeError(f"{label} missing snippet: {snippet}")


def require_collapsed(text: str, snippet: str, label: str) -> None:
    collapsed_text = " ".join(text.split())
    collapsed_snippet = " ".join(snippet.split())
    if collapsed_snippet not in collapsed_text:
        raise RuntimeError(f"{label} missing snippet: {snippet}")


def check_source(root: Path) -> None:
    runtime = gameplay_source_text(root, owners=("sound", "ui"), headers=True)
    text = diagnostic_text(root)
    for snippet in EXPECTED_HELPER_SNIPPETS:
        require(runtime, snippet, "source")
    for snippet in EXPECTED_RECOVERED_HOOK_SNIPPETS:
        require(runtime, snippet, "source")
    for snippet in EXPECTED_LIVE_HOOKS.values():
        require(runtime, snippet, "source")
    require(runtime, "kRemainingSoundCompatibilityHooks", "source")
    require(text, "kRejectedObjectiveSoundCandidates", "source")
    require(text, "remaining_compat_hooks=", "source")
    require(text, "capture_blockers=", "source")
    # The hooks go through the latch, so the diagnostic must show the latch
    # accepting the captured pair, the tick pumping exactly that pair, and a
    # louder pending request rejecting the hook.
    require(text, "latch_accepted=", "source")
    require(text, "high_seed_rejected=", "source")
    require(text, "latch_route_claim=inferred_accepted_pair_only", "source")
    require(text, "debugRemainingSoundCompatibilityHooks", "source")
    require(text, "--debug-remaining-sound-compat-hooks", "source")
    require(text, "remaining_sound_compat_hooks=ok", "source")
    require(text, "--debug-sound-runtime-capture-queue", "source")
    require(text, "sound_runtime_capture_queue=ok", "source")
    require(text, "original_cursor_priority_claim=0", "source")
    require(text, "capture_classes=", "source")
    require(text, "actor_contact_capture_candidates=", "source")
    require(text, "objective_pickup,level_complete", "source")
    for snippet in EXPECTED_RUNTIME_CAPTURE_HANDOFFS:
        require(text, snippet, "source")
    for snippet in EXPECTED_RUNTIME_ROUTE_CLASSIFICATION:
        source_snippet = (
            "natural:3,runtime_seeded:1"
            if snippet.startswith("route_classes=")
            else snippet
        )
        require(text, source_snippet, "source")
    for snippet in EXPECTED_REJECTED_OBJECTIVE_CANDIDATES:
        require(text, snippet, "source")
    for snippet in EXPECTED_CAPTURE_BLOCKERS:
        require(text, snippet, "source")

    call_lines = []
    all_source = source_text(root, None, ("runtime", "diagnostics", "dispatch"))
    masked = mask_cpp(all_source)
    direct_record_api = re.compile(
        r"^\s*std::vector<int16_t> playSound\(size_t index, bool outputEnabled\)\s*[;{]\s*$"
    )
    for match in re.finditer(r"\bplaySound\s*\(", masked):
        start = masked.rfind("\n", 0, match.start()) + 1
        end = masked.find("\n", match.end())
        if end < 0:
            end = len(masked)
        line = masked[start:end]
        if direct_record_api.fullmatch(line):
            continue
        lineno = masked.count("\n", 0, match.start()) + 1
        call_lines.append((lineno, all_source[start:end].strip()))

    # Only the engine's declaration and definition may mention the legacy
    # direct-record API. Gameplay compatibility hooks still submit their
    # captured cursor/priority pair through the latch; no direct call may
    # bypass that route, including a qualified or multiline call.
    expected_lines: list[str] = []
    actual_lines = sorted(line for _, line in call_lines)
    if actual_lines != expected_lines:
        formatted = ", ".join(f"{lineno}:{line}" for lineno, line in call_lines)
        raise RuntimeError(
            "direct playSound compatibility funnel changed: " + formatted
        )


def check_docs(root: Path) -> None:
    docs = {
        "GHIDRA_NOTES": root / "docs" / "GHIDRA_NOTES.md",
        "README": root / "README_RECONSTRUCTION.md",
        "RECOVERY_STATUS": root / "RECOVERY_STATUS.md",
    }
    for label, path in docs.items():
        text = path.read_text(encoding="utf-8")
        require_collapsed(text, "`playCompatibilitySound`", label)
        require_collapsed(text, "`playSound(index)`", label)
        require_collapsed(text, "compatibility hooks", label)
        require_collapsed(text, "original cursor/priority", label)
        require_collapsed(
            text,
            "remaining_compat_hooks=objective_pickup,level_complete",
            label,
        )
        require_collapsed(text, "--debug-remaining-sound-compat-hooks", label)
        require_collapsed(text, "latch_accepted=1", label)
        require_collapsed(text, "high_seed_rejected=1", label)
        require_collapsed(text, "--debug-sound-runtime-capture-queue", label)
        require_collapsed(text, "sound_runtime_capture_queue=ok", label)
        require_collapsed(text, "original_cursor_priority_claim=0", label)
        require_collapsed(text, EXPECTED_ACTOR_CONTACT_CAPTURE_CANDIDATES, label)
        for snippet in EXPECTED_RUNTIME_CAPTURE_HANDOFFS:
            require_collapsed(text, snippet, label)
        for snippet in EXPECTED_RUNTIME_ROUTE_CLASSIFICATION:
            require_collapsed(text, snippet, label)
        for snippet in EXPECTED_REJECTED_OBJECTIVE_CANDIDATES:
            require_collapsed(text, snippet, label)
        for snippet in EXPECTED_CAPTURE_BLOCKERS:
            require_collapsed(text, snippet, label)


def check_cmake(cmake_path: Path) -> None:
    text = cmake_path.read_text(encoding="utf-8")
    require(text, "sound_compatibility_hooks", "CMake")
    require(text, "tools/check_sound_compatibility_hooks.py", "CMake")
    require(text, "add_test(NAME remaining_sound_compat_hooks", "CMake")
    require(text, "add_test(NAME sound_runtime_capture_queue", "CMake")
    require(text, "sound_runtime_capture_queue=ok", "CMake")
    require(text, "original_cursor_priority_claim=0", "CMake")
    require(text, "capture_blockers=objective_pickup:rejected_static_candidates,level_complete:no_static_candidate", "CMake")
    require(text, "latch_accepted=1 pumped=0x0000/p3 high_seed_rejected=1", "CMake")
    require(text, "latch_accepted=1 pumped=0x003d/p10 high_seed_rejected=1", "CMake")
    require(text, "latch_route_claim=inferred_accepted_pair_only", "CMake")
    require(text, EXPECTED_ACTOR_CONTACT_CAPTURE_CANDIDATES, "CMake")
    for snippet in EXPECTED_RUNTIME_CAPTURE_HANDOFFS:
        require(text, snippet, "CMake")
    for snippet in EXPECTED_RUNTIME_ROUTE_CLASSIFICATION:
        require(text, snippet, "CMake")
    require(
        text,
        "^sound_compatibility_hooks=ok live_hooks=2 recovered_hooks=8 helpers=42 docs=3 rejected_objective_candidates=3 capture_blockers=2 runtime_capture_handoffs=4 runtime_route_classifications=3 live_diagnostic=1",
        "CMake",
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check direct playSound compatibility hooks stay explicit."
    )
    parser.add_argument("repo_root", nargs="?", type=Path, default=default_repo_root())
    args = parser.parse_args()

    root = args.repo_root.resolve()
    check_source(root)
    check_docs(root)
    check_cmake(root / "CMakeLists.txt")
    print(
        "sound_compatibility_hooks=ok "
        f"live_hooks={len(EXPECTED_LIVE_HOOKS)} "
        "recovered_hooks=8 "
        f"helpers={len(EXPECTED_HELPER_SNIPPETS) + len(EXPECTED_RECOVERED_HOOK_SNIPPETS)} "
        "docs=3 "
        f"rejected_objective_candidates={len(EXPECTED_REJECTED_OBJECTIVE_CANDIDATES)} "
        f"capture_blockers={len(EXPECTED_CAPTURE_BLOCKERS)} "
        f"runtime_capture_handoffs={len(EXPECTED_RUNTIME_CAPTURE_HANDOFFS)} "
        "runtime_route_classifications="
        f"{len(EXPECTED_RUNTIME_ROUTE_CLASSIFICATION)} "
        "live_diagnostic=1"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
