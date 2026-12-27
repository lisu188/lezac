cmake_minimum_required(VERSION 3.20)

project(lezac_cpp LANGUAGES CXX)

# Prefer the newest mode the toolchain advertises, retaining the GCC 13 CI baseline.
if(NOT DEFINED CMAKE_CXX_STANDARD)
    if("cxx_std_26" IN_LIST CMAKE_CXX_COMPILE_FEATURES)
        set(CMAKE_CXX_STANDARD 26)
    else()
        set(CMAKE_CXX_STANDARD 23)
    endif()
elseif(CMAKE_CXX_STANDARD LESS 23)
    message(FATAL_ERROR "LEZAC requires C++23 or newer")
endif()
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(SDL3 3.2 CONFIG REQUIRED COMPONENTS SDL3-shared)

add_library(lezac_core STATIC
    src/core/progress.cpp
    src/core/actor_steering_vector.cpp
    src/core/actor_motion_prefix.cpp
)
target_include_directories(lezac_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_compile_features(lezac_core PUBLIC cxx_std_23)

add_library(lezac_resources STATIC
    src/resources/asset_catalog.cpp
    src/resources/gran.cpp
    src/resources/levels.cpp
    src/resources/records.cpp
    src/resources/sound.cpp
    src/resources/background.cpp
    src/resources/binary.cpp
    src/resources/io.cpp
    src/resources/json.cpp
    src/resources/palette.cpp
    src/resources/sprites.cpp
    src/resources/tiles.cpp
)
target_include_directories(lezac_resources PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(lezac_resources PUBLIC lezac_core)

add_library(lezac_resource_diagnostics STATIC
    src/diagnostics/level_words.cpp
    src/diagnostics/runtime_oracles.cpp
)
target_link_libraries(lezac_resource_diagnostics PUBLIC lezac_resources)

add_library(lezac_sound STATIC
    src/sound/sound_engine.cpp
    src/sound/sound_interrupt_runtime.cpp
    src/sound/sdl_audio_output.cpp
)
target_include_directories(lezac_sound PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(lezac_sound PUBLIC lezac_resources SDL3::SDL3-shared)

add_library(lezac_sound_diagnostics STATIC
    src/diagnostics/sound/sound_synthesis_diagnostics.cpp
    src/diagnostics/sound/sound_evidence_diagnostics.cpp
)
target_include_directories(lezac_sound_diagnostics PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(lezac_sound_diagnostics PUBLIC lezac_sound)

add_library(lezac_rendering STATIC
    src/rendering/game_renderer.cpp
    src/rendering/world_raster.cpp
    src/rendering/hud_renderer.cpp
    src/rendering/menu_renderer.cpp
    src/rendering/pattern_fill.cpp
    src/rendering/presentation_state.cpp
    src/rendering/canvas.cpp
    src/rendering/text_renderer.cpp
    src/rendering/sdl_display.cpp
)
target_include_directories(lezac_rendering PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(lezac_rendering PUBLIC lezac_resources PRIVATE SDL3::SDL3-shared)

set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/LEZAC.EXE")
include(tools/extract_information.cmake)
add_library(lezac_ui STATIC src/ui/record_store.cpp src/ui/ui_controller.cpp src/ui/level_flow.cpp)
target_include_directories(lezac_ui PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_include_directories(lezac_ui PRIVATE ${CMAKE_CURRENT_BINARY_DIR}/generated)
target_link_libraries(lezac_ui PUBLIC lezac_resources)
target_link_libraries(lezac_rendering PUBLIC lezac_ui)
add_library(lezac_ui_diagnostics STATIC src/diagnostics/ui_diagnostics.cpp)
target_link_libraries(lezac_ui_diagnostics PUBLIC lezac_ui)

add_library(lezac_app_loop STATIC src/app/governed_loop.cpp)
target_include_directories(lezac_app_loop PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_compile_features(lezac_app_loop PUBLIC cxx_std_23)

add_library(lezac_gameplay STATIC src/gameplay/gameplay_operations.cpp)
target_include_directories(lezac_gameplay PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(lezac_gameplay PUBLIC lezac_core lezac_resources lezac_sound lezac_rendering lezac_ui)

add_library(lezac_application OBJECT src/app/app.cpp src/app/sdl_runtime.cpp src/app/input_mapper.cpp
    src/diagnostics/frame_inspector.cpp)
target_compile_definitions(lezac_application PRIVATE SDL_MAIN_HANDLED)
target_compile_options(lezac_application PRIVATE
    $<$<CXX_COMPILER_ID:GNU,Clang,AppleClang>:-Werror=return-type>
    $<$<CXX_COMPILER_ID:MSVC>:/we4715>)
target_include_directories(lezac_application PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(lezac_application PRIVATE SDL3::SDL3-shared)
add_executable(lezac_cpp src/main.cpp $<TARGET_OBJECTS:lezac_application>)
target_link_libraries(lezac_cpp PRIVATE lezac_gameplay lezac_core lezac_resources lezac_resource_diagnostics lezac_sound lezac_sound_diagnostics lezac_rendering lezac_ui lezac_ui_diagnostics lezac_app_loop SDL3::SDL3-shared)

if(WIN32)
    file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/sdl3-runtime-$<CONFIG>.txt"
         CONTENT "$<TARGET_FILE:SDL3::SDL3-shared>")
    # One writer for the shared output directory, including standalone test builds.
    add_custom_target(lezac_sdl3_runtime
        COMMAND ${CMAKE_COMMAND} -E make_directory "$<TARGET_FILE_DIR:lezac_cpp>"
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
                "$<TARGET_FILE:SDL3::SDL3-shared>" "$<TARGET_FILE_DIR:lezac_cpp>"
        VERBATIM)
    add_dependencies(lezac_cpp lezac_sdl3_runtime)
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    set_target_properties(lezac_cpp PROPERTIES
        BUILD_RPATH "$<TARGET_FILE_DIR:SDL3::SDL3-shared>"
        INSTALL_RPATH "$ORIGIN")
endif()

set(LEZAC_JSON_RESOURCES
    src/BOMPAL.PAL.json
    src/SFONLEF.ZBG.json
    src/CARO.CAR.json
    src/BOMOMIMK.SPR.json
    src/PROVA.SPR.json
    src/FONTS.SPR.json
    src/RECS.DAT.json
    src/PROEFS.SON.json
    src/GRAN.MST.json
    src/LIVELS.SCH.json
)

set(LEZAC_ORIGINAL_RESOURCES
    BOMOMIMK.SPR
    BOMPAL.PAL
    CARO.CAR
    FONTS.SPR
    GRAN.MST
    LIVELS.SCH
    PROEFS.SON
    PROVA.SPR
    RECS.DAT
    SFONLEF.ZBG
)

foreach(resource IN LISTS LEZAC_JSON_RESOURCES)
    get_filename_component(resource_name ${resource} NAME)
    add_custom_command(
        TARGET lezac_cpp POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
                ${CMAKE_CURRENT_SOURCE_DIR}/${resource}
                $<TARGET_FILE_DIR:lezac_cpp>/${resource_name}
        VERBATIM
    )
endforeach()

foreach(resource IN LISTS LEZAC_ORIGINAL_RESOURCES)
    add_custom_command(
        TARGET lezac_cpp POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
                ${CMAKE_CURRENT_SOURCE_DIR}/${resource}
                $<TARGET_FILE_DIR:lezac_cpp>/${resource}
        VERBATIM
    )
endforeach()

install(TARGETS lezac_cpp RUNTIME DESTINATION .)
foreach(resource IN LISTS LEZAC_JSON_RESOURCES)
    install(FILES ${CMAKE_CURRENT_SOURCE_DIR}/${resource} DESTINATION .)
endforeach()
foreach(resource IN LISTS LEZAC_ORIGINAL_RESOURCES)
    install(FILES ${CMAKE_CURRENT_SOURCE_DIR}/${resource} DESTINATION .)
endforeach()
if(WIN32 AND MINGW)
    get_filename_component(LEZAC_RUNTIME_COMPILER_DIR "${CMAKE_CXX_COMPILER}" DIRECTORY)
    if(CMAKE_OBJDUMP AND EXISTS "${CMAKE_OBJDUMP}")
        set(LEZAC_PE_TOOL objdump)
        set(LEZAC_PE_COMMAND "${CMAKE_OBJDUMP}")
    else()
        get_filename_component(linker_dir "${CMAKE_LINKER}" DIRECTORY)
        find_program(LEZAC_DUMPBIN NAMES dumpbin HINTS "${linker_dir}" "${LEZAC_RUNTIME_COMPILER_DIR}" REQUIRED)
        set(LEZAC_PE_TOOL dumpbin)
        set(LEZAC_PE_COMMAND "${LEZAC_DUMPBIN}")
    endif()
    configure_file(tools/install_windows_runtime.cmake.in install_windows_runtime.cmake @ONLY)
    install(CODE "set(LEZAC_RUNTIME_EXECUTABLE \"$<TARGET_FILE:lezac_cpp>\")\ninclude(\"${CMAKE_CURRENT_BINARY_DIR}/install_windows_runtime.cmake\")")
elseif(WIN32)
    install(FILES "$<TARGET_FILE:SDL3::SDL3-shared>" DESTINATION .)
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    # The imported library may itself be a symlink. Ship the real bytes, under
    # the SONAME that the loader requests after the package is relocated.
    install(CODE [[
        file(REAL_PATH "$<TARGET_FILE:SDL3::SDL3-shared>" sdl3_library)
        set(SDL3_RUNTIME_NAME "$<TARGET_SONAME_FILE_NAME:SDL3::SDL3-shared>")
        file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/." TYPE FILE
             FILES "${sdl3_library}" RENAME "${SDL3_RUNTIME_NAME}")
    ]])
endif()
if(WIN32 OR CMAKE_SYSTEM_NAME STREQUAL "Linux")
    install(CODE "set(SDL3_RUNTIME \"$<TARGET_FILE:SDL3::SDL3-shared>\")\ninclude(\"${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sdl3_runtime.cmake\")")
endif()

include(CTest)

if(BUILD_TESTING)
    function(lezac_add_gameplay_mutant target source)
        add_executable(${target} src/main.cpp $<TARGET_OBJECTS:lezac_application> ${source})
        foreach(property COMPILE_DEFINITIONS INCLUDE_DIRECTORIES LINK_DIRECTORIES LINK_LIBRARIES COMPILE_OPTIONS)
            get_target_property(value lezac_cpp ${property})
            if(value)
                if(property STREQUAL "LINK_LIBRARIES")
                    list(REMOVE_ITEM value lezac_gameplay)
                endif()
                set_target_properties(${target} PROPERTIES ${property} "${value}")
            endif()
        endforeach()
        add_dependencies(${target} lezac_cpp)
    endfunction()
    add_executable(lezac_gameplay_api_test tests/gameplay_api_test.cpp)
    target_link_libraries(lezac_gameplay_api_test PRIVATE lezac_gameplay)
    add_test(NAME gameplay_owned_fixture_api COMMAND lezac_gameplay_api_test)
    add_test(NAME actor_contact_step_original COMMAND lezac_gameplay_api_test --actor-contact-step)
    set_tests_properties(actor_contact_step_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "actor_contact_step=ok players=2 cases_per_player=66832 wall_words=65536 edge_masks=16 physical_records=1 natural_route=0")
    add_test(NAME actor_targets_original COMMAND lezac_gameplay_api_test --actor-targets)
    set_tests_properties(actor_targets_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "actor_targets=ok cases=7290 differs_from_zero=3306 one_active_differences=666 supplied_stack=1 natural_route=0")
    add_test(NAME monster_contacts_original COMMAND lezac_gameplay_api_test --monster-contacts)
    set_tests_properties(monster_contacts_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "monster_contacts=ok cases=4800 dying_hits=720 wrapped=480 both=180 natural_route=0")
    add_test(NAME reward_contacts_original COMMAND lezac_gameplay_api_test --reward-contacts)
    set_tests_properties(reward_contacts_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "reward_contacts=ok cases=8960 banks=2 grant_pairs=42 frames=84 natural_route=0")
    add_test(NAME reward_frames_original COMMAND lezac_gameplay_api_test --reward-frames)
    set_tests_properties(reward_frames_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "reward_frames=ok cases=224 updates=448 reentry_reset=1 natural_route=0")
    add_test(NAME gran_actors_original COMMAND lezac_gameplay_api_test --gran-actors)
    set_tests_properties(gran_actors_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "gran_actors=ok loads=18 original_bank=6 controlled=12 actors=126 prior_links=9 natural_route=0")
    add_test(NAME level_loading_parity COMMAND lezac_gameplay_api_test --level-loading)
    set_tests_properties(level_loading_parity PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "level_loading=ok levels=7 loads=18 frames=144 natural_route=0")
    add_test(NAME hud_palette_tail_original COMMAND lezac_gameplay_api_test --hud-palette-tail)
    set_tests_properties(hud_palette_tail_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "hud_palette_tail=ok cases=2304 natural_gameplay=0")
    add_test(NAME flame_physical_planes_original COMMAND lezac_gameplay_api_test --flame-planes)
    set_tests_properties(flame_physical_planes_original PROPERTIES
        PASS_REGULAR_EXPRESSION "flame_physical_planes=ok cases=72 flagged_chains=40 natural_gameplay=0")
    add_test(NAME flame_spawners_original COMMAND lezac_gameplay_api_test --flame-spawners)
    set_tests_properties(flame_spawners_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "flame_spawners=ok cases=142 full_bank_tags=130 actors=1024 natural_gameplay=0")
    set_tests_properties(gameplay_owned_fixture_api flame_physical_planes_original PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy")
    add_test(NAME gameplay_live_no_fixture_bridge COMMAND lezac_cpp --debug-gameplay-live-ownership
        ${CMAKE_CURRENT_BINARY_DIR}/live-session-ownership)
    set_tests_properties(gameplay_live_no_fixture_bridge PROPERTIES TIMEOUT 15
        WORKING_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR} ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy")
    add_test(NAME flame_patterns_original COMMAND lezac_gameplay_api_test --flame-patterns)
    set_tests_properties(flame_patterns_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "flame_patterns=ok capacities=796 overlapping_passes=280 natural_gameplay=0")
    add_executable(lezac_frame_iteration_test tests/core/frame_iteration_test.cpp)
    target_link_libraries(lezac_frame_iteration_test PRIVATE lezac_core)
    add_test(NAME frame_iteration_unit COMMAND lezac_frame_iteration_test)
    set_tests_properties(frame_iteration_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "frame_iteration_unit=ok state_rejections=144 phase_boundaries=3 computed_irq_cases=3 irq_instructions=108 entry_rejections=4 full_entry_admission=1 post_render_admission=1 zero_budget=1 terminal_no_work=1 full_frame_claim=0 post_render_phases=4 post_render_irq_cases=1 post_render_irq_instructions=36 post_render_restart_controls=1")
    add_executable(lezac_frame_transient_queues_test tests/core/frame_transient_queues_test.cpp)
    target_link_libraries(lezac_frame_transient_queues_test PRIVATE lezac_core)
    add_test(NAME frame_transient_queues_unit COMMAND lezac_frame_transient_queues_test)
    set_tests_properties(frame_transient_queues_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "frame_transient_queues_unit=ok state_rejections=575 caller_boundaries=8 real_call_entries=3 computed_irq_cases=10")
    add_executable(lezac_transient_update_test tests/core/transient_update_test.cpp)
    target_link_libraries(lezac_transient_update_test PRIVATE lezac_core)
    add_executable(lezac_transient_removal_test tests/core/transient_removal_test.cpp)
    target_link_libraries(lezac_transient_removal_test PRIVATE lezac_core)
    add_test(NAME transient_removal_unit COMMAND lezac_transient_removal_test)
    set_tests_properties(transient_removal_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "transient_removal_unit=ok state_rejections=1110 boundaries=111 computed_irq_cases=10 partial_copy_irqs=2 copy_grant_controls=4")
    add_executable(lezac_transient_motion_test tests/core/transient_motion_test.cpp)
    target_link_libraries(lezac_transient_motion_test PRIVATE lezac_core)
    add_test(NAME transient_motion_unit COMMAND lezac_transient_motion_test)
    set_tests_properties(transient_motion_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "transient_motion_unit=ok state_rejections=324 boundaries=27 computed_irq_cases=27 entry_rejections=4 masked_irq=1")
    add_executable(lezac_frame_tail_test tests/core/frame_tail_test.cpp)
    target_link_libraries(lezac_frame_tail_test PRIVATE lezac_core)
    add_test(NAME frame_tail_unit COMMAND lezac_frame_tail_test)
    set_tests_properties(frame_tail_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "frame_tail_unit=ok state_rejections=1401 entry_rejection=1 masked_irq=1 nested_irq=1 zero_budget=1 terminal_no_work=1 divide_control=1")
    add_executable(lezac_frame_actor_pass_test tests/core/frame_actor_pass_test.cpp)
    target_link_libraries(lezac_frame_actor_pass_test PRIVATE lezac_core)
    add_test(NAME frame_actor_pass_unit COMMAND lezac_frame_actor_pass_test)
    if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU" AND CMAKE_SYSTEM_NAME STREQUAL "Linux"
            AND CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|amd64|AMD64)$")
        add_executable(lezac_actor_copy_control tools/actor_copy_control.cpp)
        target_link_libraries(lezac_actor_copy_control PRIVATE lezac_core)
        target_compile_options(lezac_actor_copy_control PRIVATE -O1)
        add_test(NAME actor_copy_words_control COMMAND lezac_actor_copy_control 200000 words)
        set_tests_properties(actor_copy_words_control PROPERTIES TIMEOUT 30
            PASS_REGULAR_EXPRESSION "actor_copy_control=ok iterations=200000 words=259 copies=400000")
        add_test(NAME actor_copy_variant_control COMMAND lezac_actor_copy_control 200000 variant)
        set_tests_properties(actor_copy_variant_control PROPERTIES TIMEOUT 30
            PASS_REGULAR_EXPRESSION "actor_variant_control=ok iterations=200000 snapshot_bytes=.*phases=3 mutable_callee=1")
    endif()
    set_tests_properties(frame_actor_pass_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "frame_actor_pass_unit=ok state_rejections=8350 phase_controls=3 entry_rejection=1 masked_irq=1 zero_budget=1 terminal_controls=2 caller_boundaries=50 skipped_post_controls=4 boss_boundaries=443 boss_irq_controls=2 nonplayer_return_controls=8 boss_history_controls=1335 caller_history_controls=157 actor_history_controls=1 player_setup_controls=22 player_cap_controls=5 caller_stack_controls=401 timer_history_controls=9")
    add_executable(lezac_player_post_test tests/core/player_post_test.cpp)
    target_link_libraries(lezac_player_post_test PRIVATE lezac_core)
    add_test(NAME player_post_unit COMMAND lezac_player_post_test)
    set_tests_properties(player_post_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "player_post_unit=ok state_rejections=21 entry_rejection=1 masked_irq=1 zero_budget=1 terminal_no_work=1 far_return_controls=2 foreign_return_controls=2 nested_return_controls=31 caller_endpoint_controls=8")
    add_executable(lezac_actor_replay_test tests/core/actor_replay_test.cpp)
    target_link_libraries(lezac_actor_replay_test PRIVATE lezac_core)
    add_test(NAME actor_replay_unit COMMAND lezac_actor_replay_test)
    add_executable(lezac_actor_update_test tests/core/actor_update_test.cpp)
    target_link_libraries(lezac_actor_update_test PRIVATE lezac_core)
    add_test(NAME actor_update_unit COMMAND lezac_actor_update_test)
    set_tests_properties(actor_update_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_update_unit=ok state_rejections=18 entry_rejection=1 masked_irq=1 zero_budget=1 terminal_no_work=1")
    add_executable(lezac_player_motion_test tests/core/player_motion_test.cpp)
    target_link_libraries(lezac_player_motion_test PRIVATE lezac_core)
    add_test(NAME player_motion_unit COMMAND lezac_player_motion_test)
    set_tests_properties(player_motion_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "player_motion_unit=ok state_rejections=9 entry_rejection=1 masked_irq=1 zero_budget=1")
    add_executable(lezac_nonplayer_loop_test tests/core/nonplayer_loop_test.cpp)
    target_link_libraries(lezac_nonplayer_loop_test PRIVATE lezac_core)
    add_test(NAME nonplayer_loop_unit COMMAND lezac_nonplayer_loop_test)
    set_tests_properties(nonplayer_loop_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "nonplayer_loop_unit=ok entry_state_rejections=9 masked_irq=1 empty_loop=1 terminal_gate=1")
    add_executable(lezac_actor_motion_prefix_test
        tests/core/actor_motion_prefix_test.cpp
        tests/core/actor_motion_prefix_reference.cpp)
    target_link_libraries(lezac_actor_motion_prefix_test PRIVATE lezac_core)
    add_test(NAME nonplayer_motion_unit COMMAND lezac_actor_motion_prefix_test)
    set_tests_properties(nonplayer_motion_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "nonplayer_motion_unit=ok friction_min_word=1 landing_facing=1 precise_divide_fault=1 input_preserved=1.*ground_sweeps=393216 original_ledge_cases=1050 gravity_endpoints=393216")
    add_executable(lezac_actor_motion_test tests/core/actor_motion_test.cpp)
    target_link_libraries(lezac_actor_motion_test PRIVATE lezac_core)
    add_test(NAME actor_motion_unit COMMAND lezac_actor_motion_test)
    set_tests_properties(actor_motion_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_motion_unit=ok entry_state_rejections=9 masked_irq=1 precise_divide_fault=1 helper_return_boundaries=6 behavior_handoff_control=1")
    add_executable(lezac_actor_steering_vector_test tests/core/actor_steering_vector_test.cpp)
    target_link_libraries(lezac_actor_steering_vector_test PRIVATE lezac_core)
    add_test(NAME actor_steering_vector_unit COMMAND lezac_actor_steering_vector_test)
    set_tests_properties(actor_steering_vector_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_steering_vector_unit=ok original_examples=5")
    add_executable(lezac_actor_steering_test tests/core/actor_steering_test.cpp)
    target_link_libraries(lezac_actor_steering_test PRIVATE lezac_core)
    add_test(NAME actor_steering_unit COMMAND lezac_actor_steering_test)
    set_tests_properties(actor_steering_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_steering_unit=ok entry_state_rejections=7 masked_irq=1 invalid_delta=1")
    add_executable(lezac_actor_expiry_test tests/core/actor_expiry_test.cpp)
    target_link_libraries(lezac_actor_expiry_test PRIVATE lezac_core)
    add_test(NAME actor_expiry_unit COMMAND lezac_actor_expiry_test)
    set_tests_properties(actor_expiry_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_expiry_unit=ok entry_state_rejections=6 masked_irq=1 copy_grants=3")
    add_executable(lezac_actor_tile_flags_test tests/core/actor_tile_flags_test.cpp)
    target_link_libraries(lezac_actor_tile_flags_test PRIVATE lezac_core)
    add_test(NAME actor_tile_flags_unit COMMAND lezac_actor_tile_flags_test)
    set_tests_properties(actor_tile_flags_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_tile_flags_unit=ok entry_state_rejections=7 masked_irq=1")
    add_executable(lezac_actor_finish_test tests/core/actor_finish_test.cpp)
    target_link_libraries(lezac_actor_finish_test PRIVATE lezac_core)
    add_test(NAME actor_finish_unit COMMAND lezac_actor_finish_test)
    set_tests_properties(actor_finish_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_finish_unit=ok entry_rejections=5 constructor_profiles=14 profile_rejections=70 irq_rejections=6 borrowed_ds=1 live_stack=1")
    add_executable(lezac_actor_contact_test tests/core/actor_contact_test.cpp)
    target_link_libraries(lezac_actor_contact_test PRIVATE lezac_core)
    add_test(NAME actor_contact_unit COMMAND lezac_actor_contact_test)
    set_tests_properties(actor_contact_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_contact_unit=ok entry_rejections=5 constructor_profiles=12 profile_rejections=60 irq_rejections=10 live_stack=1")
    add_executable(lezac_actor_precontact_test tests/core/actor_precontact_test.cpp)
    target_link_libraries(lezac_actor_precontact_test PRIVATE lezac_core)
    add_test(NAME actor_precontact_unit COMMAND lezac_actor_precontact_test)
    set_tests_properties(actor_precontact_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_precontact_unit=ok entry_rejections=5 live_stack=1 masked_irq_rejected=1 full_prefix_constructor=1 constructor_profiles=10 profile_rejections=50")
    add_executable(lezac_frame_actor_entry_test tests/core/frame_actor_entry_test.cpp)
    target_link_libraries(lezac_frame_actor_entry_test PRIVATE lezac_core)
    add_test(NAME frame_actor_entry_unit COMMAND lezac_frame_actor_entry_test)
    set_tests_properties(frame_actor_entry_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "frame_actor_entry_unit=ok entry_rejections=5 full_prefix_constructor=1")
    add_executable(lezac_frame_prefix_test tests/core/frame_prefix_test.cpp)
    target_link_libraries(lezac_frame_prefix_test PRIVATE lezac_core)
    add_test(NAME frame_prefix_unit COMMAND lezac_frame_prefix_test)
    set_tests_properties(frame_prefix_unit PROPERTIES PASS_REGULAR_EXPRESSION "frame_prefix_unit=ok entry_rejections=5 stage_handoffs=3")
    add_executable(lezac_frame_waiting_test tests/core/frame_waiting_test.cpp)
    target_link_libraries(lezac_frame_waiting_test PRIVATE lezac_core)
    add_test(NAME frame_waiting_unit COMMAND lezac_frame_waiting_test)
    set_tests_properties(frame_waiting_unit PROPERTIES PASS_REGULAR_EXPRESSION "frame_waiting_unit=ok entry_rejections=5")
    add_executable(lezac_ammo_hud_test tests/core/ammo_hud_test.cpp)
    target_link_libraries(lezac_ammo_hud_test PRIVATE lezac_core)
    add_test(NAME ammo_hud_unit COMMAND lezac_ammo_hud_test)
    set_tests_properties(ammo_hud_unit PROPERTIES PASS_REGULAR_EXPRESSION "ammo_hud_unit=ok entry_rejections=6")
    add_executable(lezac_ammo_hud_renderer_test tests/rendering/ammo_hud_original_test.cpp)
    target_link_libraries(lezac_ammo_hud_renderer_test PRIVATE lezac_rendering)
    add_executable(lezac_reserve_hud_test tests/core/reserve_hud_test.cpp)
    target_link_libraries(lezac_reserve_hud_test PRIVATE lezac_core)
    add_test(NAME reserve_hud_unit COMMAND lezac_reserve_hud_test)
    set_tests_properties(reserve_hud_unit PROPERTIES PASS_REGULAR_EXPRESSION "reserve_hud_unit=ok entry_rejections=3")
    add_executable(lezac_reserve_hud_renderer_test tests/rendering/reserve_hud_original_test.cpp)
    target_link_libraries(lezac_reserve_hud_renderer_test PRIVATE lezac_rendering)
    add_executable(lezac_frame_spawner_test tests/core/frame_spawner_test.cpp)
    target_link_libraries(lezac_frame_spawner_test PRIVATE lezac_core)
    add_test(NAME frame_spawner_unit COMMAND lezac_frame_spawner_test)
    set_tests_properties(frame_spawner_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "frame_spawner_unit=ok entry_rejections=3 empty_dispatches=7")
    add_executable(lezac_frame_active_live_test tests/core/frame_active_live_test.cpp)
    target_link_libraries(lezac_frame_active_live_test PRIVATE lezac_core)
    add_executable(lezac_frame_prefix_live_test tests/core/frame_active_live_test.cpp)
    target_link_libraries(lezac_frame_prefix_live_test PRIVATE lezac_core)
    target_compile_definitions(lezac_frame_prefix_live_test PRIVATE LEZAC_TEST_FRAME_PREFIX=1)
    add_executable(lezac_frame_iteration_live_test tests/core/frame_active_live_test.cpp)
    target_link_libraries(lezac_frame_iteration_live_test PRIVATE lezac_core)
    target_compile_definitions(lezac_frame_iteration_live_test PRIVATE LEZAC_TEST_FRAME_ITERATION=1)
    add_executable(lezac_vga_dac_writer_test tests/core/vga_dac_writer_test.cpp)
    target_link_libraries(lezac_vga_dac_writer_test PRIVATE lezac_core)
    add_test(NAME vga_dac_writer_unit COMMAND lezac_vga_dac_writer_test)
    add_executable(lezac_frame_active_test tests/core/frame_active_test.cpp)
    target_link_libraries(lezac_frame_active_test PRIVATE lezac_core)
    add_test(NAME frame_active_unit COMMAND lezac_frame_active_test)
    set_tests_properties(frame_active_unit PROPERTIES PASS_REGULAR_EXPRESSION "frame_active_unit=ok render_irq_cases=5")
    add_executable(lezac_frame_render_test tests/core/frame_render_test.cpp)
    target_link_libraries(lezac_frame_render_test PRIVATE lezac_core)
    add_test(NAME frame_render_unit COMMAND lezac_frame_render_test)
    set_tests_properties(frame_render_unit PROPERTIES PASS_REGULAR_EXPRESSION "frame_render_unit=ok entry_rejections=3")
    add_executable(lezac_frame_world_raster_test tests/core/frame_world_raster_test.cpp)
    target_link_libraries(lezac_frame_world_raster_test PRIVATE lezac_core)
    add_test(NAME frame_world_raster_unit COMMAND lezac_frame_world_raster_test)
    set_tests_properties(frame_world_raster_unit PROPERTIES PASS_REGULAR_EXPRESSION "frame_world_raster_unit=ok rejections=5")
    add_executable(lezac_frame_view_copy_test tests/core/frame_view_copy_test.cpp)
    target_link_libraries(lezac_frame_view_copy_test PRIVATE lezac_core)
    add_test(NAME frame_view_copy_unit COMMAND lezac_frame_view_copy_test)
    set_tests_properties(frame_view_copy_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "frame_view_copy_unit=ok rejections=7")
    add_executable(lezac_frame_camera_test tests/core/frame_camera_test.cpp)
    target_link_libraries(lezac_frame_camera_test PRIVATE lezac_core)
    add_test(NAME frame_camera_unit COMMAND lezac_frame_camera_test)
    add_executable(lezac_player_start_test tests/core/player_start_test.cpp)
    add_executable(lezac_gran_group_original_test tests/gameplay/gran_group_original_test.cpp)
    target_link_libraries(lezac_gran_group_original_test PRIVATE lezac_resources)
    add_executable(lezac_actor_animation_test tests/core/actor_animation_test.cpp)
    add_executable(lezac_boss_links_test tests/core/boss_links_test.cpp)
    target_link_libraries(lezac_boss_links_test PRIVATE lezac_core)
    add_test(NAME boss_links_unit COMMAND lezac_boss_links_test)
    set_tests_properties(boss_links_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "boss_links_unit=ok entry_rejections=3 unknown_segment_rejected=1")
    target_link_libraries(lezac_actor_animation_test PRIVATE lezac_core)
    add_test(NAME actor_animation_unit COMMAND lezac_actor_animation_test)
    set_tests_properties(actor_animation_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_animation_unit=ok entry_rejections=3 oversized_copy_rejected=1 zero_copy_stalls=1")
    target_link_libraries(lezac_player_start_test PRIVATE lezac_core)
    add_test(NAME player_start_unit COMMAND lezac_player_start_test)
    set_tests_properties(player_start_unit PROPERTIES PASS_REGULAR_EXPRESSION "player_start_unit=ok entry_rejections=3")
    set_tests_properties(frame_camera_unit PROPERTIES PASS_REGULAR_EXPRESSION "frame_camera_unit=ok entry_rejections=3")
    add_executable(lezac_frame_display_test tests/core/frame_display_test.cpp)
    target_link_libraries(lezac_frame_display_test PRIVATE lezac_core)
    add_test(NAME frame_display_unit COMMAND lezac_frame_display_test)
    set_tests_properties(frame_display_unit PROPERTIES PASS_REGULAR_EXPRESSION "frame_display_edges=ok boundaries=654")
    add_test(NAME frame_pacing_calculation_unit COMMAND lezac_frame_display_test --composition)
    add_test(NAME full_pacing_unit COMMAND lezac_frame_display_test --pacing)
    set_tests_properties(full_pacing_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "frame_pacing_operation_edges=ok eligible_boundaries=1037 masked_boundaries=1")
    set_tests_properties(frame_pacing_calculation_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "frame_pacing_calculation_edges=ok boundaries=1008")
    add_executable(lezac_frame_clock_test tests/core/frame_clock_test.cpp)
    add_executable(lezac_pacing_device_clock_test tests/core/pacing_device_clock_test.cpp)
    add_executable(lezac_crt_keyboard_test tests/core/crt_keyboard_test.cpp)
    add_executable(lezac_keyboard_irq_test tests/core/keyboard_irq_test.cpp)
    add_executable(lezac_keyboard_controller_test tests/core/keyboard_controller_test.cpp)
    add_executable(lezac_game_keyboard_test tests/core/game_keyboard_test.cpp)
    add_executable(lezac_frame_hud_test tests/core/frame_hud_test.cpp)
    add_executable(lezac_frame_foreground_test tests/core/frame_foreground_test.cpp)
    target_link_libraries(lezac_frame_foreground_test PRIVATE lezac_core)
    target_link_libraries(lezac_frame_hud_test PRIVATE lezac_core)
    add_test(NAME frame_hud_unit COMMAND lezac_frame_hud_test)
    set_tests_properties(frame_hud_unit PROPERTIES PASS_REGULAR_EXPRESSION "frame_hud_unit=ok string_budget_cases=8")
    target_link_libraries(lezac_game_keyboard_test PRIVATE lezac_core)
    add_test(NAME game_keyboard_unit COMMAND lezac_game_keyboard_test)
    set_tests_properties(game_keyboard_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "game_keyboard_unit=ok cases=10 timer_boundaries=445 masked_boundaries=26")
    target_link_libraries(lezac_crt_keyboard_test PRIVATE lezac_core)
    target_link_libraries(lezac_keyboard_irq_test PRIVATE lezac_core)
    target_link_libraries(lezac_keyboard_controller_test PRIVATE lezac_core)
    add_test(NAME keyboard_controller_unit COMMAND lezac_keyboard_controller_test)
    set_tests_properties(keyboard_controller_unit PROPERTIES PASS_REGULAR_EXPRESSION "keyboard_controller_unit=ok")
    add_test(NAME keyboard_irq_unit COMMAND lezac_keyboard_irq_test)
    set_tests_properties(keyboard_irq_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "keyboard_irq_unit=ok zero_budget=1 pause_handoff=1 pause_resume=1 invalid_entry=1 invalid_ring=1")
    add_test(NAME crt_keyboard_unit COMMAND lezac_crt_keyboard_test)
    set_tests_properties(crt_keyboard_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "crt_keyboard_unit=ok timer_boundaries=91 masked_boundaries=5")
    target_link_libraries(lezac_pacing_device_clock_test PRIVATE lezac_core)
    add_test(NAME pacing_device_clock_unit COMMAND lezac_pacing_device_clock_test)
    set_tests_properties(pacing_device_clock_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "pacing_device_clock_unit=ok callback_kinds=5 profile_rejections=12")
    target_link_libraries(lezac_frame_clock_test PRIVATE lezac_core)
    add_test(NAME frame_clock_unit COMMAND lezac_frame_clock_test)
    set_tests_properties(frame_clock_unit PROPERTIES PASS_REGULAR_EXPRESSION "frame_clock_edges=ok foreground_boundaries=30")
    add_executable(lezac_pic_work_clock_test tests/core/pic_work_clock_test.cpp)
    target_link_libraries(lezac_pic_work_clock_test PRIVATE lezac_core)
    add_test(NAME pic_work_clock_unit COMMAND lezac_pic_work_clock_test)
    set_tests_properties(pic_work_clock_unit PROPERTIES PASS_REGULAR_EXPRESSION "pic_work_clock_unit=ok")
    add_executable(lezac_interruptible_dos_time_test tests/core/interruptible_dos_time_test.cpp)
    target_link_libraries(lezac_interruptible_dos_time_test PRIVATE lezac_core)
    add_test(NAME interruptible_dos_time_unit COMMAND lezac_interruptible_dos_time_test)
    set_tests_properties(interruptible_dos_time_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "interruptible_dos_time_edges=ok")
    add_executable(lezac_dos_time_test tests/core/dos_time_test.cpp)
    target_link_libraries(lezac_dos_time_test PRIVATE lezac_core)
    add_test(NAME dos_time_unit COMMAND lezac_dos_time_test)
    set_tests_properties(dos_time_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "dos_time_unit=ok")
    add_executable(lezac_timer_irq_test tests/core/timer_irq_test.cpp)
    target_link_libraries(lezac_timer_irq_test PRIVATE lezac_core)
    add_executable(lezac_timer_irq_natural_test tests/core/timer_irq_natural_test.cpp)
    target_link_libraries(lezac_timer_irq_natural_test PRIVATE lezac_core)
    add_executable(lezac_sound_interrupt_runtime_test tests/sound/sound_interrupt_runtime_test.cpp
        src/sound/sound_engine.cpp src/sound/sound_interrupt_runtime.cpp)
    target_link_libraries(lezac_sound_interrupt_runtime_test PRIVATE lezac_resources)
    add_test(NAME sound_interrupt_runtime COMMAND lezac_sound_interrupt_runtime_test ${CMAKE_CURRENT_SOURCE_DIR}/PROEFS.SON)
    set_tests_properties(sound_interrupt_runtime PROPERTIES
        PASS_REGULAR_EXPRESSION "sound_interrupt_runtime=ok cases=13858")
    add_executable(lezac_startup_timing_test tests/core/startup_timing_test.cpp)
    target_link_libraries(lezac_startup_timing_test PRIVATE lezac_resources)
    add_test(NAME startup_timing_original COMMAND lezac_startup_timing_test
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/startup_timing")
    set_tests_properties(startup_timing_original PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "startup_timing_original=ok inputs=65536 accepted=299 functions=10 service_events=55 natural_startup=0 whole_game_parity=0")
    add_executable(lezac_pattern_fill_test tests/rendering/pattern_fill_test.cpp)
    target_link_libraries(lezac_pattern_fill_test PRIVATE lezac_rendering)
    add_test(NAME pattern_fill_unit COMMAND lezac_pattern_fill_test)
    set_tests_properties(pattern_fill_unit PROPERTIES
        TIMEOUT 180 ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^pattern_fill=ok patterns=6400 compared_pixels=409600000 budgets=9 original_cursor_cases=3 semantic_stages=3 invalid_inputs=6 timing_claim=0")
    add_executable(lezac_canvas_palette_test tests/rendering/canvas_palette_test.cpp src/diagnostics/frame_inspector.cpp)
    target_link_libraries(lezac_canvas_palette_test PRIVATE lezac_rendering)
    add_test(NAME canvas_palette_unit COMMAND lezac_canvas_palette_test)
    set_tests_properties(canvas_palette_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "canvas_palette=ok indices=256 pixels=64000 rgb_preserved=1 ownership_preserved=1 clip_preserved=1 idempotent=1")
    add_executable(lezac_crt_delay_test tests/core/crt_delay_test.cpp)
    target_link_libraries(lezac_crt_delay_test PRIVATE lezac_resources)
    add_test(NAME crt_delay_original COMMAND lezac_crt_delay_test
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/crt_delay")
    set_tests_properties(crt_delay_original PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "crt_delay_original=ok cases=17 snapshots=758 replay_modes=2 original_dispatches=13273201 natural_clock=0")
    add_executable(lezac_crt_calibration_test tests/core/crt_calibration_test.cpp)
    target_link_libraries(lezac_crt_calibration_test PRIVATE lezac_core)
    add_test(NAME crt_calibration_original COMMAND lezac_crt_calibration_test)
    set_tests_properties(crt_calibration_original PROPERTIES
        TIMEOUT 120 ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy")
    add_executable(lezac_crt_startup_clock_test tests/core/crt_startup_clock_test.cpp)
    target_link_libraries(lezac_crt_startup_clock_test PRIVATE lezac_core)
    add_test(NAME crt_startup_clock_original COMMAND lezac_crt_startup_clock_test)
    set_tests_properties(crt_startup_clock_original PROPERTIES
        TIMEOUT 180 ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy")
    add_executable(lezac_frame_pacing_test tests/core/frame_pacing_test.cpp)
    target_link_libraries(lezac_frame_pacing_test PRIVATE lezac_resources)
    add_test(NAME frame_pacing_original COMMAND lezac_frame_pacing_test
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/frame_pacing")
    set_tests_properties(frame_pacing_original PROPERTIES
        PASS_REGULAR_EXPRESSION "frame_pacing_original=ok counter_inputs=65536 elapsed_inputs=65536 feedback_cases=240 natural_frames=294 measurements=8 live_clock_integrated=0")
    add_executable(lezac_cpp23_contract_test tests/core/cpp23_contract_test.cpp)
    add_test(NAME cpp23_standard_contract COMMAND lezac_cpp23_contract_test)
    add_executable(lezac_sdl_display_ownership_test
        tests/rendering/sdl_display_ownership_test.cpp src/rendering/sdl_display.cpp)
    target_include_directories(lezac_sdl_display_ownership_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    target_link_libraries(lezac_sdl_display_ownership_test PRIVATE SDL3::Headers)
    add_test(NAME sdl_display_ownership COMMAND lezac_sdl_display_ownership_test)
    add_executable(lezac_sdl_display_readback_test
        tests/rendering/sdl_display_readback_test.cpp src/rendering/sdl_display.cpp src/app/sdl_runtime.cpp)
    target_include_directories(lezac_sdl_display_readback_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    target_link_libraries(lezac_sdl_display_readback_test PRIVATE SDL3::SDL3-shared)
    target_compile_definitions(lezac_sdl_display_readback_test PRIVATE SDL_MAIN_HANDLED SDL_RenderPresent=lezacTestPresent)
    if(WIN32)
        add_dependencies(lezac_sdl_display_readback_test lezac_sdl3_runtime)
    endif()
    add_test(NAME sdl_display_readback COMMAND lezac_sdl_display_readback_test)
    set_tests_properties(sdl_display_readback PROPERTIES
        WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/startup_rng_original"
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_VIDEO_DRIVER=dummy;SDL_AUDIODRIVER=dummy;SDL_AUDIO_DRIVER=dummy;SDL_RENDER_DRIVER=software"
        PASS_REGULAR_EXPRESSION "sdl_display_readback=ok frames=3 rgb_pixels=1728000")
    add_executable(lezac_sdl_audio_output_test
        tests/sound/sdl_audio_output_test.cpp src/sound/sdl_audio_output.cpp)
    target_include_directories(lezac_sdl_audio_output_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    target_link_libraries(lezac_sdl_audio_output_test PRIVATE SDL3::Headers)
    add_test(NAME sdl_audio_output_ownership COMMAND lezac_sdl_audio_output_test)
    set_tests_properties(cpp23_standard_contract sdl_display_ownership sdl_audio_output_ownership PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy")

    add_executable(lezac_governed_loop_test tests/app/governed_loop_test.cpp)
    target_link_libraries(lezac_governed_loop_test PRIVATE lezac_app_loop)
    add_test(NAME governed_loop_unit COMMAND lezac_governed_loop_test)
    set_tests_properties(governed_loop_unit PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "governed_loop=ok cadence=1 rollover=1 cap_boundaries=4 stop_boundaries=3 quit_boundaries=2 exceptions=2 stats_reset=1")

    add_executable(lezac_records_return_test tests/ui/records_return_test.cpp)
    target_link_libraries(lezac_records_return_test PRIVATE lezac_ui)
    add_test(NAME records_return_unit COMMAND lezac_records_return_test)
    set_tests_properties(records_return_unit PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^records_return=ok cases=1920 languages=2 acknowledgement_keys=40 clocks=4 prior_menu_states=3 immediate_player_choices=2 language_restart=2 whole_game_parity=0")
    add_executable(lezac_end_run_return_test tests/ui/end_run_return_test.cpp)
    target_link_libraries(lezac_end_run_return_test PRIVATE lezac_ui)
    add_test(NAME end_run_return_unit COMMAND lezac_end_run_return_test)
    set_tests_properties(end_run_return_unit PROPERTIES
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^end_run_return=ok cases=192 languages=2 clocks=4 reasons=2 configured_players=2 prior_title_states=3 acknowledgements=2 language_restart=4 whole_game_parity=0")
    add_executable(lezac_original_end_run_test tests/ui/original_end_run_test.cpp)
    target_link_libraries(lezac_original_end_run_test PRIVATE lezac_ui)
    add_test(NAME original_end_run COMMAND lezac_original_end_run_test
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures"
        "${CMAKE_CURRENT_BINARY_DIR}/original-end-run")
    set_tests_properties(original_end_run PROPERTIES
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        # The intentional failed-save warning precedes the completion line.
        PASS_REGULAR_EXPRESSION "original_end_run=ok flows=8 compared_saved_bytes=1472 signed_cases=49 acknowledgement=1 zero_pending=1 both_slots=1 stable_ties=1 prefix_preserved=1 final_main=1 retry=1 p2_recheck=1 rank8_memory_claim=0 settled_return=1 retained_commit_bytes=1472")
    add_executable(lezac_record_adjacent_memory_test tests/ui/record_adjacent_memory_test.cpp)
    target_link_libraries(lezac_record_adjacent_memory_test PRIVATE lezac_ui)
    add_test(NAME record_adjacent_original COMMAND lezac_record_adjacent_memory_test
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures"
        "${CMAKE_CURRENT_BINARY_DIR}/record-adjacent-original")
    set_tests_properties(record_adjacent_original PROPERTIES
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy")
    add_test(NAME record_adjacent_app COMMAND lezac_cpp --debug-record-adjacent-memory
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures"
        "${CMAKE_CURRENT_BINARY_DIR}/record-adjacent-app")
    set_tests_properties(record_adjacent_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^record_adjacent_app=ok cases=2 sdl_commits=2 owned_span_bytes=13 compared_saved_bytes=184 inspected_frames=4 rank7_control=1 interrupt_dispatch_claim=0 frame_timing_claim=0 whole_game_parity=0")
    add_executable(lezac_screen_clear_test tests/rendering/screen_clear_test.cpp)
    target_link_libraries(lezac_screen_clear_test PRIVATE lezac_rendering)
    add_test(NAME screen_clear_original COMMAND lezac_screen_clear_test
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures"
        "${CMAKE_CURRENT_BINARY_DIR}/screen-clear-original")
    set_tests_properties(screen_clear_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy")
    add_executable(lezac_record_entry_page_test tests/rendering/record_entry_page_test.cpp)
    target_link_libraries(lezac_record_entry_page_test PRIVATE lezac_rendering)
    add_test(NAME record_entry_page_original COMMAND lezac_record_entry_page_test
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures"
        "${CMAKE_CURRENT_BINARY_DIR}/record-entry-page-original")
    set_tests_properties(record_entry_page_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^record_entry_page=ok original_frames=8 compared_pixels=1024000 differing_pixels=0 masks=0 literal_space=1 saved_bytes=184 escape_ignored=1 background_rng_calls=8 timing_parity=0 end_flow_parity=0")
    add_executable(lezac_records_page_test tests/rendering/records_page_test.cpp)
    target_link_libraries(lezac_records_page_test PRIVATE lezac_rendering)
    add_test(NAME records_page_original COMMAND lezac_records_page_test
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures"
        "${CMAKE_CURRENT_BINARY_DIR}/records-page-original")
    set_tests_properties(records_page_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^records_page=ok original_frames=2 compared_pixels=256000 differing_pixels=0 masks=0 raw_roundtrips=2 input_cases=40 layout_preserved=1 timing_parity=0")
    add_executable(lezac_end_screen_test tests/rendering/end_screen_test.cpp)
    target_link_libraries(lezac_end_screen_test PRIVATE lezac_rendering)
    add_test(NAME end_screen_original COMMAND lezac_end_screen_test
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures"
        "${CMAKE_CURRENT_BINARY_DIR}/end-screen-original")
    set_tests_properties(end_screen_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^end_screen=ok original_frames=2 compared_pixels=128000 differing_pixels=0 masks=0 score_cases=8 rng_calls=8 timing_parity=0")

    add_executable(lezac_sound_shared_cursor_test tests/sound/sound_shared_cursor_test.cpp
        src/sound/sound_engine.cpp src/sound/sound_interrupt_runtime.cpp src/resources/binary.cpp)
    target_include_directories(lezac_sound_shared_cursor_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME sound_shared_cursor COMMAND lezac_sound_shared_cursor_test)
    set_tests_properties(sound_shared_cursor PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^sound_shared_cursor=ok priority_cases=131072 scratch_writes=131072 rejected_requests_counted=1 default_counting=0 opt_in_bounded=1 original_runtime_claim=0")
    add_executable(lezac_timed_seed_isolation_test tests/gameplay/timed_seed_isolation_test.cpp)
    target_include_directories(lezac_timed_seed_isolation_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME timed_seed_isolation
        COMMAND lezac_timed_seed_isolation_test ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/timed_actor_writeback_original.bin)
    set_tests_properties(timed_seed_isolation PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^timed_seed_isolation=ok cases=1184 corpse_cases=592 raw_timer_boundaries=1 production_storage=1 full_app=0")
    add_executable(lezac_clocked_sound_test tests/sound/clocked_sound_test.cpp
        src/sound/sound_engine.cpp src/sound/sound_interrupt_runtime.cpp)
    target_link_libraries(lezac_clocked_sound_test PRIVATE lezac_resources)
    add_test(NAME clocked_sound
        COMMAND lezac_clocked_sound_test ${CMAKE_CURRENT_SOURCE_DIR}/PROEFS.SON)
    set_tests_properties(clocked_sound PROPERTIES PASS_REGULAR_EXPRESSION
        "clocked_sound=ok boundaries=1000 trajectories=16 terminal_order=1 priority_lifetime=1 ignored_commands=2 replacement_phase=1 period_zero=1 catchup_states=136 active_tail=1 long_stalls=2 sustained_tone=1 skipped_pcm_claim=0 native_timing_claim=0")
    add_executable(lezac_sdl3_runtime_test tests/app/sdl3_runtime_test.cpp src/app/sdl_runtime.cpp)
    target_compile_definitions(lezac_sdl3_runtime_test PRIVATE SDL_MAIN_HANDLED)
    target_link_libraries(lezac_sdl3_runtime_test PRIVATE lezac_sound)
    if(WIN32)
        add_dependencies(lezac_sdl3_runtime_test lezac_sdl3_runtime)
    endif()
    add_test(NAME sdl3_runtime_silent COMMAND lezac_sdl3_runtime_test)
    set_tests_properties(sdl3_runtime_silent PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;SDL_AUDIO_DRIVER=invalid-audio;SDL_VIDEO_DRIVER=invalid-video"
        PASS_REGULAR_EXPRESSION "sdl3_runtime=ok audio=dummy video=dummy stream_opens=3")

    add_test(NAME clocked_sound_app COMMAND lezac_cpp --debug-clocked-sound
        "${CMAKE_CURRENT_BINARY_DIR}/clocked-sound-checks")
    set_tests_properties(clocked_sound_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "clocked_sound_app=ok menu=1 pause=1 pending_priority=1 terminal_order=1 rollover=1 replay_clock=1 bounded_queue=1 frames=2 long_stall=1 bounded_tail=4410 native_timing_claim=0 device_enabled=1 audio=dummy")
    add_test(NAME clocked_sound_no_device COMMAND lezac_cpp --debug-clocked-sound-no-device)
    set_tests_properties(clocked_sound_no_device PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "clocked_sound_app=ok menu=1 pause=1 pending_priority=1 terminal_order=1 rollover=1 replay_clock=1 bounded_queue=1 frames=2 long_stall=1 bounded_tail=4410 native_timing_claim=0 device_enabled=0 audio=dummy")
    foreach(clock_state IN ITEMS menu pause)
        add_test(NAME clocked_sound_live_${clock_state}
            COMMAND lezac_cpp --debug-clocked-sound-live ${clock_state}
                    "${CMAKE_CURRENT_BINARY_DIR}/clocked-sound-checks")
        set_tests_properties(clocked_sound_live_${clock_state} PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 15
            ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "clocked_sound_live=ok state=${clock_state} independent_clock=1 gameplay_ticks=0 sweep_stopped=1 bounded_queue=1 frame_inspection=1 native_timing_claim=0 audio=dummy")
        add_test(NAME clocked_sound_live_${clock_state}_stalled
            COMMAND lezac_cpp --debug-clocked-sound-live ${clock_state}
                    "${CMAKE_CURRENT_BINARY_DIR}/clocked-sound-checks" --stall-at-deadline)
        set_tests_properties(clocked_sound_live_${clock_state}_stalled PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 15
            ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "clocked_sound_live=ok state=${clock_state} .*deadline_service=1 elapsed_ms=[0-9]+ advanced_samples=[0-9]+ advanced_interrupts=[0-9]+ stalled_deadline=1")
    endforeach()
    add_executable(lezac_sound_pitch_test tests/sound/sound_pitch_test.cpp
        src/sound/sound_engine.cpp src/sound/sound_interrupt_runtime.cpp src/resources/binary.cpp)
    target_include_directories(lezac_sound_pitch_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME sound_pitch COMMAND lezac_sound_pitch_test)
    set_tests_properties(sound_pitch PROPERTIES PASS_REGULAR_EXPRESSION
        "sound_pitch=ok frequencies=65536 pcm_cases=10 ignored_command_states=3 cursor_playback=1 direct_sweep=1 original_runtime_claim=0")
    add_executable(lezac_sound_interrupt_test tests/sound/sound_interrupt_test.cpp
        src/sound/sound_engine.cpp src/sound/sound_interrupt_runtime.cpp)
    target_link_libraries(lezac_sound_interrupt_test PRIVATE lezac_resources)
    add_test(NAME sound_interrupt
        COMMAND lezac_sound_interrupt_test ${CMAKE_CURRENT_SOURCE_DIR}/PROEFS.SON)
    set_tests_properties(sound_interrupt PROPERTIES PASS_REGULAR_EXPRESSION
        "sound_interrupt=ok phase_cases=16777216 bank_cases=8320 direct_cases=149445 inactive_cases=65536 priority_cases=65536 trajectories=14 observed_seed_ticks=8")

    add_executable(lezac_main_menu_test tests/ui/main_menu_test.cpp src/app/input_mapper.cpp)
    target_link_libraries(lezac_main_menu_test PRIVATE lezac_ui lezac_rendering SDL3::Headers)
    add_test(NAME main_menu_models COMMAND lezac_main_menu_test)
    set_tests_properties(main_menu_models PROPERTIES PASS_REGULAR_EXPRESSION "main_menu=ok cells=9 first_y=77 trail=5 languages=2 timing=1 consumed_keys=1 rollover=1 buffered_keys=1 ignored_choices=33 readiness_modes=3 consumed_enter=1 fresh_choices=2 accepted_choices=7 character_translation=1 case_cancel=1 keypad_locks=1 legacy_aliases=3 physical_controls_unchanged=1 control_noncharacters=15 enhanced_function_keys=2 alt_decimal_cases=512 alt_release=1 alt_overlap=1 keypad_alt_filtered=6 keypad_control_filtered=5 alt_decimal_zero=1 control_keypad_enter=1")
    add_executable(lezac_ui_components_test tests/ui/ui_components_test.cpp)
    target_link_libraries(lezac_ui_components_test PRIVATE lezac_ui)
    add_test(NAME ui_components COMMAND lezac_ui_components_test)
    set_tests_properties(ui_components PROPERTIES PASS_REGULAR_EXPRESSION "^ui_components=ok input=1 records=1 timing=1 callback_order=1 rng_order=1")

    add_executable(lezac_information_test tests/ui/information_test.cpp)
    target_link_libraries(lezac_information_test PRIVATE lezac_ui)
    add_test(NAME information_pages COMMAND lezac_information_test)

    add_executable(lezac_abort_run_test tests/ui/abort_run_test.cpp)
    target_link_libraries(lezac_abort_run_test PRIVATE lezac_ui)
    add_test(NAME abort_run_unit COMMAND lezac_abort_run_test)
    set_tests_properties(abort_run_unit PROPERTIES PASS_REGULAR_EXPRESSION
        "^abort_run=ok cases=8 pause_cleared=1 game_over=1 records=1 player_order=1,2 current_level=1 acknowledgement=1 restart=1 name_escape_ignored=1 fixture_teardown=1 original_record_claim=0")

    add_executable(lezac_level_results_test tests/ui/level_results_test.cpp)
    target_link_libraries(lezac_level_results_test PRIVATE lezac_ui)
    add_test(NAME level_results COMMAND lezac_level_results_test)
    set_tests_properties(level_results PROPERTIES PASS_REGULAR_EXPRESSION
        "^level_results=ok count_bonus=1 whole_award=1 reel_steps=41 rng_draws=41 delayed_rng=1 typing_steps=89 typing_boundaries=1 batching=1 rollover=1 zero_bonus=1 word_wrap=1 original_runtime_claim=0")
    add_executable(lezac_core_primitives_test tests/core/core_primitives_test.cpp)
    target_link_libraries(lezac_core_primitives_test PRIVATE lezac_core)
    add_executable(lezac_actor_storage_test tests/gameplay/actor_storage_test.cpp)
    target_include_directories(lezac_actor_storage_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_executable(lezac_actor_slots_test tests/gameplay/actor_slots_test.cpp)
    target_include_directories(lezac_actor_slots_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_executable(lezac_actor_alias_test tests/gameplay/actor_alias_test.cpp)
    target_include_directories(lezac_actor_alias_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_executable(lezac_player_record_test tests/gameplay/player_record_test.cpp)
    target_include_directories(lezac_player_record_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME player_record_storage COMMAND lezac_player_record_test)
    set_tests_properties(player_record_storage PROPERTIES
        PASS_REGULAR_EXPRESSION "^player_record_storage=ok cases=2304 bounds=9 full_state_preserved=1 whole_game_claim=0")
    add_executable(lezac_original_image_test tests/diagnostics/original_image_test.cpp)
    target_link_libraries(lezac_original_image_test PRIVATE lezac_resources)
    add_test(NAME original_image_unit COMMAND lezac_original_image_test)
    add_executable(lezac_text_fixture_test tests/diagnostics/text_fixture_test.cpp)
    target_include_directories(lezac_text_fixture_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME text_fixture_unit COMMAND lezac_text_fixture_test)
    add_executable(lezac_actor_storage_trace_test tests/diagnostics/actor_storage_trace_test.cpp)
    target_include_directories(lezac_actor_storage_trace_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME actor_storage_trace_unit COMMAND lezac_actor_storage_trace_test)
    set_tests_properties(actor_storage_trace_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_storage_trace=ok boundary_counts=3 bytes_per_sample=1608 read_only=1 inactive_tail=1 corpse=1 compaction=1 player1=1")
    add_executable(lezac_damage_storage_trace_test tests/diagnostics/damage_storage_trace_test.cpp)
    target_include_directories(lezac_damage_storage_trace_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME damage_storage_trace_unit COMMAND lezac_damage_storage_trace_test)
    add_executable(lezac_transient_storage_probe tests/gameplay/transient_storage_probe.cpp)
    target_include_directories(lezac_transient_storage_probe PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_executable(lezac_marker_storage_probe tests/gameplay/marker_storage_probe.cpp)
    target_include_directories(lezac_marker_storage_probe PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_executable(lezac_reward_storage_probe tests/gameplay/reward_storage_probe.cpp)
    target_include_directories(lezac_reward_storage_probe PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_executable(lezac_corpse_storage_probe tests/gameplay/corpse_storage_probe.cpp
        src/sound/sound_engine.cpp src/sound/sound_interrupt_runtime.cpp src/resources/binary.cpp)
    target_include_directories(lezac_corpse_storage_probe PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME actor_slots_binding_contract COMMAND lezac_actor_slots_test)
    add_test(NAME actor_alias_storage COMMAND lezac_actor_alias_test)
    set_tests_properties(actor_alias_storage PROPERTIES
        PASS_REGULAR_EXPRESSION "^actor_alias_storage=ok cases=6466 bounds=6 full_state_preserved=1 whole_game_claim=0")
    set_tests_properties(actor_slots_binding_contract PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^actor_slots=ok operations=1800")
    add_test(NAME production_actor_lifecycle_app COMMAND lezac_cpp --debug-production-actor-lifecycle)
    set_tests_properties(production_actor_lifecycle_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^production_actor_lifecycle=ok capacity=30.*descriptor_banks=2 descriptor_checks=295 descriptor_reset=1 descriptor_bounds=2 boss_copied_hotspots=7 boss_hotspot_rejections=7")
    add_test(NAME player_record_ownership_app COMMAND lezac_cpp --debug-player-record-ownership)
    set_tests_properties(player_record_ownership_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^player_record_ownership=ok players=2 motion_cases=512 legacy_adapter=0 seeded=1 natural_route=0 whole_game_claim=0")
    add_test(NAME player_walk_bands_app COMMAND lezac_cpp --debug-player-walk-bands)
    set_tests_properties(player_walk_bands_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^player_walk_bands=ok players=2 cases=1024 physical_records=1 legacy_adapter=0 seeded=1 natural_route=0 whole_game_claim=0")
    add_test(NAME hud_scratch_ownership_app COMMAND lezac_cpp --debug-hud-scratch-ownership)
    set_tests_properties(hud_scratch_ownership_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^hud_scratch_ownership=ok objective_gates=3 score_cases=64 physical_destinations=1 draw_preserved=1 legacy_adapter=0 seeded=1 natural_route=0 whole_game_claim=0")
    add_test(NAME link_alias_ownership_app COMMAND lezac_cpp --debug-link-alias-ownership)
    set_tests_properties(link_alias_ownership_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^link_alias_ownership=ok widths=20 losses=6 hud_cases=5120 phase_gates=4 legacy_adapter=0 seeded=1 natural_route=0 whole_game_claim=0 menu_bank=1")
    add_test(NAME player_pickup_window_app COMMAND lezac_cpp --debug-player-pickup-window)
    set_tests_properties(player_pickup_window_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^player_pickup_window=ok sweep=2048 live=11 bytes=83485 legacy_adapter=0 seeded=1 natural_route=0 whole_game_claim=0")
    add_test(NAME player_terrain_scratch_app COMMAND lezac_cpp --debug-player-terrain-scratch)
    set_tests_properties(player_terrain_scratch_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^player_terrain_scratch=ok cases=8242 glyph_masks=8192 mass_cases=48 zero_cell=2 health_boundaries=8242 legacy_adapter=0 seeded=1 natural_route=0 whole_game_claim=0 physical_lookups=24")
    add_test(NAME player_health_ownership_app COMMAND lezac_cpp --debug-player-health-ownership)
    set_tests_properties(player_health_ownership_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^player_health_ownership=ok players=2 observations=5141 fatal_boundaries=330 bonus_writes=1334 damage_order_checks=1536 legacy_adapter=0 seeded=1 natural_route=0 whole_game_claim=0")
    add_test(NAME hotdog_byte_health_app COMMAND lezac_cpp --debug-hotdog-byte-health)
    set_tests_properties(hotdog_byte_health_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^hotdog_byte_health=ok players=2 cases=512 overflow_cases=66 seeded=1 natural_route=0 whole_game_claim=0")
    add_test(NAME player_visual_ownership_app COMMAND lezac_cpp --debug-player-visual-ownership)
    set_tests_properties(player_visual_ownership_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^player_visual_ownership=ok players=2 observations=20 legacy_adapter=0 seeded=1 natural_route=0 whole_game_claim=0")
    add_test(NAME bomb_writeback_order_app COMMAND lezac_cpp --debug-bomb-writeback-order)
    set_tests_properties(bomb_writeback_order_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^bomb_writeback_order=ok cases=16 observations=48 types=4 parities=2 capacities=2 legacy_adapter=0 seeded=1 natural_route=0 whole_game_claim=0")
    add_test(NAME actor_storage_api_contract COMMAND lezac_actor_storage_test --api-contract)
    set_tests_properties(actor_storage_api_contract PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^actor_storage_api=ok rejected=7 mutable_writebacks=2 stable_tail=1 compiled_core=1 production_app=0")
    add_executable(lezac_monster_animation_selectors_test tests/gameplay/monster_animation_selectors_test.cpp)
    add_executable(lezac_monster_animation_original_test tests/gameplay/monster_animation_original_test.cpp)
    target_include_directories(lezac_monster_animation_original_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME monster_animation_original_helper
        COMMAND lezac_monster_animation_original_test ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_animation_original.txt)
    set_tests_properties(monster_animation_original_helper PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30
        PASS_REGULAR_EXPRESSION "^monster_animation_original=ok cases=53 updates=636 compiled_helper=1 production_app=0 seeded=1 natural_route=0 whole_game_claim=0")
    add_test(NAME monster_animation_original_app
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-animation-original ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_animation_original.txt)
    set_tests_properties(monster_animation_original_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 30
        PASS_REGULAR_EXPRESSION "^monster_animation_original=ok cases=53 updates=636 production_app=1 diagnostic_stop_after_prologue=1 boss_backup_copies=14 seeded=1 natural_route=0 whole_game_claim=0 boss_physical_resets=2 boss_capacity_rejections=2")
    add_test(NAME corpse_animation_original_app
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-corpse-animation-original ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_animation_original.txt)
    set_tests_properties(corpse_animation_original_app PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 30
        PASS_REGULAR_EXPRESSION "^corpse_animation_original=ok cases=106 updates=1272 production_app=1 diagnostic_stop_after_prologue=1 normal_corpse=1 boss_debris=1 dispatch_untouched=1 seeded=1 natural_route=0 whole_game_claim=0")
    target_include_directories(lezac_monster_animation_selectors_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME monster_animation_selectors
        COMMAND lezac_monster_animation_selectors_test ${CMAKE_CURRENT_SOURCE_DIR})
    set_tests_properties(monster_animation_selectors PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^monster_animation_selectors=ok constructors=45 states=5805 ranges=17415 overrides=2 fallback=15 compiled_helper=1 full_game_claim=0")
    add_executable(lezac_collapse_seed_geometry_test tests/gameplay/collapse_seed_geometry_test.cpp)
    target_include_directories(lezac_collapse_seed_geometry_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_executable(lezac_collapse_seed_four_neighbor_mutant tests/gameplay/collapse_seed_geometry_test.cpp)
    target_include_directories(lezac_collapse_seed_four_neighbor_mutant PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    target_compile_definitions(lezac_collapse_seed_four_neighbor_mutant PRIVATE LEZAC_FOUR_NEIGHBOR_MUTANT)
    add_executable(lezac_collapse_seed_eight_neighbor_mutant tests/gameplay/collapse_seed_geometry_test.cpp)
    target_include_directories(lezac_collapse_seed_eight_neighbor_mutant PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    target_compile_definitions(lezac_collapse_seed_eight_neighbor_mutant PRIVATE LEZAC_EIGHT_NEIGHBOR_MUTANT)
    add_executable(lezac_hud_test tests/core/hud_test.cpp)
    target_link_libraries(lezac_hud_test PRIVATE lezac_core)
    add_test(NAME hud_models COMMAND lezac_hud_test)
    set_tests_properties(hud_models PROPERTIES
        PASS_REGULAR_EXPRESSION "hud_models=ok reels=1 fades=1 capacity=1 wrap=1")

    add_test(NAME core_primitives COMMAND lezac_core_primitives_test)
    set_tests_properties(core_primitives PROPERTIES
        PASS_REGULAR_EXPRESSION "^core_primitives=ok constants=3 progress=1 fixed=1 random=1")

    add_executable(lezac_resource_io_test tests/resources/resource_io_test.cpp)
    target_link_libraries(lezac_resource_io_test PRIVATE lezac_resources)
    add_test(NAME resource_io COMMAND lezac_resource_io_test)
    set_tests_properties(resource_io PROPERTIES
        PASS_REGULAR_EXPRESSION "^resource_io=ok bytes=4 words=4 binary=5 text=5")

    add_executable(lezac_resource_json_test tests/resources/resource_json_test.cpp)
    target_link_libraries(lezac_resource_json_test PRIVATE lezac_resources)
    add_test(NAME resource_json COMMAND lezac_resource_json_test)
    set_tests_properties(resource_json PROPERTIES
        PASS_REGULAR_EXPRESSION "^resource_json=ok rows=2 objects=2 int=-42 string=lezac fallbacks=2")

    add_executable(lezac_resource_palette_test tests/resources/resource_palette_test.cpp)
    target_link_libraries(lezac_resource_palette_test PRIVATE lezac_resources)
    add_test(NAME resource_palette COMMAND lezac_resource_palette_test)
    set_tests_properties(resource_palette PROPERTIES
        PASS_REGULAR_EXPRESSION "^resource_palette=ok raw=256 json=256 truncation=1")

    add_executable(lezac_resource_binary_test tests/resources/resource_binary_test.cpp)
    target_link_libraries(lezac_resource_binary_test PRIVATE lezac_resources)
    add_test(NAME resource_binary COMMAND lezac_resource_binary_test)
    set_tests_properties(resource_binary PROPERTIES
        PASS_REGULAR_EXPRESSION "^resource_binary=ok le16=1 le32=1 cursor=1 records=2 bytes=2 truncation=5")

    add_executable(lezac_resource_sprites_test tests/resources/resource_sprites_test.cpp)
    target_link_libraries(lezac_resource_sprites_test PRIVATE lezac_resources)
    add_test(NAME resource_sprites COMMAND lezac_resource_sprites_test)
    set_tests_properties(resource_sprites PROPERTIES
        PASS_REGULAR_EXPRESSION "^resource_sprites=ok json=2 raw=2 guards=5")

    add_executable(lezac_resource_tiles_test tests/resources/resource_tiles_test.cpp)
    target_link_libraries(lezac_resource_tiles_test PRIVATE lezac_resources)
    add_test(NAME resource_tiles COMMAND lezac_resource_tiles_test)
    set_tests_properties(resource_tiles PROPERTIES
        PASS_REGULAR_EXPRESSION "^resource_tiles=ok json=2 raw=2 tile_lookup=1 guards=4")

    add_executable(lezac_resource_background_test tests/resources/resource_background_test.cpp)
    target_link_libraries(lezac_resource_background_test PRIVATE lezac_resources)
    add_test(NAME resource_background COMMAND lezac_resource_background_test)
    set_tests_properties(resource_background PROPERTIES
        PASS_REGULAR_EXPRESSION "^resource_background=ok json=4 raw=64000 palette=256 guards=4")

    add_executable(lezac_resource_catalog_test tests/resources/resource_catalog_test.cpp)
    target_link_libraries(lezac_resource_catalog_test PRIVATE lezac_resources)
    add_test(NAME resource_catalog COMMAND lezac_resource_catalog_test)
    set_tests_properties(resource_catalog PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^resource_catalog=ok formats=2 levels=7 sprite_banks=3 immutable_runtime_copies=3")

    add_executable(lezac_level_bank_test tests/resources/level_bank_test.cpp)
    target_link_libraries(lezac_level_bank_test PRIVATE lezac_resources)
    add_test(NAME level_bank_roundtrip COMMAND lezac_level_bank_test)
    set_tests_properties(level_bank_roundtrip PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "level_bank_roundtrip=ok levels=7 planes=14 bytes=41047")

    add_executable(lezac_level_words_test tests/resources/level_words_test.cpp)
    target_link_libraries(lezac_level_words_test PRIVATE lezac_resource_diagnostics)
    add_test(NAME level_fragment_words COMMAND lezac_level_words_test)
    set_tests_properties(level_fragment_words PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^level_fragment_words=ok formats=2 levels=7 ordinary=475 fragile=26")

    add_executable(lezac_resource_domain_codecs_test tests/resources/resource_domain_codecs_test.cpp)
    target_link_libraries(lezac_resource_domain_codecs_test PRIVATE lezac_resources)
    add_test(NAME resource_domain_codecs COMMAND lezac_resource_domain_codecs_test)
    set_tests_properties(resource_domain_codecs PROPERTIES
        PASS_REGULAR_EXPRESSION "^resource_domain_codecs=ok records=2 sound=2 gran=1 levels=2 rejected=24[\r\n]")

    add_executable(lezac_record_save_original_test tests/resources/record_save_original_test.cpp)
    target_link_libraries(lezac_record_save_original_test PRIVATE lezac_resources)
    add_test(NAME record_save_original COMMAND lezac_record_save_original_test
        ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/record_save_original.dat
        ${CMAKE_CURRENT_BINARY_DIR}/record-save-checks)
    set_tests_properties(record_save_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^record_save_original=ok cases=5 compared_bytes=460 differences=0")

    add_executable(lezac_hud_scratch_test tests/rendering/hud_scratch_test.cpp)
    target_link_libraries(lezac_hud_scratch_test PRIVATE lezac_rendering)
    add_test(NAME hud_scratch COMMAND lezac_hud_scratch_test)
    set_tests_properties(hud_scratch PROPERTIES
        PASS_REGULAR_EXPRESSION "^hud_scratch=ok objective_cases=4 score_cases=192 ordered_writes=1 whole_game_claim=0")
    add_executable(lezac_render_state_boundary_test tests/rendering/render_state_boundary_test.cpp)
    target_link_libraries(lezac_render_state_boundary_test PRIVATE lezac_rendering)
    add_test(NAME render_state_boundary COMMAND lezac_render_state_boundary_test)
    set_tests_properties(render_state_boundary PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^render_state_boundary=ok repeat_pixels=1 nonblank=1 rng_unchanged=1 actor_order_unchanged=1 palette_unchanged=1 live_map_alias=1")

    add_executable(lezac_world_raster_owners_test tests/rendering/world_raster_test.cpp)
    target_link_libraries(lezac_world_raster_owners_test PRIVATE lezac_rendering)
    add_executable(lezac_standalone_camera_original_test tests/rendering/standalone_camera_original_test.cpp)
    target_link_libraries(lezac_standalone_camera_original_test PRIVATE lezac_rendering)
    add_test(NAME world_raster_owners COMMAND lezac_world_raster_owners_test)
    set_tests_properties(world_raster_owners PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^world_raster_owners=ok lazy_assets=1 physical_rows=1 live_map=1 word_adjacent_byte=1 rejected_sprite_heap=1 rejected_unknown_tile=1 physical_view_destinations=1")

    add_executable(lezac_render_view_gate_test tests/rendering/render_view_gate_test.cpp)
    target_link_libraries(lezac_render_view_gate_test PRIVATE lezac_rendering)
    add_executable(lezac_render_view_initialization_test tests/rendering/render_view_initialization_test.cpp)
    target_link_libraries(lezac_render_view_initialization_test PRIVATE lezac_rendering)
    add_executable(lezac_viewport_width_original_test tests/rendering/viewport_width_original_test.cpp)
    target_link_libraries(lezac_viewport_width_original_test PRIVATE lezac_rendering)
    add_executable(lezac_survivor_viewport_original_test tests/rendering/survivor_viewport_original_test.cpp)
    target_link_libraries(lezac_survivor_viewport_original_test PRIVATE lezac_rendering)

    find_package(Python3 COMPONENTS Interpreter QUIET)
    if(Python3_Interpreter_FOUND)
        add_test(NAME sdl3_runtime_policy COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_sdl3_runtime.py ${CMAKE_COMMAND})
        add_test(NAME gameplay_ownership_guards COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_gameplay_ownership.py)
        add_test(NAME frame_post_render_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_post_render_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-post-render.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/frame-post-render-fixture.json)
        set_tests_properties(frame_post_render_fixture_contract PROPERTIES FIXTURES_SETUP frame_post_render_corpus)
        add_test(NAME frame_post_render_original COMMAND lezac_frame_iteration_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-post-render.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(frame_post_render_original PROPERTIES FIXTURES_REQUIRED frame_post_render_corpus TIMEOUT 600
            PASS_REGULAR_EXPRESSION "frame_post_render_original=ok cases=1348 replays=8088 .*post_render_prefix_executed=1 end_run_ui=16")
        add_test(NAME frame_post_render_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_post_render_fixture.py)
        set_tests_properties(frame_post_render_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_post_render_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_post_render_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/frame-post-render-mutations)
            set_tests_properties(frame_post_render_mutations PROPERTIES TIMEOUT 1800
                PASS_REGULAR_EXPRESSION "frame_post_render_mutations=ok faults=14 positive_baseline=1 sources_preserved=1")
        endif()
        add_test(NAME frame_iteration_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_iteration_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-iteration.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/frame-iteration-fixture.json)
        set_tests_properties(frame_iteration_fixture_contract PROPERTIES FIXTURES_SETUP frame_iteration_corpus)
        add_test(NAME frame_iteration_original COMMAND lezac_frame_iteration_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-iteration.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(frame_iteration_original PROPERTIES FIXTURES_REQUIRED frame_iteration_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "frame_iteration_original=ok cases=1102 replays=6612 comparisons=237846 dispatches=21968850 writes=675918 ports=480 dense_cases=64 caller_flag_checks=253 next_frames=952 restarts=30 completion=53 escape=9 view_change=16 runtime_errors=24 divide_errors=18 all_endpoint_flags=1 full_memory=1 canonical_mz_bytes=1 later_state_injected=0 rendering_prefix_executed=0 actual_app_integration=0 full_frame_claim=0 actor_pass_hold_cleared=0")
        add_test(NAME frame_iteration_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_iteration_fixture.py)
        set_tests_properties(frame_iteration_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_iteration_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_iteration_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/frame-iteration-mutations)
            set_tests_properties(frame_iteration_mutations PROPERTIES TIMEOUT 1200
                PASS_REGULAR_EXPRESSION "frame_iteration_mutations=ok faults=14 positive_baseline=1 sources_preserved=1")
        endif()
        add_test(NAME frame_transient_queues_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_transient_queues_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-transient-queues.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/frame-transient-queues-fixture.json)
        set_tests_properties(frame_transient_queues_fixture_contract PROPERTIES FIXTURES_SETUP frame_transient_queues_corpus)
        add_test(NAME frame_transient_queues_original COMMAND lezac_frame_transient_queues_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-transient-queues.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(frame_transient_queues_original PROPERTIES FIXTURES_REQUIRED frame_transient_queues_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "frame_transient_queues_original=ok cases=3973 replays=23838 comparisons=79665 caller_flag_checks=24235 dispatches=20287353 writes=542433 dense_cases=55 state_rejections=43838 computed_irq_cases=21 copy_grant_controls=9 all_endpoint_flags=1 full_memory=1 canonical_mz_bytes=1 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME frame_transient_queues_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_transient_queues_fixture.py)
        set_tests_properties(frame_transient_queues_fixture_rejections PROPERTIES
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_transient_queues_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_transient_queues_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/frame-transient-queues-mutations)
            set_tests_properties(frame_transient_queues_mutations PROPERTIES TIMEOUT 900
                PASS_REGULAR_EXPRESSION "frame_transient_queues_mutations=ok faults=14 positive_baseline=1 sources_preserved=1")
        endif()
        add_test(NAME collapse_update_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_update_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-update.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/collapse-update-fixture.json)
        set_tests_properties(collapse_update_fixture_contract PROPERTIES FIXTURES_SETUP collapse_update_corpus)
        add_test(NAME collapse_update_original COMMAND lezac_transient_update_test
            ${CMAKE_CURRENT_BINARY_DIR}/collapse-update.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(collapse_update_original PROPERTIES FIXTURES_REQUIRED collapse_update_corpus TIMEOUT 180
            PASS_REGULAR_EXPRESSION "collapse_update_original=ok cases=2551 replays=15306 comparisons=26018 dispatches=11110740 writes=328947 dense_cases=20 state_rejections=10550 computed_irq_cases=10 all_endpoint_flags=1 full_memory=1 canonical_mz_bytes=1 later_state_injected=0 actual_app_integration=0 full_frame_claim=0 terminal_rejections=1 copy_grant_controls=3")
        add_test(NAME collapse_update_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_collapse_update_fixture.py)
        set_tests_properties(collapse_update_fixture_rejections PROPERTIES
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME collapse_update_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_collapse_update_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-update-mutations)
            set_tests_properties(collapse_update_mutations PROPERTIES TIMEOUT 900
                PASS_REGULAR_EXPRESSION "collapse_update_mutations=ok faults=14 positive_baseline=1 sources_preserved=1")
        endif()
        add_test(NAME transient_update_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_transient_update_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/transient-update.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/transient-update-fixture.json)
        set_tests_properties(transient_update_fixture_contract PROPERTIES FIXTURES_SETUP transient_update_corpus)
        add_test(NAME transient_update_original COMMAND lezac_transient_update_test
            ${CMAKE_CURRENT_BINARY_DIR}/transient-update.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(transient_update_original PROPERTIES FIXTURES_REQUIRED transient_update_corpus TIMEOUT 180
            PASS_REGULAR_EXPRESSION "transient_update_original=ok cases=1142 replays=6852 comparisons=14783 dispatches=6664329 writes=122985 dense_cases=18 state_rejections=8514 computed_irq_cases=8 all_endpoint_flags=1 full_memory=1 canonical_mz_bytes=1 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME transient_update_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_transient_update_fixture.py)
        set_tests_properties(transient_update_fixture_rejections PROPERTIES
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME transient_update_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_transient_update_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/transient-update-mutations)
            set_tests_properties(transient_update_mutations PROPERTIES TIMEOUT 600
                PASS_REGULAR_EXPRESSION "transient_update_mutations=ok faults=11 positive_baseline=1 sources_preserved=1")
        endif()
        add_test(NAME transient_removal_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_transient_removal_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/transient-removal.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/transient-removal-fixture.json)
        set_tests_properties(transient_removal_fixture_contract PROPERTIES FIXTURES_SETUP transient_removal_corpus)
        add_test(NAME transient_removal_original COMMAND lezac_transient_removal_test
            ${CMAKE_CURRENT_BINARY_DIR}/transient-removal.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(transient_removal_original PROPERTIES FIXTURES_REQUIRED transient_removal_corpus TIMEOUT 180
            PASS_REGULAR_EXPRESSION "transient_removal_original=ok cases=317 replays=2853 comparisons=136490 dispatches=7111917 writes=243349 endpoint_only_long_cases=3 full_memory=1 canonical_mz_bytes=1 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME transient_removal_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_transient_removal_fixture.py)
        set_tests_properties(transient_removal_fixture_rejections PROPERTIES
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME transient_removal_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_transient_removal_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/transient-removal-mutations)
            set_tests_properties(transient_removal_mutations PROPERTIES TIMEOUT 600
                PASS_REGULAR_EXPRESSION "transient_removal_mutations=ok faults=12 positive_baseline=1 sources_preserved=1")
        endif()
        add_test(NAME transient_motion_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_transient_motion_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/transient-motion.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/transient-motion-fixture.json)
        set_tests_properties(transient_motion_fixture_contract PROPERTIES FIXTURES_SETUP transient_motion_corpus)
        add_test(NAME transient_motion_original COMMAND lezac_transient_motion_test
            ${CMAKE_CURRENT_BINARY_DIR}/transient-motion.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(transient_motion_original PROPERTIES FIXTURES_REQUIRED transient_motion_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "transient_motion_original=ok cases=132928 replays=398784 comparisons=62082 dispatches=7379712 writes=299264 dense_cases=2367 addition_flag_checks=265856 full_memory=1 all_trace_flags=1 canonical_mz_bytes=1 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME transient_motion_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_transient_motion_fixture.py)
        set_tests_properties(transient_motion_fixture_rejections PROPERTIES
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME transient_motion_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_transient_motion_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/transient-motion-mutations)
            set_tests_properties(transient_motion_mutations PROPERTIES TIMEOUT 900
                PASS_REGULAR_EXPRESSION "transient_motion_mutations=ok faults=14 positive_baseline=1 sources_preserved=1")
        endif()
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME world_raster_owner_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_world_raster_mutations.py
                --cxx ${CMAKE_CXX_COMPILER}
                --library $<TARGET_FILE:lezac_rendering> --library $<TARGET_FILE:lezac_ui>
                --library $<TARGET_FILE:lezac_resources> --library $<TARGET_FILE:lezac_core>
                --viewport-oracle ${CMAKE_CURRENT_BINARY_DIR}/viewport-width.bin
                --camera-oracle ${CMAKE_CURRENT_BINARY_DIR}/standalone-camera.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/world-raster-mutations)
            set_tests_properties(world_raster_owner_mutations PROPERTIES
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR}"
                FIXTURES_REQUIRED "viewport_width_corpus;standalone_camera_corpus"
                PASS_REGULAR_EXPRESSION "world_raster_mutations=ok faults=10 original_source_preserved=1")
        endif()
        add_test(NAME active_live_trace_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_active_live_probe.py)
        if(UNIX AND NOT APPLE)
            add_test(NAME frame_iteration_memory_stream COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_iteration_stream.py -v)
            set_tests_properties(frame_iteration_memory_stream PROPERTIES TIMEOUT 60
                ENVIRONMENT "TMPDIR=/dev/shm;SDL_AUDIODRIVER=dummy")
            add_test(NAME vga_dac_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_vga_dac_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out /dev/shm)
            set_tests_properties(vga_dac_mutations PROPERTIES TIMEOUT 180
                PASS_REGULAR_EXPRESSION "vga_dac_mutations=ok detected=7 baseline=1 production_source_preserved=1")
            add_test(NAME active_observer_builder_rejections COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_active_observer_builder.py)
            add_test(NAME frame_active_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_active_frame_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/active-mutations)
            set_tests_properties(frame_active_mutations PROPERTIES
                PASS_REGULAR_EXPRESSION "frame_active_mutations=ok faults=4 original_source_preserved=1")
        endif()
        add_test(NAME frame_render_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_render_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-render.bin --report ${CMAKE_CURRENT_BINARY_DIR}/frame-render-report.json)
        set_tests_properties(frame_render_fixture_contract PROPERTIES FIXTURES_SETUP frame_render_corpus)
        add_test(NAME frame_render_original COMMAND lezac_frame_render_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-render.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(frame_render_original PROPERTIES FIXTURES_REQUIRED frame_render_corpus
            PASS_REGULAR_EXPRESSION "frame_render_original=ok cases=26 replays=78 writes=6334308 runtime_errors=6 full_frame_claim=0")
        add_test(NAME active_render_original COMMAND lezac_frame_render_test --active
            ${CMAKE_CURRENT_BINARY_DIR}/frame-render.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(active_render_original PROPERTIES FIXTURES_REQUIRED frame_render_corpus
            PASS_REGULAR_EXPRESSION "active_render=ok frame_render_original=ok cases=26 replays=78 writes=6334308 runtime_errors=6 full_frame_claim=0")
        add_test(NAME frame_render_memory COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_render_memory.py
            --exe $<TARGET_FILE:lezac_frame_render_test> --out ${CMAKE_CURRENT_BINARY_DIR}/frame-render-memory)
        set_tests_properties(frame_render_memory PROPERTIES FIXTURES_REQUIRED frame_render_corpus
            PASS_REGULAR_EXPRESSION "frame_render_memory=ok cases=26 images=52 bytes=54525952 full_frame_claim=0")
        add_test(NAME frame_render_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_render_fixture.py)
        set_tests_properties(frame_render_fixture_rejections PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_render_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_render_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/render-mutations)
            set_tests_properties(frame_render_mutations PROPERTIES
                PASS_REGULAR_EXPRESSION "frame_render_mutations=ok faults=4 original_source_preserved=1")
        endif()
        add_test(NAME frame_export_alias_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_export_aliases.py)
        find_package(Git QUIET)
        add_test(NAME frame_tail_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_tail_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-tail.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/frame-tail-fixture.json)
        set_tests_properties(frame_tail_fixture_contract PROPERTIES FIXTURES_SETUP frame_tail_corpus TIMEOUT 180)
        add_test(NAME frame_tail_original COMMAND lezac_frame_tail_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-tail.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(frame_tail_original PROPERTIES FIXTURES_REQUIRED frame_tail_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "frame_tail_original=ok cases=2576 replays=7728 comparisons=732276 dispatches=2064066 writes=218424 dac_writes=122256 restore_rejections=85 return_rejections=33 computed_irq_cases=11 irq_instructions=396 full_memory=1 canonical_mz=1 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME frame_tail_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_tail_fixture.py -v)
        set_tests_properties(frame_tail_fixture_rejections PROPERTIES TIMEOUT 300
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME frame_tail_cli COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_tail_cli.py --exe $<TARGET_FILE:lezac_frame_tail_test>
            --fixture ${CMAKE_CURRENT_BINARY_DIR}/frame-tail.bin
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-tail-cli)
        set_tests_properties(frame_tail_cli PROPERTIES FIXTURES_REQUIRED frame_tail_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "frame_tail_cli=ok negative_controls=8 canonical_mz_bound=1 protected_inputs_preserved=1")
        add_test(NAME frame_tail_mutation_runner COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_tail_mutation_runner.py -v)
        set_tests_properties(frame_tail_mutation_runner PROPERTIES TIMEOUT 180
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME frame_tail_instruction_catalog COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/frame_tail_instruction_catalog.py)
        set_tests_properties(frame_tail_instruction_catalog PROPERTIES TIMEOUT 180
            PASS_REGULAR_EXPRESSION "frame_tail_instruction_catalog=ok")
        add_test(NAME frame_tail_instruction_catalog_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_tail_instruction_catalog.py -v)
        set_tests_properties(frame_tail_instruction_catalog_rejections PROPERTIES TIMEOUT 180)
        if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_tail_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_tail_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/frame-tail.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/frame-tail-mutations)
            set_tests_properties(frame_tail_mutations PROPERTIES FIXTURES_REQUIRED frame_tail_corpus TIMEOUT 600
                PASS_REGULAR_EXPRESSION "frame_tail_mutations=ok faults=28 positive_baseline=1 sources_preserved=1")
        endif()
        add_test(NAME frame_actor_pass_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_actor_pass_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-pass.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-pass-fixture.json)
        set_tests_properties(frame_actor_pass_fixture_contract PROPERTIES FIXTURES_SETUP frame_actor_pass_corpus TIMEOUT 180)
        add_test(NAME oracle_failure_report_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_oracle_failure_report.py -v)
        set_tests_properties(oracle_failure_report_contract PROPERTIES TIMEOUT 180
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME frame_actor_pass_original COMMAND lezac_frame_actor_pass_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-pass.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(frame_actor_pass_original PROPERTIES FIXTURES_REQUIRED frame_actor_pass_corpus TIMEOUT 600
            PASS_REGULAR_EXPRESSION "frame_actor_pass_original=ok cases=876 replays=7884 comparisons=10432263 dispatches=29521980 writes=590096 actor_calls=3398 actor_returns=3370 nonplayer_calls=2244 player_calls=1154 post_calls=1152 post_returns=1152 both_players=540 boss_calls=36 prefix_skips=460 queues=806 restarts=30 runtime_errors=22 divide_errors=18 computed_irq_cases=19 irq_instructions=684 partial_copy_irqs=3 full_memory=1 canonical_mz=1 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME frame_actor_pass_cli COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_actor_pass_cli.py
            --exe $<TARGET_FILE:lezac_frame_actor_pass_test>
            --fixture ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-pass.bin
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-pass-cli)
        set_tests_properties(frame_actor_pass_cli PROPERTIES FIXTURES_REQUIRED frame_actor_pass_corpus TIMEOUT 900
            PASS_REGULAR_EXPRESSION "frame_actor_pass_cli=ok negative_controls=8 canonical_mz_bound=1 protected_inputs_preserved=1")
        add_test(NAME frame_actor_pass_case_cli COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_actor_pass_case_cli.py
            --exe $<TARGET_FILE:lezac_frame_actor_pass_test>
            --fixture ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-pass.bin
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-pass-case-cli)
        set_tests_properties(frame_actor_pass_case_cli PROPERTIES FIXTURES_REQUIRED frame_actor_pass_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "frame_actor_pass_case_cli=ok positive_cases=3 negative_controls=11 authenticated_cases=876 full_corpus_execution_claim=0")
        add_test(NAME frame_actor_pass_probe_contracts COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_pass_probe_contracts.py -v)
        set_tests_properties(frame_actor_pass_probe_contracts PROPERTIES TIMEOUT 30
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|amd64|AMD64)$")
            if(TARGET lezac_actor_copy_control)
                add_test(NAME actor_copy_control_cli COMMAND ${Python3_EXECUTABLE} -S -B
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_copy_control_cli.py
                    --exe $<TARGET_FILE:lezac_actor_copy_control>)
                set_tests_properties(actor_copy_control_cli PROPERTIES TIMEOUT 60
                    PASS_REGULAR_EXPRESSION "actor_copy_control_cli=ok positive_controls=4 negative_controls=12 sources_preserved=1")
            endif()
            add_test(NAME frame_actor_pass_diagnostic_reports COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_pass_diagnostic_reports.py -v)
            set_tests_properties(frame_actor_pass_diagnostic_reports PROPERTIES TIMEOUT 30
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
            add_test(NAME frame_actor_pass_supervision COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_pass_supervision.py -v)
            set_tests_properties(frame_actor_pass_supervision PROPERTIES TIMEOUT 30)
            add_test(NAME frame_actor_pass_contact_operands COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_pass_contact_operands.py -v)
            set_tests_properties(frame_actor_pass_contact_operands PROPERTIES TIMEOUT 30)
            add_test(NAME frame_actor_pass_entry_operands COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_pass_entry_operands.py -v)
            set_tests_properties(frame_actor_pass_entry_operands PROPERTIES TIMEOUT 30)
        endif()
        add_test(NAME frame_actor_pass_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_actor_pass_fixture.py -v)
        set_tests_properties(frame_actor_pass_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(NOT WIN32)
            add_test(NAME frame_actor_pass_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_actor_pass_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-pass.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-pass-mutations)
            set_tests_properties(frame_actor_pass_mutations PROPERTIES FIXTURES_REQUIRED frame_actor_pass_corpus TIMEOUT 1800
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "frame_actor_pass_mutations=ok faults=45 positive_baseline=1 sources_preserved=1")
        endif()
        add_test(NAME player_post_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_player_post_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/player-post.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/player-post-fixture.json)
        set_tests_properties(player_post_fixture_contract PROPERTIES FIXTURES_SETUP player_post_corpus TIMEOUT 180)
        add_test(NAME player_post_original COMMAND lezac_player_post_test
            ${CMAKE_CURRENT_BINARY_DIR}/player-post.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(player_post_original PROPERTIES FIXTURES_REQUIRED player_post_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "player_post_original=ok cases=3102 replays=27918 comparisons=12846218 dispatches=35810295 writes=373395 player_calls=24 whole_actor_paths=50 whole_life_loss_paths=32 caller_returns=2422 divide_returns=600 runtime_errors=80 computed_irq_cases=14 irq_instructions=504 partial_copy_irqs=2 full_memory=1 canonical_mz=1 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME player_post_cli COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_player_post_cli.py
            --exe $<TARGET_FILE:lezac_player_post_test>
            --fixture ${CMAKE_CURRENT_BINARY_DIR}/player-post.bin
            --out ${CMAKE_CURRENT_BINARY_DIR}/player-post-cli)
        set_tests_properties(player_post_cli PROPERTIES FIXTURES_REQUIRED player_post_corpus TIMEOUT 600
            PASS_REGULAR_EXPRESSION "player_post_cli=ok negative_controls=8 canonical_mz_bound=1 protected_inputs_preserved=1")
        add_test(NAME player_post_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_player_post_fixture.py -v)
        set_tests_properties(player_post_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME player_post_mutation_runner_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_player_post_mutation_runner.py -v)
        set_tests_properties(player_post_mutation_runner_rejections PROPERTIES TIMEOUT 60
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(NOT WIN32)
            add_test(NAME player_post_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_player_post_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/player-post.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/player-post-mutations)
            set_tests_properties(player_post_mutations PROPERTIES FIXTURES_REQUIRED player_post_corpus TIMEOUT 1800
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "player_post_mutations=ok faults=25 positive_baseline=1 sources_preserved=1")
        endif()
        add_test(NAME actor_update_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_update_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-update.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/actor-update-fixture.json)
        set_tests_properties(actor_update_fixture_contract PROPERTIES FIXTURES_SETUP actor_update_corpus TIMEOUT 180)
        add_test(NAME actor_update_original COMMAND lezac_actor_update_test
            ${CMAKE_CURRENT_BINARY_DIR}/actor-update.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_update_original PROPERTIES FIXTURES_REQUIRED actor_update_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "actor_update_original=ok cases=7188 replays=64692 comparisons=24607971 dispatches=69429546 writes=1411439 player_calls=28 nonplayer_calls=74 returns=7180 runtime_errors=6 divide_errors=2 computed_irq_cases=11 irq_instructions=396 partial_copy_irqs=1 full_memory=1 canonical_mz=1 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME actor_update_cli COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_update_cli.py
            --exe $<TARGET_FILE:lezac_actor_update_test>
            --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-update.bin
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-update-cli)
        set_tests_properties(actor_update_cli PROPERTIES FIXTURES_REQUIRED actor_update_corpus TIMEOUT 600
            PASS_REGULAR_EXPRESSION "actor_update_cli=ok negative_controls=8 canonical_mz_bound=1 protected_inputs_preserved=1")
        add_test(NAME actor_update_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_update_fixture.py -v)
        set_tests_properties(actor_update_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(NOT WIN32)
            add_test(NAME actor_update_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_update_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-update.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-update-mutations)
            set_tests_properties(actor_update_mutations PROPERTIES FIXTURES_REQUIRED actor_update_corpus TIMEOUT 1800
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "actor_update_mutations=ok faults=16 sources_preserved=1")
        endif()
        add_test(NAME player_motion_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_player_motion_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/player-motion.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/player-motion-fixture.json)
        set_tests_properties(player_motion_fixture_contract PROPERTIES FIXTURES_SETUP player_motion_corpus TIMEOUT 180)
        add_test(NAME player_motion_original COMMAND lezac_player_motion_test
            ${CMAKE_CURRENT_BINARY_DIR}/player-motion.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(player_motion_original PROPERTIES FIXTURES_REQUIRED player_motion_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "player_motion_original=ok cases=7028 replays=63252 comparisons=11362915 dispatches=31847211 writes=673658 actual_callers=24 runtime_faults=4 computed_irq_cases=13 irq_instructions=468 partial_copy_irqs=1 full_memory=1 canonical_mz=1 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME player_motion_cli COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_player_motion_cli.py
            --exe $<TARGET_FILE:lezac_player_motion_test>
            --fixture ${CMAKE_CURRENT_BINARY_DIR}/player-motion.bin
            --out ${CMAKE_CURRENT_BINARY_DIR}/player-motion-cli)
        set_tests_properties(player_motion_cli PROPERTIES FIXTURES_REQUIRED player_motion_corpus TIMEOUT 600
            PASS_REGULAR_EXPRESSION "player_motion_cli=ok negative_controls=8 canonical_mz_bound=1 protected_inputs_preserved=1")
        add_test(NAME player_motion_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_player_motion_fixture.py -v)
        set_tests_properties(player_motion_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(NOT WIN32)
            add_test(NAME player_motion_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_player_motion_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/player-motion.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/player-motion-mutations)
            set_tests_properties(player_motion_mutations PROPERTIES FIXTURES_REQUIRED player_motion_corpus TIMEOUT 1800
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "player_motion_mutations=ok faults=12 sources_preserved=1")
        endif()
        add_test(NAME nonplayer_loop_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_nonplayer_loop_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-loop.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-loop-fixture.json)
        set_tests_properties(nonplayer_loop_fixture_contract PROPERTIES FIXTURES_SETUP nonplayer_loop_corpus TIMEOUT 180)
        add_test(NAME nonplayer_loop_original COMMAND lezac_nonplayer_loop_test
            ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-loop.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(nonplayer_loop_original PROPERTIES FIXTURES_REQUIRED nonplayer_loop_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "nonplayer_loop_original=ok cases=92 replays=828 comparisons=676160 dispatches=1912098 writes=38232 events=2294 actor_calls=453 actor_returns=449 computed_irq_cases=10 irq_instructions=360 partial_copy_irqs=1.*actual_app_integration=0 full_frame_claim=0")
        add_test(NAME nonplayer_loop_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_nonplayer_loop_fixture.py -v)
        set_tests_properties(nonplayer_loop_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(NOT WIN32)
            add_test(NAME nonplayer_loop_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_nonplayer_loop_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-loop.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-loop-mutations)
            set_tests_properties(nonplayer_loop_mutations PROPERTIES FIXTURES_REQUIRED nonplayer_loop_corpus TIMEOUT 1800
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "nonplayer_loop_mutations=ok faults=9 sources_preserved=1")
        endif()
        add_test(NAME nonplayer_motion_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_nonplayer_motion_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-motion.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-motion-fixture.json)
        set_tests_properties(nonplayer_motion_fixture_contract PROPERTIES FIXTURES_SETUP nonplayer_motion_corpus TIMEOUT 180)
        add_test(NAME nonplayer_motion_original COMMAND lezac_actor_motion_prefix_test
            ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-motion.bin)
        set_tests_properties(nonplayer_motion_original PROPERTIES FIXTURES_REQUIRED nonplayer_motion_corpus TIMEOUT 180
            PASS_REGULAR_EXPRESSION "nonplayer_motion_original=ok cases=6569 continuous_actor_cases=54 real_caller_cases=54 divide_faults=30 instructions=6120333.*terrain_executed=0 full_frame_claim=0 native_flyers=1660 flyer_instructions=5826116 native_timed=2085 native_walkers=2570 passthrough=254")
        add_test(NAME nonplayer_motion_app_original COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
            $<TARGET_FILE:lezac_cpp> --debug-nonplayer-motion-original ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-motion.bin)
        set_tests_properties(nonplayer_motion_app_original PROPERTIES FIXTURES_REQUIRED nonplayer_motion_corpus TIMEOUT 180
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "nonplayer_motion_app=ok admitted=4230 excluded_non_monster_behaviors=2339 real_caller_cases=36 divide_faults=30.*inactive_selections=66 movement_inputs=4230 actual_App_motion=1 natural_route=0 full_frame_claim=0")
        add_test(NAME timed_motion_app_original COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
            $<TARGET_FILE:lezac_cpp> --debug-timed-motion-original ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-motion.bin)
        set_tests_properties(timed_motion_app_original PROPERTIES FIXTURES_REQUIRED nonplayer_motion_corpus TIMEOUT 180
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "timed_motion_app=ok cases=2085 direct=2049 continuous=18 callers=18 offset_controls=2049 dying_players=2 physical_records=1 natural_route=0")
        add_test(NAME nonplayer_motion_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_nonplayer_motion_fixture.py -v)
        set_tests_properties(nonplayer_motion_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME nonplayer_motion_cli COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_nonplayer_motion_cli.py
            --api $<TARGET_FILE:lezac_actor_motion_prefix_test> --app $<TARGET_FILE:lezac_cpp>
            --fixture ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-motion.bin
            --out ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-motion-cli)
        set_tests_properties(nonplayer_motion_cli PROPERTIES FIXTURES_REQUIRED nonplayer_motion_corpus TIMEOUT 600
            PASS_REGULAR_EXPRESSION "nonplayer_motion_cli=ok malformed=7 executables=2 binaries_preserved=1 commands=3")
        if(NOT WIN32)
            add_test(NAME nonplayer_motion_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_nonplayer_motion_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-motion.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/nonplayer-motion-mutations)
            set_tests_properties(nonplayer_motion_mutations PROPERTIES FIXTURES_REQUIRED nonplayer_motion_corpus TIMEOUT 1800
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "nonplayer_motion_mutations=ok faults=33 sources_preserved=1")
        endif()
        add_test(NAME frozen_projection_storage COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frozen_projection.py)
        set_tests_properties(frozen_projection_storage PROPERTIES TIMEOUT 30)
        add_test(NAME actor_motion_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_motion_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-motion.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/actor-motion-fixture.json)
        set_tests_properties(actor_motion_fixture_contract PROPERTIES FIXTURES_SETUP actor_motion_corpus TIMEOUT 180)
        add_test(NAME actor_motion_original COMMAND lezac_actor_motion_test
            ${CMAKE_CURRENT_BINARY_DIR}/actor-motion.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_motion_original PROPERTIES FIXTURES_REQUIRED actor_motion_corpus TIMEOUT 900
            PASS_REGULAR_EXPRESSION "actor_motion_original=ok cases=78927 replays=236781.*computed_irq_cases=18.*one_grant=0.*continuous_actor_cases=54 real_caller_cases=54 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME actor_motion_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_motion_fixture.py -v)
        set_tests_properties(actor_motion_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR}")
        if(NOT WIN32)
            add_test(NAME actor_motion_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_motion_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-motion.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-motion-mutations)
            set_tests_properties(actor_motion_mutations PROPERTIES FIXTURES_REQUIRED actor_motion_corpus TIMEOUT 1800
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "actor_motion_mutations=ok faults=17 sources_preserved=1")
        endif()
        add_test(NAME actor_steering_vectors_fixture COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/export_actor_steering_vectors.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-steering-vectors.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/actor-steering-vectors-report.json)
        set_tests_properties(actor_steering_vectors_fixture PROPERTIES FIXTURES_SETUP actor_steering_vectors_corpus TIMEOUT 600)
        add_test(NAME actor_steering_vector_original COMMAND lezac_actor_steering_vector_test
            ${CMAKE_CURRENT_BINARY_DIR}/actor-steering-vectors.bin)
        set_tests_properties(actor_steering_vector_original PROPERTIES FIXTURES_REQUIRED actor_steering_vectors_corpus TIMEOUT 180
            PASS_REGULAR_EXPRESSION "actor_steering_vector_original=ok cases=2136 original_live_caller_rows=64 legacy_app_homing_cases=2097 legacy_app_gate_excluded=39 native_callsite=1 instructions=9086116 caller_work=231200 original_expected_writes=1 full_frame_claim=0")
        add_test(NAME actor_steering_app_original COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
            $<TARGET_FILE:lezac_cpp> --debug-actor-steering-vectors ${CMAKE_CURRENT_BINARY_DIR}/actor-steering-vectors.bin)
        set_tests_properties(actor_steering_app_original PROPERTIES FIXTURES_REQUIRED actor_steering_vectors_corpus TIMEOUT 180
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "actor_steering_app_original=ok cases=2136 homing_calls=2136 motion_gates=2136 off_gate_controls=2136 zero_period_controls=2136 legacy_gate_exclusions_checked=39 original_live_caller_rows=64 admitted_live_caller_rows=64 inactive_selections=209 inactive_caller_selections=20 random_seed_unchanged=1 actual_retargetMonster=0 actual_updateMonsterMotion=1 original_divide_fault=1 natural_route=0 full_frame_claim=0")
        add_test(NAME actor_steering_vectors_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_steering_vectors.py -v)
        set_tests_properties(actor_steering_vectors_rejections PROPERTIES TIMEOUT 900
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        add_test(NAME actor_steering_vectors_cli COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_steering_vectors_cli.py
            --api $<TARGET_FILE:lezac_actor_steering_vector_test> --app $<TARGET_FILE:lezac_cpp>
            --vectors ${CMAKE_CURRENT_BINARY_DIR}/actor-steering-vectors.bin
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-steering-vectors-cli)
        set_tests_properties(actor_steering_vectors_cli PROPERTIES FIXTURES_REQUIRED actor_steering_vectors_corpus TIMEOUT 600
            PASS_REGULAR_EXPRESSION "actor_steering_vectors_cli=ok original_cases=2136 admitted=2136 malformed=7 executables=2 binaries_preserved=1")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME actor_steering_vector_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_steering_vector_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-steering-vectors.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-steering-vector-mutations)
            set_tests_properties(actor_steering_vector_mutations PROPERTIES FIXTURES_REQUIRED actor_steering_vectors_corpus TIMEOUT 1800
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "actor_steering_vector_mutations=ok faults=12 sources_preserved=1")
        endif()
        add_test(NAME actor_steering_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_steering_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-steering.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/actor-steering-report.json)
        set_tests_properties(actor_steering_fixture_contract PROPERTIES FIXTURES_SETUP actor_steering_corpus TIMEOUT 180)
        add_test(NAME actor_steering_original COMMAND lezac_actor_steering_test
            ${CMAKE_CURRENT_BINARY_DIR}/actor-steering.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_steering_original PROPERTIES FIXTURES_REQUIRED actor_steering_corpus TIMEOUT 600
            PASS_REGULAR_EXPRESSION "actor_steering_original=ok cases=3736 replays=11208 comparisons=12286604 dispatches=34760613 writes=493199 computed_irq_cases=14 irq_instructions=504 one_grant=0 live_caller_cases=64 square_root_cases=1536 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME actor_steering_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_steering_fixture.py -v)
        set_tests_properties(actor_steering_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME actor_steering_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_steering_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-steering.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-steering-mutations)
            set_tests_properties(actor_steering_mutations PROPERTIES FIXTURES_REQUIRED actor_steering_corpus TIMEOUT 1800
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "actor_steering_mutations=ok faults=16 source_preserved=1")
        endif()
        add_test(NAME actor_expiry_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_expiry_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-expiry.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/actor-expiry-report.json)
        set_tests_properties(actor_expiry_fixture_contract PROPERTIES FIXTURES_SETUP actor_expiry_corpus TIMEOUT 600)
        add_test(NAME actor_expiry_original COMMAND lezac_actor_expiry_test
            ${CMAKE_CURRENT_BINARY_DIR}/actor-expiry.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_expiry_original PROPERTIES FIXTURES_REQUIRED actor_expiry_corpus TIMEOUT 900
            PASS_REGULAR_EXPRESSION "actor_expiry_original=ok cases=3258 replays=29322 comparisons=10863429 dispatches=30652164 writes=2428750 computed_irq_cases=20 irq_instructions=720 one_grant=0 continuous_actor_cases=96 physical_actor_alias_cases=72 real_caller_cases=24 partial_copy_irqs=2 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME actor_expiry_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_expiry_fixture.py -v)
        set_tests_properties(actor_expiry_fixture_rejections PROPERTIES TIMEOUT 1200
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME actor_expiry_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_expiry_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-expiry.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-expiry-mutations)
            set_tests_properties(actor_expiry_mutations PROPERTIES FIXTURES_REQUIRED actor_expiry_corpus TIMEOUT 1800
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "actor_expiry_mutations=ok faults=20 source_preserved=1")
        endif()
        add_test(NAME actor_tile_flags_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_tile_flags_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-tile-flags.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/actor-tile-flags-report.json)
        set_tests_properties(actor_tile_flags_fixture_contract PROPERTIES FIXTURES_SETUP actor_tile_flags_corpus TIMEOUT 180)
        add_test(NAME actor_tile_flags_original COMMAND lezac_actor_tile_flags_test
            ${CMAKE_CURRENT_BINARY_DIR}/actor-tile-flags.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_tile_flags_original PROPERTIES FIXTURES_REQUIRED actor_tile_flags_corpus TIMEOUT 900
            PASS_REGULAR_EXPRESSION "actor_tile_flags_original=ok cases=5972 replays=53748 comparisons=807228 dispatches=2061234 writes=37574 computed_irq_cases=12 irq_instructions=432 one_grant=0 continuous_actor_cases=40 later_state_injected=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME actor_tile_flags_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_tile_flags_fixture.py -v)
        set_tests_properties(actor_tile_flags_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME actor_tile_flags_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_tile_flags_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-tile-flags.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-tile-flags-mutations)
            set_tests_properties(actor_tile_flags_mutations PROPERTIES FIXTURES_REQUIRED actor_tile_flags_corpus TIMEOUT 1800
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "actor_tile_flags_mutations=ok faults=14 source_preserved=1")
        endif()
        add_test(NAME actor_finish_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_finish_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-finish.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/actor-finish-report.json)
        set_tests_properties(actor_finish_fixture_contract PROPERTIES FIXTURES_SETUP actor_finish_corpus TIMEOUT 180)
        add_test(NAME actor_finish_original COMMAND lezac_actor_finish_test
            ${CMAKE_CURRENT_BINARY_DIR}/actor-finish.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_finish_original PROPERTIES FIXTURES_REQUIRED actor_finish_corpus TIMEOUT 900
            PASS_REGULAR_EXPRESSION "actor_finish_original=ok cases=6136 replays=55224 comparisons=64171750 dispatches=181558719 writes=3401255 computed_irq_cases=43 irq_register_sensitive=0 irq_target_locals_sensitive=2 sound_irq_cases=4 irq_instructions=1580 one_grant=0 later_state_injected=0 tile_behavior_executed=0 motion_integration_executed=1 actor_near_return_executed=1 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME actor_finish_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_finish_fixture.py -v)
        set_tests_properties(actor_finish_fixture_rejections PROPERTIES TIMEOUT 2400
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME actor_finish_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_finish_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-finish.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-finish-mutations)
            set_tests_properties(actor_finish_mutations PROPERTIES FIXTURES_REQUIRED actor_finish_corpus TIMEOUT 1800
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "actor_finish_mutations=ok faults=20 source_preserved=1")
        endif()
        add_test(NAME actor_contact_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-contact.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/actor-contact-report.json)
        set_tests_properties(actor_contact_fixture_contract PROPERTIES FIXTURES_SETUP actor_contact_corpus TIMEOUT 180)
        add_test(NAME actor_contact_original COMMAND lezac_actor_contact_test
            ${CMAKE_CURRENT_BINARY_DIR}/actor-contact.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_contact_original PROPERTIES FIXTURES_REQUIRED actor_contact_corpus TIMEOUT 600
            PASS_REGULAR_EXPRESSION "actor_contact_original=ok cases=5570 replays=50130 comparisons=61090647 dispatches=172852956 writes=3245802 computed_irq_cases=27 irq_register_sensitive=0 irq_target_locals_sensitive=1 sound_irq_cases=4 irq_instructions=1004 gameplay_targets=3996 inactive_y_pairs=64 inactive_copies=23 one_grant=0 later_state_injected=0 tile_behavior_executed=0 motion_integration_executed=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME actor_contact_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_contact_fixture.py -v)
        set_tests_properties(actor_contact_fixture_rejections PROPERTIES TIMEOUT 1800
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME actor_contact_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_contact_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-contact.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-contact-mutations)
            set_tests_properties(actor_contact_mutations PROPERTIES FIXTURES_REQUIRED actor_contact_corpus TIMEOUT 1200
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1"
                PASS_REGULAR_EXPRESSION "actor_contact_mutations=ok faults=13 source_preserved=1")
        endif()
        add_test(NAME actor_precontact_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_precontact_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-precontact.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/actor-precontact-report.json)
        set_tests_properties(actor_precontact_fixture_contract PROPERTIES FIXTURES_SETUP actor_precontact_corpus TIMEOUT 180)
        add_test(NAME actor_precontact_original COMMAND lezac_actor_precontact_test
            ${CMAKE_CURRENT_BINARY_DIR}/actor-precontact.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_precontact_original PROPERTIES FIXTURES_REQUIRED actor_precontact_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "actor_precontact_original=ok cases=3158 replays=28422 comparisons=32378298 dispatches=91599084 writes=1421524 computed_irq_cases=14 irq_register_sensitive=1 later_state_injected=0 after_654e_executed=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME actor_precontact_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_precontact_fixture.py -v)
        set_tests_properties(actor_precontact_fixture_rejections PROPERTIES TIMEOUT 600
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME actor_precontact_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_precontact_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-precontact.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-precontact-mutations)
            set_tests_properties(actor_precontact_mutations PROPERTIES FIXTURES_REQUIRED actor_precontact_corpus TIMEOUT 600
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1"
                PASS_REGULAR_EXPRESSION "actor_precontact_mutations=ok faults=10 source_preserved=1")
        endif()
        add_test(NAME frame_actor_entry_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_actor_entry_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-entry.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-entry-report.json)
        set_tests_properties(frame_actor_entry_fixture_contract PROPERTIES FIXTURES_SETUP frame_actor_entry_corpus TIMEOUT 180)
        add_test(NAME frame_actor_entry_original COMMAND lezac_frame_actor_entry_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-entry.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(frame_actor_entry_original PROPERTIES FIXTURES_REQUIRED frame_actor_entry_corpus TIMEOUT 300
            PASS_REGULAR_EXPRESSION "frame_actor_entry_original=ok cases=1034 replays=9306 comparisons=30145116 dispatches=85353309 writes=1293667 computed_irq_cases=9 later_state_injected=0 actor_body_executed=0 actual_app_integration=0 full_frame_claim=0")
        add_test(NAME frame_actor_entry_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_actor_entry_fixture.py -v)
        set_tests_properties(frame_actor_entry_fixture_rejections PROPERTIES TIMEOUT 300
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_actor_entry_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_actor_entry_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-entry.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/frame-actor-entry-mutations)
            set_tests_properties(frame_actor_entry_mutations PROPERTIES FIXTURES_REQUIRED frame_actor_entry_corpus TIMEOUT 300
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1"
                PASS_REGULAR_EXPRESSION "frame_actor_entry_mutations=ok faults=9 source_preserved=1")
        endif()
        add_test(NAME frame_prefix_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_prefix_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-prefix.bin)
        set_tests_properties(frame_prefix_fixture_contract PROPERTIES FIXTURES_SETUP frame_prefix_corpus)
        add_test(NAME frame_prefix_original COMMAND lezac_frame_prefix_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-prefix.bin ${CMAKE_CURRENT_SOURCE_DIR}/LEZAC.EXE)
        set_tests_properties(frame_prefix_original PROPERTIES FIXTURES_REQUIRED frame_prefix_corpus TIMEOUT 180
            PASS_REGULAR_EXPRESSION "frame_prefix_original=ok cases=238 replays=2856 comparisons=1552630 dispatches=3973452 transfers=1034496 end_run_handoffs=2 runtime_errors=8 computed_irq_cases=8 active_prefix_executed=0 end_run_ui=0 full_frame_claim=0 work_clock_claim=0")
        add_test(NAME frame_prefix_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_prefix_fixture.py -v)
        set_tests_properties(frame_prefix_fixture_rejections PROPERTIES TIMEOUT 180
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(NOT WIN32 AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_prefix_mutation_controls COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_prefix_mutations.py
                --compiler ${CMAKE_CXX_COMPILER} --fixture ${CMAKE_CURRENT_BINARY_DIR}/frame-prefix.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/frame-prefix-mutations)
            set_tests_properties(frame_prefix_mutation_controls PROPERTIES FIXTURES_REQUIRED frame_prefix_corpus
                TIMEOUT 300 PASS_REGULAR_EXPRESSION "frame_prefix_mutations=ok compiled=12 rejected=11 production_source_unchanged=1")
        endif()
        add_test(NAME frame_waiting_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_waiting_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-waiting.bin)
        set_tests_properties(frame_waiting_fixture_contract PROPERTIES FIXTURES_SETUP frame_waiting_corpus)
        add_test(NAME frame_waiting_original COMMAND lezac_frame_waiting_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-waiting.bin ${CMAKE_CURRENT_SOURCE_DIR}/LEZAC.EXE)
        set_tests_properties(frame_waiting_original PROPERTIES FIXTURES_REQUIRED frame_waiting_corpus TIMEOUT 180
            PASS_REGULAR_EXPRESSION "frame_waiting_original=ok cases=238 replays=2856 comparisons=1145574 dispatches=2928864 transfers=1036800 end_run_handoffs=2 runtime_errors=6 computed_irq_cases=5 end_run_ui=0 full_frame_claim=0 work_clock_claim=0")
        add_test(NAME frame_waiting_app_original COMMAND lezac_cpp --debug-frame-waiting-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/frame_waiting/app.bin)
        set_tests_properties(frame_waiting_app_original PROPERTIES FIXTURES_REQUIRED frame_waiting_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;LEZAC_LOAD_ORIGINAL_ASSETS=1;LEZAC_LOAD_JSON_ASSETS=0"
            PASS_REGULAR_EXPRESSION "frame_waiting_app=ok cases=68 active=40 waiting=28 inventory_bytes=544 shared_scratch=68 controlled=1 natural=0 whole_game_parity=0")
        add_test(NAME frame_waiting_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_waiting_fixture.py --exe $<TARGET_FILE:lezac_cpp> -v)
        set_tests_properties(frame_waiting_fixture_rejections PROPERTIES TIMEOUT 180
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(NOT WIN32 AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_waiting_mutation_controls COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_waiting_mutations.py
                --compiler ${CMAKE_CXX_COMPILER} --fixture ${CMAKE_CURRENT_BINARY_DIR}/frame-waiting.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/frame-waiting-mutations)
            set_tests_properties(frame_waiting_mutation_controls PROPERTIES FIXTURES_REQUIRED frame_waiting_corpus
                TIMEOUT 300 PASS_REGULAR_EXPRESSION "frame_waiting_mutations=ok compiled=11 rejected=10 production_source_unchanged=1")
        endif()
        add_test(NAME ammo_hud_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_ammo_hud_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/ammo-hud.bin)
        set_tests_properties(ammo_hud_fixture_contract PROPERTIES FIXTURES_SETUP ammo_hud_corpus)
        add_test(NAME ammo_hud_original COMMAND lezac_ammo_hud_test
            ${CMAKE_CURRENT_BINARY_DIR}/ammo-hud.bin ${CMAKE_CURRENT_SOURCE_DIR}/LEZAC.EXE)
        set_tests_properties(ammo_hud_original PROPERTIES FIXTURES_REQUIRED ammo_hud_corpus TIMEOUT 180
            PASS_REGULAR_EXPRESSION "ammo_hud_original=ok cases=2226 replays=26712 comparisons=11968936 dispatches=30615144 transfers=5776200 runtime_errors=7 computed_irq_cases=2 full_frame_claim=0 work_clock_claim=0")
        add_test(NAME ammo_hud_renderer_original COMMAND lezac_ammo_hud_renderer_test
            ${CMAKE_CURRENT_BINARY_DIR}/ammo-hud.bin)
        set_tests_properties(ammo_hud_renderer_original PROPERTIES FIXTURES_REQUIRED ammo_hud_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "ammo_hud_renderer=ok cases=1024 indexed_pixels=393216 sprite_cases=32 sprite_pixels=4144 original_call_timing=0 whole_game_parity=0")
        add_test(NAME ammo_hud_app_original COMMAND lezac_cpp --debug-ammo-hud-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/ammo_hud/app.bin)
        set_tests_properties(ammo_hud_app_original PROPERTIES FIXTURES_REQUIRED ammo_hud_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;LEZAC_LOAD_ORIGINAL_ASSETS=1;LEZAC_LOAD_JSON_ASSETS=0"
            PASS_REGULAR_EXPRESSION "ammo_hud_app=ok cases=2048 admitted=1536 no_call_controls=512 shared_scratch=2048 ink_owner=2048 controlled=1 natural=0 whole_game_parity=0")
        add_test(NAME ammo_hud_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_ammo_hud_fixture.py --exe $<TARGET_FILE:lezac_cpp> -v)
        set_tests_properties(ammo_hud_fixture_rejections PROPERTIES TIMEOUT 180
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(NOT WIN32 AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME ammo_hud_mutation_controls COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_ammo_hud_mutations.py
                --compiler ${CMAKE_CXX_COMPILER} --fixture ${CMAKE_CURRENT_BINARY_DIR}/ammo-hud.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/ammo-hud-mutations)
            set_tests_properties(ammo_hud_mutation_controls PROPERTIES FIXTURES_REQUIRED ammo_hud_corpus
                TIMEOUT 300 PASS_REGULAR_EXPRESSION "ammo_hud_mutations=ok compiled=9 rejected=8 production_source_unchanged=1")
        endif()
        add_test(NAME reserve_hud_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_reserve_hud_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/reserve-hud.bin)
        set_tests_properties(reserve_hud_fixture_contract PROPERTIES FIXTURES_SETUP reserve_hud_corpus)
        add_test(NAME reserve_hud_original COMMAND lezac_reserve_hud_test
            ${CMAKE_CURRENT_BINARY_DIR}/reserve-hud.bin ${CMAKE_CURRENT_SOURCE_DIR}/LEZAC.EXE)
        set_tests_properties(reserve_hud_original PROPERTIES FIXTURES_REQUIRED reserve_hud_corpus
            PASS_REGULAR_EXPRESSION "reserve_hud_original=ok cases=756 replays=9072 comparisons=914802 dispatches=2311812 transfers=867456 runtime_errors=3 full_frame_claim=0 work_clock_claim=0")
        add_test(NAME reserve_hud_renderer_original COMMAND lezac_reserve_hud_renderer_test
            ${CMAKE_CURRENT_BINARY_DIR}/reserve-hud.bin)
        set_tests_properties(reserve_hud_renderer_original PROPERTIES FIXTURES_REQUIRED reserve_hud_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "reserve_hud_renderer=ok cases=512 indexed_pixels=98304 no_extra_slot_pixels=110592 original_call_timing=0 whole_game_parity=0 sentinel_cases=2 sentinel_pixels=384")
        add_test(NAME reserve_hud_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_reserve_hud_fixture.py -v)
        set_tests_properties(reserve_hud_fixture_rejections PROPERTIES
            ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
        if(NOT WIN32 AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME reserve_hud_mutation_controls COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_reserve_hud_mutations.py
                --compiler ${CMAKE_CXX_COMPILER} --fixture ${CMAKE_CURRENT_BINARY_DIR}/reserve-hud.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/reserve-hud-mutations)
            set_tests_properties(reserve_hud_mutation_controls PROPERTIES FIXTURES_REQUIRED reserve_hud_corpus
                TIMEOUT 180 PASS_REGULAR_EXPRESSION "reserve_hud_mutations=ok compiled=7 rejected=6 production_source_unchanged=1")
        endif()
        add_test(NAME frame_spawner_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_spawner_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-spawner.bin)
        set_tests_properties(frame_spawner_fixture_contract PROPERTIES FIXTURES_SETUP frame_spawner_corpus)
        add_test(NAME frame_spawner_original COMMAND lezac_frame_spawner_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-spawner.bin ${CMAKE_CURRENT_SOURCE_DIR}/LEZAC.EXE)
        set_tests_properties(frame_spawner_original PROPERTIES FIXTURES_REQUIRED frame_spawner_corpus
            PASS_REGULAR_EXPRESSION "frame_spawner_original=ok cases=151 replays=604 comparisons=97248 instructions=247344 runtime_errors=2 full_frame_claim=0 work_clock_claim=0")
        add_test(NAME frame_spawner_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_spawner_fixture.py -v)
        if(NOT WIN32 AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_spawner_mutation_controls COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_spawner_mutations.py
                --compiler ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/frame-spawner.bin
                --out ${CMAKE_CURRENT_BINARY_DIR}/frame-spawner-mutations)
            set_tests_properties(frame_spawner_mutation_controls PROPERTIES FIXTURES_REQUIRED frame_spawner_corpus
                TIMEOUT 180 PASS_REGULAR_EXPRESSION
                "frame_spawner_mutations=ok compiled=7 rejected=6 production_source_unchanged=1")
        endif()
        if(Git_FOUND)
            add_test(NAME frozen_render_checkout COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frozen_render_checkout.py
                --git ${GIT_EXECUTABLE} --out ${CMAKE_CURRENT_BINARY_DIR}/frozen-render-checkout)
            set_tests_properties(frozen_render_checkout PROPERTIES
                PASS_REGULAR_EXPRESSION "frozen_render_checkout=ok")
        endif()
        add_test(NAME render_view_gate_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_render_view_gate_fixture.py
            --oracle ${CMAKE_CURRENT_BINARY_DIR}/render-view-gate.bin
            --initialization ${CMAKE_CURRENT_BINARY_DIR}/render-view-initialization.bin)
        set_tests_properties(render_view_gate_fixture_contract PROPERTIES FIXTURES_SETUP render_view_gate_corpus)
        add_test(NAME render_view_gate_original COMMAND lezac_render_view_gate_test
            ${CMAKE_CURRENT_BINARY_DIR}/render-view-gate.bin)
        set_tests_properties(render_view_gate_original PROPERTIES FIXTURES_REQUIRED render_view_gate_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "render_view_gate=ok cases=20 retained_pixels=512000 differences=0 ownership_differences=0 active_views=54")
        add_test(NAME render_view_initialization_original COMMAND lezac_render_view_initialization_test
            ${CMAKE_CURRENT_BINARY_DIR}/render-view-initialization.bin)
        set_tests_properties(render_view_initialization_original PROPERTIES FIXTURES_REQUIRED render_view_gate_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "render_view_initialization=ok cases=2 palette_modes=2 pixels=256000 differences=0 ownership_differences=0")
        add_test(NAME render_view_gate_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_render_view_gate_fixture.py)
        set_tests_properties(render_view_gate_fixture_rejections PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME viewport_width_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_viewport_width_fixture.py
            --oracle ${CMAKE_CURRENT_BINARY_DIR}/viewport-width.bin)
        set_tests_properties(viewport_width_fixture_contract PROPERTIES FIXTURES_SETUP viewport_width_corpus)
        add_test(NAME viewport_width_original COMMAND lezac_viewport_width_original_test
            ${CMAKE_CURRENT_BINARY_DIR}/viewport-width.bin)
        set_tests_properties(viewport_width_original PROPERTIES FIXTURES_REQUIRED viewport_width_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "viewport_width=ok controls=44 views=60 widths=20 control_differences=0 control_pixels=2816000 control_pixel_differences=0 view_pixels=3072000 view_differences=0")
        add_test(NAME viewport_width_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_viewport_width_fixture.py)
        set_tests_properties(viewport_width_fixture_rejections PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME survivor_viewport_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_survivor_viewport_fixture.py
            --oracle ${CMAKE_CURRENT_BINARY_DIR}/survivor-viewport.bin)
        set_tests_properties(survivor_viewport_fixture_contract PROPERTIES FIXTURES_SETUP survivor_viewport_corpus)
        add_test(NAME survivor_viewport_original COMMAND lezac_survivor_viewport_original_test
            ${CMAKE_CURRENT_BINARY_DIR}/survivor-viewport.bin)
        set_tests_properties(survivor_viewport_original PROPERTIES FIXTURES_REQUIRED survivor_viewport_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "survivor_viewport=ok profiles=8 stages=72 pixels=3686400 differences=0 retained_hud_checks=307200")
        add_test(NAME survivor_viewport_app COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
            $<TARGET_FILE:lezac_cpp> --debug-survivor-viewport-original ${CMAKE_CURRENT_BINARY_DIR}/survivor-viewport.bin)
        set_tests_properties(survivor_viewport_app PROPERTIES FIXTURES_REQUIRED survivor_viewport_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "survivor_viewport_app=ok profiles=8 stages=72 pixels=3686400 differences=0 countdown_boundary=60 configured_slots=2 survivor_fire_ownership=1 next_level_pitch=1")
        add_test(NAME survivor_viewport_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_survivor_viewport_fixture.py)
        set_tests_properties(survivor_viewport_fixture_rejections PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME original_capture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_original_capture_contract.py -v)
        set_tests_properties(original_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
        add_test(NAME original_interrupt_trace_contract
            COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_original_interrupt_probe.py -v)
        set_tests_properties(original_interrupt_trace_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
        add_test(NAME frame_elapsed_oracle_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_elapsed_oracle.py
                --projection ${CMAKE_CURRENT_BINARY_DIR}/frame-elapsed-projection.bin)
        set_tests_properties(frame_elapsed_oracle_fixture_contract PROPERTIES FIXTURES_SETUP frame_elapsed_corpus)
        add_test(NAME frame_display_oracle_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_display_oracle.py
                --instructions ${CMAKE_CURRENT_BINARY_DIR}/frame-display-instructions.bin
                --endpoints ${CMAKE_CURRENT_BINARY_DIR}/frame-display-endpoints.bin)
        set_tests_properties(frame_display_oracle_fixture_contract PROPERTIES FIXTURES_SETUP frame_display_corpus)
        add_test(NAME full_pacing_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_full_pacing_fixture.py
                --full ${CMAKE_CURRENT_BINARY_DIR}/full-pacing-full.bin
                --gate ${CMAKE_CURRENT_BINARY_DIR}/full-pacing-gate.bin
                --feedback ${CMAKE_CURRENT_BINARY_DIR}/full-pacing-feedback.bin
                --cpu ${CMAKE_CURRENT_BINARY_DIR}/full-pacing-cpu.bin)
        set_tests_properties(full_pacing_fixture_contract PROPERTIES FIXTURES_SETUP full_pacing_corpus)
        add_test(NAME full_pacing_original COMMAND lezac_frame_clock_test --observed-irq-projection
            ${CMAKE_CURRENT_BINARY_DIR}/full-pacing-cpu.bin)
        set_tests_properties(full_pacing_original PROPERTIES FIXTURES_REQUIRED full_pacing_corpus
            PASS_REGULAR_EXPRESSION "frame_pacing_original=ok cases=1 comparisons=120816 delivered_irqs=1")
        foreach(mode full gate feedback)
            if(mode STREQUAL "full")
                set(pacing_option --pacing-oracle)
            else()
                set(pacing_option --${mode}-oracle)
            endif()
            add_test(NAME full_pacing_${mode}_oracle COMMAND lezac_frame_display_test ${pacing_option}
                ${CMAKE_CURRENT_BINARY_DIR}/full-pacing-${mode}.bin)
            set_tests_properties(full_pacing_${mode}_oracle PROPERTIES FIXTURES_REQUIRED full_pacing_corpus)
        endforeach()
        add_test(NAME full_pacing_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_full_pacing_fixture.py)
        add_test(NAME pacing_device_clock_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_pacing_device_clock_fixture.py
                --cpu ${CMAKE_CURRENT_BINARY_DIR}/pacing-device-cpu.bin
                --clock ${CMAKE_CURRENT_BINARY_DIR}/pacing-device-clock.bin)
        set_tests_properties(pacing_device_clock_fixture_contract PROPERTIES FIXTURES_SETUP pacing_device_clock_corpus)
        add_test(NAME pacing_device_clock_original COMMAND lezac_frame_clock_test --device-clock-projection
            ${CMAKE_CURRENT_BINARY_DIR}/pacing-device-cpu.bin ${CMAKE_CURRENT_BINARY_DIR}/pacing-device-clock.bin)
        set_tests_properties(pacing_device_clock_original PROPERTIES FIXTURES_REQUIRED pacing_device_clock_corpus
            PASS_REGULAR_EXPRESSION "frame_pacing_original=ok cases=2 comparisons=265588 delivered_irqs=2.*coupled_clock=1 predicted_irqs=4")
        add_test(NAME pacing_device_clock_coupling_controls COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_pacing_clock_coupling.py --binary $<TARGET_FILE:lezac_frame_clock_test>
            --cpu ${CMAKE_CURRENT_BINARY_DIR}/pacing-device-cpu.bin --clock ${CMAKE_CURRENT_BINARY_DIR}/pacing-device-clock.bin)
        set_tests_properties(pacing_device_clock_coupling_controls PROPERTIES FIXTURES_REQUIRED pacing_device_clock_corpus)
        add_test(NAME pacing_device_clock_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_pacing_device_clock_fixture.py)
        add_test(NAME crt_keyboard_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_crt_keyboard_fixture.py
                --cpu ${CMAKE_CURRENT_BINARY_DIR}/crt-keyboard-cpu.bin
                --classification ${CMAKE_CURRENT_BINARY_DIR}/crt-keyboard-classification.bin
                --pending ${CMAKE_CURRENT_BINARY_DIR}/crt-keyboard-pending.bin)
        set_tests_properties(crt_keyboard_fixture_contract PROPERTIES FIXTURES_SETUP crt_keyboard_corpus)
        add_test(NAME crt_keyboard_original COMMAND lezac_crt_keyboard_test --original ${CMAKE_CURRENT_BINARY_DIR}/crt-keyboard-cpu.bin)
        set_tests_properties(crt_keyboard_original PROPERTIES FIXTURES_REQUIRED crt_keyboard_corpus
            PASS_REGULAR_EXPRESSION "crt_keyboard_original=ok cases=6 comparisons=150")
        add_test(NAME crt_keyboard_classification COMMAND lezac_crt_keyboard_test --classification ${CMAKE_CURRENT_BINARY_DIR}/crt-keyboard-classification.bin)
        set_tests_properties(crt_keyboard_classification PROPERTIES FIXTURES_REQUIRED crt_keyboard_corpus
            PASS_REGULAR_EXPRESSION "bios_keyboard_classification=ok inputs=65536")
        add_test(NAME crt_keyboard_pending_oracle COMMAND lezac_crt_keyboard_test --pending-oracle ${CMAKE_CURRENT_BINARY_DIR}/crt-keyboard-pending.bin)
        set_tests_properties(crt_keyboard_pending_oracle PROPERTIES FIXTURES_REQUIRED crt_keyboard_corpus
            PASS_REGULAR_EXPRESSION "crt_keyboard_pending_oracle=ok cases=510 pending_inputs=255")
        add_test(NAME crt_keyboard_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_crt_keyboard_fixture.py)
        add_test(NAME keyboard_irq_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_keyboard_irq_fixture.py
            --cpu ${CMAKE_CURRENT_BINARY_DIR}/keyboard-irq-cpu.bin --bios ${CMAKE_CURRENT_BINARY_DIR}/keyboard-irq-bios.bin)
        set_tests_properties(keyboard_irq_fixture_contract PROPERTIES FIXTURES_SETUP keyboard_irq_corpus)
        add_test(NAME keyboard_irq_original COMMAND lezac_keyboard_irq_test --original ${CMAKE_CURRENT_BINARY_DIR}/keyboard-irq-cpu.bin)
        set_tests_properties(keyboard_irq_original PROPERTIES FIXTURES_REQUIRED keyboard_irq_corpus
            PASS_REGULAR_EXPRESSION "keyboard_irq_original=ok cases=82 comparisons=13552 instructions=13388 ordered_io=492")
        add_test(NAME bios_keyboard_original COMMAND lezac_keyboard_irq_test --bios ${CMAKE_CURRENT_BINARY_DIR}/keyboard-irq-bios.bin)
        set_tests_properties(bios_keyboard_original PROPERTIES FIXTURES_REQUIRED keyboard_irq_corpus
            PASS_REGULAR_EXPRESSION "bios_keyboard_original=ok cases=65536 bytes=9961472 pause_handoffs=64")
        add_test(NAME keyboard_irq_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_keyboard_irq_fixture.py)
        set_tests_properties(keyboard_irq_fixture_rejections PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME keyboard_device_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_keyboard_device_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/keyboard-device.bin)
        set_tests_properties(keyboard_device_fixture_contract PROPERTIES FIXTURES_SETUP keyboard_device_corpus)
        add_test(NAME keyboard_controller_original COMMAND lezac_keyboard_controller_test
            --original ${CMAKE_CURRENT_BINARY_DIR}/keyboard-device.bin)
        set_tests_properties(keyboard_controller_original PROPERTIES FIXTURES_REQUIRED keyboard_device_corpus
            PASS_REGULAR_EXPRESSION "keyboard_port_clock_original=ok cases=20 early_core_slices=14")
        add_test(NAME keyboard_device_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_keyboard_device_fixture.py)
        set_tests_properties(keyboard_device_fixture_rejections PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME game_keyboard_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_game_keyboard_fixture.py
            --cpu ${CMAKE_CURRENT_BINARY_DIR}/game-keyboard-cpu.bin)
        set_tests_properties(game_keyboard_fixture_contract PROPERTIES FIXTURES_SETUP game_keyboard_corpus)
        add_test(NAME game_keyboard_original COMMAND lezac_game_keyboard_test --original ${CMAKE_CURRENT_BINARY_DIR}/game-keyboard-cpu.bin)
        set_tests_properties(game_keyboard_original PROPERTIES FIXTURES_REQUIRED game_keyboard_corpus
            PASS_REGULAR_EXPRESSION "game_keyboard_original=ok cases=3 comparisons=260 reads=6")
        add_test(NAME game_keyboard_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_game_keyboard_fixture.py)
        add_test(NAME frame_world_raster_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_world_raster_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-world-raster.bin --report ${CMAKE_CURRENT_BINARY_DIR}/frame-world-raster-report.json)
        set_tests_properties(frame_world_raster_fixture_contract PROPERTIES FIXTURES_SETUP frame_world_raster_corpus)
        add_test(NAME frame_world_raster_original COMMAND lezac_frame_world_raster_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-world-raster.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(frame_world_raster_original PROPERTIES FIXTURES_REQUIRED frame_world_raster_corpus
            PASS_REGULAR_EXPRESSION "frame_world_raster_original=ok cases=22 replays=66 writes=2860080 full_frame_claim=0")
        add_test(NAME frame_world_raster_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_world_raster_fixture.py)
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_world_raster_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_world_raster_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/raster-mutations)
            set_tests_properties(frame_world_raster_mutations PROPERTIES
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR}"
                PASS_REGULAR_EXPRESSION "frame_world_raster_mutations=ok faults=4 original_source_preserved=1")
        endif()
        add_test(NAME frame_camera_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_camera_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-camera.bin --report ${CMAKE_CURRENT_BINARY_DIR}/frame-camera-report.json)
        set_tests_properties(frame_camera_fixture_contract PROPERTIES FIXTURES_SETUP frame_camera_corpus)
        add_test(NAME gran_loader_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_gran_loader_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/gran-loader.bin --report ${CMAKE_CURRENT_BINARY_DIR}/gran-loader-report.json)
        set_tests_properties(gran_loader_fixture_contract PROPERTIES FIXTURES_SETUP gran_loader_corpus)
        add_test(NAME gran_group_original COMMAND lezac_gran_group_original_test
            ${CMAKE_CURRENT_BINARY_DIR}/gran-loader.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(gran_group_original PROPERTIES FIXTURES_REQUIRED gran_loader_corpus
            PASS_REGULAR_EXPRESSION "gran_group_original=ok cases=24 complete_storage_bytes=75600 preserved_inactive_tail=1 owner_bindings=24")
        add_test(NAME gran_loader_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_gran_loader_fixture.py)
        add_test(NAME actor_animation_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_animation_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/actor-animation.bin --report ${CMAKE_CURRENT_BINARY_DIR}/actor-animation-report.json)
        set_tests_properties(actor_animation_fixture_contract PROPERTIES FIXTURES_SETUP actor_animation_corpus)
        add_test(NAME boss_links_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_links_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/boss-links.bin --report ${CMAKE_CURRENT_BINARY_DIR}/boss-links-report.json)
        set_tests_properties(boss_links_fixture_contract PROPERTIES FIXTURES_SETUP boss_links_corpus)
        add_test(NAME boss_links_original COMMAND lezac_boss_links_test
            ${CMAKE_CURRENT_BINARY_DIR}/boss-links.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(boss_links_original PROPERTIES FIXTURES_REQUIRED boss_links_corpus
            PASS_REGULAR_EXPRESSION "boss_links_original=ok cases=1413 replays=5652 comparisons=368425 writes=45014")
        add_test(NAME boss_links_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_boss_links_fixture.py)
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME boss_links_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_boss_links_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/boss-links.bin --out ${CMAKE_CURRENT_BINARY_DIR}/boss-links-mutations)
            set_tests_properties(boss_links_mutations PROPERTIES FIXTURES_REQUIRED boss_links_corpus
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR}"
                PASS_REGULAR_EXPRESSION "boss_links_mutations=ok faults=8 source_preserved=1")
        endif()
        add_test(NAME actor_animation_original COMMAND lezac_actor_animation_test
            ${CMAKE_CURRENT_BINARY_DIR}/actor-animation.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_animation_original PROPERTIES FIXTURES_REQUIRED actor_animation_corpus
            PASS_REGULAR_EXPRESSION "actor_animation_original=ok cases=1011 replays=4044 comparisons=71759 writes=14347 string_bytes=1897")
        add_test(NAME actor_animation_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_animation_fixture.py)
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME actor_animation_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_animation_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/actor-animation.bin --out ${CMAKE_CURRENT_BINARY_DIR}/actor-animation-mutations)
            set_tests_properties(actor_animation_mutations PROPERTIES FIXTURES_REQUIRED actor_animation_corpus
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR}"
                PASS_REGULAR_EXPRESSION "actor_animation_mutations=ok faults=8 original_source_preserved=1")
        endif()
        add_test(NAME standalone_camera_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_standalone_camera_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/standalone-camera.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/standalone-camera-report.json)
        set_tests_properties(standalone_camera_fixture_contract PROPERTIES FIXTURES_SETUP standalone_camera_corpus)
        add_test(NAME standalone_camera_original COMMAND lezac_standalone_camera_original_test
            ${CMAKE_CURRENT_BINARY_DIR}/standalone-camera.bin)
        set_tests_properties(standalone_camera_original PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            FIXTURES_REQUIRED standalone_camera_corpus ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "standalone_camera_original=ok cases=24 pixels=1536000 differences=0 live_owners=1")
        add_test(NAME standalone_camera_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_standalone_camera_fixture.py)
        add_test(NAME player_start_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_player_start_fixture.py --out ${CMAKE_CURRENT_BINARY_DIR}/player-start.bin)
        set_tests_properties(player_start_fixture_contract PROPERTIES FIXTURES_SETUP player_start_corpus)
        add_test(NAME player_start_cpu_original COMMAND lezac_player_start_test
            ${CMAKE_CURRENT_BINARY_DIR}/player-start.bin ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(player_start_cpu_original PROPERTIES FIXTURES_REQUIRED player_start_corpus
            PASS_REGULAR_EXPRESSION "player_start_cpu=ok cases=1043 replays=4172 comparisons=97877 writes=14053 runtime_errors=3 whole_game_parity=0")
        add_test(NAME player_start_app_original COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
            $<TARGET_FILE:lezac_cpp> --debug-player-start-original ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/player_start/app.bin)
        set_tests_properties(player_start_app_original PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            FIXTURES_REQUIRED player_start_corpus PASS_REGULAR_EXPRESSION
            "player_start_app=ok cases=1040 startup_placement=1040 reentry=1040 controlled=1 natural=0 whole_game_parity=0")
        add_test(NAME player_start_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_player_start_fixture.py --exe $<TARGET_FILE:lezac_cpp> -v)
        set_tests_properties(player_start_fixture_rejections PROPERTIES ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR}")
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME player_start_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_player_start_mutations.py --cxx ${CMAKE_CXX_COMPILER}
                --fixture ${CMAKE_CURRENT_BINARY_DIR}/player-start.bin --out ${CMAKE_CURRENT_BINARY_DIR}/player-start-mutations)
            set_tests_properties(player_start_mutations PROPERTIES FIXTURES_REQUIRED player_start_corpus
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR}"
                PASS_REGULAR_EXPRESSION "player_start_mutations=ok faults=5 source_preserved=1")
        endif()
        add_test(NAME frame_camera_original COMMAND lezac_frame_camera_test ${CMAKE_CURRENT_BINARY_DIR}/frame-camera.bin)
        set_tests_properties(frame_camera_original PROPERTIES FIXTURES_REQUIRED frame_camera_corpus
            PASS_REGULAR_EXPRESSION "frame_camera_original=ok cases=1876 replays=7504 comparisons=438001 runtime_errors=3 full_frame_claim=0")
        add_test(NAME frame_camera_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_camera_fixture.py)
        if(UNIX AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            add_test(NAME frame_camera_mutations COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_camera_mutations.py
                --cxx ${CMAKE_CXX_COMPILER} --out ${CMAKE_CURRENT_BINARY_DIR}/camera-mutations)
            set_tests_properties(frame_camera_mutations PROPERTIES
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR}"
                PASS_REGULAR_EXPRESSION "frame_camera_mutations=ok faults=4 original_source_preserved=1")
        endif()
        add_test(NAME frame_hud_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_hud_fixture.py
            --cpu ${CMAKE_CURRENT_BINARY_DIR}/frame-hud-cpu.bin --clock ${CMAKE_CURRENT_BINARY_DIR}/frame-hud-clock.bin
            --oracle ${CMAKE_CURRENT_BINARY_DIR}/frame-hud-oracle.bin)
        set_tests_properties(frame_hud_fixture_contract PROPERTIES FIXTURES_SETUP frame_hud_corpus)
        add_test(NAME frame_view_copy_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_view_copy_fixture.py
            --out ${CMAKE_CURRENT_BINARY_DIR}/frame-view-copy.bin
            --report ${CMAKE_CURRENT_BINARY_DIR}/frame-view-copy-report.json)
        set_tests_properties(frame_view_copy_fixture_contract PROPERTIES FIXTURES_SETUP frame_view_copy_corpus)
        add_test(NAME frame_view_copy_original COMMAND lezac_frame_view_copy_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-view-copy.bin)
        set_tests_properties(frame_view_copy_original PROPERTIES FIXTURES_REQUIRED frame_view_copy_corpus
            PASS_REGULAR_EXPRESSION "frame_view_copy_original=ok cases=12 replays=144 word_wrap_faults=3 full_frame_claim=0")
        add_test(NAME frame_view_copy_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_view_copy_fixture.py)
        add_test(NAME frame_foreground_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_foreground_fixture.py
            --cpu ${CMAKE_CURRENT_BINARY_DIR}/frame-foreground-cpu.bin --clock ${CMAKE_CURRENT_BINARY_DIR}/frame-foreground-clock.bin
            --palette ${CMAKE_CURRENT_BINARY_DIR}/frame-foreground-palette.bin)
        set_tests_properties(frame_foreground_fixture_contract PROPERTIES FIXTURES_SETUP frame_foreground_corpus)
        add_test(NAME frame_foreground_original COMMAND lezac_frame_foreground_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-foreground-cpu.bin ${CMAKE_CURRENT_BINARY_DIR}/frame-foreground-clock.bin)
        set_tests_properties(frame_foreground_original PROPERTIES FIXTURES_REQUIRED frame_foreground_corpus
            PASS_REGULAR_EXPRESSION "frame_foreground_original=ok cases=2 comparisons=216686 transfers=0 millisecond_grants=36 device_callbacks=18 predicted_irqs=0")
        add_test(NAME render_palette_original COMMAND lezac_frame_foreground_test --palette-oracle
            ${CMAKE_CURRENT_BINARY_DIR}/frame-foreground-palette.bin)
        set_tests_properties(render_palette_original PROPERTIES FIXTURES_REQUIRED frame_foreground_corpus
            PASS_REGULAR_EXPRESSION "render_palette_original=ok cases=96 callback_checks=384 profile_rejections=23")
        add_test(NAME frame_foreground_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_foreground_fixture.py)
        add_test(NAME frame_foreground_sdl_provenance COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_foreground_sdl_provenance.py)
        add_test(NAME foreground_live_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_foreground_live_fixture.py
            --cpu ${CMAKE_CURRENT_BINARY_DIR}/foreground-live-cpu.bin --clock ${CMAKE_CURRENT_BINARY_DIR}/foreground-live-clock.bin)
        set_tests_properties(foreground_live_fixture_contract PROPERTIES FIXTURES_SETUP foreground_live_corpus)
        add_test(NAME foreground_live_original COMMAND lezac_frame_foreground_test --live
            ${CMAKE_CURRENT_BINARY_DIR}/foreground-live-cpu.bin ${CMAKE_CURRENT_BINARY_DIR}/foreground-live-clock.bin)
        set_tests_properties(foreground_live_original PROPERTIES FIXTURES_REQUIRED foreground_live_corpus
            PASS_REGULAR_EXPRESSION "frame_foreground_live=ok cases=2 comparisons=289010 transfers=304 millisecond_grants=48 device_callbacks=22 predicted_irqs=2")
        add_test(NAME active_foreground_original COMMAND lezac_frame_foreground_test --active frozen
            ${CMAKE_CURRENT_BINARY_DIR}/frame-foreground-cpu.bin ${CMAKE_CURRENT_BINARY_DIR}/frame-foreground-clock.bin)
        set_tests_properties(active_foreground_original PROPERTIES FIXTURES_REQUIRED frame_foreground_corpus
            PASS_REGULAR_EXPRESSION "active_handoff=ok frame_foreground_original=ok cases=2 comparisons=216686")
        add_test(NAME active_foreground_live_original COMMAND lezac_frame_foreground_test --active live
            ${CMAKE_CURRENT_BINARY_DIR}/foreground-live-cpu.bin ${CMAKE_CURRENT_BINARY_DIR}/foreground-live-clock.bin)
        set_tests_properties(active_foreground_live_original PROPERTIES FIXTURES_REQUIRED foreground_live_corpus
            PASS_REGULAR_EXPRESSION "active_handoff=ok frame_foreground_live=ok cases=2 comparisons=289010 transfers=304 millisecond_grants=48 device_callbacks=22 predicted_irqs=2")
        add_test(NAME foreground_live_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_foreground_live_fixture.py)
        add_test(NAME frame_hud_original COMMAND lezac_frame_hud_test --original
            ${CMAKE_CURRENT_BINARY_DIR}/frame-hud-cpu.bin ${CMAKE_CURRENT_BINARY_DIR}/frame-hud-clock.bin)
        set_tests_properties(frame_hud_original PROPERTIES FIXTURES_REQUIRED frame_hud_corpus
            PASS_REGULAR_EXPRESSION "frame_hud_original=ok cases=2 comparisons=1386 string_transfers=304")
        add_test(NAME frame_hud_oracle COMMAND lezac_frame_hud_test --oracle ${CMAKE_CURRENT_BINARY_DIR}/frame-hud-oracle.bin)
        set_tests_properties(frame_hud_oracle PROPERTIES FIXTURES_REQUIRED frame_hud_corpus
            PASS_REGULAR_EXPRESSION "frame_hud_oracle=ok cases=17 copy_modes=2 full_endpoint_flags=1 timer_boundaries=655")
        add_executable(lezac_hud_objective_original_test tests/rendering/hud_objective_original_test.cpp)
        target_link_libraries(lezac_hud_objective_original_test PRIVATE lezac_rendering)
        add_test(NAME hud_objective_original COMMAND lezac_hud_objective_original_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-hud-oracle.bin)
        set_tests_properties(hud_objective_original PROPERTIES FIXTURES_REQUIRED frame_hud_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "hud_objective_original=ok cases=14 draws=84 indexed_pixels=13056 differences=0 flag_differences=0")
        add_test(NAME hud_objective_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_hud_objective_fixture.py
            --oracle ${CMAKE_CURRENT_BINARY_DIR}/hud-objective-oracle.bin)
        set_tests_properties(hud_objective_fixture_contract PROPERTIES FIXTURES_SETUP hud_objective_corpus)
        add_test(NAME hud_objective_boundaries COMMAND lezac_hud_objective_original_test
            ${CMAKE_CURRENT_BINARY_DIR}/hud-objective-oracle.bin)
        set_tests_properties(hud_objective_boundaries PROPERTIES FIXTURES_REQUIRED hud_objective_corpus
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "hud_objective_original=ok cases=17 draws=102 indexed_pixels=21504 differences=0 flag_differences=0")
        add_test(NAME hud_objective_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_hud_objective_fixture.py)
        set_tests_properties(hud_objective_fixture_rejections PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR}")
        add_test(NAME frame_hud_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_hud_fixture.py)
        add_test(NAME frame_display_instructions COMMAND lezac_frame_display_test --instructions
            ${CMAKE_CURRENT_BINARY_DIR}/frame-display-instructions.bin)
        set_tests_properties(frame_display_instructions PROPERTIES FIXTURES_REQUIRED frame_display_corpus
            PASS_REGULAR_EXPRESSION "frame_display_instructions=ok cases=256 comparisons=296714 runtime_error_cases=16")
        add_test(NAME frame_display_endpoints COMMAND lezac_frame_display_test --endpoints
            ${CMAKE_CURRENT_BINARY_DIR}/frame-display-endpoints.bin)
        set_tests_properties(frame_display_endpoints PROPERTIES FIXTURES_REQUIRED frame_display_corpus
            PASS_REGULAR_EXPRESSION "frame_display_endpoints=ok cases=196608 denominator_profiles=3 numerator_inputs=65536")
        add_test(NAME frame_display_oracle_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_display_oracle.py)
        add_test(NAME frame_display_control_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_display_controls.py
                --cpu-projection ${CMAKE_CURRENT_BINARY_DIR}/display-control-cpu.bin
                --clock-projection ${CMAKE_CURRENT_BINARY_DIR}/display-control-pic.bin)
        set_tests_properties(frame_display_control_fixture_contract PROPERTIES FIXTURES_SETUP display_control_corpus)
        add_test(NAME frame_display_control_original COMMAND lezac_frame_clock_test
            ${CMAKE_CURRENT_BINARY_DIR}/display-control-cpu.bin ${CMAKE_CURRENT_BINARY_DIR}/display-control-pic.bin)
        set_tests_properties(frame_display_control_original PROPERTIES FIXTURES_REQUIRED display_control_corpus
            PASS_REGULAR_EXPRESSION "frame_pacing_calculation_original=ok cases=2 comparisons=1768 delivered_irqs=0")
        add_test(NAME frame_display_control_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_display_controls.py)
        add_test(NAME frame_display_input_route_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_display_input_route.py)
        add_test(NAME frame_elapsed_oracle COMMAND lezac_frame_clock_test --oracle
            ${CMAKE_CURRENT_BINARY_DIR}/frame-elapsed-projection.bin)
        set_tests_properties(frame_elapsed_oracle PROPERTIES FIXTURES_REQUIRED frame_elapsed_corpus
            PASS_REGULAR_EXPRESSION "frame_elapsed_oracle=ok cases=3375 comparisons=6750")
        add_test(NAME frame_elapsed_oracle_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_elapsed_oracle.py)
        add_test(NAME frame_clock_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_clock_fixture.py
                --cpu-projection ${CMAKE_CURRENT_BINARY_DIR}/frame-clock-cpu.bin
                --clock-projection ${CMAKE_CURRENT_BINARY_DIR}/frame-clock-pic.bin)
        set_tests_properties(frame_clock_fixture_contract PROPERTIES FIXTURES_SETUP frame_clock_corpus)
        add_test(NAME frame_clock_original COMMAND lezac_frame_clock_test
            ${CMAKE_CURRENT_BINARY_DIR}/frame-clock-cpu.bin ${CMAKE_CURRENT_BINARY_DIR}/frame-clock-pic.bin)
        set_tests_properties(frame_clock_original PROPERTIES FIXTURES_REQUIRED frame_clock_corpus
            PASS_REGULAR_EXPRESSION "frame_clock_original=ok cases=2 comparisons=1492 delivered_irqs=1")
        add_test(NAME frame_clock_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_clock_fixture.py)
        add_test(NAME frame_clock_input_route_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_clock_input_route.py)
        add_test(NAME pic_work_clock_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_pic_work_clock_fixture.py
                --cpu-projection ${CMAKE_CURRENT_BINARY_DIR}/pic-dos-time-projection.bin
                --clock-projection ${CMAKE_CURRENT_BINARY_DIR}/pic-work-clock-projection.bin)
        set_tests_properties(pic_work_clock_fixture_contract PROPERTIES FIXTURES_SETUP pic_work_clock_corpus)
        add_test(NAME pic_dos_time_original COMMAND lezac_interruptible_dos_time_test
            ${CMAKE_CURRENT_BINARY_DIR}/pic-dos-time-projection.bin
            ${CMAKE_CURRENT_BINARY_DIR}/pic-work-clock-projection.bin)
        set_tests_properties(pic_dos_time_original PROPERTIES FIXTURES_REQUIRED pic_work_clock_corpus
            PASS_REGULAR_EXPRESSION "coupled_clock=1 predicted_irqs=2 later_cpu_flags_injected=0 whole_game_clock_claim=0")
        add_test(NAME pic_clock_input_route_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_pic_clock_input_route.py)
        add_test(NAME pic_work_clock_fixture_rejections
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_pic_work_clock_fixture.py)
        add_test(NAME interruptible_dos_time_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_interruptible_dos_time_fixture.py
                --projection ${CMAKE_CURRENT_BINARY_DIR}/interruptible-dos-time-projection.bin)
        set_tests_properties(interruptible_dos_time_fixture_contract PROPERTIES FIXTURES_SETUP interruptible_dos_time_corpus)
        add_test(NAME interruptible_dos_time_original COMMAND lezac_interruptible_dos_time_test
            ${CMAKE_CURRENT_BINARY_DIR}/interruptible-dos-time-projection.bin)
        set_tests_properties(interruptible_dos_time_original PROPERTIES FIXTURES_REQUIRED interruptible_dos_time_corpus
            PASS_REGULAR_EXPRESSION "interruptible_dos_time_original=ok cases=21 comparisons=13764 delivered_irqs=1")
        add_test(NAME dos_timer_capture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_dos_timer_capture.py)
        add_test(NAME interruptible_dos_time_fixture_rejections
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_interruptible_dos_time_fixture.py)
        add_test(NAME dos_time_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_dos_time_fixture.py
                --projection ${CMAKE_CURRENT_BINARY_DIR}/dos-time-projection.bin)
        set_tests_properties(dos_time_fixture_contract PROPERTIES FIXTURES_SETUP dos_time_corpus)
        add_test(NAME dos_time_capture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_dos_time_capture.py)
        add_test(NAME dos_time_fixture_rejections
            COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_dos_time_fixture.py)
        add_test(NAME dos_time_original COMMAND lezac_dos_time_test
            ${CMAKE_CURRENT_BINARY_DIR}/dos-time-projection.bin)
        set_tests_properties(dos_time_original PROPERTIES FIXTURES_REQUIRED dos_time_corpus
            PASS_REGULAR_EXPRESSION "dos_time_original=ok windows=20 comparisons=13040")
        add_test(NAME timer_irq_natural_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_timer_irq_natural_fixture.py
                --projection ${CMAKE_CURRENT_BINARY_DIR}/timer-irq-natural-projection.bin)
        set_tests_properties(timer_irq_natural_fixture_contract PROPERTIES FIXTURES_SETUP timer_irq_natural_corpus)
        add_test(NAME timer_irq_natural COMMAND lezac_timer_irq_natural_test
            ${CMAKE_CURRENT_BINARY_DIR}/timer-irq-natural-projection.bin)
        set_tests_properties(timer_irq_natural PROPERTIES FIXTURES_REQUIRED timer_irq_natural_corpus
            PASS_REGULAR_EXPRESSION "timer_irq_natural=ok comparisons=2868")
        add_test(NAME timer_irq_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_timer_irq_fixture.py
                --projection ${CMAKE_CURRENT_BINARY_DIR}/timer-irq-projection.bin)
        set_tests_properties(timer_irq_fixture_contract PROPERTIES FIXTURES_SETUP timer_irq_corpus)
        add_test(NAME timer_irq_fixture_rejections
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_timer_irq_fixture.py)
        add_test(NAME timer_irq_capture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_timer_irq_capture.py)
        add_test(NAME timer_irq_original COMMAND lezac_timer_irq_test
            ${CMAKE_CURRENT_BINARY_DIR}/timer-irq-projection.bin ${CMAKE_CURRENT_SOURCE_DIR}/PROEFS.SON)
        set_tests_properties(timer_irq_original PROPERTIES FIXTURES_REQUIRED timer_irq_corpus
            PASS_REGULAR_EXPRESSION "timer_irq_original=ok cases=164 comparisons=21090")
        add_test(NAME startup_timing_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_startup_timing_fixture.py)
        set_tests_properties(startup_timing_fixture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
        add_test(NAME crt_delay_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_original_crt_delay.py -v)
        set_tests_properties(crt_delay_fixture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
    endif()

    if(Python3_Interpreter_FOUND)
        add_test(NAME pattern_fill_original COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_pattern_fill_original.py
            --exe $<TARGET_FILE:lezac_cpp>
            --fixture ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/pattern_fill_original.json
            --out ${CMAKE_CURRENT_BINARY_DIR}/pattern-fill-original)
        add_test(NAME pattern_fill_checker COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_pattern_fill_checker.py)
        set_tests_properties(pattern_fill_original pattern_fill_checker PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 180
            ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
        set_tests_properties(pattern_fill_original PROPERTIES
            PASS_REGULAR_EXPRESSION "^pattern_fill_original=ok invocations=2 original_frames=6 verified_rgb_bytes=1152000 cursor_cases=6 first_evidence_unchanged=1 actual_app_fixture=1 natural_timing_claim=0")
        add_test(NAME frame_pacing_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_original_frame_pacing.py -v)
        set_tests_properties(frame_pacing_fixture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
        add_test(NAME frame_iteration_work_original
            COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_frame_iteration_work.py -v)
        set_tests_properties(frame_iteration_work_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 60
            ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
    endif()

    add_executable(lezac_jolly_cloud_rain_test tests/gameplay/jolly_cloud_rain_test.cpp)
    target_include_directories(lezac_jolly_cloud_rain_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME jolly_cloud_lifecycle COMMAND lezac_cpp --debug-jolly-cloud-lifecycle)
    set_tests_properties(jolly_cloud_lifecycle PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "jolly_cloud_lifecycle=ok shared_rearm=1 reset=1 held_states=4 final_attempt=1 production_frame=1 deferred_movement=1 zero_rng=1 natural_pickup=0 whole_game_claim=0")
    if(Python3_Interpreter_FOUND)
        foreach(rain_mode IN ITEMS core app)
            if(rain_mode STREQUAL "app")
                set(rain_exe $<TARGET_FILE:lezac_cpp>)
                set(rain_args --app)
            else()
                set(rain_exe $<TARGET_FILE:lezac_jolly_cloud_rain_test>)
                set(rain_args)
            endif()
            add_test(NAME jolly_cloud_${rain_mode}_original
                COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_jolly_cloud_original.py
                    --exe ${rain_exe} ${rain_args} --out ${CMAKE_CURRENT_BINARY_DIR}/jolly-cloud-checks)
            set_tests_properties(jolly_cloud_${rain_mode}_original PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 45
                ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "jolly_cloud_original=ok cases=8 samples=293 compared_bytes=[0-9]+ production_app=[01] natural=0 whole_game_claim=0")
        endforeach()
        add_test(NAME jolly_cloud_checker_contracts
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_jolly_cloud_checker.py
                --exe $<TARGET_FILE:lezac_jolly_cloud_rain_test>)
        set_tests_properties(jolly_cloud_checker_contracts PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 30
            ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy")
    endif()

    add_executable(lezac_flame_contact_word_test tests/gameplay/flame_contact_word_test.cpp)
    target_include_directories(lezac_flame_contact_word_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)

    if(Python3_Interpreter_FOUND)
        add_test(NAME original_end_run_repeat COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_end_run_repeat.py
            --exe $<TARGET_FILE:lezac_original_end_run_test>
            --fixtures ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures
            --out ${CMAKE_CURRENT_BINARY_DIR}/original-end-run-repeat)
        set_tests_properties(original_end_run_repeat PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
            TIMEOUT 180
            PASS_REGULAR_EXPRESSION "^original_end_run_repeat=ok invocations=2 flows=16 compared_saved_bytes=2944 first_evidence_unchanged=1")
        foreach(record_profile IN ITEMS records entry)
            if(record_profile STREQUAL "records")
                set(record_repeat_target lezac_records_page_test)
                set(record_repeat_name records_page_repeat)
                set(record_repeat_pixels 512000)
            else()
                set(record_repeat_target lezac_record_entry_page_test)
                set(record_repeat_name record_entry_page_repeat)
                set(record_repeat_pixels 2048000)
            endif()
            add_test(NAME ${record_repeat_name} COMMAND ${Python3_EXECUTABLE} -S -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_record_pages_repeat.py
                --profile ${record_profile} --exe $<TARGET_FILE:${record_repeat_target}>
                --fixtures ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures
                --out ${CMAKE_CURRENT_BINARY_DIR}/${record_repeat_name})
            set_tests_properties(${record_repeat_name} PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
                TIMEOUT 180
                PASS_REGULAR_EXPRESSION "^record_pages_repeat=ok profile=${record_profile} invocations=2 compared_pixels=${record_repeat_pixels} first_evidence_unchanged=1")
        endforeach()
        add_test(NAME end_screen_repeat COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_end_screen_repeat.py
            --exe $<TARGET_FILE:lezac_end_screen_test> --fixtures ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures
            --out ${CMAKE_CURRENT_BINARY_DIR}/end-screen-repeat)
        set_tests_properties(end_screen_repeat PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
            TIMEOUT 180
            PASS_REGULAR_EXPRESSION "^end_screen_repeat=ok invocations=2 original_frames=4 compared_pixels=256000 first_evidence_unchanged=1")
        add_test(NAME record_save_repeat COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_record_save_repeat.py
            --exe $<TARGET_FILE:lezac_record_save_original_test>
            --fixture ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/record_save_original.dat
            --out ${CMAKE_CURRENT_BINARY_DIR}/record-save-repeat)
        set_tests_properties(record_save_repeat PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
            TIMEOUT 180
            PASS_REGULAR_EXPRESSION "^record_save_repeat=ok invocations=2 binary_cases=10 compared_bytes=920 first_evidence_unchanged=1")
        add_test(NAME buffered_menu_output_tools_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_buffered_menu_output.py -v)
        set_tests_properties(buffered_menu_output_tools_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30)
        add_test(NAME corpse_animation_tools_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_corpse_animation_tools.py -v)
        set_tests_properties(corpse_animation_tools_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30)
        set(LEZAC_CORPSE_SKIP_SOURCE ${CMAKE_CURRENT_BINARY_DIR}/corpse-animation-skip/app.cpp)
        add_custom_command(OUTPUT ${LEZAC_CORPSE_SKIP_SOURCE}
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/make_corpse_animation_skip_mutant.py
                --source ${CMAKE_CURRENT_SOURCE_DIR}/src/gameplay/gameplay_operations.cpp --out ${LEZAC_CORPSE_SKIP_SOURCE}
            DEPENDS src/gameplay/gameplay_operations.cpp tools/make_corpse_animation_skip_mutant.py
            VERBATIM)
        lezac_add_gameplay_mutant(lezac_corpse_animation_skip_mutant ${LEZAC_CORPSE_SKIP_SOURCE})
        add_test(NAME corpse_animation_skip_mutant
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_corpse_animation_skip_mutant.py
                --exe $<TARGET_FILE:lezac_corpse_animation_skip_mutant>
                --fixture ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_animation_original.txt
                --out ${CMAKE_CURRENT_BINARY_DIR}/corpse-animation-mutant-checks)
        set_tests_properties(corpse_animation_skip_mutant PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 60
            PASS_REGULAR_EXPRESSION "^corpse_animation_skip_mutant=rejected actual_app=1 expected_boundary_failure=1 seeded=1 natural_route=0 whole_game_claim=0")
        add_test(NAME monster_animation_fixture_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_animation_fixture_contract.py
                --exe $<TARGET_FILE:lezac_monster_animation_original_test>
                --fixture ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_animation_original.txt)
        set_tests_properties(monster_animation_fixture_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 60
            PASS_REGULAR_EXPRESSION "^monster_animation_fixture_contract=ok accepted=2 rejected=7 compiled_helper=1 production_app=0")
        foreach(transient_target IN ITEMS helper app)
            if(transient_target STREQUAL "app")
                set(transient_exe $<TARGET_FILE:lezac_cpp>)
                set(transient_app_flag --production-app)
            else()
                set(transient_exe $<TARGET_FILE:lezac_transient_storage_probe>)
                set(transient_app_flag)
            endif()
            add_test(NAME transient_storage_${transient_target}_original
                COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_transient_storage_original.py
                    --exe ${transient_exe} ${transient_app_flag}
                    --out ${CMAKE_CURRENT_BINARY_DIR}/transient-storage-checks)
            set_tests_properties(transient_storage_${transient_target}_original PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 60
                PASS_REGULAR_EXPRESSION "^transient_storage_original=ok operations=256 compared_bytes=403200")
        endforeach()
        add_test(NAME transient_storage_tools_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_transient_storage_checker.py -v)
        set_tests_properties(transient_storage_tools_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30)
        foreach(marker_target IN ITEMS helper app)
            if(marker_target STREQUAL "app")
                set(marker_exe $<TARGET_FILE:lezac_cpp>)
                set(marker_app_flag --production-app)
            else()
                set(marker_exe $<TARGET_FILE:lezac_marker_storage_probe>)
                set(marker_app_flag)
            endif()
            add_test(NAME marker_storage_${marker_target}_original
                COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_marker_storage_original.py
                    --exe ${marker_exe} ${marker_app_flag}
                    --out ${CMAKE_CURRENT_BINARY_DIR}/marker-storage-checks)
            set_tests_properties(marker_storage_${marker_target}_original PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 60
                PASS_REGULAR_EXPRESSION "^marker_storage_original=ok operations=1008 compared_bytes=1587600")
        endforeach()
        add_test(NAME marker_storage_tools_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_marker_storage_checker.py -v)
        set_tests_properties(marker_storage_tools_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30)
        foreach(reward_target IN ITEMS helper app)
            if(reward_target STREQUAL "app")
                set(reward_exe $<TARGET_FILE:lezac_cpp>)
                set(reward_app_flag --production-app)
            else()
                set(reward_exe $<TARGET_FILE:lezac_reward_storage_probe>)
                set(reward_app_flag)
            endif()
            add_test(NAME reward_storage_${reward_target}_original
                COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_reward_storage_original.py
                    --exe ${reward_exe} ${reward_app_flag}
                    --out ${CMAKE_CURRENT_BINARY_DIR}/reward-storage-checks)
            set_tests_properties(reward_storage_${reward_target}_original PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 60
                PASS_REGULAR_EXPRESSION "^reward_storage_original=ok operations=4982 compared_bytes=7896470")
            add_test(NAME reward_storage_${reward_target}_protocol
                COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_reward_storage_protocol.py
                    --exe ${reward_exe} ${reward_app_flag}
                    --out ${CMAKE_CURRENT_BINARY_DIR}/reward-storage-checks)
            set_tests_properties(reward_storage_${reward_target}_protocol PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 60
                PASS_REGULAR_EXPRESSION "^reward_storage_protocol=ok rejected=34")
        endforeach()
        add_test(NAME reward_storage_tools_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_reward_storage_checker.py -v)
        set_tests_properties(reward_storage_tools_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30)
        foreach(corpse_target IN ITEMS helper app)
            if(corpse_target STREQUAL "app")
                set(corpse_exe $<TARGET_FILE:lezac_cpp>)
                set(corpse_app_flag --production-app)
            else()
                set(corpse_exe $<TARGET_FILE:lezac_corpse_storage_probe>)
                set(corpse_app_flag)
            endif()
            add_test(NAME corpse_storage_${corpse_target}_original
                COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_corpse_storage_original.py
                    --exe ${corpse_exe} ${corpse_app_flag}
                    --out ${CMAKE_CURRENT_BINARY_DIR}/corpse-storage-checks)
            set_tests_properties(corpse_storage_${corpse_target}_original PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 60
                PASS_REGULAR_EXPRESSION "^corpse_storage_original=ok operations=3252 compared_bytes=5180436")
            add_test(NAME corpse_storage_${corpse_target}_protocol
                COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_corpse_storage_protocol.py
                    --exe ${corpse_exe} ${corpse_app_flag}
                    --out ${CMAKE_CURRENT_BINARY_DIR}/corpse-storage-checks)
            set_tests_properties(corpse_storage_${corpse_target}_protocol PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 60
                PASS_REGULAR_EXPRESSION "^corpse_storage_protocol=ok rejected=36")
        endforeach()
        add_test(NAME corpse_storage_tools_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_corpse_storage_checker.py -v)
        set_tests_properties(corpse_storage_tools_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30)
        add_test(NAME actor_storage_core_original
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_storage_core.py
                --exe $<TARGET_FILE:lezac_actor_storage_test>
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-storage-checks)
        set_tests_properties(actor_storage_core_original PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 60
            PASS_REGULAR_EXPRESSION "^actor_storage_core=ok operations=5852 compared_bytes=9216900 compiled_core=1 production_app=0 whole_game_claim=0")
        add_test(NAME actor_storage_checker_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_storage_checker.py -v)
        set_tests_properties(actor_storage_checker_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30)
        add_test(NAME clocked_sound_routing
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_clocked_sound_routing.py)
        set_tests_properties(clocked_sound_routing PROPERTIES PASS_REGULAR_EXPRESSION
            "clocked_sound_routing=ok live_paths=2 request_paths=4 mutations=23 native_timing_claim=0")
        add_test(NAME clocked_sound_routing_mutations
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tests/test_clocked_sound_routing.py)
        set_tests_properties(clocked_sound_routing_mutations PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30)
        add_test(NAME clocked_sound_deadline_contract
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_clocked_sound_deadline.py)
        set_tests_properties(clocked_sound_deadline_contract PROPERTIES PASS_REGULAR_EXPRESSION
            "clocked_sound_deadline_contract=ok mutations=12 compiled_live_claim=0 native_timing_claim=0")
        add_test(NAME sound_pitch_original
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_pitch_original.py
                    --exe $<TARGET_FILE:lezac_sound_pitch_test>)
        set_tests_properties(sound_pitch_original PROPERTIES PASS_REGULAR_EXPRESSION
            "sound_pitch_original=ok frequencies=65536 helper_bytes=45 numerator=1193181 ignored_max=18")
        add_test(NAME sound_interrupt_original
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_interrupt_original.py
                    --exe $<TARGET_FILE:lezac_sound_interrupt_test>)
        set_tests_properties(sound_interrupt_original PROPERTIES PASS_REGULAR_EXPRESSION
            "sound_interrupt_original=ok windows=4 phase_cases=16777216 bank_cases=8320 direct_cases=149445 priority_cases=65536")
    endif()

    if(Python3_Interpreter_FOUND)
        add_test(NAME flame_contact_word
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_flame_contact_word.py
                    --exe $<TARGET_FILE:lezac_flame_contact_word_test>)
        set_tests_properties(flame_contact_word PROPERTIES
            PASS_REGULAR_EXPRESSION "flame_contact_word=ok cases=1376256 groups=21 executed_original_fixture=1 output_mutants=4 natural_gameplay=0 whole_game_parity=0")
        add_test(NAME flame_contact_word_contract
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_flame_contact_word.py --self-check)
        set_tests_properties(flame_contact_word_contract PROPERTIES
            PASS_REGULAR_EXPRESSION "flame_contact_word_contract=ok source_mutants=25 compiled_cpp=0 natural_gameplay=0")
        add_test(NAME flame_seeded_cursor_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_flame_seeded_cursor_contract.py -v)
        set_tests_properties(flame_seeded_cursor_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
        add_test(NAME level_exporter_counts
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_level_exporter_counts.py)
        set_tests_properties(level_exporter_counts PROPERTIES
            PASS_REGULAR_EXPRESSION "level_exporter_counts=ok shipped_levels=7 boundary_words=8 committed_bank=1 glyph_independent=1")
        add_test(NAME resource_exports
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_resource_exports.py -v)
        add_test(NAME main_menu_original
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_main_menu_fixture.py
                    --exe $<TARGET_FILE:lezac_main_menu_test>)
        set_tests_properties(main_menu_original PROPERTIES
            PASS_REGULAR_EXPRESSION "main_menu_original=ok frames=16 pixels=1024000 text_steps=313 fade_steps=128 mutations=15 whole_game_parity=0")
        add_test(NAME main_menu_capture_self_check
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_main_menu.py --self-check)
        set_tests_properties(main_menu_capture_self_check PROPERTIES
            PASS_REGULAR_EXPRESSION "main_menu_capture_self_check=ok windows=2 arena=4096 fade_zero=1 live=0")
        add_test(NAME main_menu_character_evidence
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_main_menu_character_evidence.py)
        set_tests_properties(main_menu_character_evidence PROPERTIES
            PASS_REGULAR_EXPRESSION "main_menu_character_evidence=ok original_cases=16 failed_records=5 mutations=6 whole_game_parity=0")
        add_test(NAME original_work_clock_evidence
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_original_work_clock.py -v)
        set_tests_properties(original_work_clock_evidence PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
        add_test(NAME bios_menu_input_evidence
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_bios_menu_input_evidence.py)
        set_tests_properties(bios_menu_input_evidence PROPERTIES
            PASS_REGULAR_EXPRESSION "bios_menu_evidence=ok originals=13 failed_records=4 cpp_physical_cases=3 sources=6 images=6 rejection_mutations=7 whole_game_parity=0 manual_input=0")
        add_test(NAME legacy_keypad_evidence
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_legacy_keypad_evidence.py)
        set_tests_properties(legacy_keypad_evidence PROPERTIES
            PASS_REGULAR_EXPRESSION "legacy_keypad_evidence=ok originals=8 failed_records=7 cpp_live_cases=4 sources=4 images=8 rejection_mutations=10 whole_game_parity=0 manual_input=0")
        add_test(NAME source_guardrails_selftest
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_source_guardrails.py)
        set_tests_properties(source_guardrails_selftest PROPERTIES
            PASS_REGULAR_EXPRESSION "^source_guardrails_selftest=ok")
    endif()

    add_test(NAME validate_assets COMMAND $<TARGET_FILE:lezac_cpp> --validate)
    set_tests_properties(validate_assets PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "level_7=140x52 objective_tile=106 required_bonus=1 destruction=10 spawners=0 portals=2 triggers=1")

    add_test(NAME validate_json_assets
        COMMAND ${CMAKE_COMMAND} -E env LEZAC_LOAD_JSON_ASSETS=1
                $<TARGET_FILE:lezac_cpp> --validate)
    set_tests_properties(validate_json_assets PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "level_7=140x52 objective_tile=106 required_bonus=1 destruction=10 spawners=0 portals=2 triggers=1")

    add_test(NAME validate_build_dir_original_assets
        COMMAND ${CMAKE_COMMAND} -E chdir $<TARGET_FILE_DIR:lezac_cpp>
                $<TARGET_FILE:lezac_cpp> --validate)
    set_tests_properties(validate_build_dir_original_assets PROPERTIES
        PASS_REGULAR_EXPRESSION
            "level_7=140x52 objective_tile=106 required_bonus=1 destruction=10 spawners=0 portals=2 triggers=1")

    add_test(NAME install_layout_smoke
        COMMAND ${CMAKE_COMMAND}
                -D BUILD_DIR=${CMAKE_BINARY_DIR}
                -D CONFIG=$<CONFIG>
                -D INSTALL_DIR=${CMAKE_CURRENT_BINARY_DIR}/install_layout_smoke
                -P ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_install_layout.cmake)
    set_tests_properties(install_layout_smoke PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^install_layout=ok resources=20 sdl3_runtime=[01] validate=1")

    add_test(NAME windows_runtime_policy
        COMMAND ${CMAKE_COMMAND} -P ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_windows_runtime_policy.cmake)
    set_tests_properties(windows_runtime_policy PROPERTIES
        PASS_REGULAR_EXPRESSION "^windows_runtime_policy=ok cases=36 separators=2 case_insensitive=1 exact_root=1")

    add_test(NAME core_resource_raw_roundtrip
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-core-resource-raw-roundtrip)
    set_tests_properties(core_resource_raw_roundtrip PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^core_resource_raw_roundtrip=ok palette_size=768 palette_sum=20767 palette_weighted=6683027 palette_xor=0x31 background_raw_size=34292 background_sum=2442898 background_weighted=37574726726 background_xor=0x30 background_pixels=64000 background_pixel_sum=7462763 background_pixel_nonzero=63832 background_pixel_xor=0x2b tile_raw_size=8450 tile_count=132 tile_payload=8448 tile_sum=601303 tile_weighted=2783120138 tile_xor=0x01")

    add_test(NAME shipped_file_manifest
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-shipped-file-manifest)
    set_tests_properties(shipped_file_manifest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^shipped_file_manifest=ok files=14 total_size=193537 total_sum=13037980 total_weighted=235960201921 total_xor=0x6e exe_size=52384 exe_image_base=0x0770 exe_image_size=50480 exe_filename_names=10 exe_filename_refs=15 exe_sound_anchor=1000:0626 exe_gran_anchor=1000:2ad4 exe_level_anchor=1000:2ef3 exe_record_refs=2 exe_font_refs=5 docs=2 setup_log=566")

    add_test(NAME port_completion_status
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-port-completion-status)
    set_tests_properties(port_completion_status PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "port_completion_status=ok subsystems=23 implemented=23 open_original_evidence_items=3 port_functionally_complete=0 original_fidelity_claim=0")

    add_test(NAME original_asset_load
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-original-asset-load)
    set_tests_properties(original_asset_load PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^original_asset_load=ok palettes=2 background=320x200 pixels=64000 tiles=132 sprites=250 records=7 sound_steps=130 sound_chunks=6 gran_records=7 levels=7 cells=47700 spawners=15 portals=21 triggers=3")

    add_test(NAME validate_original_assets
        COMMAND ${CMAKE_COMMAND} -E env LEZAC_LOAD_ORIGINAL_ASSETS=1
                $<TARGET_FILE:lezac_cpp> --validate)
    set_tests_properties(validate_original_assets PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "level_7=140x52 objective_tile=106 required_bonus=1 destruction=10 spawners=0 portals=2 triggers=1")

    add_test(NAME level_raw_roundtrip
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-level-raw-roundtrip)
    set_tests_properties(level_raw_roundtrip PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "level_raw_roundtrip=ok levels=7 cells=47700 spawners=15 portals=21 triggers=3 fieldA_prefix=0x4000 fieldA_words=0x4005,0x401e,0x4036,0x403c,0x4066,0x409f,0x4041 fieldA_payloads=5,30,54,60,102,159,65 fieldB_words=0x0042,0x0189,0x02e3,0x01b3,0x03dc,0x0aa4,0x014a fieldB_total=5675")

    add_test(NAME word_layer_embedded_fields
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-word-layer)
    set_tests_properties(word_layer_embedded_fields PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "word_layer=ok levels=7 low=5675 high=501 high_unique=501 high_components=268 high_same_word_components=501 fieldB_total=5675 fieldB_matches_low=7 fieldA_payload_matches_high=1 fieldA_payload_matches_high_unique=1 fieldA_payload_matches_high_components=0 fieldA_payload_matches_high_same_word_components=1")

    add_test(NAME level_completion_denominator
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-level-completion-denominator)
    set_tests_properties(level_completion_denominator PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^level_completion_denominator=ok levels=7 fieldB_denominators=66,393,739,435,988,2724,330 required_destruction=50,60,20,70,65,40,10 thresholds=33,236,148,305,643,1090,33 before_blocked=7 at_complete=7 fieldB_total=5675 percent_model=integer_floor required_bonus=1,3,7,3,8,8,1 bonus_before_blocked=7")

    add_test(NAME fixed_point_integration
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-fixed)
    set_tests_properties(fixed_point_integration PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "vel=64 ticks=4 pos=1 frac=0[ \n\r\t]+vel=-64 ticks=1 pos=-1 frac=192[ \n\r\t]+vel=-64 ticks=4 pos=-1 frac=0[ \n\r\t]+vel=256 ticks=4 pos=4 frac=0[ \n\r\t]+vel=-256 ticks=4 pos=-4 frac=0")

    add_test(NAME ui_smoke_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --smoke-ui 3)
    set_tests_properties(ui_smoke_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^ui_smoke=ok frames=3 frame_inspection=1")

    add_test(NAME ui_controls_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --smoke-controls)
    set_tests_properties(ui_controls_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^control_smoke=ok manual_controls=s,e,r fire_keys=n,kp0,insert background_toggle=1 view_width=320->312->320 two_player_width_locked=1 frame_inspection=1 reentry_key_release=1 shared_fire_consumption=1 width_step=8 width_min=168 width_max=320 ignored_bounds=2 backdrop_latched=1 width_repeat=1")

    add_test(NAME ui_controls_json_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy LEZAC_LOAD_JSON_ASSETS=1
                $<TARGET_FILE:lezac_cpp> --smoke-controls)
    set_tests_properties(ui_controls_json_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/src
        PASS_REGULAR_EXPRESSION "^control_smoke=ok .*reentry_key_release=1 shared_fire_consumption=1")

    add_test(NAME menu_frame_flow_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-menu-frame-flow)
    set_tests_properties(menu_frame_flow_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^menu_frame_flow=ok pages=main,info,instructions,records unique_frames=[0-9]+ gameplay_background_toggle=1 records_sound_cursor=0x0024 records_sound_priority=2 start_game=1 escape_exit=1 frame_inspection=1")

    add_test(NAME buffered_menu_repeat_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-buffered-menu-repeat)
    set_tests_properties(buffered_menu_repeat_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^buffered_menu_repeat=ok players=2 consumed_menu_skip=1 consumed_intro_skip=1 later_repeat_ack=1 modifiers_ignored=1 gameplay_commands_unchanged=1 escape_repeat=1 frame_inspection=1 queued_alt_release_consumed=1 pending_alt_preserved=1 end_modifiers=2 end_repeats=3 end_acknowledgements=2 prompt_skips=4 field_bounds=1")

    foreach(render_mode IN ITEMS single split)
        if(render_mode STREQUAL "single")
            set(render_fixture render_boundary_original.txt)
            set(render_width 312)
            set(render_pixels 1422720)
        else()
            set(render_fixture render_boundary_split_original.txt)
            set(render_width 152)
            set(render_pixels 693120)
        endif()
        add_test(NAME render_boundary_${render_mode}
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    $<TARGET_FILE:lezac_cpp> --debug-render-boundary-original
                    tests/fixtures/${render_fixture})
        set_tests_properties(render_boundary_${render_mode} PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "render_boundary_original=ok views=30 width=${render_width} compared_pixels=${render_pixels} normalized_rgb=1 gradient_generation=1 seeded_map_backdrop=1 natural_route=0 whole_game_parity=0")
    endforeach()
    foreach(render_level IN ITEMS 3 4 5 6)
        if(render_level EQUAL 3 OR render_level EQUAL 6)
            set(render_views 13)
            set(render_pixels 616512)
        else()
            set(render_views 15)
            set(render_pixels 711360)
        endif()
        add_test(NAME render_boundary_tall_level${render_level}
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    $<TARGET_FILE:lezac_cpp> --debug-render-boundary-original
                    tests/fixtures/render_boundary_tall_level${render_level}_original.txt)
        set_tests_properties(render_boundary_tall_level${render_level} PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "render_boundary_original=ok views=${render_views} width=312 compared_pixels=${render_pixels} normalized_rgb=1 gradient_generation=1 seeded_map_backdrop=1 natural_route=0 whole_game_parity=0")
    endforeach()
    add_test(NAME render_boundary_tall_split
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-render-boundary-original
                tests/fixtures/render_boundary_tall_level3_split_original.txt)
    set_tests_properties(render_boundary_tall_split PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "render_boundary_original=ok views=15 width=152 compared_pixels=346560 normalized_rgb=1 gradient_generation=1 seeded_map_backdrop=1 natural_route=0 whole_game_parity=0")
    if(Python3_Interpreter_FOUND)
        add_test(NAME render_boundary_capture_contract
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_render_boundary.py --self-check)
        set_tests_properties(render_boundary_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "render_capture_self_check=ok windows=12 cases=30 live=0")
        add_test(NAME render_boundary_tall_capture_contract
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_render_boundary.py --self-check --level 6)
        set_tests_properties(render_boundary_tall_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "render_capture_self_check=ok windows=12 cases=15 live=0")
        add_test(NAME render_boundary_fixture_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_render_boundary_fixture.py
                    --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(render_boundary_fixture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "render_boundary_fixture=ok captures=7 lf_crlf=1 truncated_rejected=7 mutations_rejected=174 no_output_files=1")
    endif()

    foreach(palette_level IN ITEMS 1 4)
        add_test(NAME red_palette_level${palette_level}_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    $<TARGET_FILE:lezac_cpp> --debug-red-palette-original
                    tests/fixtures/red_palette_level${palette_level}_original.txt)
        set_tests_properties(red_palette_level${palette_level}_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "red_palette_original=ok cases=4 samples=122 writes=[0-9]+ compared_pixels=5785728 actual_dac=1 frame_wrap=1 byte_wrap=1 seeded_scene=1 natural_route=0 whole_game_parity=0")
    endforeach()
    add_test(NAME red_palette_lifecycle
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-red-palette-lifecycle)
    set_tests_properties(red_palette_lifecycle PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "red_palette_lifecycle=ok gameplay_cadence=1 pause_menu_intro_hold=1 level_frame_preserved=1 new_game_frame_reset=1 phase_preserved=1 frame_wrap=1")
    if(Python3_Interpreter_FOUND)
        add_test(NAME red_palette_capture_contract
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_red_palette.py --self-check)
        set_tests_properties(red_palette_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "palette_capture_self_check=ok windows=6 cases=4 samples=122 live=0")
        add_test(NAME red_palette_fixture_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_red_palette_fixture.py
                    --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(red_palette_fixture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "red_palette_fixture=ok captures=2 lf_crlf=1 truncated_rejected=2 mutations_rejected=42 indexed_hashes=1 no_output_files=1")
    endif()

    add_test(NAME gameplay_palette_presentation
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-gameplay-palette-presentation)
    set_tests_properties(gameplay_palette_presentation PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "gameplay_palette_presentation=ok frames=80 pre_actor_frame_retained=1 indexed_pixels=[0-9]+ rgb_pixels=[0-9]+ recolored_world=[0-9]+ recolored_hud=[0-9]+ actual_tick_and_present=1 seeded_scene=1 natural_route=0 whole_game_parity=0")
    if(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND Python3_Interpreter_FOUND)
        add_library(lezac_sdl_present_observer SHARED tests/rendering/sdl_present_observer.cpp)
        target_link_libraries(lezac_sdl_present_observer PRIVATE SDL3::SDL3-shared ${CMAKE_DL_LIBS})
        set_property(TARGET lezac_sdl_present_observer APPEND PROPERTY BUILD_RPATH "$<TARGET_FILE_DIR:SDL3::SDL3-shared>")
        add_test(NAME gameplay_palette_sdl_submission
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_gameplay_palette_present.py
                --exe $<TARGET_FILE:lezac_cpp> --observer $<TARGET_FILE:lezac_sdl_present_observer>)
        set_tests_properties(gameplay_palette_sdl_submission PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "gameplay_palette_sdl=ok pixels=64000 exact_scale=3 late_palette_submitted=1 seeded_scene=1 natural_route=0 whole_game_parity=0")
        add_test(NAME gameplay_palette_check_failures
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_gameplay_palette_present.py)
        set_tests_properties(gameplay_palette_check_failures PROPERTIES
            ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")
    endif()

    foreach(capacity_mode IN ITEMS bomb spawner)
        add_test(NAME shared_capacity_${capacity_mode}_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    $<TARGET_FILE:lezac_cpp> --debug-shared-capacity-original
                    tests/fixtures/shared_capacity_${capacity_mode}_original.txt)
        set_tests_properties(shared_capacity_${capacity_mode}_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "shared_capacity_original=ok mode=${capacity_mode} cases=[0-9]+ accepted=[0-9]+ rejected=[0-9]+ existing_actors_unchanged=1 inventory=1 rng=1 spawner_reload=1 seeded=1 natural_route=0 whole_game_parity=0")
        if(Python3_Interpreter_FOUND)
            add_test(NAME shared_capacity_${capacity_mode}_capture_contract
                COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_shared_capacity.py
                        --self-check --mode ${capacity_mode})
            set_tests_properties(shared_capacity_${capacity_mode}_capture_contract PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION "shared_capacity_capture_self_check=ok windows=8 live=0")
        endif()
    endforeach()
    if(Python3_Interpreter_FOUND)
        add_test(NAME shared_capacity_fixture_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_shared_capacity_fixture.py
                    --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(shared_capacity_fixture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "shared_capacity_fixture=ok captures=2 lf_crlf=1 truncated_rejected=2 mutations_rejected=64 no_output_files=1")
    endif()

    add_test(NAME shared_actor_order_original
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-shared-actor-order-original
                tests/fixtures/shared_actor_order_original.txt)
    set_tests_properties(shared_actor_order_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "shared_actor_order_original=ok cases=10 samples=410 actor_states=7685 stable_compaction=1 same_pass_appends=1 in_place_conversion=1 rng=1 map=1 seeded=1 natural_route=0 whole_game_parity=0 birth_id_conservation=1")
    if(Python3_Interpreter_FOUND)
        set(actor_identity_mutant_source ${CMAKE_CURRENT_BINARY_DIR}/actor-identity-mutant/app.cpp)
        add_custom_command(OUTPUT ${actor_identity_mutant_source}
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/make_corpse_identity_mutant.py
                --source ${CMAKE_CURRENT_SOURCE_DIR}/src/gameplay/gameplay_operations.cpp --out ${actor_identity_mutant_source}
            DEPENDS src/gameplay/gameplay_operations.cpp tools/make_corpse_identity_mutant.py VERBATIM)
        lezac_add_gameplay_mutant(lezac_actor_identity_mutant ${actor_identity_mutant_source})
        add_test(NAME corpse_conversion_identity_mutant
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_corpse_identity_mutant.py
                --exe $<TARGET_FILE:lezac_actor_identity_mutant>
                --fixture ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/shared_actor_order_original.txt
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-identity-mutant-checks)
        set_tests_properties(corpse_conversion_identity_mutant PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
            TIMEOUT 90 PASS_REGULAR_EXPRESSION "^corpse_identity_mutant=ok rejected=1 production_app=1 original_replay=1 whole_game_claim=0")
        add_test(NAME corpse_conversion_identity_checker_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_corpse_identity_checker.py -v)
        set_tests_properties(corpse_conversion_identity_checker_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 30)
        add_test(NAME corpse_conversion_identity_live_binding
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_corpse_identity_live_binding.py
                --exe $<TARGET_FILE:lezac_cpp> --mutant $<TARGET_FILE:lezac_actor_identity_mutant>
                --fixture ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/shared_actor_order_original.txt
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-identity-live-binding)
        set_tests_properties(corpse_conversion_identity_live_binding PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
            TIMEOUT 210 PASS_REGULAR_EXPRESSION "^corpse_identity_live_binding=ok cases=3 compiled_baseline=1 compiled_mutant=1 real_children=1 retained_input=1 audio=dummy whole_game_claim=0")
        add_test(NAME shared_actor_order_capture_contract
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_shared_actor_order.py --self-check)
        set_tests_properties(shared_actor_order_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "shared_actor_order_capture_self_check=ok windows=15 cases=10 live=0")
        add_test(NAME shared_actor_order_fixture_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_shared_actor_order_fixture.py --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(shared_actor_order_fixture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "shared_actor_order_fixture=ok cases=10 samples=410 lf_crlf=1 truncated_rejected=2 mutations_rejected=79 no_output_files=1")
        add_test(NAME original_shared_actor_native_capture_contract
            COMMAND ${Python3_EXECUTABLE} -B tools/check_original_shared_actor_native.py --self-check)
        set_tests_properties(original_shared_actor_native_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
            PASS_REGULAR_EXPRESSION "^original_shared_actor_self_check=ok cases=10 samples=410 actor_states=7685 executor_required=0 live=0")
        add_test(NAME original_shared_actor_native_contract_regression
            COMMAND ${Python3_EXECUTABLE} -B tools/test_original_shared_actor_native_contract.py)
        set_tests_properties(original_shared_actor_native_contract_regression PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
            PASS_REGULAR_EXPRESSION "original_shared_actor_native_contract=ok tests=23 executor_required=0")
    endif()

    foreach(visual_mode IN ITEMS single split)
        add_test(NAME visual_order_${visual_mode}_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    $<TARGET_FILE:lezac_cpp> --debug-visual-order-original
                    tests/fixtures/visual_order_${visual_mode}_original.txt)
        set_tests_properties(visual_order_${visual_mode}_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "visual_order_original=ok views=40 pixels=[0-9]+ different_pixels=0 discriminating_pairs=6 players=1 clipping=1 shake=1 normalized_rgb=1 seeded_visuals=1 natural_route=0 whole_game_parity=0")
        if(Python3_Interpreter_FOUND)
            set(visual_mode_args)
            if(visual_mode STREQUAL "split")
                list(APPEND visual_mode_args --split-view)
            endif()
            add_test(NAME visual_order_${visual_mode}_capture_contract
                COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_visual_order.py --self-check ${visual_mode_args})
            set_tests_properties(visual_order_${visual_mode}_capture_contract PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION "visual_order_capture_self_check=ok windows=17 views=40 live=0")
            add_test(NAME visual_order_${visual_mode}_fixture_guard
                COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_order_fixture.py
                        --exe $<TARGET_FILE:lezac_cpp> --mode ${visual_mode})
            set_tests_properties(visual_order_${visual_mode}_fixture_guard PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION "visual_order_fixture=ok mode=${visual_mode} views=40 lf_crlf=1 truncated_rejected=2 mutations_rejected=49 indexed_hashes=40 no_output_files=1")
        endif()
    endforeach()

    foreach(launch_level IN ITEMS 6 7)
        add_test(NAME launch_marker_level${launch_level}_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    $<TARGET_FILE:lezac_cpp> --debug-launch-marker-original
                    tests/fixtures/launch_marker_level${launch_level}_original.txt)
        set_tests_properties(launch_marker_level${launch_level}_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "launch_marker_original=ok level=${launch_level} cases=10 samples=120 views=120 marker_states=114 compared_pixels=5690880 different_pixels=0 capacity=30 normalized_rgb=1 cached_gate_seed=0 natural_route=0 whole_game_parity=0")
        if(Python3_Interpreter_FOUND)
            add_test(NAME launch_marker_level${launch_level}_capture_contract
                COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_launch_marker.py --self-check --level ${launch_level})
            set_tests_properties(launch_marker_level${launch_level}_capture_contract PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION "launch_marker_capture_self_check=ok windows=39 cases=10 live=0")
            add_test(NAME launch_marker_level${launch_level}_fixture_guard
                COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_launch_marker_fixture.py --exe $<TARGET_FILE:lezac_cpp> --level ${launch_level})
            set_tests_properties(launch_marker_level${launch_level}_fixture_guard PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION "launch_marker_fixture=ok level=${launch_level} views=120 lf_crlf=1 truncated_rejected=2 mutations_rejected=63 indexed_hashes=120 no_output_files=1")
        endif()
    endforeach()
    add_test(NAME frame_sequence_boss_level7_fight_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-frame-sequence boss_level7_fight ${CMAKE_CURRENT_BINARY_DIR}/boss_level7_fight_frames)
    set_tests_properties(frame_sequence_boss_level7_fight_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "frame_sequence=ok scenario=boss_level7_fight frames=6 size=320x200")

    foreach(variant IN ITEMS "" "near_")
        add_test(NAME boss_defeat_${variant}original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-boss-defeat-original tests/fixtures/boss_defeat_${variant}original_level7.txt)
        set_tests_properties(boss_defeat_${variant}original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_defeat_original=ok cases=2 samples=360 actor_states=1361 link_states=24 effect_states=1865 views=30 compared_pixels=1422720 different_pixels=0 seeded_case_boundary=1 per_tick_actor_seed=0 whole_game_parity=0")
        if(Python3_Interpreter_FOUND)
            set(near_args)
            if(variant STREQUAL "near_")
                set(near_args --near)
            endif()
            add_test(NAME boss_defeat_${variant}fixture_guard
                COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_continuous_fixture.py --exe $<TARGET_FILE:lezac_cpp> --defeat ${near_args})
            set_tests_properties(boss_defeat_${variant}fixture_guard PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION "boss_defeat_fixture=ok near=[01] cases=2 samples=360 indexed_hashes=30 lf_crlf=1 truncations_rejected=2 mutations_rejected=108 no_output_files=1")
        endif()
    endforeach()
    if(Python3_Interpreter_FOUND)
        add_test(NAME boss_defeat_capture_contract
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_boss_defeat.py --self-check)
        set_tests_properties(boss_defeat_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_defeat_capture_self_check=ok windows=34 cases=2 samples=180 live=0")
    endif()

    foreach(variant IN ITEMS "" "near_")
        set(near_args)
        set(damage_updates 12)
        if(variant STREQUAL "near_")
            set(near_args --near)
            set(damage_updates 10)
        endif()
        add_test(NAME boss_impact_${variant}original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-boss-impact-original tests/fixtures/boss_impact_${variant}original_level7.txt)
        set_tests_properties(boss_impact_${variant}original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_impact_original=ok cases=2 samples=360 actor_states=2520 link_states=2160 effect_states=185 views=30 compared_pixels=1422720 different_pixels=0 seeded_case_boundary=1 per_tick_actor_seed=0 whole_game_parity=0 damage_updates=${damage_updates} life_losses=2 flame_states=112")
        if(Python3_Interpreter_FOUND)
            add_test(NAME boss_impact_${variant}fixture_guard
                COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_continuous_fixture.py --exe $<TARGET_FILE:lezac_cpp> --impact ${near_args})
            set_tests_properties(boss_impact_${variant}fixture_guard PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION "boss_impact_fixture=ok near=[01] cases=2 samples=360 indexed_hashes=30 lf_crlf=1 truncations_rejected=2 mutations_rejected=129 no_output_files=1")
        endif()
    endforeach()
    if(Python3_Interpreter_FOUND)
        add_test(NAME boss_impact_capture_contract
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_boss_defeat.py --nonfatal --self-check)
        set_tests_properties(boss_impact_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_impact_capture_self_check=ok windows=37 cases=2 samples=180 live=0")
    endif()

    foreach(variant IN ITEMS "" "near_")
        set(near_args)
        set(damage_updates 12)
        set(effect_states 813)
        set(dying_states 0)
        set(waiting_states 0)
        set(mutations 148)
        if(variant STREQUAL "near_")
            set(near_args --near)
            set(damage_updates 17)
            set(effect_states 511)
            set(dying_states 120)
            set(waiting_states 198)
            set(mutations 238)
        endif()
        add_test(NAME boss_mass_${variant}original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-boss-mass-original tests/fixtures/boss_mass_${variant}original_level7.txt)
        set_tests_properties(boss_mass_${variant}original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_mass_original=ok cases=2 samples=360 actor_states=2520 link_states=2160 effect_states=${effect_states} views=30 compared_pixels=1422720 different_pixels=0 seeded_case_boundary=1 per_tick_actor_seed=0 whole_game_parity=0 damage_updates=${damage_updates} life_losses=2 flame_states=2964 player_dying_states=${dying_states} player_waiting_states=${waiting_states}")
        if(Python3_Interpreter_FOUND)
            add_test(NAME boss_mass_${variant}fixture_guard
                COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_continuous_fixture.py --exe $<TARGET_FILE:lezac_cpp> --mass ${near_args})
            set_tests_properties(boss_mass_${variant}fixture_guard PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION "boss_mass_fixture=ok near=[01] cases=2 samples=360 indexed_hashes=30 lf_crlf=1 truncations_rejected=2 mutations_rejected=${mutations} no_output_files=1")
        endif()
    endforeach()
    if(Python3_Interpreter_FOUND)
        add_test(NAME boss_mass_capture_contract
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_boss_defeat.py --mass --self-check)
        set_tests_properties(boss_mass_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_mass_capture_self_check=ok windows=45 cases=2 samples=180 live=0")
        add_test(NAME reentry_wait_capture_contract
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_boss_defeat.py --reentry-wait --self-check)
        set_tests_properties(reentry_wait_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "boss_mass_capture_self_check=ok windows=50 cases=1 samples=420 live=0")
        add_test(NAME boss_active_combat_capture_contract
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_boss_defeat.py --active-combat --self-check)
        set_tests_properties(boss_active_combat_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "boss_active_combat_capture_self_check=ok windows=48 cases=1 samples=800 live=0")
        add_test(NAME boss_active_combat_evidence
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_active_combat_evidence.py)
        set_tests_properties(boss_active_combat_evidence PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_active_combat_evidence=ok samples=800 views=12 shots=22 reentries=3 keys=66 sealed_replay=1 live_replay=0 whole_game_parity=0")
        add_test(NAME boss_active_combat_original
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_active_combat_evidence.py --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(boss_active_combat_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
            TIMEOUT 180
            PASS_REGULAR_EXPRESSION "boss_active_combat_fixture=ok samples=800 views=12 shots=22 reentries=3 keys=66 newline_variants=2 mutations_rejected=22 silent_children=1 whole_game_parity=0")
        add_test(NAME boss_extended_combat_evidence
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_extended_combat_evidence.py)
        set_tests_properties(boss_extended_combat_evidence PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_extended_combat_evidence=ok samples=3200 views=15 shots=96 reentries=10 keys=266 defeat=1714 cleanup=1833 sealed_replay=1 live_replay=0 whole_game_parity=0")
        add_test(NAME boss_extended_combat_original
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_extended_combat_evidence.py --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(boss_extended_combat_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
            TIMEOUT 180
            PASS_REGULAR_EXPRESSION "boss_extended_combat_fixture=ok samples=3200 views=15 shots=96 reentries=10 keys=266 newline_variants=2 mutations_rejected=16 silent_children=1 whole_game_parity=0")
        add_test(NAME reentry_wait_original_evidence
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_reentry_wait_evidence.py --self-test)
        set_tests_properties(reentry_wait_original_evidence PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            TIMEOUT 180
            PASS_REGULAR_EXPRESSION "original_reentry_evidence=ok samples=420 increment_boundaries=230 intro=1 views=22 death=15 waiting=75 restart=304 mutations=1939 production_replay=0 whole_game_parity=0")
    endif()

    foreach(reentry_mode IN ITEMS reentry_wait zero_reserve fire_reentry)
        string(REPLACE "_" "-" reentry_command "${reentry_mode}")
        if(reentry_mode STREQUAL "reentry_wait")
            set(reentry_command "reentry")
        endif()
        add_test(NAME boss_${reentry_mode}_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-boss-${reentry_command}-original
                tests/fixtures/boss_${reentry_mode}_original_level7.txt)
        set_tests_properties(boss_${reentry_mode}_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_reentry_original=ok cases=1 samples=(420|140).*different_pixels=0.*input_reentry=[01]")
    endforeach()
    if(Python3_Interpreter_FOUND)
        foreach(mode IN ITEMS zero-reserve fire-reentry)
            add_test(NAME boss_${mode}_capture_contract
                COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_boss_defeat.py --${mode} --self-check)
            set_tests_properties(boss_${mode}_capture_contract PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                ENVIRONMENT "SDL_AUDIODRIVER=dummy"
                PASS_REGULAR_EXPRESSION "boss_mass_capture_self_check=ok windows=50 cases=1 samples=(420|140) live=0")
        endforeach()
        add_test(NAME boss_reentry_fixture_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_reentry_fixture.py --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(boss_reentry_fixture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            TIMEOUT 360
            PASS_REGULAR_EXPRESSION "boss_reentry_fixture=ok cases=3 samples=980 views=60 mutations=130 newline_variants=2 silent_children=1 whole_game_parity=0")
    endif()

    add_test(NAME boss_continuous_original
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-boss-continuous-original tests/fixtures/boss_continuous_original_level7.txt)
    set_tests_properties(boss_continuous_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "boss_continuous_original=ok cases=3 samples=600 actor_states=4200 link_states=3600 effect_states=46 views=30 compared_pixels=1422720 different_pixels=0 seeded_case_boundary=1 per_tick_actor_seed=0 whole_game_parity=0")
    add_test(NAME boss_continuous_near_original
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-boss-continuous-original tests/fixtures/boss_continuous_near_original_level7.txt)
    set_tests_properties(boss_continuous_near_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "boss_continuous_original=ok cases=3 samples=600 actor_states=4200 link_states=3600 effect_states=46 views=30 compared_pixels=1422720 different_pixels=0 seeded_case_boundary=1 per_tick_actor_seed=0 whole_game_parity=0")
    if(Python3_Interpreter_FOUND)
        add_test(NAME boss_continuous_capture_contract
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_boss_continuous.py --self-check)
        set_tests_properties(boss_continuous_capture_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_continuous_capture_self_check=ok windows=34 cases=3 samples=200 live=0")
        add_test(NAME boss_continuous_fixture_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_continuous_fixture.py --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(boss_continuous_fixture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_continuous_fixture=ok near=0 cases=3 samples=600 indexed_hashes=30 lf_crlf=1 truncations_rejected=2 mutations_rejected=86 no_output_files=1")
        add_test(NAME boss_continuous_near_fixture_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_boss_continuous_fixture.py --exe $<TARGET_FILE:lezac_cpp> --near)
        set_tests_properties(boss_continuous_near_fixture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "boss_continuous_fixture=ok near=1 cases=3 samples=600 indexed_hashes=30 lf_crlf=1 truncations_rejected=2 mutations_rejected=86 no_output_files=1")
    endif()

    add_test(NAME key_ownership_original
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-key-ownership-original
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/key_ownership_original_level1.txt)
    set_tests_properties(key_ownership_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^key_ownership_original=ok cases=21 samples=84 players=2 adapter=1 event_fire=1 single_player_aliases=4 whole_game_parity=0")
    add_test(NAME portal_down_key_banks
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-portal-down-key-banks)
    set_tests_properties(portal_down_key_banks PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^portal_down_key_banks=ok alias_sequences=2 fresh_makes=2 two_player_banks=2 queued_sdl_events=1 original_portal_constructor=1 manual_input_claim=0")
    if(Python3_Interpreter_FOUND)
        add_test(NAME key_ownership_capture_self_check
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_key_ownership.py --self-check)
        set_tests_properties(key_ownership_capture_self_check PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "^key_ownership_self_check=ok cases=21 samples=84 hooks=2 live=0")
        add_test(NAME key_ownership_fixture_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_key_ownership_fixture.py --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(key_ownership_fixture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "^key_ownership_fixture=ok cases=21 samples=84 mutations=114 newline_variants=2 silent_children=1")
    endif()

    add_test(NAME active_fire_original
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-active-fire-original
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/active_fire_original_level1.txt)
    set_tests_properties(active_fire_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^active_fire_original=ok cases=64 players=2 governed_input=1 seeded=1 natural=0 whole_game_parity=0")
    if(Python3_Interpreter_FOUND)
        add_test(NAME active_fire_capture_self_check
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_active_fire.py --self-check)
        set_tests_properties(active_fire_capture_self_check PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "^active_fire_self_check=ok cases=64 hooks=2 players=2 live=0")
        add_test(NAME active_fire_fixture_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_active_fire_fixture.py --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(active_fire_fixture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "^active_fire_fixture=ok cases=64 mutations=103 newline_variants=2 silent_children=1")
    endif()

    if(Python3_Interpreter_FOUND)
        add_test(NAME waiting_map_fixture_contract COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_waiting_placement_fixture.py)
        set_tests_properties(waiting_map_fixture_contract PROPERTIES FIXTURES_SETUP waiting_map_corpus)
        add_test(NAME waiting_map_fixture_rejections COMMAND ${Python3_EXECUTABLE} -S -B
            ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_waiting_placement_fixture.py --exe $<TARGET_FILE:lezac_cpp> -v)
    endif()
    add_test(NAME waiting_map_original COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
        $<TARGET_FILE:lezac_cpp> --debug-waiting-map-original
        ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/waiting_placement/oracle.bin)
    set_tests_properties(waiting_map_original PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        FIXTURES_REQUIRED waiting_map_corpus PASS_REGULAR_EXPRESSION
        "waiting_map_original=ok cases=320 production_prepass=1 map_layouts=4 shared_cursor=1 controlled=1 natural=0 whole_game_parity=0")
    add_test(NAME state2_prepass_original
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-state2-prepass-original
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/state2_prepass_original_level1.txt)
    set_tests_properties(state2_prepass_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^state2_prepass_original=ok cases=54 players=2 production_prepass=1 seeded=1 natural=0 whole_game_parity=0")
    if(Python3_Interpreter_FOUND)
        add_test(NAME state2_prepass_capture_self_check
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_state2_prepass.py --self-check)
        set_tests_properties(state2_prepass_capture_self_check PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "^state2_prepass_self_check=ok cases=54 hooks=2 players=2 live=0")
        add_test(NAME state2_prepass_fixture_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_state2_prepass_fixture.py --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(state2_prepass_fixture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy"
            PASS_REGULAR_EXPRESSION "^state2_prepass_fixture=ok cases=54 mutations=206 newline_variants=2 silent_children=1 whole_game_parity=0")
    endif()

    add_test(NAME level1_frame_inspection_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-level1-frame-inspection)
    set_tests_properties(level1_frame_inspection_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "level1_frame_inspection=ok level=1 size=60x33 p1_xy=104,168 p1_bomb_tile=13,21 initial_small=200 after_n_small=199 bombs=1 menu_uniform=0 gameplay_uniform=0 menu_game_different=1 hud_nonempty=1 world_nonempty=1 player_visible=1 bomb_visible=1 explosion_visible=1 completion_visible=1 advanced_level=2")

    add_test(NAME frame_sequence_capture_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-frame-sequence level1_bomb_route
                ${CMAKE_CURRENT_BINARY_DIR}/frame_sequence_capture)
    set_tests_properties(frame_sequence_capture_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^frame_sequence=ok scenario=level1_bomb_route frames=7 size=320x200")

    add_test(NAME frame_sequence_capture_monster_bomb_reward_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-frame-sequence monster_bomb_reward
                ${CMAKE_CURRENT_BINARY_DIR}/frame_sequence_capture_monster_bomb_reward)
    set_tests_properties(frame_sequence_capture_monster_bomb_reward_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^frame_sequence=ok scenario=monster_bomb_reward frames=9 size=320x200 seeded_monster=1 flame_updates=3 corpse_sprite=47 corpse_ticks=49 delayed_reward=1 reward_sprite=65 reward_type=yellow_bomb_box score_delta=3000 original_runtime_claim=0 reward_motion_claim=0 visual_claim=0")

    add_test(NAME frame_sequence_capture_monster_spawner_behavior4_level2_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-frame-sequence
                monster_spawner_behavior4_level2
                ${CMAKE_CURRENT_BINARY_DIR}/frame_sequence_capture_monster_spawner_behavior4_level2)
    set_tests_properties(frame_sequence_capture_monster_spawner_behavior4_level2_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^frame_sequence=ok scenario=monster_spawner_behavior4_level2 frames=4 size=320x200")

    add_test(NAME frame_sequence_capture_monster_spawner_behavior4_level3_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-frame-sequence
                monster_spawner_behavior4_level3
                ${CMAKE_CURRENT_BINARY_DIR}/frame_sequence_capture_monster_spawner_behavior4_level3)
    set_tests_properties(frame_sequence_capture_monster_spawner_behavior4_level3_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^frame_sequence=ok scenario=monster_spawner_behavior4_level3 frames=4 size=320x200")

    add_test(NAME frame_sequence_capture_monster_behavior4_target_selection_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-frame-sequence
                monster_behavior4_target_selection
                ${CMAKE_CURRENT_BINARY_DIR}/frame_sequence_capture_monster_behavior4_target_selection)
    set_tests_properties(frame_sequence_capture_monster_behavior4_target_selection_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^frame_sequence=ok scenario=monster_behavior4_target_selection frames=6 size=320x200")

    add_test(NAME frame_sequence_capture_boss_level7_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-frame-sequence
                boss_level7
                ${CMAKE_CURRENT_BINARY_DIR}/frame_sequence_capture_boss_level7)
    set_tests_properties(frame_sequence_capture_boss_level7_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^frame_sequence=ok scenario=boss_level7 frames=4 size=320x200")

    add_test(NAME frame_sequence_capture_launch_pad_route_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-frame-sequence
                launch_pad_route
                ${CMAKE_CURRENT_BINARY_DIR}/frame_sequence_capture_launch_pad_route)
    set_tests_properties(frame_sequence_capture_launch_pad_route_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^frame_sequence=ok scenario=launch_pad_route frames=5 size=320x200")

    add_test(NAME autoplayer_level1_bomb_route_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer level1_bomb_route)
    set_tests_properties(autoplayer_level1_bomb_route_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=level1_bomb_route route_frames=[0-9]+ .*p1_bomb_tile=24,21 bombs=1 explosion=1 frame_inspection=1")

    add_test(NAME autoplayer_pause_flow_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer pause_flow)
    set_tests_properties(autoplayer_pause_flow_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=pause_flow paused_overlay=1 frozen_ticks=1 frozen_bomb=1 frozen_inputs=1 resumed=1 escape_menu=1 frame_inspection=1 original_pause_claim=0")

    add_test(NAME autoplayer_death_reentry_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer death_reentry)
    set_tests_properties(autoplayer_death_reentry_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=death_reentry death_state_ticks=60 lives=2 energy=100 reentered=1 wait_restart=1 unwinnable_restart=1 early_unwinnable_fire_blocked=1 frame_inspection=1")

    add_test(NAME autoplayer_death_visuals_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer death_visuals)
    set_tests_properties(autoplayer_death_visuals_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=death_visuals death_state_ticks=60 start_frame=0x4a tick1_frame=0x4b tick5_frame=0x4c live_sprites=67,68,69 cursor_legacy_sprites=74,75,76 draw_offset=16,16 effect_entry_xy=104,168 effect_entry_frames=0x4a,0x4b,0x4c effect_entry_sprites=67,68,69 effect_entry_draw_offset=16,16 cursor_legacy_hash_mismatch=1 row3_live_renderer=1 frame_inspection=1 visual_claim=0")

    add_test(NAME autoplayer_two_player_death_visuals_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer two_player_death_visuals)
    set_tests_properties(autoplayer_two_player_death_visuals_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=two_player_death_visuals p1_effect_xy=104,168 p2_effect_xy=280,168 p2_frames=0x4a,0x4b p2_sprites=67,68 p1_frame=0x4a p1_sprite=67 draw_offset=16,16 effects_separate=1 cursor_legacy_hash_mismatch=1 frame_inspection=1 visual_claim=0")

    add_test(NAME autoplayer_level_transition_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer level_transition)
    set_tests_properties(autoplayer_level_transition_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=level_transition start_level=1 completed_bonus=[0-9]+ completed_destruction=[0-9]+ transition_frames=101 advanced_level=2 frame_inspection=1")

    add_test(NAME autoplayer_portal_weapon_route_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer portal_weapon_route)
    set_tests_properties(autoplayer_portal_weapon_route_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=portal_weapon_route level=[0-9]+ switched_weapon=2 medium_bomb=1 switch_hold_ticks=5 switch_trigger=release switch_sound=0x0024/p2 portal_key=[0-9]+ portal_from=[0-9]+,[0-9]+ portal_to=[0-9]+,[0-9]+ cooldown=0 frame_inspection=1")

    add_test(NAME autoplayer_launch_pad_route_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer launch_pad_route)
    set_tests_properties(autoplayer_launch_pad_route_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=launch_pad_route level=6 pad_tile=[0-9]+,[0-9]+ input=down up_down_cancelled=1 overhead_blocked=1 original_velocity=-2000 normal_jump_velocity=-848 marker_frame=0x5b marker_kind=0x0b marker_mode=5 marker_timer=5 marker_lifetime_updates=9 sound=0x0035/p5 marker_visible=1 frame_inspection=1")

    add_test(NAME autoplayer_records_flow_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer records_flow)
    set_tests_properties(autoplayer_records_flow_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=records_flow record_score=999999 record_level=3 name=bot frame_inspection=1")

    add_test(NAME autoplayer_monster_bomb_reward_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer monster_bomb_reward)
    set_tests_properties(autoplayer_monster_bomb_reward_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=monster_bomb_reward monster_dead=1 seeded_monster=1 flame_updates=3 corpse_sprite=47 corpse_ticks=49 delayed_reward=1 reward_sprite=65 reward_collected=1 score_delta=3000 frames_inspected=10 frame_inspection=1 original_runtime_claim=0 reward_motion_claim=0 visual_claim=0")

    add_test(NAME autoplayer_monster_behavior3_multihit_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer monster_behavior3_multihit)
    set_tests_properties(autoplayer_monster_behavior3_multihit_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=monster_behavior3_multihit moved_px=[0-9]+ first_hit_hp=1 second_hit_kill=1 reward_collected=1 score_delta=[0-9]+ frame_inspection=1")

    add_test(NAME autoplayer_monster_static_facing_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer monster_static_facing)
    set_tests_properties(autoplayer_monster_static_facing_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=monster_static_facing seeded_cases=10 native_boundary=345 cursor_reset=1 visible_latched=1 natural_campaign_claim=0")

    add_test(NAME autoplayer_monster_behavior4_chase_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer monster_behavior4_chase)
    set_tests_properties(autoplayer_monster_behavior4_chase_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=monster_behavior4_chase chase_dx=[0-9]+ timer_after=2 killed=1 frame_inspection=1")

    add_test(NAME autoplayer_monster_spawner_cycle_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer monster_spawner_cycle)
    set_tests_properties(autoplayer_monster_spawner_cycle_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=monster_spawner_cycle spawner_index=1 reserved_slot=1 released_slot=1 respawned=1 frame_inspection=1")

    add_test(NAME autoplayer_monster_spawner_behavior4_level2_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer monster_spawner_behavior4_level2)
    set_tests_properties(autoplayer_monster_spawner_behavior4_level2_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=monster_spawner_behavior4_level2 level=2 spawner_index=[0-9]+ ai0=[0-9]+ ai1=[0-9]+ ai2=[0-9]+ hp=[0-9]+ vx8=[0-9-]+ vy8=[0-9-]+ frame_inspection=1")

    add_test(NAME autoplayer_monster_spawner_behavior4_level3_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer monster_spawner_behavior4_level3)
    set_tests_properties(autoplayer_monster_spawner_behavior4_level3_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=monster_spawner_behavior4_level3 level=3 spawner_index=[0-9]+ ai0=[0-9]+ ai1=[0-9]+ ai2=[0-9]+ hp=[0-9]+ vx8=[0-9-]+ vy8=[0-9-]+ frame_inspection=1")

    add_test(NAME autoplayer_boss_level7_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer boss_level7)
    set_tests_properties(autoplayer_boss_level7_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=boss_level7 boss_actors=7 links=6 springs=2 orbits=4 head_sprite=40 head_box=5x4 head_pos=100,100 sprite_bank=prova head_target=nearest_player target_metric=manhattan roar_cursor=0x69 roar_priority=4 rng_order=roar-speed-jump damage_frames=[0-9]+ score_award=0 trigger_key=1000 debris=7 debris_cleared=1 frames_inspected=4 spawn_hash=[0-9a-f]+ motion_hash=[0-9a-f]+ death_hash=[0-9a-f]+ clear_hash=[0-9a-f]+ original_runtime_claim=0")

    add_test(NAME autoplayer_monster_behavior4_target_selection_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer monster_behavior4_target_selection)
    set_tests_properties(autoplayer_monster_behavior4_target_selection_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=monster_behavior4_target_selection level=3 spawner_index=[0-9]+ initial_target=2 retarget_p1=1 retarget_p2=1 frame_inspection=1")

    add_test(NAME autoplayer_monster_behavior4_player_states_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer monster_behavior4_player_states)
    set_tests_properties(autoplayer_monster_behavior4_player_states_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=monster_behavior4_player_states original_cases=13 pending_and_absent_cases=11 production_boundaries=24 lifecycle_death_wait_reentry=1 frame_inspections=25 natural_campaign_claim=0")

    add_test(NAME frame_sequence_capture_monster_behavior4_player_states_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-frame-sequence monster_behavior4_player_states
                ${CMAKE_CURRENT_BINARY_DIR}/frame_sequence_capture_monster_behavior4_player_states)
    set_tests_properties(frame_sequence_capture_monster_behavior4_player_states_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^frame_sequence=ok scenario=monster_behavior4_player_states frames=26 size=320x200")

    add_test(NAME autoplayer_collapse_playback_route_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer collapse_playback_route)
    set_tests_properties(autoplayer_collapse_playback_route_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=collapse_playback_route collapse_started=1 collapse_count=2 playback_frames=102 pickup_started=1 moved_rows=1 retired_rest=95 destroyed=0 frame_inspection=1")

    add_test(NAME autoplayer_two_player_route_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer two_player_route)
    set_tests_properties(autoplayer_two_player_route_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=two_player_route .*p2_bomb_tile=[0-9]+,[0-9]+ p2_fire_key=kp0 bombs=1 frame_inspection=1")

    add_test(NAME autoplayer_two_player_progression_dummy
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-autoplayer two_player_progression)
    set_tests_properties(autoplayer_two_player_progression_dummy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^autoplayer=ok scenario=two_player_progression p1_moved=1 p2_death_timer=60 p2_reentered=1 p2_bomb_tile=[0-9]+,[0-9]+ p2_fire_key=kp0 p2_score=800 collected=1 frame_inspection=1")

    if(Python3_Interpreter_FOUND)
        add_test(NAME silent_launcher_policy
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_silent_launchers.py)
        set_tests_properties(silent_launcher_policy PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^silent_launchers=ok shell_policies=13 native_policy=1 child_cases=16 grandchildren=16 games_started=0")

        add_test(NAME python_tool_syntax_lane_result_preflight
            COMMAND ${Python3_EXECUTABLE} -B -m py_compile
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_write_runtime.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_explosion_procmem.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_sound_callsite_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_dispatch_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_dispatch_ready_pipeline.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_dispatch_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_dispatch_gate_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_dispatch_gate_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_evidence_map.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_callsite_context.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_callsite_scan.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_procmem_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_callsite_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_callsite_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_procmem_route_chords.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_state6_context.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_weapon_switch_context.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_launch_pad_context.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_procmem_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_procmem_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_callsite_procmem_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_update_dispatch_gates.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_update_debug_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_update_runtime_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_debug_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_procmem_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_runtime_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_optional_original_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_contact_scanner_debug_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_contact_scanner_runtime_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debug_capture_batch_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debug_capture_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debug_capture_ready_pipeline.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debug_capture_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debug_capture_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_evidence_map.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_lane_result_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_lane_result_layout.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_lane_result_orchestrator.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_lane_result_preflight.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_lane_result_wrapper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_gran_data_evidence_map.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_compare_bundle_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_compare_workflow.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_compare_ppm.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_state2_visual_compare_workflow.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_evidence_blocker_note.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_evidence_environment.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_record_flow_evidence_map.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_result_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_result_ready_pipeline.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_result_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_result_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_result_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_div_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_div_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_word_classification.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_contact_failure_retention.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_contacts_original.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_write_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_write_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_branch_anchor_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_write_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_write_ready_pipeline.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_write_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_gran_usage_guardrail.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_ready_fixture_provenance_contract.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_runtime_evidence_guardrail.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_guardrail.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_promotion_candidate.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_promotion_entry.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_promotion_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_promotion_plan.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_promotion_workflow.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_state2_visual_frame_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_callsite_debug_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_compatibility_hooks.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_table_debug_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_table_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_native_windows_validation_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_actor_dispatch_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_debug_capture_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_lane_result_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_lane_write_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/preflight_original_evidence_environment.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/compare_state2_visual_row_game_previews.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/ready_result_checker_support.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/ready_result_fixture_guardrails.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_actor_dispatch_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_branch_anchor_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_actor_dispatch_gate_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_debug_capture_batch.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_debug_capture.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_debug_capture_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_behavior4_procmem_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_frame_compare_bundle.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_lane_result_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_lane_result_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_lane_div_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_lane_write_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/summarize_lane_write_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_actor_dispatch_gates.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_actor_contact_routes.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_sound_callsite_routes.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_behavior4_procmem_routes.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_branch_anchor_routes.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_lane_div_routes.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_lane_write_routes.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_lane_result_routes.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/plan_visual_claim_promotions.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/validate_visual_claim_promotion_candidate.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/write_visual_claim_promotion_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/write_visual_claim_promotion_entry.py)
        set_tests_properties(python_tool_syntax_lane_result_preflight PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})

        add_test(NAME held_fire_capture_self_check
            COMMAND ${Python3_EXECUTABLE} -B
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_held_fire.py --self-check)
        set_tests_properties(held_fire_capture_self_check PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "^held_fire_self_check=ok hooks=2 slots=16 stride=128 resident_bytes=4096 live=0")
        add_test(NAME held_fire_objective_context_self_check
            COMMAND ${Python3_EXECUTABLE} -B
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_held_fire.py --objective-context --self-check)
        set_tests_properties(held_fire_objective_context_self_check PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "^held_fire_self_check=ok hooks=3 slots=16 stride=128 resident_bytes=4096 live=0")
        add_test(NAME held_fire_capture_guard
            COMMAND ${Python3_EXECUTABLE} -B
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_held_fire_capture.py)
        set_tests_properties(held_fire_capture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
        add_test(NAME startup_held_fire_capture_guard
            COMMAND ${Python3_EXECUTABLE} -B
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_startup_held_fire.py)
        set_tests_properties(startup_held_fire_capture_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
        add_executable(lezac_startup_held_replay tests/gameplay/startup_held_replay.cpp)
        target_link_libraries(lezac_startup_held_replay PRIVATE lezac_gameplay)
        add_test(NAME startup_held_replay_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_startup_held_replay.py
                    $<TARGET_FILE:lezac_startup_held_replay>)
        set_tests_properties(startup_held_replay_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
            TIMEOUT 90 LABELS "level1;original;fullframe"
            PASS_REGULAR_EXPRESSION "^startup_held_replay=ok frames=290 makes=267 breaks=1 death=205 resumed=266 rgb_pixels=18560000")

        add_test(NAME startup_rng_capture_self_check
            COMMAND ${Python3_EXECUTABLE} -B
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_startup_rng.py --self-check)
        set_tests_properties(startup_rng_capture_self_check PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "^startup_rng_self_check=ok hooks=6 first_draws=32 resident_bytes=4096 live=0")
        add_test(NAME startup_rng_original
            COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_startup_rng.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/startup-rng-checks)
        set_tests_properties(startup_rng_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION "startup_rng_original=ok menu_draws=0 intro_draws=8 initialization_draws=398 compared_pixels=128000 backdrop_bytes=60000 natural_clock=1 whole_game_parity=0")

        add_test(NAME seed_original_level_self_check
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/seed_original_level.py --self-check)
        set_tests_properties(seed_original_level_self_check PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^seed_original_level_self_check=ok signature=1000:aaab data_string_offset=0x8b runtime_ds=0x0c8f level_byte=0x79b7 level_range=1-7 objective_fields=destructible:ds79b4,bonus_target:ds2086,destruction_target:ds79b3 objective_counters=bonus:ds2088,destruction:ds79b5 completion_flags=bonus:ds79c5,destruction:ds79c6 completion_helper=1000:3184 completion_gate=1000:8283 collapse_queue=ds:2080 advance_routine=1000:1d61 inc_level=1000:2051 completed_game_gate=1000:829b runtime_tables=ds:1bae/0x26,ds:c21e/0x08,ds:79ea/0x10 runtime_counts=ds:208d,ds:79f9,ds:c496 runtime_camera=ds:c216,ds:c218,ds:c20a,ds:c20c pinned_windows=11")

        add_test(NAME monster_sprite_consumption_capture_self_check
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_monster_sprite_consumption_procmem.py
                    --self-check)
        set_tests_properties(monster_sprite_consumption_capture_self_check PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^monster_sprite_consumption_self_check=ok schema=lezac_original_monster_sprite_consumption_v1 image_base=0x0770 data_signature=1000:aaab runtime_ds=0x0c8f tick=ds:78c2 actors=ds:1bae/0x26 visuals=ds:c21e/0x08 descriptors=ds:c322/92x4 sprites=91 payload_bytes=19985 reward_sprites=61-67 pinned_windows=5 live=0 popup_windows=0")

        add_test(NAME actor_dispatch_gate_sweep_summary_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_dispatch_gate_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_dispatch_gate_sweep_summary_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_dispatch_gate_sweep_summary_check=ok cases=26")

        add_test(NAME actor_dispatch_ready_manifest_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_dispatch_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_dispatch_ready_manifest_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_dispatch_ready_manifest_check=ok cases=18")

        add_test(NAME actor_dispatch_ready_results_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_dispatch_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_dispatch_ready_results_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_dispatch_ready_results_check=ok cases=29")

        add_test(NAME actor_dispatch_ready_pipeline_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_dispatch_ready_pipeline.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_dispatch_ready_pipeline_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_dispatch_ready_pipeline_check=ok cases=4")

        add_test(NAME original_evidence_environment_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_evidence_environment.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(original_evidence_environment_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^original_evidence_environment_check=ok cases=11")

        add_test(NAME gran_data_evidence_map
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_gran_data_evidence_map.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(gran_data_evidence_map PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^gran_data_evidence_map=ok raw_size=399 record_size=57 records=7 sha256=3f0cf17706d557ca863d6e39bfa6641fba777a88815ba3f0a22e5ac89e0e39e2 zero_bytes=150 ctests=3 docs=3 source_guards=5 opaque_claim=1")

        add_test(NAME original_evidence_blocker_note_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_evidence_blocker_note.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(original_evidence_blocker_note_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^original_evidence_blocker_note=ok docs=1 ctest=1 commands=4 blocker=windows_no_default_wsl_distro")

        add_test(NAME frame_compare_identical
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/frame_compare.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/frame_compare/a.pnm
                    ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/frame_compare/b.pnm)
        set_tests_properties(frame_compare_identical PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^frame_compare=ok size=2x2 normalized=none pixels=4 exact_match=1 exact_different_pixels=0 threshold=0 threshold_different_pixels=0 max_delta=0")

        add_test(NAME frame_compare_ppm_raster_boundary
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_compare_ppm.py)
        set_tests_properties(frame_compare_ppm_raster_boundary PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^frame_compare_ppm=ok cases=1551 malformed_rejected=12 first_samples=256 separators=6 pillow_fallback=0")

        add_test(NAME frame_compare_workflow_contract
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_compare_workflow.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(frame_compare_workflow_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^frame_compare_workflow=ok wrapper=1 helpers=4 docs=1 ctest=2 scenarios=2 original_preflight=1 failure_manifest=1")

        add_test(NAME frame_compare_bundle_summary_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_frame_compare_bundle_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(frame_compare_bundle_summary_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^frame_compare_bundle_summary_check=ok cases=5")

        add_test(NAME state2_visual_compare_workflow
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_state2_visual_compare_workflow.py
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    $<TARGET_FILE:lezac_cpp>
                    ${CMAKE_CURRENT_BINARY_DIR}/state2_visual_compare_workflow)
        set_tests_properties(state2_visual_compare_workflow PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^state2_visual_compare_workflow=ok helpers=2 docs=4 ctest=1 compared=12")

        add_test(NAME state2_visual_frame_capture_helper_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_state2_visual_frame_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    ${CMAKE_CURRENT_BINARY_DIR}/state2_visual_frame_capture_helper)
        set_tests_properties(state2_visual_frame_capture_helper_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^state2_visual_frame_capture_helper=ok scenarios=1 frames=6 docs=3 ctest=2 dry_run=")

        add_test(NAME explosion_freeze_patch_describe_lane_result_3d3f
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_explosion_procmem.py
                    ${CMAKE_CURRENT_BINARY_DIR}/freeze_patch_describe
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --describe-freeze-patch
                    --freeze-ghidra-offset 1000:3D3F
                    --freeze-patch-mode lane-result-cs-scratch)
        set_tests_properties(explosion_freeze_patch_describe_lane_result_3d3f PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "freeze_patch_description=ok .*ghidra_offset=0x3d3f .*file_offset=0x44af .*patch_mode=lane-result-cs-scratch .*expected_original_bytes=268805 original_bytes=268805 patch_bytes=e9beb4 .*scratch_offset=0xf280 scratch_length=18 body_offset=0xf200 body_length=65")

        add_test(NAME explosion_freeze_patch_describe_lane_result_3ed3
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_explosion_procmem.py
                    ${CMAKE_CURRENT_BINARY_DIR}/freeze_patch_describe
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --describe-freeze-patch
                    --freeze-ghidra-offset 1000:3ED3
                    --freeze-patch-mode lane-result-cs-scratch)
        set_tests_properties(explosion_freeze_patch_describe_lane_result_3ed3 PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "freeze_patch_description=ok .*ghidra_offset=0x3ed3 .*file_offset=0x4643 .*patch_mode=lane-result-cs-scratch .*expected_original_bytes=268805 original_bytes=268805 patch_bytes=e92ab3 .*scratch_offset=0xf280 scratch_length=18 body_offset=0xf200 body_length=65")

        add_test(NAME explosion_freeze_patch_describe_lane_result_wrong_offset
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_explosion_procmem.py
                    ${CMAKE_CURRENT_BINARY_DIR}/freeze_patch_describe
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --describe-freeze-patch
                    --freeze-ghidra-offset 1000:3D2D
                    --freeze-patch-mode lane-result-cs-scratch)
        set_tests_properties(explosion_freeze_patch_describe_lane_result_wrong_offset PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "lane-result-cs-scratch is only valid at 1000:3D3F or 1000:3ED3")

        add_test(NAME explosion_lane_result_preflight
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_lane_result_preflight.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_result_preflight PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_preflight=ok .*offsets=1000:3D3F,1000:3ED3 .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_fixture_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_lane_result_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox)
        set_tests_properties(explosion_lane_result_fixture_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_fixtures=ok files=13 valid=2 malformed=11 cmake_tests=13")

        add_test(NAME explosion_lane_result_layout_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_lane_result_layout.py
                    ${CMAKE_CURRENT_SOURCE_DIR} --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(explosion_lane_result_layout_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_layout=ok fields=9 writer_loops=2")

        add_test(NAME explosion_lane_result_orchestrator_cmake_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_lane_result_orchestrator.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/CMakeLists.txt)
        set_tests_properties(explosion_lane_result_orchestrator_cmake_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_orchestrator_cmake=ok tests=15 will_fail=3")

        add_test(NAME explosion_lane_result_wrapper_output_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_lane_result_wrapper.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_result_wrapper_output_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_wrapper_output=ok cases=15")

        add_test(NAME explosion_evidence_map
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_explosion_evidence_map.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_evidence_map PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^explosion_evidence_map=ok fixtures=49 playback_ctests=49 lane_result_helper_ctests=26 critical_offsets=16 .*oracle_flag=--debug-explosion-playback-oracle docs=3")

        add_test(NAME explosion_lane_result_route_sweep_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_lane_result_routes.py
                    /tmp/lezac-lane-result-route-sweep-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --route x:2.00,c:0.50
                    --route x:1.50,z:0.50)
        set_tests_properties(explosion_lane_result_route_sweep_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_route_sweep=ok mode=dry_run .*offset=forward routes=2 route_labels=x2p00_c0p50,x1p50_z0p50 capture_commands=2 oracle_commands=0")

        add_test(NAME explosion_lane_result_route_sweep_default_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_lane_result_routes.py
                    /tmp/lezac-lane-result-route-sweep-default-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle)
        set_tests_properties(explosion_lane_result_route_sweep_default_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_route_sweep=ok mode=dry_run .*offset=forward routes=4 route_labels=x2p00,x2p00_c0p50,x1p50_z0p50,x2p00_m0p35 capture_commands=4 oracle_commands=0 .*environment_preflight=1")

        add_test(NAME explosion_lane_result_route_sweep_output_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_result_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_result_route_sweep_output_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_route_sweep_output=ok cases=11")

        add_test(NAME explosion_lane_result_route_sweep_summary_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_result_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_result_route_sweep_summary_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_route_sweep_summary_check=ok cases=12")

        add_test(NAME explosion_lane_write_static_model
            COMMAND $<TARGET_FILE:lezac_cpp> --debug-lane-write-static-model)
        set_tests_properties(explosion_lane_write_static_model PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_write_static_model=ok image_base=0x0770 sites=4 forward=2 reverse=2 collapse=2 debris=2 jump_over_debris=2 debris_marker_base=0x4e20 debris_marker_stride=0x0b debris_marker_setups=2 shared_tail=2 pending_natural_forward=0x3d2d stores=0x3d1b:forward/collapse/al:0x6617,0x3d2d:forward/debris/dl:0x2097,0x3eaf:reverse/collapse/al:0x6618,0x3ec1:reverse/debris/dl:0x2098")

        add_test(NAME lane_write_tag_model
            COMMAND $<TARGET_FILE:lezac_cpp> --debug-lane-write-tag-model)
        set_tests_properties(lane_write_tag_model PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_write_tag_model=ok marker=0x4e20 collapse_stride=0x000f debris_stride=0x000b collapse_forward_base=0x6617 collapse_reverse_base=0x6618 debris_forward_base=0x2097 debris_reverse_base=0x2098 cases=4 collapse_cases=2 debris_cases=2 tags=0x0002:collapse:slot0x0002:di0x001e:forward0x6635:reverse0x6636,0x0005:collapse:slot0x0005:di0x004b:forward0x6662:reverse0x6663,0x4e21:debris:slot0x0001:di0x000b:forward0x20a2:reverse0x20a3,0x4ee8:debris:slot0x00c8:di0x0898:forward0x292f:reverse0x2930 pending_natural_forward=0x3d2d original_capture_claim=0")

        add_test(NAME explosion_lane_div_route_sweep_default_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_lane_div_routes.py
                    /tmp/lezac-lane-div-route-sweep-default-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle)
        set_tests_properties(explosion_lane_div_route_sweep_default_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_div_route_sweep=ok mode=dry_run .*offsets=1 offset_labels=3ce3 offset_addresses=1000:3CE3 routes=1 route_labels=x2p00_m0p35 capture_commands=1 oracle_commands=0 runtime_freeze_preset=late-collapse .*environment_preflight=1")

        add_test(NAME explosion_lane_div_route_sweep_output_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_div_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_div_route_sweep_output_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_div_route_sweep_output=ok cases=22")

        add_test(NAME explosion_lane_div_route_sweep_summary_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_div_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_div_route_sweep_summary_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_div_route_sweep_summary_check=ok cases=21")
        add_test(NAME explosion_lane_word_classification
            COMMAND ${Python3_EXECUTABLE} -B
                ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_word_classification.py)
        set_tests_properties(explosion_lane_word_classification PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30
            PASS_REGULAR_EXPRESSION "^lane_word_classification=ok boundary_cases=16 raw_words=65536 summarizers=2 cli_cases=12 original_byte_binding=1 natural_capture_claim=0")

        add_test(NAME explosion_lane_write_route_sweep_default_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_lane_write_routes.py
                    /tmp/lezac-lane-write-route-sweep-default-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle)
        set_tests_properties(explosion_lane_write_route_sweep_default_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_write_route_sweep=ok mode=dry_run .*offsets=2 offset_labels=3d2d,3ec1 offset_addresses=1000:3D2D,1000:3EC1 routes=4 route_labels=x2p00,x2p00_c0p50,x1p50_z0p50,x2p00_m0p35 capture_commands=8 oracle_commands=0 runtime_freeze_preset=late-collapse .*environment_preflight=1")

        add_test(NAME explosion_lane_write_route_sweep_forward_debris_expanded_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_lane_write_routes.py
                    /tmp/lezac-lane-write-route-sweep-forward-expanded-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --route-preset
                    forward-debris-expanded
                    --offset
                    forward-debris)
        set_tests_properties(explosion_lane_write_route_sweep_forward_debris_expanded_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_write_route_sweep=ok mode=dry_run .*offsets=1 offset_labels=3d2d offset_addresses=1000:3D2D routes=10 route_labels=x2p00,x1p75,x2p25,x2p00_c0p25,x2p00_c0p50,x2p00_c0p75,x2p00_m0p35,x5p00_m0p50_x2p00,x3p00_z0p50_x2p00,x1p50_left0p50_x2p00 capture_commands=10 oracle_commands=0 runtime_freeze_preset=late-collapse .*route_preset=forward-debris-expanded")

        add_test(NAME explosion_lane_write_route_sweep_forward_helper_tag_open_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_lane_write_routes.py
                    /tmp/lezac-lane-write-route-sweep-helper-tag-open-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --route-preset
                    forward-helper-tag-open
                    --offset
                    forward-collapse
                    --offset
                    forward-debris
                    --runtime-freeze-preset
                    none
                    --runtime-freeze-before-bomb)
        set_tests_properties(explosion_lane_write_route_sweep_forward_helper_tag_open_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_write_route_sweep=ok mode=dry_run .*offsets=2 offset_labels=3d1b,3d2d offset_addresses=1000:3D1B,1000:3D2D routes=2 route_labels=x3p00_z0p50_x2p00,x1p50_left0p50_x2p00 capture_commands=4 oracle_commands=0 runtime_freeze_preset=none .*route_preset=forward-helper-tag-open")

        add_test(NAME explosion_lane_write_route_sweep_output_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_write_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_write_route_sweep_output_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_write_route_sweep_output=ok cases=21")

        add_test(NAME explosion_lane_write_route_sweep_summary_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_write_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_write_route_sweep_summary_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_write_route_sweep_summary_check=ok cases=22")

        add_test(NAME explosion_branch_anchor_route_sweep_default_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_branch_anchor_routes.py
                    /tmp/lezac-branch-anchor-route-sweep-default-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle)
        set_tests_properties(explosion_branch_anchor_route_sweep_default_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^branch_anchor_route_sweep=ok mode=dry_run .*targets=3 target_labels=high_debris_target_sample,high_debris_word_gate,effect_forward_pass_call .*timings=before_bomb routes=4 route_labels=x2p00,x2p00_c0p35,x2p00_c0p65,x2p00_m0p35 capture_commands=12 oracle_commands=0 .*environment_preflight=1")

        add_test(NAME explosion_branch_anchor_route_sweep_output_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_branch_anchor_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_branch_anchor_route_sweep_output_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^branch_anchor_route_sweep_output=ok cases=11")

        add_test(NAME explosion_branch_anchor_route_sweep_summary_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_branch_anchor_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_branch_anchor_route_sweep_summary_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^branch_anchor_route_sweep_summary_check=ok cases=9")

        add_test(NAME explosion_lane_write_ready_manifest_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_write_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_write_ready_manifest_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_write_ready_manifest_check=ok cases=19")

        add_test(NAME explosion_lane_write_ready_results_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_write_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_write_ready_results_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_write_ready_results_check=ok cases=25")

        add_test(NAME explosion_lane_write_ready_pipeline_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_write_ready_pipeline.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_write_ready_pipeline_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_write_ready_pipeline_check=ok cases=9")

        add_test(NAME explosion_lane_result_ready_manifest_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_result_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_result_ready_manifest_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_ready_manifest_check=ok cases=19")

        add_test(NAME explosion_lane_result_ready_results_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_result_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_result_ready_results_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_ready_results_check=ok cases=25")

        add_test(NAME explosion_lane_result_ready_pipeline_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_lane_result_ready_pipeline.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_result_ready_pipeline_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_ready_pipeline_check=ok cases=9")

        add_test(NAME actor_contact_route_sweep_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_actor_contact_routes.py
                    /tmp/lezac-actor-contact-route-sweep-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --target contact_scanner_start
                    --timing before_route
                    --route x:5.00,m:0.50,x:2.00
                    --route x:3.00,z:0.50,x:2.00)
        set_tests_properties(actor_contact_route_sweep_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_contact_route_sweep=ok mode=dry_run .*target=contact_scanner_start timings=before_route routes=2 route_labels=x5p00_m0p50_x2p00,x3p00_z0p50_x2p00 capture_commands=2")

        add_test(NAME actor_contact_route_sweep_default_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_actor_contact_routes.py
                    /tmp/lezac-actor-contact-route-sweep-default-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run)
        set_tests_properties(actor_contact_route_sweep_default_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_contact_route_sweep=ok mode=dry_run .*target=contact_scanner_start timings=before_bomb,before_route routes=4 .*route_labels=x2p00,x5p00_m0p50_x2p00,x3p00_z0p50_x2p00,x1p50_left0p50_x2p00 .*capture_commands=8 .*environment_preflight=1")

        add_test(NAME actor_contact_route_sweep_all_targets_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_actor_contact_routes.py
                    /tmp/lezac-actor-contact-route-sweep-all-targets-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --all-targets
                    --timing before_bomb
                    --route x:2.00)
        set_tests_properties(actor_contact_route_sweep_all_targets_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_contact_route_sweep=ok mode=dry_run .*target=all timings=before_bomb routes=1 route_labels=x2p00 capture_commands=9 targets=9 target_names=actor_update_start,actor_update_end,actor_update_gate5,actor_update_gate5_integration,actor_update_gate5_exit,actor_update_gate6,contact_scanner_callsite,contact_scanner_start,contact_scanner_end .*environment_preflight=1")

        add_test(NAME actor_contact_route_sweep_output_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_contact_route_sweep_output_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_contact_route_sweep_output=ok cases=10")

        add_test(NAME sound_callsite_route_sweep_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_sound_callsite_routes.py
                    /tmp/lezac-sound-callsite-route-sweep-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --timing before_route
                    --route x:5.00,m:0.50,x:2.00
                    --route x:3.00,z:0.50,x:2.00)
        set_tests_properties(sound_callsite_route_sweep_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_callsite_route_sweep=ok mode=dry_run .*target=contact_scanner_runtime_sound timings=before_route routes=2 route_labels=x5p00_m0p50_x2p00,x3p00_z0p50_x2p00 capture_commands=2")

        add_test(NAME sound_callsite_route_sweep_default_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_sound_callsite_routes.py
                    /tmp/lezac-sound-callsite-route-sweep-default-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run)
        set_tests_properties(sound_callsite_route_sweep_default_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_callsite_route_sweep=ok mode=dry_run .*target=contact_scanner_runtime_sound timings=before_bomb,before_route routes=4 .*route_labels=x2p00,x5p00_m0p50_x2p00,x3p00_z0p50_x2p00,x1p50_left0p50_x2p00 .*capture_commands=8 .*environment_preflight=1")

        add_test(NAME sound_callsite_route_sweep_output_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_callsite_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(sound_callsite_route_sweep_output_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_callsite_route_sweep_output=ok cases=11")

        add_test(NAME procmem_route_chords
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_procmem_route_chords.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(procmem_route_chords PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^procmem_route_chords=ok chord=z[+]x hold_seconds=0.5 keydown=z,x keyup=x,z invalid=3")

        add_test(NAME behavior4_procmem_route_sweep_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_behavior4_procmem_routes.py
                    /tmp/lezac-behavior4-procmem-route-sweep-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --target behavior4_motion_start
                    --target integration_8_8_start
                    --timing before_route
                    --route x:5.00,m:0.50,x:2.00
                    --route x:3.00,z:0.50,x:2.00)
        set_tests_properties(behavior4_procmem_route_sweep_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^behavior4_procmem_route_sweep=ok mode=dry_run .*scenario=monster_behavior4_target_selection expected_level=3 targets=2 target_names=behavior4_motion_start,integration_8_8_start timings=before_route routes=2 route_labels=x5p00_m0p50_x2p00,x3p00_z0p50_x2p00 capture_commands=4")

        add_test(NAME behavior4_procmem_route_sweep_all_targets_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_behavior4_procmem_routes.py
                    /tmp/lezac-behavior4-procmem-route-sweep-all-targets-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --all-targets
                    --timing before_bomb
                    --route x:2.00)
        set_tests_properties(behavior4_procmem_route_sweep_all_targets_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^behavior4_procmem_route_sweep=ok mode=dry_run .*expected_level=3 targets=6 target_names=spawner_loop_start,spawner_loop_end,behavior4_motion_start,behavior4_motion_end,integration_8_8_start,integration_8_8_end timings=before_bomb routes=1 route_labels=x2p00 capture_commands=6")

        add_test(NAME behavior4_procmem_route_sweep_output_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_procmem_route_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(behavior4_procmem_route_sweep_output_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^behavior4_procmem_route_sweep_output=ok cases=11")

        add_test(NAME behavior4_procmem_route_sweep_summary_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_procmem_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(behavior4_procmem_route_sweep_summary_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^behavior4_procmem_route_sweep_summary_check=ok cases=8")

        add_test(NAME actor_dispatch_gate_sweep_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_actor_dispatch_gates.py
                    /tmp/lezac-actor-dispatch-gate-sweep-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --target actor_update_gate5
                    --target actor_update_gate6
                    --timing both
                    --route x:2.00,c:0.50
                    --route Left:0.25,space:0.75)
        set_tests_properties(actor_dispatch_gate_sweep_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_dispatch_gate_sweep=ok mode=dry_run .*targets=2 .*target_labels=actor_update_gate5,actor_update_gate6 .*timings=before_bomb,before_route routes=2 .*sweep_commands=2 .*capture_commands=8")

        add_test(NAME actor_dispatch_gate_sweep_default_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_actor_dispatch_gates.py
                    /tmp/lezac-actor-dispatch-gate-sweep-default-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run)
        set_tests_properties(actor_dispatch_gate_sweep_default_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_dispatch_gate_sweep=ok mode=dry_run .*targets=5 .*target_labels=actor_update_gate5,actor_update_gate5_integration,actor_update_gate5_exit,actor_update_gate6,contact_scanner_callsite .*timings=before_route routes=4 .*route_labels=x2p00,x5p00_m0p50_x2p00,x3p00_z0p50_x2p00,x1p50_left0p50_x2p00 .*sweep_commands=5 .*capture_commands=20 .*environment_preflight=1")

        add_test(NAME actor_dispatch_gate_sweep_all_targets_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/sweep_original_actor_dispatch_gates.py
                    /tmp/lezac-actor-dispatch-gate-sweep-all-targets-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --target-set all)
        set_tests_properties(actor_dispatch_gate_sweep_all_targets_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_dispatch_gate_sweep=ok mode=dry_run .*targets=9 .*target_labels=actor_update_start,actor_update_end,actor_update_gate5,actor_update_gate5_integration,actor_update_gate5_exit,actor_update_gate6,contact_scanner_callsite,contact_scanner_start,contact_scanner_end .*timings=before_route routes=4 .*sweep_commands=9 .*capture_commands=36 .*environment_preflight=1")

        add_test(NAME actor_dispatch_gate_sweep_output_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_dispatch_gate_sweep.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_dispatch_gate_sweep_output_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_dispatch_gate_sweep_output=ok cases=9")

        add_test(NAME actor_contact_callsite_scan
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_callsite_scan.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_contact_callsite_scan PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_contact_callsite_scan=ok .*scanner_entry=1000:5CB0 .*scanner_return=1000:604F .*scanner_calls=1000:6555 .*callsite_bytes=e858f7 .*actor_update_entry=1000:6053")

        add_test(NAME actor_contact_callsite_context
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_callsite_context.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_contact_callsite_context PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_contact_callsite_context=ok .*gate=1000:654E .*gate_bytes=807ecf06 .*skip_target=1000:655B .*callsite=1000:6555 .*call_target=1000:5CB0 .*integration=1000:73E5 .*sibling_gate=1000:65A2 .*sibling_end_target=1000:777F .*integration_jumps=1000:6558,1000:65D7")

        add_test(NAME actor_update_dispatch_gates
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_update_dispatch_gates.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_update_dispatch_gates PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_update_dispatch_gates=ok .*gates=1000:654E=06,1000:65A2=05,1000:7595=05 .*gate6_call_target=1000:5CB0 .*gate5_integration_target=1000:73E5 .*gate5_exit_target=1000:777F")

        add_test(NAME sound_state6_context
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_state6_context.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(sound_state6_context PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_state6_context=ok .*constructor_calls=7 .*constructor_immediate_modes=2:1,5:5 .*dynamic_mode_source=spawner[+]0x1a .*shipped_spawners=15 .*shipped_modes=3:9,4:6 state6_spawners=0 .*tick=DS:78C2 modulus=29 equivalent_period=58 .*cursor=0x0069 priority=4 .*blocker=shipped_actor_modes_exclude_6 .*docs=4")

        add_test(NAME sound_weapon_switch_context
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_weapon_switch_context.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(sound_weapon_switch_context PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_weapon_switch_context=ok .*players=2 counters=DS:79B0,DS:79B1 inputs=DS:1B83[+]DS:1B84 threshold_ticks=5 trigger=release .*cursor=0x0024 priority=2 .*counter_reset=1000:68BD .*runtime_route=z[+]x:1.50 runtime_hold_counter=0x14 runtime_cursor=0x0024 runtime_priority=2 docs=4")

        add_test(NAME sound_launch_pad_context
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_launch_pad_context.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(sound_launch_pad_context PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_launch_pad_context=ok .*input_irq=1000:10A5 .*down_gate=1000:68E2 portal_gate=1000:68EC launch_gate=1000:6912 sound=0x0035/p5 launch_velocity=-2000 normal_jump_velocity=-848 marker=frame0x5b/kind0x0b/mode5/timer5/vy-200 visual_row=DS:C48E:0c0a994d obsolete_zero_row_rejected=1 launch_tiles=7 level6=4 level7=3 docs=4")

        add_test(NAME actor_contact_static_model
            COMMAND $<TARGET_FILE:lezac_cpp> --debug-actor-contact-static-model)
        set_tests_properties(actor_contact_static_model PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_contact_static_model=ok image_base=0x0770 scanner=0x5cb0..0x604f scanner_entry_bytes=5589 scanner_return_bytes=c9c20200 actor_update=0x6053..0x777f actor_entry_bytes=5589 actor_return_bytes=c9c20400 gates=3 bp31=0x654e:0x0006,0x65a2:0x0005,0x7595:0x0005 scanner_call_count=1 scanner_calls=0x6555 scanner_call_context=gate6 gate6_skip=0x655b gate6_call=0x5cb0 gate6_integration=0x73e5 gate5_skip=0x65da gate5_integration=0x73e5 gate5_exit_skip=0x759e gate5_exit=0x777f integration_jumps=0x6558,0x65d7")

        add_test(NAME capture_directory_isolation
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_capture_directories.py)

        find_program(BASH_EXECUTABLE bash)
        if(BASH_EXECUTABLE)
            add_test(NAME behavior4_debug_capture_helper_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_BEHAVIOR4_DEBUG_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_behavior4_debug.sh
                        lezac-behavior4-debug-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        monster_behavior4_target_selection)
            set_tests_properties(behavior4_debug_capture_helper_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^behavior4_debug_capture=ok mode=dry_run scenario=monster_behavior4_target_selection route=debugger_seeded .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")

            add_test(NAME behavior4_debug_capture_helper_level2_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_BEHAVIOR4_DEBUG_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_behavior4_debug.sh
                        lezac-behavior4-debug-level2-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        monster_spawner_behavior4_level2)
            set_tests_properties(behavior4_debug_capture_helper_level2_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^behavior4_debug_capture=ok mode=dry_run scenario=monster_spawner_behavior4_level2 route=debugger_seeded .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")

            add_test(NAME behavior4_debug_capture_helper_level3_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_BEHAVIOR4_DEBUG_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_behavior4_debug.sh
                        lezac-behavior4-debug-level3-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        monster_spawner_behavior4_level3)
            set_tests_properties(behavior4_debug_capture_helper_level3_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^behavior4_debug_capture=ok mode=dry_run scenario=monster_spawner_behavior4_level3 route=debugger_seeded .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")

            add_test(NAME behavior4_procmem_helper_spawner_loop_start_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_BEHAVIOR4_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_behavior4_procmem.sh
                        lezac-behavior4-procmem-spawner-start-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        spawner_loop_start)
            set_tests_properties(behavior4_procmem_helper_spawner_loop_start_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^behavior4_procmem=ok mode=dry_run target=spawner_loop_start ghidra=1000:7A6B capture_class=behavior4_runtime static_region=spawner_loop .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME behavior4_procmem_helper_spawner_loop_end_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_BEHAVIOR4_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_behavior4_procmem.sh
                        lezac-behavior4-procmem-spawner-end-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        spawner_loop_end)
            set_tests_properties(behavior4_procmem_helper_spawner_loop_end_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^behavior4_procmem=ok mode=dry_run target=spawner_loop_end ghidra=1000:7C2C capture_class=behavior4_runtime static_region=spawner_loop .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME behavior4_procmem_helper_branch_start_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_BEHAVIOR4_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_behavior4_procmem.sh
                        lezac-behavior4-procmem-branch-start-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        behavior4_motion_start)
            set_tests_properties(behavior4_procmem_helper_branch_start_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^behavior4_procmem=ok mode=dry_run target=behavior4_motion_start ghidra=1000:70D7 capture_class=behavior4_runtime static_region=behavior4_motion .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME behavior4_procmem_helper_branch_end_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_BEHAVIOR4_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_behavior4_procmem.sh
                        lezac-behavior4-procmem-branch-end-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        behavior4_motion_end)
            set_tests_properties(behavior4_procmem_helper_branch_end_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^behavior4_procmem=ok mode=dry_run target=behavior4_motion_end ghidra=1000:714F capture_class=behavior4_runtime static_region=behavior4_motion .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME behavior4_procmem_helper_integration_start_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_BEHAVIOR4_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_behavior4_procmem.sh
                        lezac-behavior4-procmem-integration-start-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        integration_8_8_start)
            set_tests_properties(behavior4_procmem_helper_integration_start_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^behavior4_procmem=ok mode=dry_run target=integration_8_8_start ghidra=1000:73E5 capture_class=behavior4_runtime static_region=integration_8_8 .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME behavior4_procmem_helper_integration_end_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_BEHAVIOR4_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_behavior4_procmem.sh
                        lezac-behavior4-procmem-integration-end-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        integration_8_8_end)
            set_tests_properties(behavior4_procmem_helper_integration_end_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^behavior4_procmem=ok mode=dry_run target=integration_8_8_end ghidra=1000:741B capture_class=behavior4_runtime static_region=integration_8_8 .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME actor_update_debug_capture_helper_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_UPDATE_DEBUG_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_update_debug.sh
                        lezac-actor-update-debug-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        object_collision_jump_live)
            set_tests_properties(actor_update_debug_capture_helper_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_update_debug_capture=ok mode=dry_run scenario=object_collision_jump_live route=debugger_seeded .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")

            add_test(NAME actor_update_debug_capture_helper_contact_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_UPDATE_DEBUG_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_update_debug.sh
                        lezac-actor-update-debug-contact-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        monster_contact_damage_live)
            set_tests_properties(actor_update_debug_capture_helper_contact_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_update_debug_capture=ok mode=dry_run scenario=monster_contact_damage_live route=debugger_seeded .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")

            add_test(NAME actor_update_debug_capture_helper_behavior4_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_UPDATE_DEBUG_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_update_debug.sh
                        lezac-actor-update-debug-behavior4-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        monster_behavior4_chase)
            set_tests_properties(actor_update_debug_capture_helper_behavior4_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_update_debug_capture=ok mode=dry_run scenario=monster_behavior4_chase route=debugger_seeded .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")

            add_test(NAME contact_scanner_debug_capture_helper_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_CONTACT_SCANNER_DEBUG_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_contact_scanner_debug.sh
                        lezac-contact-scanner-debug-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        monster_contact_damage_live)
            set_tests_properties(contact_scanner_debug_capture_helper_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^contact_scanner_debug_capture=ok mode=dry_run scenario=monster_contact_damage_live route=debugger_seeded .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")

            add_test(NAME contact_scanner_debug_capture_helper_object_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_CONTACT_SCANNER_DEBUG_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_contact_scanner_debug.sh
                        lezac-contact-scanner-debug-object-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        object_collision_jump_live)
            set_tests_properties(contact_scanner_debug_capture_helper_object_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^contact_scanner_debug_capture=ok mode=dry_run scenario=object_collision_jump_live route=debugger_seeded .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")

            add_test(NAME contact_scanner_debug_capture_helper_behavior4_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_CONTACT_SCANNER_DEBUG_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_contact_scanner_debug.sh
                        lezac-contact-scanner-debug-behavior4-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        monster_behavior4_chase)
            set_tests_properties(contact_scanner_debug_capture_helper_behavior4_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^contact_scanner_debug_capture=ok mode=dry_run scenario=monster_behavior4_chase route=debugger_seeded .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")

            add_test(NAME visual_table_debug_capture_helper_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_VISUAL_TABLE_DEBUG_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_visual_table_debug.sh
                        lezac-visual-table-debug-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        state2_death_table_consumption)
            set_tests_properties(visual_table_debug_capture_helper_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^visual_table_debug_capture=ok mode=dry_run scenario=state2_death_table_consumption route=debugger_seeded .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")

            foreach(sound_callsite_scenario
                    bomb_object_sound
                    collapse_fracture_sound
                    monster_death_sound
                    portal_teleport_sound
                    tile_trigger_sound
                    bonus_pickup_sound
                    player_damage_sound
                    player_death_sound
                    record_name_prompt_sound
                    record_name_commit_sound
                    post_end_flow_record_sound
                    records_page_sound
                    contact_scanner_runtime_sound
                    actor_update_runtime_cursor_0024_sound
                    actor_update_runtime_cursor_0035_sound
                    actor_update_runtime_cursor_0021_sound)
                add_test(NAME sound_callsite_debug_capture_helper_${sound_callsite_scenario}_dry_run
                    COMMAND ${CMAKE_COMMAND} -E env LEZAC_SOUND_CALLSITE_DEBUG_DRY_RUN=1
                            ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                            ${BASH_EXECUTABLE}
                            ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_sound_callsite_debug.sh
                            lezac-sound-callsite-debug-${sound_callsite_scenario}-dry-run
                            ${CMAKE_CURRENT_SOURCE_DIR}
                            ${sound_callsite_scenario})
                set_tests_properties(sound_callsite_debug_capture_helper_${sound_callsite_scenario}_dry_run PROPERTIES
                    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                    PASS_REGULAR_EXPRESSION
                        "^sound_callsite_debug_capture=ok mode=dry_run scenario=${sound_callsite_scenario} route=debugger_seeded capture_class=[^ ]+ static_region=[^ ]+ .*manifest=.*raw_dump=.*candidate_fixture=.*environment_preflight=dry_run")
            endforeach()

            add_test(NAME state2_visual_frame_capture_helper_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_STATE2_VISUAL_FRAME_CAPTURE_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_state2_visual_frames.sh
                        lezac-state2-visual-frame-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        state2_death_table_consumption)
            set_tests_properties(state2_visual_frame_capture_helper_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^state2_visual_frame_capture=ok mode=dry_run scenario=state2_death_table_consumption route=debugger_seeded expected_frames=6 .*manifest=.*frame_plan=.*environment_preflight=dry_run")

            add_test(NAME actor_contact_procmem_helper_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_CONTACT_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_contact_procmem.sh
                        lezac-actor-contact-procmem-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        actor_update_start)
            set_tests_properties(actor_contact_procmem_helper_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_contact_procmem=ok mode=dry_run target=actor_update_start ghidra=1000:6053 .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME actor_contact_procmem_helper_actor_update_end_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_CONTACT_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_contact_procmem.sh
                        lezac-actor-contact-procmem-actor-update-end-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        actor_update_end)
            set_tests_properties(actor_contact_procmem_helper_actor_update_end_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_contact_procmem=ok mode=dry_run target=actor_update_end ghidra=1000:777F .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME actor_contact_procmem_helper_actor_update_gate5_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_CONTACT_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_contact_procmem.sh
                        lezac-actor-contact-procmem-gate5-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        actor_update_gate5)
            set_tests_properties(actor_contact_procmem_helper_actor_update_gate5_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_contact_procmem=ok mode=dry_run target=actor_update_gate5 ghidra=1000:65A2 .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME actor_contact_procmem_helper_actor_update_gate5_integration_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_CONTACT_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_contact_procmem.sh
                        lezac-actor-contact-procmem-gate5-integration-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        actor_update_gate5_integration)
            set_tests_properties(actor_contact_procmem_helper_actor_update_gate5_integration_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_contact_procmem=ok mode=dry_run target=actor_update_gate5_integration ghidra=1000:65D7 .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME actor_contact_procmem_helper_actor_update_gate5_exit_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_CONTACT_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_contact_procmem.sh
                        lezac-actor-contact-procmem-gate5-exit-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        actor_update_gate5_exit)
            set_tests_properties(actor_contact_procmem_helper_actor_update_gate5_exit_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_contact_procmem=ok mode=dry_run target=actor_update_gate5_exit ghidra=1000:7595 .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME actor_contact_procmem_helper_actor_update_gate6_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_CONTACT_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_contact_procmem.sh
                        lezac-actor-contact-procmem-gate6-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        actor_update_gate6)
            set_tests_properties(actor_contact_procmem_helper_actor_update_gate6_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_contact_procmem=ok mode=dry_run target=actor_update_gate6 ghidra=1000:654E .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME actor_contact_procmem_helper_contact_scanner_callsite_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_CONTACT_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_contact_procmem.sh
                        lezac-actor-contact-procmem-contact-callsite-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        contact_scanner_callsite)
            set_tests_properties(actor_contact_procmem_helper_contact_scanner_callsite_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_contact_procmem=ok mode=dry_run target=contact_scanner_callsite ghidra=1000:6555 .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME actor_contact_procmem_helper_contact_scanner_start_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_CONTACT_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_contact_procmem.sh
                        lezac-actor-contact-procmem-contact-start-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        contact_scanner_start)
            set_tests_properties(actor_contact_procmem_helper_contact_scanner_start_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_contact_procmem=ok mode=dry_run target=contact_scanner_start ghidra=1000:5CB0 .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME actor_contact_procmem_helper_contact_scanner_end_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_ACTOR_CONTACT_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_actor_contact_procmem.sh
                        lezac-actor-contact-procmem-contact-end-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        contact_scanner_end)
            set_tests_properties(actor_contact_procmem_helper_contact_scanner_end_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^actor_contact_procmem=ok mode=dry_run target=contact_scanner_end ghidra=1000:604F .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME sound_callsite_procmem_helper_contact_scanner_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_SOUND_CALLSITE_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_sound_callsite_procmem.sh
                        lezac-sound-callsite-procmem-contact-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        contact_scanner_runtime_sound)
            set_tests_properties(sound_callsite_procmem_helper_contact_scanner_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^sound_callsite_procmem=ok mode=dry_run target=contact_scanner_runtime_sound ghidra=1000:5E81 capture_class=actor_contact_runtime static_region=contact_scanner .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME sound_callsite_procmem_helper_actor_update_cursor_0024_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_SOUND_CALLSITE_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_sound_callsite_procmem.sh
                        lezac-sound-callsite-procmem-actor-update-0024-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        actor_update_runtime_cursor_0024_sound)
            set_tests_properties(sound_callsite_procmem_helper_actor_update_cursor_0024_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^sound_callsite_procmem=ok mode=dry_run target=actor_update_runtime_cursor_0024_sound ghidra=1000:6844 capture_class=actor_contact_runtime static_region=actor_update .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME sound_callsite_procmem_helper_actor_update_cursor_0035_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_SOUND_CALLSITE_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_sound_callsite_procmem.sh
                        lezac-sound-callsite-procmem-actor-update-0035-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        actor_update_runtime_cursor_0035_sound)
            set_tests_properties(sound_callsite_procmem_helper_actor_update_cursor_0035_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^sound_callsite_procmem=ok mode=dry_run target=actor_update_runtime_cursor_0035_sound ghidra=1000:6924 capture_class=actor_contact_runtime static_region=actor_update .*procmem_out=.*environment_preflight=dry_run")

            add_test(NAME sound_callsite_procmem_helper_actor_update_cursor_0021_dry_run
                COMMAND ${CMAKE_COMMAND} -E env LEZAC_SOUND_CALLSITE_PROCMEM_DRY_RUN=1
                        ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/run_isolated_capture_test.py
                        ${BASH_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_sound_callsite_procmem.sh
                        lezac-sound-callsite-procmem-actor-update-0021-dry-run
                        ${CMAKE_CURRENT_SOURCE_DIR}
                        actor_update_runtime_cursor_0021_sound)
            set_tests_properties(sound_callsite_procmem_helper_actor_update_cursor_0021_dry_run PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                PASS_REGULAR_EXPRESSION
                    "^sound_callsite_procmem=ok mode=dry_run target=actor_update_runtime_cursor_0021_sound ghidra=1000:7386 capture_class=actor_contact_runtime static_region=actor_update .*procmem_out=.*environment_preflight=dry_run")
        endif()

        add_test(NAME behavior4_debug_capture_helper_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_debug_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(behavior4_debug_capture_helper_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^behavior4_debug_capture_helper=ok scenarios=3 anchors=6 outputs=7 cmake_tests=3 docs=2")

        add_test(NAME behavior4_procmem_helper_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_procmem_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(behavior4_procmem_helper_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^behavior4_procmem_helper=ok targets=6 cmake_tests=6 docs=3")

        add_test(NAME actor_update_debug_capture_helper_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_update_debug_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_update_debug_capture_helper_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_update_debug_capture_helper=ok scenarios=3 anchors=4 outputs=7 cmake_tests=3 docs=2")

        add_test(NAME contact_scanner_debug_capture_helper_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_contact_scanner_debug_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(contact_scanner_debug_capture_helper_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^contact_scanner_debug_capture_helper=ok scenarios=3 anchors=2 outputs=7 cmake_tests=3 docs=2")

        add_test(NAME visual_table_debug_capture_helper_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_table_debug_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(visual_table_debug_capture_helper_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^visual_table_debug_capture_helper=ok scenarios=1 anchors=5 outputs=7 cmake_test=1 docs=3")

        add_test(NAME sound_callsite_debug_capture_helper_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_callsite_debug_capture_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(sound_callsite_debug_capture_helper_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_callsite_debug_capture_helper=ok scenarios=16 anchors=17 outputs=7 cmake_tests=16 docs=3")

        add_test(NAME sound_callsite_procmem_helper_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_callsite_procmem_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(sound_callsite_procmem_helper_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_callsite_procmem_helper=ok targets=4 cmake_tests=4 docs=3")

        add_test(NAME sound_callsite_route_sweep_summary_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_callsite_route_sweep_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(sound_callsite_route_sweep_summary_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_callsite_route_sweep_summary_check=ok cases=10")

        add_test(NAME sound_compatibility_hooks
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_compatibility_hooks.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(sound_compatibility_hooks PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_compatibility_hooks=ok live_hooks=2 recovered_hooks=8 helpers=42 docs=3 rejected_objective_candidates=3 capture_blockers=2 runtime_capture_handoffs=4 runtime_route_classifications=3 live_diagnostic=1")

        add_test(NAME debug_capture_summary_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debug_capture_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(debug_capture_summary_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^debug_capture_summary_check=ok cases=11")

        add_test(NAME debug_capture_batch_summary_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debug_capture_batch_summary.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(debug_capture_batch_summary_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^debug_capture_batch_summary_check=ok cases=7")

        add_test(NAME debug_capture_ready_manifest_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debug_capture_ready_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(debug_capture_ready_manifest_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^debug_capture_ready_manifest_check=ok cases=12")

        add_test(NAME debug_capture_ready_results_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debug_capture_ready_results.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(debug_capture_ready_results_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^debug_capture_ready_results_check=ok cases=24")

        add_test(NAME debug_capture_ready_pipeline_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debug_capture_ready_pipeline.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(debug_capture_ready_pipeline_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^debug_capture_ready_pipeline_check=ok cases=4")

        add_test(NAME actor_contact_procmem_helper_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_procmem_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_contact_procmem_helper_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_contact_procmem_helper=ok targets=9 cmake_tests=9 docs=2")

        add_test(NAME actor_contact_evidence_map
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_contact_evidence_map.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(actor_contact_evidence_map PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_contact_evidence_map=ok targets=9 gate_targets=5 actor_update_fixtures=5 contact_scanner_fixtures=5 ctests=27 oracle_flags=2 docs=3")

        add_test(NAME actor_update_runtime_oracle_fixture_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_update_runtime_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox
                    --cmake ${CMAKE_CURRENT_SOURCE_DIR}/CMakeLists.txt
                    --source ${CMAKE_CURRENT_SOURCE_DIR}/src/app/app.cpp)
        set_tests_properties(actor_update_runtime_oracle_fixture_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^actor_update_runtime_oracle_fixtures=ok files=5 valid=2 malformed=3 original=0 cmake_tests=5 source_command=1")

        add_test(NAME contact_scanner_runtime_oracle_fixture_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_contact_scanner_runtime_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox
                    --cmake ${CMAKE_CURRENT_SOURCE_DIR}/CMakeLists.txt
                    --source ${CMAKE_CURRENT_SOURCE_DIR}/src/app/app.cpp)
        set_tests_properties(contact_scanner_runtime_oracle_fixture_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^contact_scanner_runtime_oracle_fixtures=ok files=5 valid=1 malformed=4 original=0 cmake_tests=5 source_command=1")

        add_test(NAME behavior4_runtime_oracle_fixture_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_runtime_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox
                    --cmake ${CMAKE_CURRENT_SOURCE_DIR}/CMakeLists.txt
                    --source ${CMAKE_CURRENT_SOURCE_DIR}/src/app/app.cpp)
        set_tests_properties(behavior4_runtime_oracle_fixture_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^behavior4_runtime_oracle_fixtures=ok files=4 valid=1 malformed=3 original=0 cmake_tests=4 source_command=1")

        add_test(NAME visual_table_oracle_fixture_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_table_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox
                    --cmake ${CMAKE_CURRENT_SOURCE_DIR}/CMakeLists.txt
                    --source ${CMAKE_CURRENT_SOURCE_DIR}/src/app/app.cpp)
        set_tests_properties(visual_table_oracle_fixture_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^visual_table_oracle_fixtures=ok files=6 valid=2 malformed=4 original=1 cmake_tests=6 source_command=1")

        add_test(NAME visual_state2_evidence_map
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_state2_evidence_map.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(visual_state2_evidence_map PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^visual_state2_evidence_map=ok state2_fixtures=6 visual_fixtures=6 state2_ctests=6 visual_ctests=6 model_ctests=11 oracle_flags=2 docs=3 checker_ctests=1")

        add_test(NAME sound_callsite_oracle_fixture_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_callsite_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox
                    --cmake ${CMAKE_CURRENT_SOURCE_DIR}/CMakeLists.txt
                    --source ${CMAKE_CURRENT_SOURCE_DIR}/src/app/app.cpp)
        set_tests_properties(sound_callsite_oracle_fixture_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_callsite_oracle_fixtures=ok files=4 valid=1 malformed=3 original=0 cmake_tests=4 source_command=1")

        add_test(NAME optional_original_oracle_fixture_conventions
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_optional_original_oracle_fixtures.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(optional_original_oracle_fixture_conventions PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^optional_original_oracle_fixtures=ok lanes=5 scripts=5 prefixes=5 original_counts=5 cmake=5 docs=3")

        add_test(NAME native_windows_validation_helper_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_native_windows_validation_helper.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(native_windows_validation_helper_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^native_windows_validation_helper=ok script=1 cmake=1 docs=2")

        add_test(NAME gran_usage_guardrail
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_gran_usage_guardrail.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(gran_usage_guardrail PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^gran_usage_guardrail=ok source_refs=28 load_refs=2 debug_refs=20 member_refs=1 live_consumer_refs=1 live_refs=0 ctest=3 docs=3 accessor_refs=1 alias_refs=1")

        add_test(NAME gran_usage_guardrail_selftest
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_gran_usage_guardrail.py
                    --self-test)
        set_tests_properties(gran_usage_guardrail_selftest PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^gran_usage_guardrail_selftest=ok positive=1 live_ref=1 missing_debug=1 docs=1")

        add_test(NAME ready_fixture_provenance_contract
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_ready_fixture_provenance_contract.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(ready_fixture_provenance_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^ready_fixture_provenance_contract=ok docs=1 validator=1 writers=6 runners=4 result_summaries=4 dry_run_missing_fixture_bypass=4 ledger_selftests=9")

        add_test(NAME port_completion_status_checker
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_port_completion_status.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(port_completion_status_checker PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^port_completion_status_checker=ok subsystems=23 open_items=3 ctest=3 docs=3")

        add_test(NAME livels_debris_sites
            COMMAND ${Python3_EXECUTABLE} -B
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_livels_fragment_words.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/LIVELS.SCH)
        set_tests_properties(livels_debris_sites PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^livels_debris_sites=ok levels=7 total_tiles=47700 bomb_objects=5,30,54,60,102,142,65 bomb_objects_total=458 seedable=0,6,10,14,12,30,15 seedable_total=87 level1_seedable=0 scope=initial_above_cell ordinary_ids=475 fragile_ids=26 visual_claim=0")

        add_test(NAME livels_debris_sites_selfcheck
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/scan_livels_debris_sites.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/LIVELS.SCH --self-check)
        set_tests_properties(livels_debris_sites_selfcheck PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^scan_livels_debris_sites_self_check=ok levels=7 total_tiles=47700 l1_objective_tile=108@27,15")

        add_test(NAME behavior4_window_attribution
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_window_attribution.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(behavior4_window_attribution PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^behavior4_window_attribution=ok window=1000:728C..731B window_bytes=144 behavior4_skip=1000:714F entry_guard=cmp_al_3 gate_writes=4 gate_writes_inside_window=0 behavior4_executes_window=0 attribution=behavior3_only original_fidelity_claim=0")

        add_test(NAME port_completion_status_checker_selftest
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_port_completion_status.py
                    --self-test)
        set_tests_properties(port_completion_status_checker_selftest PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^port_completion_status_checker_selftest=ok positive=1 size_mismatch=1 missing_doc_item=1 missing_cmake=1")

        add_test(NAME visual_claim_guardrail
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_guardrail.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(visual_claim_guardrail PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^visual_claim_guardrail=ok fixtures=80 claim0=80 claim1=0 ledger=1 promoted=0 ctest=1 docs=3")

        add_test(NAME visual_claim_guardrail_selftest
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_guardrail.py
                    --self-test)
        set_tests_properties(visual_claim_guardrail_selftest PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^visual_claim_guardrail_selftest=ok positive=1 missing_artifact=1 unready_bundle=1 mismatch=1")

        add_test(NAME visual_claim_promotion_entry_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_promotion_entry.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(visual_claim_promotion_entry_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^visual_claim_promotion_entry_check=ok cases=4")

        add_test(NAME visual_claim_promotion_candidate_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_promotion_candidate.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(visual_claim_promotion_candidate_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^visual_claim_promotion_candidate_check=ok cases=5")

        add_test(NAME visual_claim_promotion_plan_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_promotion_plan.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(visual_claim_promotion_plan_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^visual_claim_promotion_plan_check=ok cases=8")

        add_test(NAME visual_claim_promotion_manifest_expectations
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_promotion_manifest.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(visual_claim_promotion_manifest_expectations PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^visual_claim_promotion_manifest_check=ok cases=6")

        add_test(NAME visual_claim_promotion_workflow
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_visual_claim_promotion_workflow.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(visual_claim_promotion_workflow PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^visual_claim_promotion_workflow=ok docs=1 tools=6 ctest=6")

        add_test(NAME runtime_evidence_guardrail
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_runtime_evidence_guardrail.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(runtime_evidence_guardrail PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^runtime_evidence_guardrail=ok fixtures=80 original_runtime=24 visual_claim0=24 temp_copy=24 runtime_segments=24 ledger=1 ctest=1 docs=3")

        add_test(NAME runtime_evidence_guardrail_selftest
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_runtime_evidence_guardrail.py
                    --self-test)
        set_tests_properties(runtime_evidence_guardrail_selftest PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^runtime_evidence_guardrail_selftest=ok positive=1 missing_fixture_doc=1 bad_segment=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_preflight
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    --preflight-only
                    --asset-dir ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_result_capture_orchestrator_preflight PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_capture_orchestrator=ok mode=preflight .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_preflight_positional
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --preflight-only)
        set_tests_properties(explosion_lane_result_capture_orchestrator_preflight_positional PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_capture_orchestrator=ok mode=preflight .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_dry_run
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-dry-run
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle)
        set_tests_properties(explosion_lane_result_capture_orchestrator_dry_run PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_capture_orchestrator=ok mode=dry_run .*environment_preflight=1 .*offsets=2 capture_commands=2 oracle_commands=0 offset_labels=3d3f,3ed3 offset_addresses=1000:3D3F,1000:3ED3 .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_dry_run_with_oracle
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-dry-run-oracle
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --cpp-exe ${CMAKE_CURRENT_BINARY_DIR}/lezac_cpp)
        set_tests_properties(explosion_lane_result_capture_orchestrator_dry_run_with_oracle PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_capture_orchestrator=ok mode=dry_run .*offsets=2 capture_commands=2 oracle_commands=2 offset_labels=3d3f,3ed3 offset_addresses=1000:3D3F,1000:3ED3 .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_dry_run_single_offset
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-dry-run-one
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --offset 3D3F)
        set_tests_properties(explosion_lane_result_capture_orchestrator_dry_run_single_offset PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_capture_orchestrator=ok mode=dry_run .*offsets=1 capture_commands=1 oracle_commands=0 offset_labels=3d3f offset_addresses=1000:3D3F .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_dry_run_reverse_alias
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-dry-run-reverse
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --offset reverse)
        set_tests_properties(explosion_lane_result_capture_orchestrator_dry_run_reverse_alias PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_capture_orchestrator=ok mode=dry_run .*offsets=1 capture_commands=1 oracle_commands=0 offset_labels=3ed3 offset_addresses=1000:3ED3 .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_dry_run_mixed_order
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-dry-run-mixed-order
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --offset reverse
                    --offset forward)
        set_tests_properties(explosion_lane_result_capture_orchestrator_dry_run_mixed_order PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_capture_orchestrator=ok mode=dry_run .*offsets=2 capture_commands=2 oracle_commands=0 offset_labels=3ed3,3d3f offset_addresses=1000:3ED3,1000:3D3F .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_dry_run_timing_args
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-dry-run-timing
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --offset forward
                    --runtime-freeze-after-bomb-seconds 0.125
                    --level-start-seconds 2.25
                    --right-hold-seconds 3.5
                    --sample-seconds 6.75
                    --sample-interval 0.015
                    --route-state-interval 0.5
                    --route-step x:1.25
                    --route-step Left:0.50
                    --tail-freeze-check-seconds 1.25)
        set_tests_properties(explosion_lane_result_capture_orchestrator_dry_run_timing_args PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "--runtime-freeze-after-bomb-seconds 0\\.125 .*--level-start-seconds 2\\.25 .*--right-hold-seconds 3\\.5 .*--sample-seconds 6\\.75 .*--sample-interval 0\\.015 .*--route-state-interval 0\\.5 .*--tail-freeze-check-seconds 1\\.25 .*--route-step x:1\\.25 .*--route-step Left:0\\.50")

        add_test(NAME explosion_lane_result_capture_orchestrator_dry_run_natural_forward
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-dry-run-natural-forward
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --offset forward
                    --route-step x:2.00
                    --route-step c:0.50
                    --sample-seconds 5.0
                    --sample-interval 0.005
                    --route-state-interval 0
                    --tail-freeze-check-seconds 0.75)
        set_tests_properties(explosion_lane_result_capture_orchestrator_dry_run_natural_forward PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_capture_orchestrator=ok mode=dry_run .*offsets=1 capture_commands=1 oracle_commands=0 offset_labels=3d3f offset_addresses=1000:3D3F .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_dry_run_alias_offsets
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-dry-run-aliases
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --offset forward
                    --offset reverse)
        set_tests_properties(explosion_lane_result_capture_orchestrator_dry_run_alias_offsets PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_capture_orchestrator=ok mode=dry_run .*offsets=2 capture_commands=2 oracle_commands=0 offset_labels=3d3f,3ed3 offset_addresses=1000:3D3F,1000:3ED3 .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_dry_run_duplicate_offset
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-dry-run-duplicate
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --offset 3D3F
                    --offset 1000:3D3F)
        set_tests_properties(explosion_lane_result_capture_orchestrator_dry_run_duplicate_offset PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^lane_result_capture_orchestrator=ok mode=dry_run .*offsets=1 capture_commands=1 oracle_commands=0 offset_labels=3d3f offset_addresses=1000:3D3F .*result_tail=1 result_tail_bytes=8b46f63b46f075c58a46f3c47e04268805c9c20600 .*wrong_offset_guard=1")

        add_test(NAME explosion_lane_result_capture_orchestrator_bad_offset
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-dry-run-bad-offset
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle
                    --offset sideways)
        set_tests_properties(explosion_lane_result_capture_orchestrator_bad_offset PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            WILL_FAIL TRUE)

        add_test(NAME explosion_lane_result_capture_orchestrator_refuses_repo_output
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    ${CMAKE_CURRENT_SOURCE_DIR}/lane-result-runtime-refusal
                    ${CMAKE_CURRENT_SOURCE_DIR}
                    --dry-run
                    --skip-oracle)
        set_tests_properties(explosion_lane_result_capture_orchestrator_refuses_repo_output PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            WILL_FAIL TRUE)

        add_test(NAME explosion_lane_result_capture_orchestrator_requires_approval
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_lane_result_runtime.py
                    /tmp/lezac-lane-result-runtime-refusal
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(explosion_lane_result_capture_orchestrator_requires_approval PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            WILL_FAIL TRUE)
    endif()

    add_test(NAME records_update_temp
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-record-update
                ${CMAKE_CURRENT_BINARY_DIR}/records_test.dat)
    set_tests_properties(records_update_temp PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^record_update=ok top=999999 level=0 name=TEST binary=1 raw_size=92 encoded=TEST::::")

    add_test(NAME records_update_json_temp
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-record-update
                ${CMAKE_CURRENT_BINARY_DIR}/records_test.json)
    set_tests_properties(records_update_json_temp PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^record_update=ok top=999999 level=9 name=TEST binary=0 raw_size=0 encoded=TEST::::")

    add_test(NAME records_raw_roundtrip
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-records-raw-roundtrip)
    set_tests_properties(records_raw_roundtrip PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^records_raw_roundtrip=ok raw_size=92 count=7 record_size=13 score_sum=3508890 top=541200 cutoff=474930 name_length8_count=7 decoded_aga=7 encoded_colon_padded=7 byte_sum=6047 weighted_sum=278918 xor=0xdd")

    add_test(NAME record_entry_static_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-record-entry-static-model)
    set_tests_properties(record_entry_static_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^record_entry_static_model=ok routine=0x1845..0x1ad6 template=0x183c template_len=8 template_byte=0x3a record_stride=13 stride_imuls=3 shift_copy_bytes=13 shift_copies=1 name_offset=4 name_copy_bytes=8 name_copies=2 score_offset=0 score_bytes=4 backspace_key=0x08 enter_key=0x0d prompt_sound=0x0078/p11 commit_sound=0x0008/p11")

    add_test(NAME records_name_entry_temp
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-record-name-entry
                ${CMAKE_CURRENT_BINARY_DIR}/records_name_test.dat)
    set_tests_properties(records_name_entry_temp PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^record_name_entry=ok top=999999 name=test padded=test:::: capped=ab cdefg encoded_space=ab cdefg empty=nessuno empty_encoded=:::::::: typed_nessuno_encoded=nessuno: preserved_empty=::::::::")

    add_test(NAME records_name_entry_cursor
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-record-name-entry-cursor)
    set_tests_properties(records_name_entry_cursor PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^record_name_entry_cursor=ok empty_slot=0 typed_slot=1 second_slot=2 backspace_slot=1 cursor_pixels=[0-9]+,[0-9]+,[0-9]+,[0-9]+ backspace_restores_frame=1 frame_inspection=1")

    add_test(NAME records_name_entry_repeat_temp
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-record-name-entry-repeat
                ${CMAKE_CURRENT_BINARY_DIR}/records_name_repeat_test.dat)
    set_tests_properties(records_name_entry_repeat_temp PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^record_name_entry_repeat=ok repeated_space=1 repeated_letters=3 repeated_backspaces=2 ignored_repeat_enter=1 ignored_repeat_escape=1 final_name=a b cursor_slot=3 committed=1")

    add_test(NAME records_save_failure_temp
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-record-save-failure
                ${CMAKE_CURRENT_BINARY_DIR}/missing_records_dir/records_test.dat)
    set_tests_properties(records_save_failure_temp PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "record_save_failure=ok pending_preserved=999999 retry_committed=1 name=FAIL")

    add_test(NAME end_flow_records_temp
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-end-flow-records
                ${CMAKE_CURRENT_BINARY_DIR}/end_flow_records_test.dat)
    set_tests_properties(end_flow_records_temp PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^end_flow_records=ok completion_level=2 p1_record=999997 p2_record=999998 records=7 cutoff_equal_prompted=1 rank8_memory_claim=0 p2_recheck_skipped=1")

    add_test(NAME end_flow_frame_flow
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-end-flow-frame-flow)
    set_tests_properties(end_flow_frame_flow PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^end_flow_frame_flow=ok game_over_scores=1,2 completed_score=1 final_level=7 completed_page=1 confirm_clears_scores=1 frame_inspection=1")

    add_test(NAME end_flow_static_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-end-flow-static-model)
    set_tests_properties(end_flow_static_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^end_flow_static_model=ok routine=0x1b14..0x1d42 game_over_string=0x1ae1 completed_strings=0x1aeb,0x1af9 mode_param=bp\\+4 completed_flag=0x208c player_score_ptrs=0x785a,0x7888 player_markers=0x31,0x32 key_latch=0x2058 record_cutoff=0x1b52/0x1b54 record_stride=13 record_entry_call=0x1845 signed_cutoff=1 inclusive_cutoff=1 acknowledgement_before_records=1 player_order=1,2")

    add_test(NAME sound_render COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-render)
    set_tests_properties(sound_render PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "sound_render_1=cursor:0 samples:3148 nonzero:3148 min:-7200 max:7200[ \n\r\t]+sound_render_2=cursor:0x8 samples:14166 nonzero:14166 min:-7200 max:7200[ \n\r\t]+sound_render_3=cursor:0x12 samples:11018 nonzero:5509 min:-7200 max:7200[ \n\r\t]+sound_render_4=cursor:0x1a samples:4722 nonzero:4722 min:-7200 max:7200[ \n\r\t]+sound_render_5=cursor:0x21 samples:1574 nonzero:1574 min:-7200 max:7200[ \n\r\t]+sound_render_6=cursor:0x27 samples:7870 nonzero:7870 min:-7200 max:7200[ \n\r\t]+sound_render_total=samples:42498 nonzero:36989")

    add_test(NAME sound_cursor_segments
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-cursor-segments)
    set_tests_properties(sound_cursor_segments PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "sound_cursor_segments=ok")

    add_test(NAME son_raw_roundtrip
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-son-raw-roundtrip)
    set_tests_properties(son_raw_roundtrip PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^son_raw_roundtrip=ok raw_size=782 step_count=130 payload_size=780 json_chunks=6")

    add_test(NAME sound_loader_static_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-loader-static-model)
    set_tests_properties(sound_loader_static_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^sound_loader_static_model=ok routine=0x0630..0x06aa filename=proefs.son filename_anchor=0x0625 step_count=0x0082 step_size=6 payload_bytes=780 count_read_bytes=2 sound_bank_ptr=0x79c0 count_local=bp-0x82 count_times_six=1 read_calls=2")

    add_test(NAME son_step_fields
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-son-step-fields)
    set_tests_properties(son_step_fields PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "son_step_fields=ok steps=130 first_period=0x00f7 first_stop_cursor=0x0005 final_stop_cursor=0x0082 tail_pair_nonzero_steps=118 tail_behavior=preserved_playback_unused")

    add_test(NAME son_tail_field_mutation
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-son-tail-field-mutation)
    set_tests_properties(son_tail_field_mutation PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^son_tail_fields_mutation=ok steps=130 mutated_steps=130 compared_cursors=14 .* tail_pair_nonzero_steps=118 ignored_tail_bytes=4,5 tail_behavior=preserved_playback_unused")

    add_test(NAME sound_tick_static_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-tick-static-model)
    set_tests_properties(sound_tick_static_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^sound_tick_static_model=ok routine=0x0fbe..0x1088 direct_sweep_threshold=0xea60 direct_sweep_subtract=0xea42 direct_sweep_step=4 cursor_increment=0x1014 entry_stride=6 entry_base=sound_bank\\+cursor\\*6-6 stop_sentinel=0x7530 period_word_offsets=0 gate_byte_offset=2 period_byte_offset=3 word_entry_reads=2 byte_entry_reads=2 tail_read_patterns=0 ignored_tail_bytes=4,5 tail_behavior=preserved_playback_unused")

    add_test(NAME sound_latch_static_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-latch-static-model)
    set_tests_properties(sound_latch_static_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^sound_latch_static_model=ok routine=0x165a..0x167d active_flag=0x79c4 current_priority=0x799e pending_priority=0x799f pending_cursor=0x2074 current_cursor=0x78c0 inactive_accept=1 reject_branch=0x167d accept_branch=0x166c current_minus_one_compare=1 copies_priority=1 copies_cursor=1 sets_active=1")

    add_test(NAME gran_raw_roundtrip
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-gran-raw-roundtrip)
    set_tests_properties(gran_raw_roundtrip PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^gran_raw_roundtrip=ok raw_size=399 record_size=57 raw_records=7 payload_size=399 json_records=7 raw_json_match=1 byte_sum=12560 weighted_sum=337318 nonzero_bytes=249 zero_bytes=150 xor=0x0c record_sums=631,2230,1389,1242,1780,2720,2568 record_weighted_sums=18094,59871,40052,35568,63621,65838,54274 record_nonzero=31,41,29,30,33,41,44 record_xor=0x83,0x08,0x53,0x80,0xd0,0xda,0x5e")

    add_test(NAME gran_static_consumer_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-gran-static-consumer-model)
    set_tests_properties(gran_static_consumer_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^gran_static_consumer_model=ok image_base=0x0770 filename_literal=1000:2ad3 level_gate=1000:2e78 level_gate_byte=ds:79b7 level_gate_value=7 reader=1000:08a5..0c32 pinned_windows=12 file_size=399 consumed=399 actor_records=7 actor_record_stride=0x26 actor_table=ds:1bae actor_count_global=ds:208d sprite_bytes=46,46,45,45,40,42,43 visual_offsets=38:10,42:4,-7:10,-12:16,0:0,-8:18,39:17 visual_table=ds:c21e visual_stride=8 record_types=0x10,0x0e,0x0f,0x00,0x00,0x00,0x00 segment_link_field=0x25 extra_records=6 extra_record_stride=0x10 extra_table=ds:79ea extra_count_global=ds:79f9 seven_by_57_layout=0 original_runtime_claim=0")

    add_test(NAME gran_boss_model
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-gran-boss-model)
    set_tests_properties(gran_boss_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^gran_boss_model=ok selector=1000:2c90 level7_bank=prova.spr anim_sets=0x0e:41..42,0x0f:43..44,0x10:40..40 boss_actors=7 head_visual=6 head_hp=10 head_lives=1 head_box=5x4 links=6 spring_links=2 orbit_links=4 actor=head:vis6:100,100:spr39 actor=segment:vis7:92,118:spr41 actor=segment:vis8:139,117:spr42 actor=segment:vis5:88,116:spr44 actor=segment:vis4:93,110:spr44 actor=segment:vis3:142,104:spr45 actor=segment:vis2:138,110:spr45 visual_rebase=2 runtime_actor_index_base=1 runtime_link_index_base=1 runtime_visual_count=9 original_runtime_placement_claim=1 original_runtime_timing_claim=0")

    add_test(NAME boss_runtime_evidence
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-boss-runtime-evidence
                tests/fixtures/boss_runtime_original_level7.txt)
    set_tests_properties(boss_runtime_evidence PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^boss_runtime_evidence=ok original_actor_index_base=1 original_head=1 original_head_visual=6 original_segments=6 segment_visuals=2,3,4,5,7,8 original_actors=7 original_link_index_base=1 original_segment_links=6 original_link_target_visual=6 original_visual_count=9 original_head_box=5x4 port_head=1 port_head_visual=6 port_segments=6 port_actors=7 port_links=6 port_link_target_visual=6 port_head_box=5x4 head_kind=0x1e head_behavior=6 segment_kind=0x1f segment_behavior=5 visual_rebase=2 link_params_matched=6/6 original_spring_links=2 original_orbit_links=4 port_spring_links=2 port_orbit_links=4 boss_structure_confirmed=1 boss_placement_confirmed=1 boss_segment_motion_confirmed=1")

    add_test(NAME turbo_random
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-turbo-random)
    set_tests_properties(turbo_random PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^turbo_random=ok seq100_from0=0,56,29,76,86,17,85,3,95,96,74,16 seq1000_from_0x1234abcd=949,374,129,775,697,545,722,975 multiplier=0x08088405 increment=1 extraction=high16_mod_L original=0x920:0x13a8 advance=0x920:0x13f7 seed=ds:1afe multiplier_word=cs:142d static_bytes=1")

    add_test(NAME boss_head_decisions
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-boss-head-decisions)
    set_tests_properties(boss_head_decisions PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^boss_head_decisions=ok tick0=roar49,speed924 tick1=roar29,speed525 tick2=roar97,speed295 tick3=roar22,speed925 roar_gate=>0x46 magnitude_only=1 direction_source=caller_dx direction_test=autoplayer_boss_level7 source=1000:5CB0")

    add_test(NAME gran_profile
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-gran)
    set_tests_properties(gran_profile PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "gran_record_profile record=7 bytes=57 zero_bytes=13 nonzero_bytes=44 byte_sum=2568 weighted_sum=54274 xor=0x5e")

    add_test(NAME gran_summary
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-gran)
    set_tests_properties(gran_summary PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^gran_record_profile=summary record_size=57 records=7 stride=3 groups_per_record=19")

    add_test(NAME sound_priority_latch
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-priority-latch)
    set_tests_properties(sound_priority_latch PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "sound_latch=ok")

    add_test(NAME sound_selector_map
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-selector-map)
    set_tests_properties(sound_selector_map PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "sound_selector_map=ok")

    if(Python3_Interpreter_FOUND)
        add_test(NAME sound_callsite_map
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_sound_callsite_map.py
                    ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(sound_callsite_map PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^sound_callsite_map=ok cues=6 .*direct_sweeps=4 .*priority_latch=1000:165a\\.\\.167d .*tick_window=1000:0fbe\\.\\.1088 .*tests=10")
    endif()

    add_test(NAME static_sound_requests
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-static-sound-requests)
    set_tests_properties(static_sound_requests PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^static_sound_requests=ok writes=27 image_base=0x0770 latch=0x165a latch_candidates=21 latch_refs=22 priority_candidates=21 direct_sweep=5 mapped=18 unresolved=9 record_prompt=0x1857:0x0078/p11 record_commit=0x1a44:0x0008/p11 records_page=0x2083:0x0024/p2 level_intro=0x2c04:0x0078/p11 collapse_fracture=0x557b:0xea74/p3 monster_death=0x5c9e:0x003d/p12 weapon_switch=0x6844:0x0024/p2 launch_pad=0x6924:0x0035/p5 mapped_labels=0x1857:record_name_prompt,0x1a44:record_name_commit,0x2083:records_page,0x2c04:level_intro,0x30b1:player_death,0x41a9:explosion_small,0x41ed:explosion_medium,0x4231:explosion_large,0x431d:explosion_super,0x557b:collapse_fracture,0x575d:tile_trigger,0x5a0e:portal_teleport,0x5c9e:monster_death,0x6844:weapon_switch,0x6924:launch_pad,0x6e34:bomb_object_high,0x6f82:bonus_pickup,0x7f84:player_damage unresolved_candidates=0x1d9c,0x202d,0x49bd,0x4b2c,0x4d3c,0x4dd3,0x5e81,0x7386,0x789c unresolved_labels=0x1d9c:post_end_flow_record_region,0x202d:record_table_cursor_only,0x49bd:cursor_0027_priority5,0x4b2c:collapse_playback_rejected,0x4d3c:cursor_2710,0x4dd3:cursor_2710,0x5e81:cursor_0069_priority4,0x7386:cursor_0021_priority1,0x789c:cursor_0001_no_latch remaining_compat_hooks=objective_pickup,level_complete capture_blockers=objective_pickup:rejected_static_candidates,level_complete:no_static_candidate rejected_objective_candidates=0x4b2c:collapse_playback,0x6d75:bomb_object_high_gate,0x6924:non_objective_tile_gate")

    add_test(NAME input_fire_key_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-input-fire-key-model)
    set_tests_properties(input_fire_key_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^input_fire_key_model=ok image_base=0x0770 handler=1000:1091 p1_gate=DS:1b7b p1_make=0x31 p1_break=0xb1 p1_refs=7 p1_sdl=n p1_compat=space,rctrl p2_gate=DS:1b80 p2_make=0x52 p2_break=0xd2 p2_refs=7 p2_sdl=kp0,insert")

    add_test(NAME remaining_sound_compat_hooks
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-remaining-sound-compat-hooks)
    set_tests_properties(remaining_sound_compat_hooks PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^remaining_sound_compat_hooks=ok live_hooks=2 helper=playCompatibilitySound objective_pickup=index0/cursor0x0000/blocker=rejected_static_candidates collected_delta=1 score_delta=800 latch_seed=0x0024/p2 latch_accepted=1 pumped=0x0000/p3 high_seed_rejected=1 level_complete=index5/cursor0x003d/blocker=no_static_candidate calls_first_tick=1 repeat_calls=0 advanced_level=2 latch_seed=0x0024/p2 latch_accepted=1 pumped=0x003d/p10 high_seed_rejected=1 latch_route_claim=inferred_accepted_pair_only capture_blockers=objective_pickup:rejected_static_candidates,level_complete:no_static_candidate original_cursor_priority_claim=0")

    add_test(NAME static_sound_contexts
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-static-sound-contexts)
    set_tests_properties(static_sound_contexts PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^static_sound_contexts=ok image_base=0x0770 end_flow_dispatcher=0x1b14..0x1d42 first_post_end_flow_sound=0x1d9c level_complete_static_candidate=none record_ui_writes=0x1857:0x0078/p11:name_entry_region,0x1a44:0x0008/p11:name_entry_region,0x1d9c:0x003d/p10:post_end_flow_record_region,0x202d:0x0021/deferred:record_table_region,0x2083:0x0024/p2:record_table_region")

    add_test(NAME static_sound_unresolved_contexts
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-static-sound-unresolved-contexts)
    set_tests_properties(static_sound_unresolved_contexts PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^static_sound_unresolved_contexts=ok writes=9 image_base=0x0770 latch=0x165a local_latch=6 local_latch_refs=6 inline_priority=3 preceding_priority=2 no_priority=4 no_latch=3 direct_sweep=0 cursor_2710=2 region_counts=actor_update:1,contact_scanner:1,effect_extent_scan:2,explosion_playback:2,post_actor_update_no_latch:1,record_ui:2 capture_classes=actor_contact_runtime:2,effect_extent_static:2,explosion_static:2,post_actor_update_no_latch:1,record_ui_static:2 actor_contact_capture_candidates=0x5e81:contact_scanner,0x7386:actor_update contexts=0x1d9c:0x003d/p10:inline:latch1:record_ui:post_end_flow_record_region,0x202d:0x0021/no_priority:none:latch1:record_ui:record_table_cursor_only,0x49bd:0x0027/p5:inline:latch1:explosion_playback:cursor_0027_priority5,0x4b2c:0x0021/p2:preceding:latch1:explosion_playback:collapse_playback_rejected,0x4d3c:0x2710/no_priority:none:latch0:effect_extent_scan:cursor_2710,0x4dd3:0x2710/no_priority:none:latch0:effect_extent_scan:cursor_2710,0x5e81:0x0069/p4:inline:latch1:contact_scanner:cursor_0069_priority4,0x7386:0x0021/p1:preceding:latch1:actor_update:cursor_0021_priority1,0x789c:0x0001/no_priority:none:latch0:post_actor_update_no_latch:cursor_0001_no_latch")

    add_test(NAME sound_runtime_capture_queue
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-runtime-capture-queue)
    set_tests_properties(sound_runtime_capture_queue PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^sound_runtime_capture_queue=ok capture_class=actor_contact_runtime targets=4 first_target=actor_update_runtime_cursor_0024_sound helper=tools/capture_original_sound_callsite_procmem.sh route_sweep=tools/sweep_original_sound_callsite_routes.py oracle=--debug-sound-callsite-oracle fixture_prefix=sound_callsite_oracle_original promotion_status=runtime_fixture_required approval_flags=LEZAC_SOUND_CALLSITE_APPROVE_PROCMEM,LEZAC_SOUND_CALLSITE_APPROVE_RUNTIME_INSTRUMENTATION original_cursor_priority_claim=0 regions=actor_update:3,contact_scanner:1 route_classes=natural:3,runtime_seeded:1 state6_capture_blocker=shipped_actor_modes_exclude_6 target_queue=actor_update_runtime_cursor_0024_sound:0x6844:0x0024/p2:actor_update:cursor_0024_priority2:staged:natural:normalized_fixture_required,actor_update_runtime_cursor_0035_sound:0x6924:0x0035/p5:actor_update:launch_pad:staged:natural:level6_route_required,actor_update_runtime_cursor_0021_sound:0x7386:0x0021/p1:actor_update:cursor_0021_priority1:staged:natural:semantic_event_unknown,contact_scanner_runtime_sound:0x5e81:0x0069/p4:contact_scanner:cursor_0069_priority4:seeded_only:runtime_seeded:shipped_actor_modes_exclude_6")

    add_test(NAME record_name_sound
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-record-name-sound
                ${CMAKE_CURRENT_BINARY_DIR}/records_name_sound_test.dat)
    set_tests_properties(record_name_sound PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^record_name_sound=ok prompt_cursor=0x0078 prompt_priority=11 commit_cursor=0x0008 commit_priority=11 direct_sweep=0 ghidra_prompt=1000:1857 ghidra_commit=1000:1a44 latch=1000:165a")

    add_test(NAME records_page_sound
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-records-page-sound)
    set_tests_properties(records_page_sound PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^records_page_sound=ok cursor=0x0024 priority=2 direct_sweep=0 ghidra=1000:2083 latch=1000:165a string=punteggi_migliori")

    add_test(NAME weapon_switch_sound
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-weapon-switch-sound)
    set_tests_properties(weapon_switch_sound PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^weapon_switch_sound=ok hold_ticks=5 trigger=release short_chord_ignored=1 selected=2 cursor=0x0024 priority=2 direct_sweep=0 pumped=1 ghidra=1000:6844 latch=1000:165a")

    add_test(NAME bomb_place_sound
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-bomb-place-sound)
    set_tests_properties(bomb_place_sound PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^bomb_place_sound=ok placed=1 placement_requests=0 fracture_cursor=0xea74 priority=3 direct_sweep=1 pumped=1 fracture=1000:557b latch=1000:165a")

    add_test(NAME monster_death_sound
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-death-sound)
    set_tests_properties(monster_death_sound PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^monster_death_sound=ok cursor=0x003d priority=12 direct_sweep=0 state=2 death_timer_initialized=50 reward_pending=1 reward_spawned=0 pumped=1 ghidra=1000:5c9e latch=1000:165a generic_corpse_request=0 boss_chain_request=1")

    add_test(NAME bomb_object_sound
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-bomb-object-sound)
    set_tests_properties(bomb_object_sound PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "bomb_object_sound=ok")

    add_test(NAME player_damage_sound
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-player-damage-sound)
    set_tests_properties(player_damage_sound PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "player_damage_sound=ok nonlethal_energy=99 second_energy=98 nonlethal_cooldown=0 death_energy=100 dead=1 lives=3 pending_life_loss=1 cursor=0x2d priority=4 death_cursor=0x56 death_priority=5")

    add_test(NAME original_damage_counters
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-original-damage-counters)
    set_tests_properties(original_damage_counters PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "original_damage_counters=ok p1_hits=3 p1_energy=97 p1_hurt_requests=1 p2_hits=2 p2_energy=98 p2_hurt_requests=1 zero_pass_silent=1 state2_hurt_without_subtract=1 underflow_raw=255 death_dispatch=1 live_p1_energy=97 live_p2_energy=98 live_underflow_dead=1 live_state2_energy=100 live_pending_life_loss=1")

    # The raw actor countdown is 60 and wraps while waiting. Reentry adds no
    # cooldown; the separate shared fallback counter expires at 230.
    add_test(NAME player_state2_death_fields
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-player-state2-death-fields)
    set_tests_properties(player_state2_death_fields PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "player_state2_death_fields=ok reentry_dead=1 reentry_lives_during_countdown=3 reentry_lives_after=2 reentry_energy=100 pending_life_loss=1 reentry_timer=60 death_state_timer=60 vx=0 vy=0 grounded=0 death_cursor=0x56 death_priority=5 early_reentry_blocked=1 after_59_blocked=1 reentered=1 cooldown=0 zero_lives_during_countdown=1 zero_lives_after=0 zero_timer=0 zero_death_state_after_60=0 no_gameover_with_p1=1")

    add_test(NAME original_state2_return_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-original-state2-return-model)
    set_tests_properties(original_state2_return_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "original_state2_return_model=ok cases=4 production=1 gate_latched_at_death=1 shared_gate=1 timer_start=60 early_fire_blocked=1 reserve_zero_playable=1")

    add_test(NAME reserve_life_lifecycle
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-reserve-life-lifecycle)
    add_test(NAME boss_physical_ownership
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
            LEZAC_LOAD_ORIGINAL_ASSETS=1 LEZAC_LOAD_JSON_ASSETS=0
            $<TARGET_FILE:lezac_cpp> --debug-boss-physical-ownership)
    set_tests_properties(boss_physical_ownership PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "boss_physical_ownership=ok initial_cursor_byte_differences=0 coordinate_mismatches=0 animation_byte_mismatches=0 ticks=8 physical_links=48 rendered_frames=2 frame_changed=1 death_conversions=7")
    set_tests_properties(reserve_life_lifecycle PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "reserve_life_lifecycle=ok cases=3 start_reserves=2 deaths_per_player=3 zero_reserve_reentry=1 both_player_orders=1 menu_restart=1 hud_frames=15 damage_injected=1 natural_route=0")

    add_test(NAME state2_animation_init_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-original-state2-animation-init)
    set_tests_properties(state2_animation_init_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "original_state2_animation_init=ok actor_offset=0x16 bytes=12,12,8,6,6,4,1 duplicate_0a=1 duplicate_06=1 terminator=1 ghidra=1000:06ab")

    add_test(NAME transient_animation_backup_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-original-transient-animation-backup)
    set_tests_properties(transient_animation_backup_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "transient_animation_backup_original=ok cases=2 updates=12 production_updater=1 backup_preserved=1 seeded=1 natural_route=0 whole_game_parity=0")

    add_test(NAME state2_animation_advance_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-original-state2-animation-advance)
    set_tests_properties(state2_animation_advance_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "original_state2_animation_advance=ok death_start=0x72 death_end=0x79 delay=3 mode1_first_frame=0x73 mode1_after_5=0x74 wrap_frame=0x72 wrap_counter=0 mode2_seq=4,3,2,3 mode2_final_step=1 mode3_restored_frame=8 mode3_restored_mode=1 mode0_unchanged=1 ghidra=1000:6053")

    add_test(NAME state2_visual_row_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-original-state2-visual-row-model)
    set_tests_properties(state2_visual_row_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "original_state2_visual_row_model=ok frame_range=0x4a..0x4f rows=4a:10,10,7d,43;4b:10,10,7d,44;4c:10,10,7d,45;4d:10,10,7d,46;4e:10,10,7d,47;4f:10,10,7d,48 row0_sequence=10,10,10,10,10,10 row1_sequence=10,10,10,10,10,10 row2_sequence=7d,7d,7d,7d,7d,7d row3_sequence=43,44,45,46,47,48 sprite_bank=BOMOMIMK sprite_source=row_byte3 sprite_candidates=67,68,69,70,71,72 field_candidates=row0_draw_x,row1_draw_y,row2_constant,row3_sprite_index draw_offset_bytes=0x10,0x10 draw_offset_candidate=16,16 row2_constant=0x7d row3_sprite_index_range=0x43..0x48 range_guard=1 visual_claim=0 ghidra=1000:6053")

    add_test(NAME state2_visual_row_assets
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-original-state2-visual-row-assets)
    set_tests_properties(state2_visual_row_assets PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "original_state2_visual_row_assets=ok bank=BOMOMIMK row3_sprites=67:16x16:nonzero147:bbox0,0,14,15;68:16x16:nonzero39:bbox3,4,11,11;69:16x16:nonzero67:bbox2,2,12,12;70:16x16:nonzero138:bbox0,0,15,15;71:16x16:nonzero145:bbox0,0,15,15;72:16x16:nonzero76:bbox0,0,15,15 row3_nonzero_sequence=147,39,67,138,145,76 row3_all_in_bounds=1 row3_all_16x16=1 cursor_sprites=74:16x16:nonzero140:bbox1,2,15,13;75:16x16:nonzero198:bbox0,0,15,14;76:16x16:nonzero224:bbox0,0,15,15;77:16x16:nonzero197:bbox0,0,15,15;78:16x16:nonzero113:bbox0,0,15,15;79:10x5:nonzero22:bbox0,0,8,4 cursor_nonzero_sequence=140,198,224,197,113,22 row3_minus_frame=-7 cursor_matches_row3=0 visual_claim=0 ghidra=1000:6053")

    add_test(NAME state2_visual_row_preview
        COMMAND $<TARGET_FILE:lezac_cpp> --capture-state2-visual-row-preview
                ${CMAKE_CURRENT_BINARY_DIR}/state2_visual_row_preview)
    set_tests_properties(state2_visual_row_preview PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^state2_visual_row_preview=ok frames=6 outputs=12 row3_sprites=67,68,69,70,71,72 cursor_sprites=74,75,76,77,78,79 row3_minus_frame=-7 row3_cursor_hash_mismatch=1 visual_claim=0 .* manifest=manifest.txt")

    add_test(NAME state2_visual_row_game_preview
        COMMAND $<TARGET_FILE:lezac_cpp> --capture-state2-visual-row-game-preview
                ${CMAKE_CURRENT_BINARY_DIR}/state2_visual_row_game_preview)
    set_tests_properties(state2_visual_row_game_preview PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^state2_visual_row_game_preview=ok frames=6 outputs=12 current_sprites=67,68,69,70,71,72 cursor_sprites=74,75,76,77,78,79 cursor_minus_current=7 draw_offsets=16,16;16,16;16,16;16,16;16,16;16,16 cursor_hash_mismatch=1 effect_entry_xy=104,168 current_renderer=effect_entry_row_byte3 current_base=state2_effect_entry current_draw_offsets=effect_entry_row_byte0,row_byte1 cursor_renderer=debug_only visual_claim=0 .* manifest=manifest.txt")

    add_test(NAME behavior4_static_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-behavior4-static-model)
    set_tests_properties(behavior4_static_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^behavior4_static_model=ok image_base=0x0770 anchors=6 spawner=2 branch=2 integration=2 target_map=0x7a6b:spawner_loop_start/spawner_loop,0x7c2c:spawner_loop_end/spawner_loop,0x70d7:behavior4_motion_start/behavior4_motion,0x714f:behavior4_motion_end/behavior4_motion,0x73e5:integration_8_8_start/integration_8_8,0x741b:integration_8_8_end/integration_8_8 runtime_oracle=--debug-behavior4-runtime-oracle procmem_helper=tools/capture_original_behavior4_procmem.sh visual_claim=0")

    add_test(NAME behavior4_runtime_oracle_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-behavior4-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/behavior4_runtime_oracle_synthetic.txt)
    set_tests_properties(behavior4_runtime_oracle_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "behavior4_runtime_oracle=ok fixture=behavior4_runtime_oracle_synthetic scenario=monster_behavior4_target_selection level=3 runtime_cs=0x1a2b runtime_ds=0x2b3c spawner_index=5 spawner_behavior=4 spawner_ai=20,214,66 spawner_hp=4 actor_slot=0 before_xy=0x0068,0x00a8 after_xy=0x0069,0x00a8 velocity8=32,0 motion_timer=1 target_before=2 target_after=1 players_dead=0,1 breaks=6 dump_bytes=32 temp_copy=1 visual_claim=0")

    add_test(NAME behavior4_runtime_oracle_bad_segment
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-behavior4-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/behavior4_runtime_oracle_bad_segment.txt
                --expect-error)
    set_tests_properties(behavior4_runtime_oracle_bad_segment PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "behavior4_runtime_oracle=error fixture=behavior4_runtime_oracle_bad_segment reason=breakpoint_segment_mismatch expected=0x1a2b actual=0xffff")

    add_test(NAME behavior4_runtime_oracle_missing_actor_after
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-behavior4-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/behavior4_runtime_oracle_missing_actor_after.txt
                --expect-error)
    set_tests_properties(behavior4_runtime_oracle_missing_actor_after PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "behavior4_runtime_oracle=error fixture=behavior4_runtime_oracle_missing_actor_after reason=actor_after_missing")

    add_test(NAME behavior4_runtime_oracle_bad_behavior
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-behavior4-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/behavior4_runtime_oracle_bad_behavior.txt
                --expect-error)
    set_tests_properties(behavior4_runtime_oracle_bad_behavior PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "behavior4_runtime_oracle=error fixture=behavior4_runtime_oracle_bad_behavior reason=spawner_behavior_not_4 actual=3")

    add_test(NAME actor_update_runtime_oracle_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-actor-update-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/actor_update_runtime_oracle_synthetic.txt)
    set_tests_properties(actor_update_runtime_oracle_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "actor_update_runtime_oracle=ok fixture=actor_update_runtime_oracle_synthetic scenario=object_collision_jump_live level=1 runtime_cs=0x1a2b runtime_ds=0x2b3c actor_slot=0 behavior=3 kind=1 before_xy=0x0068,0x00a8 after_xy=0x0069,0x00a8 velocity8=32,0 state=0,0 contact_flags=0x0000,0x0005 scan_subject=0 scan_other=1 scan_contact=1 player_contact=0 monster_contact=0 object_contact=1 damage_pending=0 tile_probe=13,22 tile=0x0025 object=0x0013 passable=0 standable=1 breaks=4 dump_bytes=32 temp_copy=1 visual_claim=0")

    add_test(NAME actor_update_runtime_oracle_dispatch_gates_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-actor-update-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/actor_update_runtime_oracle_dispatch_gates_synthetic.txt)
    set_tests_properties(actor_update_runtime_oracle_dispatch_gates_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "actor_update_runtime_oracle=ok fixture=actor_update_runtime_oracle_dispatch_gates_synthetic scenario=monster_contact_damage_live level=1 runtime_cs=0x1a2b runtime_ds=0x2b3c actor_slot=0 behavior=3 kind=1 before_xy=0x0068,0x00a8 after_xy=0x0069,0x00a8 velocity8=32,0 state=0,0 contact_flags=0x0000,0x0005 scan_subject=0 scan_other=1 scan_contact=1 player_contact=0 monster_contact=0 object_contact=1 damage_pending=0 tile_probe=13,22 tile=0x0025 object=0x0013 passable=0 standable=1 breaks=9 dump_bytes=32 temp_copy=1 visual_claim=0 dispatch_gates=actor_update_gate5,actor_update_gate5_integration,actor_update_gate5_exit,actor_update_gate6,contact_scanner_callsite")

    add_test(NAME actor_update_runtime_oracle_bad_segment
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-actor-update-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/actor_update_runtime_oracle_bad_segment.txt
                --expect-error)
    set_tests_properties(actor_update_runtime_oracle_bad_segment PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "actor_update_runtime_oracle=error fixture=actor_update_runtime_oracle_bad_segment reason=breakpoint_segment_mismatch expected=0x1a2b actual=0xffff")

    add_test(NAME actor_update_runtime_oracle_missing_contact_scan
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-actor-update-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/actor_update_runtime_oracle_missing_contact_scan.txt
                --expect-error)
    set_tests_properties(actor_update_runtime_oracle_missing_contact_scan PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "actor_update_runtime_oracle=error fixture=actor_update_runtime_oracle_missing_contact_scan reason=contact_scan_missing")

    add_test(NAME actor_update_runtime_oracle_bad_actor_slot
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-actor-update-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/actor_update_runtime_oracle_bad_actor_slot.txt
                --expect-error)
    set_tests_properties(actor_update_runtime_oracle_bad_actor_slot PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "actor_update_runtime_oracle=error fixture=actor_update_runtime_oracle_bad_actor_slot reason=actor_slot_changed before=0 after=2")

    add_test(NAME contact_scanner_runtime_oracle_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-contact-scanner-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/contact_scanner_runtime_oracle_synthetic.txt)
    set_tests_properties(contact_scanner_runtime_oracle_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "contact_scanner_runtime_oracle=ok fixture=contact_scanner_runtime_oracle_synthetic scenario=monster_contact_damage_live level=1 runtime_cs=0x1a2b runtime_ds=0x2b3c subject_slot=0 other_slot=1 subject_kind=0 other_kind=1 subject_xy=0x0068,0x00a8 other_xy=0x0070,0x00aa subject_size=16,24 other_size=16,16 subject_flags=0x0000,0x0003 contact=1 player_contact=1 monster_contact=1 object_contact=0 damage_pending=2 overlap=8,14 breaks=2 dump_bytes=16 temp_copy=1 visual_claim=0")

    add_test(NAME contact_scanner_runtime_oracle_bad_segment
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-contact-scanner-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/contact_scanner_runtime_oracle_bad_segment.txt
                --expect-error)
    set_tests_properties(contact_scanner_runtime_oracle_bad_segment PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "contact_scanner_runtime_oracle=error fixture=contact_scanner_runtime_oracle_bad_segment reason=breakpoint_segment_mismatch expected=0x1a2b actual=0xffff")

    add_test(NAME contact_scanner_runtime_oracle_missing_contact_scan
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-contact-scanner-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/contact_scanner_runtime_oracle_missing_contact_scan.txt
                --expect-error)
    set_tests_properties(contact_scanner_runtime_oracle_missing_contact_scan PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "contact_scanner_runtime_oracle=error fixture=contact_scanner_runtime_oracle_missing_contact_scan reason=contact_scan_missing")

    add_test(NAME contact_scanner_runtime_oracle_missing_dimensions
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-contact-scanner-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/contact_scanner_runtime_oracle_missing_dimensions.txt
                --expect-error)
    set_tests_properties(contact_scanner_runtime_oracle_missing_dimensions PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "contact_scanner_runtime_oracle=error fixture=contact_scanner_runtime_oracle_missing_dimensions reason=missing_field record=subject_actor field=w")

    add_test(NAME contact_scanner_runtime_oracle_bad_subject_flags
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-contact-scanner-runtime-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/contact_scanner_runtime_oracle_bad_subject_flags.txt
                --expect-error)
    set_tests_properties(contact_scanner_runtime_oracle_bad_subject_flags PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "contact_scanner_runtime_oracle=error fixture=contact_scanner_runtime_oracle_bad_subject_flags reason=contact_flags_before_mismatch actor=0x0001 scan=0x0000")

    add_test(NAME sound_callsite_oracle_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-callsite-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/sound_callsite_oracle_synthetic.txt)
    set_tests_properties(sound_callsite_oracle_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "sound_callsite_oracle=ok fixture=sound_callsite_oracle_synthetic scenario=player_damage_sound level=1 runtime_cs=0x1a2b runtime_ds=0x2b3c label=hurt callsite=0x1000:7f9a latch=0x1000:165a cursor=0x002d priority=4 active_before=0 current_priority_before=0 accepted=1 active_after=1 current_priority_after=4 current_cursor_after=0x002d direct_sweep=0 breaks=2 dump_bytes=42 temp_copy=1 visual_claim=0")

    add_test(NAME sound_callsite_oracle_bad_segment
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-callsite-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/sound_callsite_oracle_bad_segment.txt
                --expect-error)
    set_tests_properties(sound_callsite_oracle_bad_segment PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "sound_callsite_oracle=error fixture=sound_callsite_oracle_bad_segment reason=breakpoint_segment_mismatch expected=0x1a2b actual=0xffff")

    add_test(NAME sound_callsite_oracle_missing_request
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-callsite-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/sound_callsite_oracle_missing_request.txt
                --expect-error)
    set_tests_properties(sound_callsite_oracle_missing_request PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "sound_callsite_oracle=error fixture=sound_callsite_oracle_missing_request reason=sound_request_missing")

    add_test(NAME sound_callsite_oracle_bad_pending_cursor
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sound-callsite-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/sound_callsite_oracle_bad_pending_cursor.txt
                --expect-error)
    set_tests_properties(sound_callsite_oracle_bad_pending_cursor PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "sound_callsite_oracle=error fixture=sound_callsite_oracle_bad_pending_cursor reason=pending_cursor_dump_mismatch expected=0x002d actual=0x002e")

    add_test(NAME visual_table_oracle_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-visual-table-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/visual_table_oracle_synthetic.txt)
    set_tests_properties(visual_table_oracle_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "visual_table_oracle=ok fixture=visual_table_oracle_synthetic scenario=state2_death_table_consumption runtime_cs=0x1a2b runtime_ds=0x2b3c actor_slot=0 actor_state=2 anim_current=0x72 anim_range=0x72..0x79 anim_mode=1 visual_frame=0x72 row_addr=0xc4ea row=10,18,20,00 bank=BOMOMIMK sprite_index=16 sprite_source=row_byte0 draw_offset=24,32 effect_slot=0 effect_before_xy=0x0018,0x0028 effect_after_xy=0x0018,0x0028 effect_after_frame=0x72 breaks=5 temp_copy=1 visual_claim=0")

    add_test(NAME visual_table_oracle_original_state2_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-visual-table-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/visual_table_oracle_original_state2_runtime.txt)
    set_tests_properties(visual_table_oracle_original_state2_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "visual_table_oracle=ok fixture=visual_table_oracle_original_state2_runtime scenario=state2_death_table_consumption runtime_cs=0x01ed runtime_ds=0x0c8f actor_slot=0 actor_state=2 anim_current=0x4a anim_range=0x4a..0x4f anim_mode=1 visual_rows=6 visual_frames=0x4a..0x4f rows=4a@c44a:10,10,7d,43;4b@c44e:10,10,7d,44;4c@c452:10,10,7d,45;4d@c456:10,10,7d,46;4e@c45a:10,10,7d,47;4f@c45e:10,10,7d,48 bank=BOMOMIMK sprite_indices=67,68,69,70,71,72 sprite_source=row_byte3 draw_offsets=16,16;16,16;16,16;16,16;16,16;16,16 effect_slot=0 effect_before_xy=0x0068,0x00a8 effect_after_xy=0x0068,0x00a8 effect_after_frames=0x4a breaks=5 temp_copy=1 visual_claim=0")

    add_test(NAME visual_table_oracle_bad_segment
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-visual-table-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/visual_table_oracle_bad_segment.txt
                --expect-error)
    set_tests_properties(visual_table_oracle_bad_segment PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "visual_table_oracle=error fixture=visual_table_oracle_bad_segment reason=breakpoint_segment_mismatch expected=0x1a2b actual=0xffff")

    add_test(NAME visual_table_oracle_missing_row_byte
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-visual-table-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/visual_table_oracle_missing_row_byte.txt
                --expect-error)
    set_tests_properties(visual_table_oracle_missing_row_byte PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "visual_table_oracle=error fixture=visual_table_oracle_missing_row_byte reason=missing_byte address=c4ed")

    add_test(NAME visual_table_oracle_sprite_without_row
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-visual-table-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/visual_table_oracle_sprite_without_row.txt
                --expect-error)
    set_tests_properties(visual_table_oracle_sprite_without_row PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "visual_table_oracle=error fixture=visual_table_oracle_sprite_without_row reason=visual_row_missing_for_sprite")

    add_test(NAME visual_table_oracle_bad_row_byte3_sprite
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-visual-table-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/visual_table_oracle_bad_row_byte3_sprite.txt
                --expect-error)
    set_tests_properties(visual_table_oracle_bad_row_byte3_sprite PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "visual_table_oracle=error fixture=visual_table_oracle_bad_row_byte3_sprite reason=sprite_index_row3_mismatch row3=67 sprite_index=66")

    add_test(NAME state2_runtime_frame_oracle_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-state2-runtime-frame-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/state2_runtime_frame_oracle_synthetic.txt)
    set_tests_properties(state2_runtime_frame_oracle_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "state2_runtime_frame_oracle=ok fixture=state2_runtime_frame_oracle_synthetic runtime_cs=0x1a2b runtime_ds=0x2b3c death_cursor=0x56 death_start=0x72 death_end=0x79 table_entry_base=0xc322 first_entry_addr=0xc4ea frame_rows=8 first_row=10,18,20,00 last_row=17,18,20,00 rows=72@c4ea:10,18,20,00;73@c4ee:11,18,20,00;74@c4f2:12,18,20,00;75@c4f6:13,18,20,00;76@c4fa:14,18,20,00;77@c4fe:15,18,20,00;78@c502:16,18,20,00;79@c506:17,18,20,00 row0_sequence=10,11,12,13,14,15,16,17 row1_sequence=18,18,18,18,18,18,18,18 row2_sequence=20,20,20,20,20,20,20,20 row3_sequence=00,00,00,00,00,00,00,00 effect0_xy=0x0018,0x0028 breaks=4 temp_copy=1 visual_claim=0")

    add_test(NAME state2_runtime_frame_oracle_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-state2-runtime-frame-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/state2_runtime_frame_oracle_original.txt)
    set_tests_properties(state2_runtime_frame_oracle_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "state2_runtime_frame_oracle=ok fixture=state2_runtime_frame_oracle_original runtime_cs=0x01ed runtime_ds=0x0c8f death_cursor=0x45 death_start=0x4a death_end=0x4f table_entry_base=0xc322 first_entry_addr=0xc44a frame_rows=6 first_row=10,10,7d,43 last_row=10,10,7d,48 rows=4a@c44a:10,10,7d,43;4b@c44e:10,10,7d,44;4c@c452:10,10,7d,45;4d@c456:10,10,7d,46;4e@c45a:10,10,7d,47;4f@c45e:10,10,7d,48 row0_sequence=10,10,10,10,10,10 row1_sequence=10,10,10,10,10,10 row2_sequence=7d,7d,7d,7d,7d,7d row3_sequence=43,44,45,46,47,48 effect0_xy=0x0068,0x00a8 breaks=5 temp_copy=1 visual_claim=0")

    add_test(NAME state2_runtime_frame_oracle_bad_segment
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-state2-runtime-frame-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/state2_runtime_frame_oracle_bad_segment.txt
                --expect-error)
    set_tests_properties(state2_runtime_frame_oracle_bad_segment PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "state2_runtime_frame_oracle=error fixture=state2_runtime_frame_oracle_bad_segment reason=dump_segment_mismatch expected=0x2b3c actual=0xffff address=0060")

    add_test(NAME state2_runtime_frame_oracle_bad_breakpoint
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-state2-runtime-frame-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/state2_runtime_frame_oracle_bad_breakpoint.txt
                --expect-error)
    set_tests_properties(state2_runtime_frame_oracle_bad_breakpoint PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "state2_runtime_frame_oracle=error fixture=state2_runtime_frame_oracle_bad_breakpoint reason=breakpoint_offset_mismatch expected=3108 actual=3109")

    add_test(NAME state2_runtime_frame_oracle_missing_global_byte
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-state2-runtime-frame-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/state2_runtime_frame_oracle_missing_global_byte.txt
                --expect-error)
    set_tests_properties(state2_runtime_frame_oracle_missing_global_byte PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "state2_runtime_frame_oracle=error fixture=state2_runtime_frame_oracle_missing_global_byte reason=missing_byte address=006a")

    add_test(NAME state2_runtime_frame_oracle_missing_table_row
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-state2-runtime-frame-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/state2_runtime_frame_oracle_missing_table_row.txt
                --expect-error)
    set_tests_properties(state2_runtime_frame_oracle_missing_table_row PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "state2_runtime_frame_oracle=error fixture=state2_runtime_frame_oracle_missing_table_row reason=missing_byte address=c506")

    add_test(NAME explosion_playback_oracle_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_synthetic.txt)
    set_tests_properties(explosion_playback_oracle_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_synthetic .*playback_breaks=15 .*debris0_tile_index=0x0393 debris0_flagged=0xc000 debris0_forward=0x04 debris0_reverse=0x05 debris0_lookup=0x6b .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 collapse0_forward=0x02 collapse0_reverse=0x03 .*high_debris_target_delta=0x0001 high_debris_target_offset=0x0394 .*high_debris_target_byte=0x75 high_debris_word_layer_value=0x8009 .*effect0_xy=0x0018,0x0028 effect0_sprite=0x84 effect0_detail=0x75 effect0_timer=0x08 effect0_variant=0x05 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_lane_div_scratch_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_div_scratch_synthetic.txt)
    set_tests_properties(explosion_playback_oracle_lane_div_scratch_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_lane_div_scratch_synthetic .*playback_breaks=16 observed_freeze_count=1 observed_freeze_offset=0x3ce3 .*observed_lane_forward_divide=1 observed_lane_reverse_divide=0 .*lane_div_scratch_present=1 lane_div_kind=forward lane_div_cs_offset=0x3d23 lane_div_ax=0xfff7 lane_div_dx=0xffff lane_div_cx=0x0001 lane_div_bx=0x0000 lane_div_active_count=0x0001 lane_div_loop_index=0x0001 lane_div_weight_local=0x0001 lane_div_numerator_low=0xfff7 lane_div_numerator_high=0xffff .*debris0_tile_index=0x0393 debris0_flagged=0xc000 .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_lane_result_scratch_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_scratch_synthetic.txt)
    set_tests_properties(explosion_playback_oracle_lane_result_scratch_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_lane_result_scratch_synthetic .*playback_breaks=16 observed_freeze_count=1 observed_freeze_offset=0x3d3f .*observed_lane_forward_result=1 observed_lane_reverse_result=0 .*lane_result_scratch_present=1 lane_result_kind=forward lane_result_cs_offset=0xf280 lane_result_output=0x0004 lane_result_es=0x2b3c lane_result_di=0x78d2 lane_result_arg_offset=0x78d2 lane_result_arg_segment=0x2b3c lane_result_result_local=0x0004 lane_result_active_count=0x0001 lane_result_loop_index=0x0001 lane_result_target_before=0x0010 .*freeze_expected_old_bytes_present=1 freeze_expected_old_bytes=268805 freeze_old_bytes=268805 .*debris0_tile_index=0x0393 debris0_flagged=0xc000 .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_lane_result_reverse_scratch_synthetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_reverse_scratch_synthetic.txt)
    set_tests_properties(explosion_playback_oracle_lane_result_reverse_scratch_synthetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_lane_result_reverse_scratch_synthetic .*playback_breaks=16 observed_freeze_count=1 observed_freeze_offset=0x3ed3 .*observed_lane_forward_result=0 observed_lane_reverse_result=1 .*lane_result_scratch_present=1 lane_result_kind=reverse lane_result_cs_offset=0xf280 lane_result_output=0x0000 lane_result_es=0x2b3c lane_result_di=0x78d4 lane_result_arg_offset=0x78d4 lane_result_arg_segment=0x2b3c lane_result_result_local=0x0000 lane_result_active_count=0x0001 lane_result_loop_index=0x0001 lane_result_target_before=0x0004 .*freeze_expected_old_bytes_present=1 freeze_expected_old_bytes=268805 freeze_old_bytes=268805 .*debris0_tile_index=0x0393 debris0_flagged=0xc000 .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3d3f_lane_result_runtime_seeded
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3d3f_lane_result_runtime_seeded.txt)
    set_tests_properties(explosion_playback_oracle_original_3d3f_lane_result_runtime_seeded PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3d3f_lane_result_runtime_seeded .*playback_breaks=25 observed_freeze_count=1 observed_freeze_offset=0x3d3f .*observed_lane_forward_result=1 observed_lane_reverse_result=0 .*lane_result_scratch_present=1 lane_result_kind=forward lane_result_cs_offset=0xf280 lane_result_output=0x00fa lane_result_es=0x0c44 lane_result_di=0x78d2 lane_result_arg_offset=0x78d2 lane_result_arg_segment=0x0c44 lane_result_result_local=0x00fa lane_result_active_count=0x0001 lane_result_loop_index=0x0001 lane_result_target_before=0x00f3 .*freeze_expected_old_bytes_present=1 freeze_expected_old_bytes=268805 freeze_old_bytes=268805 .*runtime_seeded=1 runtime_seed_kind=debris-writeback runtime_seed_direction=forward runtime_seed_word=0xc004 runtime_seed_patch_applied=1 .*lane_globals_present=1 lane_update_flag=0x01 lane_word_global_value=0xc004 lane_target_offset_global_value=0x0a7a effect_input_globals_present=1 effect_forward_input_global_value=0xf3 effect_reverse_input_global_value=0x00 .*debris_count=0x00ca debris_count_base=0x2941 debris_base=0x2941 .*collapse_count=0x0002 collapse_count_base=0x662f collapse_base=0x662f .*collapse0_start=0x07a0 collapse0_end=0x07be collapse0_word=0x0002 collapse0_flagged=0x8002 .*effect0_xy=0x00a8,0x00a8 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x45 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3d3f_lane_result_route_step_no_freeze
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3d3f_lane_result_route_step_no_freeze.txt)
    set_tests_properties(explosion_playback_oracle_original_3d3f_lane_result_route_step_no_freeze PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3d3f_lane_result_route_step_no_freeze .*playback_breaks=25 observed_freeze_count=0 observed_freeze_offset=0x0000 .*observed_lane_forward_result=0 observed_lane_reverse_result=0 .*lane_result_scratch_present=0 freeze_expected_old_bytes_present=1 freeze_expected_old_bytes=268805 freeze_old_bytes=268805 runtime_seeded=0 lane_globals_present=1 lane_update_flag=0x05 lane_word_global_value=0x0004 lane_target_offset_global_value=0x072c effect_input_globals_present=1 effect_forward_input_global_value=0x00 effect_reverse_input_global_value=0xfb .*debris_count=0x00ca debris_count_base=0x2941 debris_base=0x2941 .*debris0_tile_index=0x03a3 debris0_flagged=0xc002 .*collapse_count=0x0004 collapse_count_base=0x664d collapse_base=0x664d .*collapse0_start=0x0562 collapse0_end=0x0742 collapse0_word=0x0005 collapse0_flagged=0x8005 .*effect0_xy=0x00f0,0x00b0 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x3f temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3d3f_lane_result_runtime_natural
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3d3f_lane_result_runtime_natural.txt)
    set_tests_properties(explosion_playback_oracle_original_3d3f_lane_result_runtime_natural PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3d3f_lane_result_runtime_natural .*playback_breaks=25 observed_freeze_count=1 observed_freeze_offset=0x3d3f .*observed_lane_forward_result=1 observed_lane_reverse_result=0 .*lane_result_scratch_present=1 lane_result_kind=forward lane_result_cs_offset=0xf280 lane_result_output=0x0002 lane_result_es=0x0c44 lane_result_di=0x78d2 lane_result_arg_offset=0x78d2 lane_result_arg_segment=0x0c44 lane_result_result_local=0x0002 lane_result_active_count=0x0001 lane_result_loop_index=0x0001 lane_result_target_before=0x0021 .*freeze_expected_old_bytes_present=1 freeze_expected_old_bytes=268805 freeze_old_bytes=268805 runtime_seeded=0 .*lane_globals_present=1 lane_update_flag=0x00 lane_word_global_value=0x0000 lane_target_offset_global_value=0x0000 effect_input_globals_present=1 effect_forward_input_global_value=0xf8 effect_reverse_input_global_value=0xfc .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*debris0_tile_index=0x0541 debris0_flagged=0xc004 debris0_forward=0x26 debris0_reverse=0x00 debris0_lookup=0x67 .*collapse_count=0x0003 collapse_count_base=0x663e collapse_base=0x663e .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 collapse0_forward=0x00 collapse0_reverse=0x08 .*effect0_xy=0x00a4,0x00b0 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x42 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3ed3_lane_result_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3ed3_lane_result_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_3ed3_lane_result_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3ed3_lane_result_runtime .*playback_breaks=25 observed_freeze_count=1 observed_freeze_offset=0x3ed3 .*observed_lane_forward_result=0 observed_lane_reverse_result=1 .*lane_result_scratch_present=1 lane_result_kind=reverse lane_result_cs_offset=0xf280 lane_result_output=0x00ef lane_result_es=0x18b3 lane_result_di=0x3fe6 lane_result_arg_offset=0x3fe6 lane_result_arg_segment=0x18b3 lane_result_result_local=0x00ef lane_result_active_count=0x0001 lane_result_loop_index=0x0001 lane_result_target_before=0x00de .*freeze_expected_old_bytes_present=1 freeze_expected_old_bytes=268805 freeze_old_bytes=268805 .*lane_globals_present=1 lane_update_flag=0x00 lane_word_global_value=0x0000 lane_target_offset_global_value=0x0000 effect_input_globals_present=1 effect_forward_input_global_value=0x10 effect_reverse_input_global_value=0xd6 .*debris_count=0x00c7 debris_count_base=0x2920 debris_base=0x209e .*debris0_tile_index=0x0540 debris0_flagged=0x0000 .*collapse_count=0x0001 collapse_count_base=0x6620 collapse_base=0x6620 .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 collapse0_forward=0x0f collapse0_reverse=0xd6 .*effect0_xy=0x00bf,0x00b0 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x40 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_lane_result_missing_target_before
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_missing_target_before.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_missing_target_before PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_missing_target_before reason=lane_result_field_missing field=target_before")

    add_test(NAME explosion_playback_oracle_lane_result_bad_far_pointer
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_bad_far_pointer.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_bad_far_pointer PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_bad_far_pointer reason=lane_result_far_pointer_mismatch")

    add_test(NAME explosion_playback_oracle_lane_result_bad_output_local
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_bad_output_local.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_bad_output_local PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_bad_output_local reason=lane_result_output_local_mismatch")

    add_test(NAME explosion_playback_oracle_lane_result_bad_expected_old_bytes
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_bad_expected_old_bytes.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_bad_expected_old_bytes PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_bad_expected_old_bytes reason=freeze_expected_old_bytes_mismatch")

    add_test(NAME explosion_playback_oracle_lane_result_expected_without_old_bytes
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_expected_without_old_bytes.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_expected_without_old_bytes PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_expected_without_old_bytes reason=freeze_expected_without_old_bytes")

    add_test(NAME explosion_playback_oracle_lane_result_missing_expected_old_bytes
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_missing_expected_old_bytes.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_missing_expected_old_bytes PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_missing_expected_old_bytes reason=lane_result_expected_old_bytes_missing")

    add_test(NAME explosion_playback_oracle_lane_result_bad_scratch_offset
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_bad_scratch_offset.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_bad_scratch_offset PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_bad_scratch_offset reason=lane_result_scratch_offset_mismatch")

    add_test(NAME explosion_playback_oracle_lane_result_bad_kind
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_bad_kind.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_bad_kind PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_bad_kind reason=lane_result_forward_kind_without_forward_freeze")

    add_test(NAME explosion_playback_oracle_lane_result_bad_loop_bounds
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_bad_loop_bounds.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_bad_loop_bounds PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_bad_loop_bounds reason=lane_result_loop_bounds")

    add_test(NAME explosion_playback_oracle_lane_result_bad_target_before_width
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_bad_target_before_width.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_bad_target_before_width PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_bad_target_before_width reason=lane_result_target_before_width")

    add_test(NAME explosion_playback_oracle_lane_result_field_without_present
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_result_field_without_present.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_result_field_without_present PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_result_field_without_present reason=lane_result_field_without_present")

    add_test(NAME explosion_playback_oracle_selected_bases
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_selected_bases.txt)
    set_tests_properties(explosion_playback_oracle_selected_bases PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_selected_bases .*debris_base=0x209e .*debris0_tile_index=0x0393 debris0_flagged=0xc000 .*collapse_base=0x662f .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 .*effect_base=0xc22e .*effect0_xy=0x0018,0x0028 effect0_sprite=0x84 effect0_detail=0x75 effect0_timer=0x08 effect0_variant=0x05 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_count_selected
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_count_selected.txt)
    set_tests_properties(explosion_playback_oracle_count_selected PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_count_selected .*debris_count_present=1 debris_count=0x0001 debris_count_base=0x209e debris_base=0x209e .*collapse_count_present=1 collapse_count=0x0001 collapse_count_base=0x6620 collapse_base=0x6620 .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 .*effect_base=0xc22e .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_sparse_count
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_sparse_count.txt)
    set_tests_properties(explosion_playback_oracle_sparse_count PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_sparse_count .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*debris0_tile_index=0x0540 debris0_flagged=0xc004 .*debris0_lookup=0x67 .*collapse_count_base=0x6620 collapse_base=0x6620 .*effect_base=0xc22e .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_4b6a_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_4b6a_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_4b6a_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_4b6a_runtime .*playback_breaks=13 observed_freeze_count=1 observed_freeze_offset=0x4b6a observed_high_zero_branch=1 observed_high_word_gate=0 observed_effect_forward_call=0 observed_effect_reverse_call=0 .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*debris0_tile_index=0x0540 debris0_flagged=0xc004 debris0_forward=0x3b debris0_reverse=0x00 debris0_lookup=0x67 .*collapse_count=0x0002 collapse_count_base=0x662f collapse_base=0x662f .*collapse0_start=0x0916 collapse0_end=0x0918 collapse0_word=0x000a collapse0_flagged=0x800a .*high_debris_target_offset=0x0541 .*high_debris_target_byte=0x00 high_debris_word_layer_value=0x0000 .*effect_base=0xc22e .*effect0_xy=0x00a9,0x00b0 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x40 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_4c75_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_4c75_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_4c75_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_4c75_runtime .*playback_breaks=13 observed_freeze_count=1 observed_freeze_offset=0x4c75 observed_high_zero_branch=0 observed_high_word_gate=1 observed_effect_forward_call=0 observed_effect_reverse_call=0 .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*debris0_tile_index=0x0541 debris0_flagged=0xc004 debris0_forward=0x3a debris0_reverse=0x00 debris0_lookup=0x67 .*collapse_count=0x0003 collapse_count_base=0x663e collapse_base=0x663e .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 .*high_debris_target_offset=0x05b9 .*high_debris_target_byte=0x00 high_debris_word_layer_value=0x0000 .*effect_base=0xc22e .*effect0_xy=0x00af,0x00b0 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x40 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_4c75_bp4_scratch_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_4c75_bp4_scratch_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_4c75_bp4_scratch_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_4c75_bp4_scratch_runtime .*playback_breaks=15 observed_freeze_count=1 observed_freeze_offset=0x4c75 observed_high_zero_branch=0 observed_high_word_gate=1 observed_effect_forward_call=0 observed_effect_reverse_call=0 .*bp4_local_present=1 bp4_local_cs_offset=0x4c7e bp4_local_value=0x0003 .*lane_globals_present=1 lane_update_flag=0x00 lane_word_global_value=0x0000 lane_target_offset_global_value=0x0000 effect_input_globals_present=1 effect_forward_input_global_value=0xf7 effect_reverse_input_global_value=0xfc .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*high_debris_target_offset=0x05b9 .*high_debris_target_byte=0x00 high_debris_word_layer_value=0x0000 .*effect_base=0xc22e .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3cd4_lane_div_scratch_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3cd4_lane_div_scratch_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_3cd4_lane_div_scratch_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3cd4_lane_div_scratch_runtime .*playback_breaks=19 observed_freeze_count=1 observed_freeze_offset=0x3cd4 .*observed_lane_forward_divide=1 observed_lane_reverse_divide=0 .*lane_div_scratch_present=1 lane_div_kind=forward lane_div_cs_offset=0x3d24 lane_div_ax=0xfff8 lane_div_dx=0xffff lane_div_cx=0x0005 lane_div_bx=0x0000 lane_div_active_count=0x0001 lane_div_loop_index=0x0001 lane_div_weight_local=0x0005 lane_div_numerator_low=0xfff8 lane_div_numerator_high=0xffff .*lane_globals_present=1 lane_update_flag=0x01 lane_word_global_value=0x8009 lane_target_offset_global_value=0x0a7a .*debris_count=0x00ca debris_count_base=0x2941 debris_base=0x2941 .*collapse_count=0x0002 collapse_count_base=0x662f collapse_base=0x662f .*collapse0_start=0x07a0 collapse0_end=0x07be collapse0_word=0x0002 collapse0_flagged=0x8002 .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3ce3_lane_div_scratch_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3ce3_lane_div_scratch_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_3ce3_lane_div_scratch_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3ce3_lane_div_scratch_runtime .*playback_breaks=19 observed_freeze_count=1 observed_freeze_offset=0x3ce3 .*observed_lane_forward_divide=1 observed_lane_reverse_divide=0 .*lane_div_scratch_present=1 lane_div_kind=forward lane_div_cs_offset=0x3d33 lane_div_ax=0x001c lane_div_dx=0x0000 lane_div_cx=0x0010 lane_div_bx=0x0000 lane_div_active_count=0x0001 lane_div_loop_index=0x0001 lane_div_weight_local=0x0010 lane_div_numerator_low=0x001c lane_div_numerator_high=0x0000 .*lane_globals_present=1 lane_update_flag=0x00 lane_word_global_value=0x0000 lane_target_offset_global_value=0x0000 .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*collapse_count=0x0001 collapse_count_base=0x6620 collapse_base=0x6620 .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 collapse0_forward=0x09 collapse0_reverse=0xf5 .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3d1b_lane_write_scratch_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3d1b_lane_write_scratch_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_3d1b_lane_write_scratch_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3d1b_lane_write_scratch_runtime .*playback_breaks=23 observed_freeze_count=1 observed_freeze_offset=0x3d1b .*observed_lane_forward_write=1 observed_lane_reverse_write=0 observed_lane_collapse_write=1 observed_lane_debris_write=0 .*lane_write_scratch_present=1 lane_write_kind=forward lane_write_target=collapse lane_write_cs_offset=0x3d6b lane_write_output=0x0001 lane_write_di=0x002d lane_write_tag=0x0003 lane_write_active_count=0x0001 lane_write_loop_index=0x0001 lane_write_result_local=0x0001 .*collapse_count=0x0001 collapse_count_base=0x6620 collapse_base=0x6620 .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 collapse0_forward=0x11 collapse0_reverse=0xec .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3d1b_lane_write_trampoline_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3d1b_lane_write_trampoline_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_3d1b_lane_write_trampoline_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3d1b_lane_write_trampoline_runtime .*playback_breaks=23 observed_freeze_count=1 observed_freeze_offset=0x3d1b .*observed_lane_forward_write=1 observed_lane_reverse_write=0 observed_lane_collapse_write=1 observed_lane_debris_write=0 .*lane_write_scratch_present=1 lane_write_kind=forward lane_write_target=collapse lane_write_cs_offset=0xf080 lane_write_output=0x0004 lane_write_di=0x003c lane_write_tag=0x0004 lane_write_active_count=0x0001 lane_write_loop_index=0x0001 lane_write_result_local=0x0004 .*collapse_count=0x0003 collapse_count_base=0x663e collapse_base=0x663e .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 collapse0_forward=0x0e collapse0_reverse=0x10 .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3d2d_lane_write_trampoline_no_freeze
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3d2d_lane_write_trampoline_no_freeze.txt)
    set_tests_properties(explosion_playback_oracle_original_3d2d_lane_write_trampoline_no_freeze PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3d2d_lane_write_trampoline_no_freeze .*playback_breaks=23 observed_freeze_count=0 observed_freeze_offset=0x0000 .*observed_lane_forward_write=0 observed_lane_reverse_write=0 observed_lane_collapse_write=0 observed_lane_debris_write=0 .*lane_write_scratch_present=0 .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*collapse_count=0x0003 collapse_count_base=0x663e collapse_base=0x663e .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3d2d_lane_write_runtime_seeded
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3d2d_lane_write_runtime_seeded.txt)
    set_tests_properties(explosion_playback_oracle_original_3d2d_lane_write_runtime_seeded PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3d2d_lane_write_runtime_seeded .*playback_breaks=23 observed_freeze_count=1 observed_freeze_offset=0x3d2d .*observed_lane_forward_write=1 observed_lane_reverse_write=0 observed_lane_collapse_write=0 observed_lane_debris_write=1 .*lane_write_scratch_present=1 lane_write_kind=forward lane_write_target=debris lane_write_cs_offset=0xf080 lane_write_output=0x0035 lane_write_di=0x0898 lane_write_tag=0x4ee8 lane_write_active_count=0x0001 lane_write_loop_index=0x0001 lane_write_result_local=0x0035 .*runtime_seeded=1 runtime_seed_kind=debris-writeback runtime_seed_direction=forward runtime_seed_word=0xc004 runtime_seed_patch_applied=1 .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*debris0_tile_index=0x0542 debris0_flagged=0xc004 .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3eaf_lane_write_trampoline_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3eaf_lane_write_trampoline_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_3eaf_lane_write_trampoline_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3eaf_lane_write_trampoline_runtime .*playback_breaks=23 observed_freeze_count=1 observed_freeze_offset=0x3eaf .*observed_lane_forward_write=0 observed_lane_reverse_write=1 observed_lane_collapse_write=1 observed_lane_debris_write=0 .*lane_write_scratch_present=1 lane_write_kind=reverse lane_write_target=collapse lane_write_cs_offset=0xf080 lane_write_output=0x0000 lane_write_di=0x003c lane_write_tag=0x0004 lane_write_active_count=0x0001 lane_write_loop_index=0x0001 lane_write_result_local=0x0000 .*collapse_count=0x0003 collapse_count_base=0x663e collapse_base=0x663e .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 collapse0_forward=0x0e collapse0_reverse=0x10 .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3ec1_lane_write_trampoline_no_freeze
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3ec1_lane_write_trampoline_no_freeze.txt)
    set_tests_properties(explosion_playback_oracle_original_3ec1_lane_write_trampoline_no_freeze PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3ec1_lane_write_trampoline_no_freeze .*playback_breaks=23 observed_freeze_count=0 observed_freeze_offset=0x0000 .*observed_lane_forward_write=0 observed_lane_reverse_write=0 observed_lane_collapse_write=0 observed_lane_debris_write=0 .*lane_write_scratch_present=0 .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*collapse_count=0x0003 collapse_count_base=0x663e collapse_base=0x663e .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3ec1_lane_write_runtime_seeded
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3ec1_lane_write_runtime_seeded.txt)
    set_tests_properties(explosion_playback_oracle_original_3ec1_lane_write_runtime_seeded PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3ec1_lane_write_runtime_seeded .*playback_breaks=23 observed_freeze_count=1 observed_freeze_offset=0x3ec1 .*observed_lane_forward_write=0 observed_lane_reverse_write=1 observed_lane_collapse_write=0 observed_lane_debris_write=1 .*lane_write_scratch_present=1 lane_write_kind=reverse lane_write_target=debris lane_write_cs_offset=0xf080 lane_write_output=0x0000 lane_write_di=0x0898 lane_write_tag=0x4ee8 lane_write_active_count=0x0001 lane_write_loop_index=0x0001 lane_write_result_local=0x0000 .*runtime_seeded=1 runtime_seed_kind=debris-writeback runtime_seed_direction=reverse runtime_seed_word=0xc004 runtime_seed_patch_applied=1 .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*debris0_tile_index=0x0543 debris0_flagged=0xc004 .*temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_3ec1_lane_write_runtime_natural
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_3ec1_lane_write_runtime_natural.txt)
    set_tests_properties(explosion_playback_oracle_original_3ec1_lane_write_runtime_natural PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_3ec1_lane_write_runtime_natural .*playback_breaks=25 observed_freeze_count=1 observed_freeze_offset=0x3ec1 .*observed_lane_forward_write=0 observed_lane_reverse_write=1 observed_lane_collapse_write=0 observed_lane_debris_write=1 .*lane_write_scratch_present=1 lane_write_kind=reverse lane_write_target=debris lane_write_cs_offset=0xf080 lane_write_output=0x00fb lane_write_di=0x0898 lane_write_tag=0x4ee8 lane_write_active_count=0x0005 lane_write_loop_index=0x0002 lane_write_result_local=0x00fb .*runtime_seeded=0 lane_globals_present=1 lane_update_flag=0x00 lane_word_global_value=0x0000 lane_target_offset_global_value=0x0000 effect_input_globals_present=1 effect_forward_input_global_value=0x00 effect_reverse_input_global_value=0x00 .*debris_count=0x00c7 debris_count_base=0x2920 debris_base=0x209e .*debris0_tile_index=0x044f debris0_flagged=0x0000 debris0_forward=0x4f debris0_reverse=0x00 debris0_lookup=0x75 .*collapse_count=0x0001 collapse_count_base=0x6620 collapse_base=0x6620 .*collapse0_start=0x0a7e collapse0_end=0x0a80 collapse0_word=0x0009 collapse0_flagged=0x8009 .*effect0_xy=0x00b4,0x0090 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x3f temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_4c96_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_4c96_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_4c96_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_4c96_runtime .*playback_breaks=13 observed_freeze_count=1 observed_freeze_offset=0x4c96 observed_high_zero_branch=0 observed_high_word_gate=0 observed_effect_forward_call=1 observed_effect_reverse_call=0 .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*debris0_tile_index=0x0541 debris0_flagged=0xc004 debris0_forward=0x3a debris0_reverse=0x00 debris0_lookup=0x67 .*collapse_count=0x0003 collapse_count_base=0x663e collapse_base=0x663e .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 .*high_debris_target_offset=0x05b9 .*high_debris_target_byte=0x00 high_debris_word_layer_value=0x0000 .*effect_base=0xc22e .*effect0_xy=0x00af,0x00b0 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x40 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_4ca9_runtime
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_4ca9_runtime.txt)
    set_tests_properties(explosion_playback_oracle_original_4ca9_runtime PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_4ca9_runtime .*playback_breaks=13 observed_freeze_count=1 observed_freeze_offset=0x4ca9 observed_high_zero_branch=0 observed_high_word_gate=0 observed_effect_forward_call=0 observed_effect_reverse_call=1 .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*debris0_tile_index=0x0541 debris0_flagged=0xc004 debris0_forward=0x3a debris0_reverse=0x00 debris0_lookup=0x67 .*collapse_count=0x0003 collapse_count_base=0x663e collapse_base=0x663e .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 .*high_debris_target_offset=0x05b9 .*high_debris_target_byte=0x00 high_debris_word_layer_value=0x0000 .*effect_base=0xc22e .*effect0_xy=0x00af,0x00b0 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x40 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_4c99_temp_copy
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_4c99_temp_copy.txt)
    set_tests_properties(explosion_playback_oracle_original_4c99_temp_copy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_4c99_temp_copy .*playback_breaks=15 observed_freeze_count=1 observed_freeze_offset=0x4c99 observed_high_zero_branch=0 observed_high_word_gate=0 observed_effect_forward_call=0 observed_effect_reverse_call=0 observed_effect_forward_return=1 observed_effect_reverse_return=0 .*bp4_local_present=0 .*lane_globals_present=1 lane_update_flag=0x00 lane_word_global_value=0x0000 lane_target_offset_global_value=0x0000 effect_input_globals_present=1 effect_forward_input_global_value=0xf7 effect_reverse_input_global_value=0xfc .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*debris0_tile_index=0x0541 debris0_flagged=0xc004 debris0_forward=0x26 debris0_reverse=0x00 debris0_lookup=0x67 .*collapse_count=0x0003 collapse_count_base=0x663e collapse_base=0x663e .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 collapse0_forward=0x00 collapse0_reverse=0x04 .*high_debris_target_offset=0x05b9 .*high_debris_target_byte=0x00 high_debris_word_layer_value=0x0000 .*effect_base=0xc22e .*effect0_xy=0x00a4,0x00b0 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x41 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_original_4cac_temp_copy
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_original_4cac_temp_copy.txt)
    set_tests_properties(explosion_playback_oracle_original_4cac_temp_copy PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=ok fixture=explosion_playback_oracle_original_4cac_temp_copy .*playback_breaks=15 observed_freeze_count=1 observed_freeze_offset=0x4cac observed_high_zero_branch=0 observed_high_word_gate=0 observed_effect_forward_call=0 observed_effect_reverse_call=0 observed_effect_forward_return=0 observed_effect_reverse_return=1 .*bp4_local_present=0 .*lane_globals_present=1 lane_update_flag=0x00 lane_word_global_value=0x0000 lane_target_offset_global_value=0x0000 effect_input_globals_present=1 effect_forward_input_global_value=0xf7 effect_reverse_input_global_value=0xfc .*debris_count=0x00c8 debris_count_base=0x292b debris_base=0x292b .*debris0_tile_index=0x0541 debris0_flagged=0xc004 debris0_forward=0x26 debris0_reverse=0x00 debris0_lookup=0x67 .*collapse_count=0x0003 collapse_count_base=0x663e collapse_base=0x663e .*collapse0_start=0x0a06 collapse0_end=0x0a08 collapse0_word=0x0009 collapse0_flagged=0x8009 collapse0_forward=0x00 collapse0_reverse=0x04 .*high_debris_target_offset=0x05b9 .*high_debris_target_byte=0x00 high_debris_word_layer_value=0x0000 .*effect_base=0xc22e .*effect0_xy=0x00a4,0x00b0 effect0_sprite=0x10 effect0_detail=0x10 effect0_timer=0x7d effect0_variant=0x41 temp_copy=1 visual_claim=0")

    add_test(NAME explosion_playback_oracle_bad_segment
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_bad_segment.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_bad_segment PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_bad_segment reason=dump_segment_mismatch expected=0x2b3c actual=0xffff address=2090")

    add_test(NAME explosion_playback_oracle_missing_effect_byte
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_missing_effect_byte.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_missing_effect_byte PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_missing_effect_byte reason=missing_byte address=c225")

    add_test(NAME explosion_playback_oracle_freeze_missing_break
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_freeze_missing_break.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_freeze_missing_break PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_freeze_missing_break reason=instrumented_freeze_without_observed_break")

    add_test(NAME explosion_playback_oracle_freeze_without_instrumented_flag
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_freeze_without_instrumented_flag.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_freeze_without_instrumented_flag PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_freeze_without_instrumented_flag reason=observed_break_without_instrumented_freeze")

    add_test(NAME explosion_playback_oracle_freeze_without_runtime_patch
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_freeze_without_runtime_patch.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_freeze_without_runtime_patch PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_freeze_without_runtime_patch reason=observed_break_without_runtime_patch")

    add_test(NAME explosion_playback_oracle_multiple_freeze_breaks
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_multiple_freeze_breaks.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_multiple_freeze_breaks PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_multiple_freeze_breaks reason=multiple_observed_freeze_breaks")

    add_test(NAME explosion_playback_oracle_top_freeze_without_runtime_patch
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_top_freeze_without_runtime_patch.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_top_freeze_without_runtime_patch PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_top_freeze_without_runtime_patch reason=instrumented_freeze_without_runtime_patch")

    add_test(NAME explosion_playback_oracle_bp4_local_without_word_gate
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_bp4_local_without_word_gate.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_bp4_local_without_word_gate PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_bp4_local_without_word_gate reason=bp4_local_without_word_gate_freeze")

    add_test(NAME explosion_playback_oracle_lane_div_without_divide_freeze
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_div_without_divide_freeze.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_div_without_divide_freeze PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_div_without_divide_freeze reason=lane_div_scratch_without_lane_divide_freeze")

    add_test(NAME explosion_playback_oracle_lane_write_bad_di
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosion-playback-oracle
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dosbox/explosion_playback_oracle_lane_write_bad_di.txt
                --expect-error)
    set_tests_properties(explosion_playback_oracle_lane_write_bad_di PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_playback_oracle=error fixture=explosion_playback_oracle_lane_write_bad_di reason=lane_write_collapse_tag_di_mismatch")

    add_test(NAME state2_effect_placement_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-original-state2-effect-placement)
    set_tests_properties(state2_effect_placement_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "original_state2_effect_placement=ok cases=14 production=1 solid_range=1..76 left_unbounded=1 right_floor=24 wrap16=1")

    add_test(NAME player_state2_return_active
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-player-state2-return-active)
    set_tests_properties(player_state2_return_active PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "player_state2_return_active=ok p1_death_timer=60 p1_after_59=1 p1_after_60=0 gate0_dead=1 gate0_energy=100 gate1_reentered=1 p1_energy=100 p1_cooldown=0 p1_death_timer_clear=0 p1_reentry_timer_clear=0 p2_gate1_reentered=1 p2_energy=100 p2_cooldown=0 p2_death_timer_clear=0 p2_reentry_timer_clear=0 no_gameover_with_p1=1 p2_out_stays_dead=1 p2_reenter_blocked=1 p1_alive_after_p2_out=1 both_out_gameover=1 zero_reserve_reentered=1 live_fallback_shortcut=0 original_reachability=0")

    add_test(NAME ds79b9_fallback_reachability
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-player-state2-return-active
                tests/fixtures/ds79b9_fallback_original_gameover.txt)
    set_tests_properties(ds79b9_fallback_reachability PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "live_fallback_shortcut=0 original_reachability=1")

    add_test(NAME sprite_transparency
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sprite-transparency)
    set_tests_properties(sprite_transparency PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^sprite_transparency=ok zero_only=1 ff_pixels=369 primary=104 prova=114 fonts=151")

    add_test(NAME sprite_raw_roundtrip
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sprite-raw-roundtrip)
    set_tests_properties(sprite_raw_roundtrip PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^sprite_raw_roundtrip=ok banks=3 raw_bytes=46843 sprites=250 pixels=46340 zero=21396 nonzero=24944 ff=369 max=48x20 bomomimk=91 prova=91 fonts=68")

    add_test(NAME sprite_layout_static_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sprite-layout-static-model)
    set_tests_properties(sprite_layout_static_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^sprite_layout_static_model=ok banks=3 raw_bytes=46843 sprites=250 pixels=46340 zero=21396 nonzero=24944 ff=369 max=48x20 trailing=0 bomomimk=bytes:20168,sprites:91,pixels:19985,zero:9303,ff:104,max:21x16,first:16x16,last:12x10 prova=bytes:21250,sprites:91,pixels:21067,zero:9363,ff:114,max:48x20,first:16x16,last:12x10 fonts=bytes:5425,sprites:68,pixels:5288,zero:2730,ff:151,max:10x10,first:10x10,last:8x8")

    add_test(NAME sprite_blit_contract
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-sprite-blit-contract)
    set_tests_properties(sprite_blit_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^sprite_blit_contract=ok width=4 height=2 drawn=6 skipped_zero=2 ff_visible=2 bg_preserved=2 outside_preserved=2")

    add_test(NAME monster_slots COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-slots)
    set_tests_properties(monster_slots PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "monster_slots=ok initial_slots=2 returned_immediate=1 death_timer_initialized=50 first_visible_timer=49 visible_ticks=49 reward_delayed=1")

    add_test(NAME monster_motion_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-motion-model)
    set_tests_properties(monster_motion_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "monster_motion_model=ok carry_pos=11 carry_frac=4 neg_pos=9 neg_frac=254 b3_init_vx=0 b3_init_frame=43-44 b3_fall_zero_dx=11/11 b3_fall_vy=704 b3_land_vy=0 b3_land_y=24 b3_land_fracy=128 b3_land_vx=256 b3_misaligned_fall_y=31 b3_misaligned_land_y=24 b3_misaligned_land_vx=256 b3_ledge_vx=-256 b3_ledge_vy=0 b3_ledge_frame=43-44 b3_ledge_cases=16 b4_chase_vx=512 b4_chase_vy=0 b4_timer=6 b4_frame=39-41")

    add_test(NAME walker_turn_points
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-walker-turn-points)
    set_tests_properties(walker_turn_points PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 30
        PASS_REGULAR_EXPRESSION
            "^walker_turn_points=ok left_x=67 right_x=452 right_turns=2 left_turns=2 walkers=2 spawn_ticks=255,345 spawn_gap=90 hotspot_y=6 rest_visual_y=174 fall_ticks=7 spawn_frame=44 anim_mod4=336/336 flip_high=5/5")

    add_test(NAME spawners_summary
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-spawners)
    set_tests_properties(spawners_summary PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "spawner_total=15[ \n\r\t]+monster_kind_counts=1:7,2:2,3:3,4:3[ \n\r\t]+behavior_counts=3:9,4:6")

    add_test(NAME bonus_rewards COMMAND $<TARGET_FILE:lezac_cpp> --debug-bonuses)
    set_tests_properties(bonus_rewards PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^bonuses=ok sprites=7 rain=0 sound_cursor=0x8 sound_priority=5")

    add_test(NAME bonus_reward_static_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-bonus-reward-static-model)
    set_tests_properties(bonus_reward_static_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "bonus_reward_static_model=ok image_base=0x0770 score_table_file=0xb1c6 score_table_ghidra=0xaa56 rewards=7 scores=2000,1000,1500,2000,3000,1000,5000 sprite_indices=61,62,63,64,65,66,67 bomomimk_sprites=91 sprite_in_bounds=7 score_sum=15500 top_score=5000 pickup_sound=0x0008/p5")

    add_test(NAME reward_pickup_phase COMMAND $<TARGET_FILE:lezac_cpp> --debug-reward-pickup-phase)
    set_tests_properties(reward_pickup_phase PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^reward_pickup_phase=ok cases=28 conversion_draw=1 deferred_grant=1 inherited_fraction=1 reused_slot=1 both_players=1 one_bonus_latch=1 strict_contact=1 selection_preserved=1 inherited_animation=1 original_runtime_claim=0")

    add_test(NAME monster_sprite_table_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-sprite-table-model)
    set_tests_properties(monster_sprite_table_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^monster_sprite_table_model=ok bank=BOMOMIMK normal_ranges=k1_left:43-44,k1_right:45-46,k2:39-41,k3:49-51,k4:53-55 normal_frames=39,40,41,43,44,45,46,49,50,51,53,54,55 impact_candidates=42,47,48,52,56 death_runtime_renderer=47,48 reward_frames=61,62,63,64,65,66,67 reward_scores=2000,1000,1500,2000,3000,1000,5000 normal_nonzero=122,118,115,126,124,126,124,159,160,155,138,135,136 impact_nonzero=130,114,114,166,150 death_nonzero=114,114 reward_nonzero=87,156,135,121,149,153,147 normal_dims=16x16,16x16,16x16,17x10,17x10,17x10,17x10,16x16,16x16,16x16,16x16,16x16,16x16 impact_dims=16x16,17x10,17x10,16x16,16x16 death_dims=17x10,17x10 reward_dims=10x12,16x10,16x10,16x10,16x10,16x10,16x16 frame_count=27 frames_16x16=13 pre_sprite=44 last_pre_fatal_sprite=43 pre_sprite_runs=44x4,43x2 impact_equals_death=1 corpse_original_ticks=49 corpse_ticks=49 reward_delay=corpse_expiry death_runtime_claim=1 reward61_runtime_claim=1 original_runtime_claim=1 reward_motion_claim=0 visual_claim=0 ghidra=1000:70bc..7513 corpse_expiry_ghidra=1000:766d..7750")

    add_test(NAME monster_blast_damage
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-blast-damage)
    set_tests_properties(monster_blast_damage PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^monster_blast_damage=ok drops=2")

    # Even placement frame: first countdown runs on an odd frame, so the
    # original byte seed of 20 expires after 39 updates. The trace test below
    # covers every countdown sample for all four weapons and both phases.
    add_test(NAME bomb_fuse COMMAND $<TARGET_FILE:lezac_cpp> --debug-bomb-fuse)
    set_tests_properties(bomb_fuse PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "bomb_fuse=ok fuse=39 effects=1 flames=8 delayed_final_life=1 stale_reset_guard=1")

    add_test(NAME bomb_fuse_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-bomb-fuse-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/bomb_fuses_original)
    set_tests_properties(bomb_fuse_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^bomb_fuse_original=ok cases=8 samples=1156 seeds=20,30,40,200 first_update_next_frame=1 pause=1")

    add_test(NAME bomb_fuse_capture_contract
        COMMAND ${Python3_EXECUTABLE} tools/capture_original_bomb_fuses.py --self-check)
    set_tests_properties(bomb_fuse_capture_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^bomb_fuse_capture_self_check=ok windows=9 live=0")

    add_test(NAME bomb_motion_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-bomb-motion-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/bomb_motion_original)
    set_tests_properties(bomb_motion_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^bomb_motion_original=ok cases=16 samples=2304 seeds=20,30,40,200 first_update_next_frame=1 pause=1 live_motion_states=2288 expiry_positions=16 sprites=57,58,59,60")

    add_test(NAME original_bomb_lifetime_capture_contract
        COMMAND ${Python3_EXECUTABLE} tools/check_original_bomb_native.py --self-check)
    set_tests_properties(original_bomb_lifetime_capture_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^original_bomb_lifetime_self_check=ok native_traces=16 updates=2304 executor_required=0 live=0")

    add_test(NAME original_bomb_native_contract_regression
        COMMAND ${Python3_EXECUTABLE} -B tools/test_original_bomb_native_contract.py)
    set_tests_properties(original_bomb_native_contract_regression PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "original_bomb_native_contract=ok tests=27 executor_required=0")

    add_test(NAME natural_bomb_visual_original
        COMMAND ${Python3_EXECUTABLE} tools/check_natural_bomb_visual_fixture.py
            --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(natural_bomb_visual_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^natural_bomb_visual_fixture=ok observations=354 natural_types=1 newline_variants=2 mutations_rejected=16 whole_game_parity=0")

    add_test(NAME explosion_profiles
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-explosions)
    set_tests_properties(explosion_profiles PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "explosion_profiles=ok types=4 states=4,5,6,7 sound_offsets=0xea74,0xea7e,0xea88,0xeace")

    add_test(NAME damage_queues
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-damage-queues)
    set_tests_properties(damage_queues PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "damage_queues=ok debris_stride=11 collapse_stride=15 damaged_bit=0x8000 deferred_threshold=0x4000 collapse_flagged=0x8006 debris_flagged=0xc000 collapse_count=7 collapse_forward=2 collapse_reverse=3 debris_lookup=107 debris_forward=4 debris_reverse=5 consumer_forward=0x3bb2 consumer_reverse=0x3d46 lookup_forward=0x3a7e lookup_reverse=0x3b18 effect_update=0x45fa high_target_sample=0x4b3f high_target_byte_gate=0x4b61 high_zero_branch=0x4b6a high_nonzero_branch=0x4c20 high_word_load=0x4c64 high_word_gate=0x4c75 high_word_gate_skip=0x4cae effect_forward_call=0x4c96 effect_reverse_call=0x4ca9 effect_forward_return=0x4c99 effect_reverse_return=0x4cac effect_forward_input_global=0x78d2 effect_reverse_input_global=0x78d4 lane_target_offset_global=0x659a lane_word_global=0x655e lane_update_flag=0x2078 collapse_slot=1 collapse_weight=14 collapse_forward_write=0x6626 collapse_reverse_write=0x6627 debris_slot=1 debris_tag=0x4e21 debris_forward_write=0x20a2 debris_reverse_write=0x20a3")

    add_test(NAME lane_helper_model
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-lane-helper-model)
    set_tests_properties(lane_helper_model PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "lane_helper_model=ok helper_forward=0x3bb2 helper_reverse=0x3d46 lookup_forward=0x3a7e lookup_reverse=0x3b18 input_forward_global=0x78d2 input_reverse_global=0x78d4 ret_bytes=6 input_far_pointer_arg=bp4 weight_byte_arg=bp8 signed_input_byte=1 active_count_global=0x2078 staging_word_base=0x655c staging_word_first=0x655e staging_target_base=0x6598 staging_target_first=0x659a staging_tag_base=0x65d4 staging_tag_first=0x65d6 selector_global=0x2074 debris_count_global=0x207e collapse_count_global=0x2080 high_tag_base=0x4e20 neighbor_lane_scratch=0x661e collapse_forward_base=0x6617 collapse_reverse_base=0x6618 collapse_weight_base=0x661f collapse_forward_record_offset=6 collapse_reverse_record_offset=7 collapse_weight_record_offset=14 debris_forward_base=0x2097 debris_reverse_base=0x2098 debris_forward_record_offset=4 debris_reverse_record_offset=5 blend_far=0x0920:0x0945 writes_input_byte=1 writes_staged_tags=1 exact_arithmetic=signed_32_divide_toward_zero")

    add_test(NAME lane_blend_arithmetic
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-lane-blend-arithmetic)
    set_tests_properties(lane_blend_arithmetic PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "lane_blend_arithmetic=ok routine=0x0920:0x0945 operation=signed_32_by_32_divide dividend_reg=dx:ax divisor_reg=bx:cx quotient_reg=dx:ax quotient_byte=al remainder_reg=bx:cx quotient_rounding=toward_zero remainder_sign=dividend zero_divisor_branch=0x09ac zero_divisor_error_ax=0x00c8 lane_numerator=signed_lane_byte_times_unsigned_weight_sum lane_denominator=unsigned_weight_sum caller_forward=0x3bb2 caller_reverse=0x3d46 caller_forward_call=0x3ce3 caller_reverse_call=0x3e77 sample_neg9_div1_q=0xfff7 sample_neg9_div1_al=0xf7 sample_neg9_div2_q=0xfffc sample_neg9_div2_al=0xfc sample_pos9_div4_q=0x0002 sample_pos9_div4_al=0x02 sample_neg1_div2_q=0x0000 sample_neg1_div2_al=0x00")

    add_test(NAME bomb_object_explosion_effects
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-bomb-object-explosion-effects)
    set_tests_properties(bomb_object_explosion_effects PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "bomb_object_explosion_effects=ok cases=2 .*collapse_level=1 collapse_tile=24,22 collapse_count=2 collapse_start_off=0x0a06 collapse_end_off=0x0a08 collapse_word=0x0009 collapse_flagged=0x8009 .*collapse_affected_bytes=4 .*score_table=1 expiry_consumption=0 explicit_pickup=1 sound_offset=0xea74")

    add_test(NAME debris_motion_live
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-debris-motion-live)
    set_tests_properties(debris_motion_live PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^debris_motion_live=ok level=4 seed_tile=70,38 glyph=0x6a word=0x4027 hover_ticks=8 step_stamps=1 cascade=debris free_run=800 max_rest=99 retired_with_glyph=2 survivors=0 flag_cleared=1 retires_on_rest=1")

    # The interactive loop must fire gameplay ticks at the original's governed
    # rate, not at the SDL frame rate: every per-tick subsystem (debris,
    # walkers, spawners, boss, animation, fuses) advances once per update()
    # call. nominal_ticks_per_second is exact; the measured rate is
    # host-dependent and only its ceiling is pinned (the diagnostic itself
    # rejects anything above the band or below the stall floor).
    # The impact/corpse sprite is DS:[0x77 + kind*2 + dir] with dir = (vx>0)?2:1
    # (1000:745B). This drives the live bomb-kill path for each kind and for
    # both velocity signs, including the vx==0 case and two cases that pair a
    # walk band with the opposite velocity, which is what separates the
    # byte-cited velocity rule from an animation-band rule.
    add_test(NAME monster_impact_sprites
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-impact-sprites
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_impact_sprites_original_level1.txt)
    set_tests_properties(monster_impact_sprites PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^monster_impact_sprites=ok table=ds:0x0077[+]kind[*]2[+]dir dir_rule=vx>0 ghidra=1000:745b cases=k1_vx_neg,k1_vx_pos,k1_band_left_vx_pos,k1_band_right_vx_neg,k1_vx_zero,k2,k3,k4 corpse_sprites=47,48,48,47,47,42,52,56 held_ticks=50,50,50,50,50,50,50,50 capture_frames=357[.][.]405 band_independent=1 visual_claim=0")

    if(Python3_Interpreter_FOUND)
        add_test(NAME monster_impact_fixture_newlines
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_impact_fixture_newlines.py
                    --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(monster_impact_fixture_newlines PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "^monster_impact_fixture_newlines=ok lf=1 crlf=1")
    endif()

    # The bounce's two RNG draws come off the shared LCG, so their order and
    # count decide every later random number. The seed alone cannot pin the
    # order (the LCG advances the same whatever range is asked for), so this
    # checks the two CONSUMED values: the kick takes Random(0x1E), the sound
    # offset takes Random(8).
    # The debris pass runs before the collapse pass (1000:45FA at 805D, then
    # 1000:5102 at 8067). Observable because a dissolving fragment re-seeds the
    # cell above through the seeder, which can enqueue a collapse record: in
    # the byte order that record is decremented on the SAME tick.
    # Level-2 behaviour-4 (kind-2 flyer) motion capture. Asserts only what the
    # capture settles: the 14-tick retarget cadence (re-derived from the rows,
    # not read from the header) and that the captured animation frames sit in
    # the port's kind-2 range. The velocity SELECTION formula is NOT settled --
    # the RNG is shared with two live walkers, so draws cannot be attributed --
    # and the fixture carries velocity_selection_recovered=0.
    # Second level for the recovered actor-contact core. The level-1 fixture
    # left "one level" on the open item's unevidenced list; these rows are
    # level 2 and drive the port's live gravity, walk-speed seeding and
    # wall-reflection paths.
    # The natural forward debris writeback at 1000:3D2D, observed on level 2.
    # Re-derives the pure-vx-overwrite events from the rows (every other byte
    # of the record identical, which rules out friction, bounce and reseed)
    # rather than trusting the fixture's own count.
    # Debris shatter playback (the port's stepper: one glyph per tick,
    # 0x76->0x77->0x78->0xFF for a non-fragile word). The historical lifetime
    # interpretation was withdrawn because the rows omit the live queue bound.
    # The inventory of values the ORIGINAL has not established. This repo's
    # recurring failure has been a green suite verifying the port against
    # itself -- a pin echoing a port constant with no captured datum behind it
    # (the withdrawn 41-tick "measured" bomb fuse and the erroneous debris
    # saturation inference both survived that way). This forces every
    # UNEVIDENCED/UNRECOVERED/INFERRED marker in the source to be tracked in
    # docs/recovery/unevidenced_constants.md and vice versa, so the set cannot
    # drift in either direction.
    add_test(NAME unevidenced_constants
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_unevidenced_constants.py
                --source ${CMAKE_CURRENT_SOURCE_DIR}/src/app/app.cpp
                --doc ${CMAKE_CURRENT_SOURCE_DIR}/docs/recovery/unevidenced_constants.md)
    set_tests_properties(unevidenced_constants PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^unevidenced_constants=ok tracked=3 source=app.cpp doc=unevidenced_constants.md drift=0")

    add_test(NAME debris_shatter_playback
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-debris-shatter-playback
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/debris_shatter_playback_original_level2.txt)
    set_tests_properties(debris_shatter_playback PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^debris_shatter_playback=ok level=2 chain=0x76,0x77,0x78,0xff ticks_per_glyph=1 terminal=dissolve word=0xc007 port_stepper_matches=1 rest_lifetime_claim=0 stale_slots_not_liveness=1 visual_claim=0")

    add_test(NAME natural_fragment_playback
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_fragment_playback.py
                --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_fragment_playback_out)
    set_tests_properties(natural_fragment_playback PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 300 LABELS "level1;level2;original;fullframe;natural-route"
        PASS_REGULAR_EXPRESSION
            "natural_fragment_playback=ok visits=5322 events=10772 stamps=34 landing_writes=12 restarts=4 fragile_terminals=2 removals=8 map_bytes=10949880 frames=585 observer_neutral=1 whole_game_claim=0")

    add_test(NAME natural_forward_debris_writeback
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-natural-forward-debris-writeback
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/natural_forward_debris_writeback_original_level2.txt)
    set_tests_properties(natural_forward_debris_writeback PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^natural_forward_debris_writeback=ok level=2 ghidra=1000:3d2d ticks_sampled=3927 pure_vx_overwrites=3 target=record[+]4 observable=1 blend_formula_recovered=0 port_models_blend=1 visual_claim=0")

    add_test(NAME debris_impacts_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-debris-impacts
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/debris_impacts_original.txt)
    set_tests_properties(debris_impacts_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^debris_impacts=ok cases=9 debris_records=16 collapse_records=3 seeded_original=1 natural_route_claim=0 frames_inspected=9 last_hash=[0-9a-f]+")

    add_test(NAME debris_impacts_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_debris_impacts.py --self-check)
    set_tests_properties(debris_impacts_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^debris_impacts_capture_self_check=ok windows=5 seeded=1 live=0")

    add_test(NAME collapse_steps_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-collapse-steps-original
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/collapse_steps_original.txt)
    set_tests_properties(collapse_steps_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^collapse_steps=ok cases=27 debris_records=4 collapse_records=28 seeded_original=1 natural_route_claim=0 frames_inspected=27 last_hash=[0-9a-f]+ transient_actor_claim=0")

    add_test(NAME collapse_steps_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_collapse_steps.py --self-check)
    set_tests_properties(collapse_steps_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^collapse_steps_capture_self_check=ok windows=4 probes=27 live=0")

    add_test(NAME debris_rest_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-debris-rest
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/debris_rest_original.txt)
    set_tests_properties(debris_rest_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^debris_rest=ok cases=9 debris_records=6 collapse_records=0 seeded_original=1 natural_route_claim=0 frames_inspected=9 last_hash=[0-9a-f]+")

    add_test(NAME original_debris_table
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_original_debris_table.py)
    set_tests_properties(original_debris_table PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^original_debris_table=ok stale_tail_cases=3 full_live_range=1 invalid_bounds=2 truncated_guard=1")

    add_test(NAME original_collapse_actors
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_collapse_actors.py
                --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(original_collapse_actors PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 120
        PASS_REGULAR_EXPRESSION "^original_collapse_actors=ok cases=2476 actor_states=1822 admissions=414 output_mutants=6 clean_unused_slots=1 natural_gameplay=0")
    add_test(NAME original_collapse_actors_contract
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_collapse_actors.py --self-check)
    set_tests_properties(original_collapse_actors_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 30
        PASS_REGULAR_EXPRESSION "^original_collapse_actors_contract=ok source_mutants=29 comparator_mutants=6 compiled_cpp=0")
    add_test(NAME original_collapse_actors_checker
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_collapse_actor_checker.py)
    set_tests_properties(original_collapse_actors_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 30
        PASS_REGULAR_EXPRESSION "^collapse_actor_checker=ok probe_modes=10 comparison_cases=9 mocked_probe=1 game_execution_claim=0")

    add_test(NAME original_collapse_update
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_collapse_update.py
                --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(original_collapse_update PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 120
        PASS_REGULAR_EXPRESSION "^original_collapse_update=ok cases=2395 native_crosschecks=27 output_mutants=1 natural_gameplay=0 actors_claim=0")
    add_test(NAME original_collapse_update_contract
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_collapse_update.py --self-check)
    set_tests_properties(original_collapse_update_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^original_collapse_contract=ok source_mutants=8 initializer_mutants=8 compiled_cpp=0")

    add_test(NAME fragment_retirement_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_fragment_retirement.py
                --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(fragment_retirement_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^fragment_retirement=ok fragments=32 collapses=36 bytes=206401 original_cpu=0 natural_gameplay=0 bounds=68 bound_bytes=55584")

    add_test(NAME fragment_bank_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_fragment_bank.py
                --exe $<TARGET_FILE:lezac_gameplay_api_test>)
    set_tests_properties(fragment_bank_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 120
        PASS_REGULAR_EXPRESSION "^fragment_bank=ok direct=203 flame=199 bytes=15017488 original_cpu=0 natural_gameplay=0")

    add_test(NAME fracture_motion_scratch COMMAND lezac_gameplay_api_test --fracture-motion)
    set_tests_properties(fracture_motion_scratch PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^fracture_motion=ok cases=6 natural_gameplay=0")

    add_test(NAME original_debris_update
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_debris_dispatch.py
                --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(original_debris_update PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 120
        PASS_REGULAR_EXPRESSION "^original_debris_update=ok cases=1061 native_crosschecks=18 output_mutants=1 natural_gameplay=0 sound_claim=0")
    add_test(NAME original_debris_update_contract
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_debris_dispatch.py --self-check)
    set_tests_properties(original_debris_update_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^original_debris_contract=ok source_mutants=6 compiled_cpp=0")

    add_test(NAME original_debris_wrap
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_debris_wrap.py
                --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(original_debris_wrap PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 120
        PASS_REGULAR_EXPRESSION "^original_debris_wrap=ok cases=276 native_crosschecks=18 rollover_counterexamples=108 output_mutants=1 natural_gameplay=0")
    add_test(NAME original_debris_wrap_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_original_debris_wrap.py)
    set_tests_properties(original_debris_wrap_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 60)

    add_test(NAME original_debris_phase
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_original_debris_phase.py
                --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(original_debris_phase PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 150
        PASS_REGULAR_EXPRESSION "^original_debris_phase=ok cases=360 phase_counterexamples=127 compiled_cpp=1 natural_gameplay=0 continuous_original_frame=0")
    add_test(NAME original_debris_phase_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_original_debris_phase.py)
    set_tests_properties(original_debris_phase_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 60)

    add_test(NAME collapse_seed_geometry_original
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_seed_geometry.py
                --exe $<TARGET_FILE:lezac_collapse_seed_geometry_test>
                --four-neighbor-exe $<TARGET_FILE:lezac_collapse_seed_four_neighbor_mutant>
                --eight-neighbor-exe $<TARGET_FILE:lezac_collapse_seed_eight_neighbor_mutant>)
    set_tests_properties(collapse_seed_geometry_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^collapse_seed_geometry=ok cases=1124 compiled_flood_mutants=2 output_mutants=1 natural_gameplay=0 full_seeder_claim=0")
    add_test(NAME collapse_seed_geometry_contract
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_seed_geometry.py --self-check)
    set_tests_properties(collapse_seed_geometry_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^collapse_seed_contract=ok source_mutants=6 compiled_cpp=0 natural_gameplay=0")

    add_test(NAME collapse_contacts_original
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_contacts_original.py
                --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(collapse_contacts_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^collapse_contacts_original=ok cases=9184 groups=14 capacity_failures=1248 partial_allocation_failures=672 output_mutants=4 natural_gameplay=0 whole_game_parity=0")
    add_test(NAME collapse_contacts_contract
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_contacts_original.py --self-check)
    set_tests_properties(collapse_contacts_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^collapse_contacts_contract=ok source_mutants=37 compiled_cpp=0 natural_gameplay=0")
    add_test(NAME collapse_seed_history_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_seed_history.py)
    add_test(NAME collapse_seed_history_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_seed_history.py --self-check)
    add_test(NAME collapse_seed_history_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_seed_history.py
                --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-seed-history-app)
    set_tests_properties(collapse_seed_history_fixture collapse_seed_history_checker collapse_seed_history_original
        PROPERTIES ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(collapse_seed_history_original PROPERTIES TIMEOUT 90)
    add_test(NAME collapse_lane_history_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_lane_history.py)
    add_test(NAME collapse_lane_history_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_lane_history.py --self-check)
    add_test(NAME collapse_lane_history_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_lane_history.py
                --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-lane-history-app)
    set_tests_properties(collapse_lane_history_fixture collapse_lane_history_checker collapse_lane_history_original
        PROPERTIES ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(collapse_lane_history_original PROPERTIES TIMEOUT 120)
    add_test(NAME collapse_support_history_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_lane_history.py --profile support)
    add_test(NAME collapse_support_history_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_lane_history.py --profile support --self-check)
    add_test(NAME collapse_support_history_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_lane_history.py
                --profile support --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-support-history-app)
    set_tests_properties(collapse_support_history_fixture collapse_support_history_checker collapse_support_history_original
        PROPERTIES ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(collapse_support_history_original PROPERTIES TIMEOUT 120)
    add_test(NAME collapse_continuity_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_continuity.py)
    add_test(NAME collapse_continuity_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_continuity.py --self-check)
    add_test(NAME collapse_continuity_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_continuity.py
                --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-continuity-app)
    set_tests_properties(collapse_continuity_fixture collapse_continuity_checker collapse_continuity_original
        PROPERTIES ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(collapse_continuity_original PROPERTIES TIMEOUT 240)
    add_test(NAME collapse_continuous_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_continuous.py)
    add_test(NAME collapse_continuous_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_continuous.py --self-check)
    add_test(NAME collapse_continuous_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_continuous.py
                --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-continuous-app)
    set_tests_properties(collapse_continuous_fixture collapse_continuous_checker collapse_continuous_original
        PROPERTIES ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(collapse_continuous_original PROPERTIES TIMEOUT 240)
    foreach(mode continuity continuous)
        add_test(NAME collapse_contact_${mode}_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_${mode}.py
                    --profile contact-continuity)
        add_test(NAME collapse_contact_${mode}_checker
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_${mode}.py
                    --profile contact-continuity --self-check)
        add_test(NAME collapse_contact_${mode}_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_${mode}.py
                    --profile contact-continuity --exe $<TARGET_FILE:lezac_cpp>
                    --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-contact-${mode}-app)
        set_tests_properties(collapse_contact_${mode}_fixture collapse_contact_${mode}_checker collapse_contact_${mode}_original
            PROPERTIES ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
        set_tests_properties(collapse_contact_${mode}_original PROPERTIES TIMEOUT 240)
    endforeach()
    add_test(NAME physics_dispatch_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_physics_dispatch.py)
    add_test(NAME physics_dispatch_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_physics_dispatch.py --self-check)
    add_test(NAME physics_dispatch_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_physics_dispatch.py
                --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/physics-dispatch-app)
    set_tests_properties(physics_dispatch_fixture physics_dispatch_checker physics_dispatch_original
        PROPERTIES ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(physics_dispatch_original PROPERTIES TIMEOUT 240)
    add_test(NAME collapse_support_transport_contract
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_support_transport.py
                --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-support-transport)
    set_tests_properties(collapse_support_transport_contract PROPERTIES TIMEOUT 60
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    add_test(NAME collapse_history_ctest_contract
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_history_ctest.py
                --ctest-dir ${CMAKE_CURRENT_BINARY_DIR} --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-history-ctest)
    set_tests_properties(collapse_history_ctest_contract PROPERTIES TIMEOUT 60
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    add_test(NAME collapse_history_repetition_contract
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_history_repetition.py
                --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-history-repetition)
    set_tests_properties(collapse_history_repetition_contract PROPERTIES TIMEOUT 60
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    add_test(NAME recovery_python_compatibility
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_recovery_python315.py)
    set_tests_properties(recovery_python_compatibility PROPERTIES TIMEOUT 120
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "recovery_python_compat=ok tests=6 schema_controls=5 compression_runs=2 retained_limit_bytes=8388608 production_app=0")
    add_test(NAME collapse_contacts_failure_retention
        COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_contact_failure_retention.py)
    set_tests_properties(collapse_contacts_failure_retention PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 30
        PASS_REGULAR_EXPRESSION "^collapse_contact_failure_retention=ok probe_modes=10 comparison_cases=12 mocked_probe=1 original_game_claim=0")

    add_test(NAME actor_contact_level2_evidence
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-actor-contact-level2-evidence
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/actor_contact_original_level2.txt)
    set_tests_properties(actor_contact_level2_evidence PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^actor_contact_level2_evidence=ok level=2 kind=1 behavior=3 walker_a_ticks=666 walker_b_ticks=566 hotspot=6 gravity_step=64 ladder_len=11 walk_speed=208 reflect=208,-104,-208 clamp_exercised=0 visual_claim=0")

    add_test(NAME walker_gravity_word_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-walker-gravity-word-evidence
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/walker_gravity_word_original.bin)
    set_tests_properties(walker_gravity_word_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^walker_gravity_word=ok cases=32 production_updates=32 word_wrap=2 landing=10 terminal=2047 seeded_original=1 natural_route_claim=0 visual_claim=0")

    add_test(NAME walker_gravity_word_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_walker_gravity_word_fixture.py)
    set_tests_properties(walker_gravity_word_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^walker_gravity_fixture=ok cases=32 bytes=486 word_wrap=2 landing=10 original_window=0x716e..0x71a4")

    add_test(NAME walker_gravity_word_fixture_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_walker_gravity_word_fixture.py --self-test)
    set_tests_properties(walker_gravity_word_fixture_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^walker_gravity_fixture_selftest=ok cases=32 byte_mutations=486 truncated=1 trailing=1 original_mutation=1")

    add_test(NAME walker_gravity_word_replay_guard
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_walker_gravity_word_fixture.py
                --replay-exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(walker_gravity_word_replay_guard PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^walker_gravity_replay_guard=ok positive=1 rejected=18 audio=dummy")

    add_test(NAME walker_gravity_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_walker_gravity.py --self-check)
    set_tests_properties(walker_gravity_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^walker_gravity_self_check=ok cases=32 hook_free_stack_preserved=1 live=0")

    add_test(NAME timed_gravity_word_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-timed-gravity-word-evidence
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/timed_gravity_word_original.bin)
    set_tests_properties(timed_gravity_word_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^timed_gravity_word=ok cases=64 helper_updates=64 caller_updates=64 kinds=12,13 word_wrap=4 landing=20 seeded_original=1 natural_route_claim=0 visual_claim=0")

    add_test(NAME timed_gravity_word_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_timed_gravity_word_fixture.py)
    set_tests_properties(timed_gravity_word_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^timed_gravity_fixture=ok cases=64 bytes=866 kinds=12,13 word_wrap=4 landing=20 original_window=0x701c..0x704e")

    add_test(NAME timed_gravity_word_fixture_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_timed_gravity_word_fixture.py --self-test)
    set_tests_properties(timed_gravity_word_fixture_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^timed_gravity_fixture_selftest=ok cases=64 byte_mutations=866 truncated=1 trailing=1 original_mutation=1")

    add_test(NAME timed_gravity_word_replay_guard
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_timed_gravity_word_fixture.py
                --replay-exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(timed_gravity_word_replay_guard PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^timed_gravity_replay_guard=ok positive=1 rejected=18 audio=dummy")

    add_test(NAME timed_gravity_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_timed_gravity.py --self-check)
    set_tests_properties(timed_gravity_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^timed_gravity_self_check=ok cases=64 kinds=12,13 hook_free_stack_preserved=1 live=0")

    add_test(NAME dying_player_gravity_word_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-dying-player-gravity-word-evidence
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/dying_player_gravity_word_original.bin)
    set_tests_properties(dying_player_gravity_word_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^dying_player_gravity_word=ok cases=64 helper_updates=64 caller_updates=64 players=1,2 kind=0 word_wrap=4 landing=20 seeded_original=1 natural_route_claim=0 visual_claim=0")

    add_test(NAME dying_player_gravity_word_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_dying_player_gravity_word_fixture.py)
    set_tests_properties(dying_player_gravity_word_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^dying_player_gravity_fixture=ok cases=64 bytes=866 players=1,2 kind=0 word_wrap=4 landing=20 original_window=0x701c..0x704e")

    add_test(NAME dying_player_gravity_word_fixture_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_dying_player_gravity_word_fixture.py --self-test)
    set_tests_properties(dying_player_gravity_word_fixture_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^dying_player_gravity_fixture_selftest=ok cases=64 byte_mutations=866 truncated=1 trailing=1 original_mutation=1")

    add_test(NAME dying_player_gravity_word_replay_guard
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_dying_player_gravity_word_fixture.py
                --replay-exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(dying_player_gravity_word_replay_guard PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^dying_player_gravity_replay_guard=ok positive=1 rejected=18 audio=dummy")

    add_test(NAME dying_player_gravity_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_dying_player_gravity.py --self-check)
    set_tests_properties(dying_player_gravity_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^dying_player_gravity_self_check=ok cases=64 players=1,2 kind=0 hook_free_stack_preserved=1 live=0")

    add_test(NAME active_player_gravity_word_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-active-player-gravity-word-evidence
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/active_player_gravity_word_original.bin)
    set_tests_properties(active_player_gravity_word_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^active_player_gravity_word=ok cases=32 helper_updates=32 caller_updates=32 players=1,2 kind=0 word_wrap=4 airborne_only=1 landing_claim=0 natural_route_claim=0 visual_claim=0")

    add_test(NAME active_player_gravity_word_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_active_player_gravity_word_fixture.py)
    set_tests_properties(active_player_gravity_word_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^active_player_gravity_fixture=ok cases=32 bytes=448 players=1,2 kind=0 word_wrap=4 airborne_only=1 landing_claim=0 original_window=0x6743..0x6753")

    add_test(NAME active_player_gravity_word_fixture_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_active_player_gravity_word_fixture.py --self-test)
    set_tests_properties(active_player_gravity_word_fixture_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^active_player_gravity_fixture_selftest=ok cases=32 byte_mutations=448 truncated=1 trailing=1 original_mutation=1")

    add_test(NAME active_player_gravity_word_replay_guard
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_active_player_gravity_word_fixture.py
                --replay-exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(active_player_gravity_word_replay_guard PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^active_player_gravity_replay_guard=ok positive=1 rejected=18 audio=dummy")

    add_test(NAME active_player_gravity_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_active_player_gravity.py --self-check)
    set_tests_properties(active_player_gravity_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^active_player_gravity_self_check=ok cases=32 players=1,2 kind=0 hook_free_stack_preserved=1 live=0")

    add_test(NAME flyer_contact_motion_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-flyer-contact-motion-evidence
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/flyer_contact_motion_original.bin)
    set_tests_properties(flyer_contact_motion_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^flyer_contact_motion=ok cases=176 production_updates=176 kinds=1..8 signed_neg_boundaries=8 far_steering=16 near_steering=16 position_velocity_fraction_rng=1 seeded_original=1 natural_route_claim=0 visual_claim=0")

    add_test(NAME flyer_contact_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_flyer_contact_fixture.py)
    set_tests_properties(flyer_contact_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^flyer_contact_fixture=ok cases=176 bytes=6400 kinds=1..8 signed_neg_boundaries=8 original_window=0x7062..0x741e")

    add_test(NAME flyer_contact_fixture_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_flyer_contact_fixture.py --self-test)
    set_tests_properties(flyer_contact_fixture_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^flyer_contact_fixture_selftest=ok byte_mutations=6400 truncated=1 trailing=1 original_mutation=1")

    add_test(NAME flyer_contact_replay_guard
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_flyer_contact_fixture.py
                --replay-exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(flyer_contact_replay_guard PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^flyer_contact_replay_guard=ok positive=1 rejected=18 audio=dummy")

    add_test(NAME flyer_contact_retained_archive
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_flyer_contact_fixture.py --archive)
    set_tests_properties(flyer_contact_retained_archive PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^flyer_contact_retained_archive=ok captures=2 cases_each=176 members=24 byte_verified=1 negative_diagnostic_preserved=1")

    add_test(NAME flyer_contact_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_flyer_contacts.py --self-check)
    set_tests_properties(flyer_contact_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^flyer_contacts_self_check=ok cases=176 kinds=1..8 live=0")

    add_test(NAME actor_player_contact_signed_word
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-actor-player-contact-signed-word)
    set_tests_properties(actor_player_contact_signed_word PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^actor_player_contact_signed_word=ok axis_cases=524288 corner_cases=225 origins=4 threshold=10 min_word_passes=1 native_runtime_claim=0 natural_route_claim=0 visual_claim=0")

    add_test(NAME actor_player_contact_opcodes
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_player_contact_opcodes.py)
    set_tests_properties(actor_player_contact_opcodes PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^actor_player_contact_opcodes=ok players=2 axes=4 threshold=10 accepted_words=20 min_word_passes=1 native_runtime_claim=0")

    add_test(NAME actor_player_contact_opcode_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_player_contact_opcodes.py --self-test)
    set_tests_properties(actor_player_contact_opcode_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^actor_player_contact_opcode_selftest=ok byte_mutations=122 original_mutation=1 native_runtime_claim=0")

    add_test(NAME reward_pickup_phase_opcodes
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_reward_pickup_phase_opcodes.py)
    set_tests_properties(reward_pickup_phase_opcodes PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^reward_pickup_opcodes=ok windows=13 players=2 conversion_range=3 normal_ranges=10,4 super_ranges=13,5,2 marker_sprites=88,86,87,88,89,86,90 deferred_player_grant=1 native_runtime_claim=0")

    add_test(NAME reward_pickup_phase_opcode_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_reward_pickup_phase_opcodes.py --self-test)
    set_tests_properties(reward_pickup_phase_opcode_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^reward_pickup_opcode_selftest=ok byte_mutations=198 native_runtime_claim=0")

    add_test(NAME monster_coordinate_writeback_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-coordinate-writeback
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_coordinate_writeback_original.bin)
    set_tests_properties(monster_coordinate_writeback_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^monster_coordinate_writeback=ok cases=256 production_updates=256 kinds=1..8 profiles=2 outside_level=112 position_velocity_fraction_rng_hp_animation=1 seeded_original=1 natural_route_claim=0 visual_claim=0")

    add_test(NAME monster_writeback_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_writeback_fixture.py)
    set_tests_properties(monster_writeback_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^monster_writeback_fixture=ok cases=256 bytes=8256 kinds=1..8 outside=112 original_exit=0x777f")

    add_test(NAME monster_writeback_fixture_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_writeback_fixture.py --self-test)
    set_tests_properties(monster_writeback_fixture_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^monster_writeback_fixture_selftest=ok byte_mutations=8256 truncated=1 trailing=1 original_mutation=1")

    add_test(NAME monster_writeback_replay_guard
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_writeback_fixture.py
                --replay-exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(monster_writeback_replay_guard PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^monster_writeback_replay_guard=ok positive=1 rejected=18 audio=dummy")

    add_test(NAME monster_writeback_retained_archive
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_writeback_fixture.py --archive)
    set_tests_properties(monster_writeback_retained_archive PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^monster_writeback_retained_archive=ok captures=2 cases_each=256 members=27 byte_verified=1 negative_diagnostic_preserved=1")

    add_test(NAME monster_writeback_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_monster_writeback.py --self-check)
    set_tests_properties(monster_writeback_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "monster_writeback_self_check=ok cases=256 kinds=1..8 profiles=2 live=0")

    add_test(NAME monster_coordinate_word_wrap_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-coordinate-word-wrap
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_coordinate_word_wrap_original.bin)
    set_tests_properties(monster_coordinate_word_wrap_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^monster_coordinate_word_wrap=ok cases=768 production_updates=768 kinds=1..8 profiles=6 outside_level=768 positive_wrap=120 negative_wrap=120 position_velocity_fraction_rng_hp_animation=1 seeded_original=1 natural_route_claim=0 visual_claim=0")

    add_test(NAME monster_word_wrap_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_word_wrap_fixture.py)
    set_tests_properties(monster_word_wrap_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^monster_word_wrap_fixture=ok cases=768 bytes=24640 kinds=1..8 profiles=6 positive_wrap=120 negative_wrap=120 original_exit=0x777f")

    add_test(NAME monster_word_wrap_fixture_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_word_wrap_fixture.py --self-test)
    set_tests_properties(monster_word_wrap_fixture_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^monster_word_wrap_fixture_selftest=ok byte_mutations=24640 truncated=1 trailing=1 original_mutation=1")

    add_test(NAME monster_word_wrap_replay_guard
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_word_wrap_fixture.py
                --replay-exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(monster_word_wrap_replay_guard PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^monster_word_wrap_replay_guard=ok positive=1 rejected=18 audio=dummy")

    add_test(NAME monster_word_wrap_retained_archive
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_word_wrap_fixture.py --archive)
    set_tests_properties(monster_word_wrap_retained_archive PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^monster_word_wrap_retained_archive=ok captures=2 cases_each=768 members=29 byte_verified=1 negative_diagnostic_preserved=1")

    add_test(NAME monster_word_wrap_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_monster_word_wrap.py --self-check)
    set_tests_properties(monster_word_wrap_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "monster_word_wrap_self_check=ok cases=768 kinds=1..8 profiles=6 live=0")

    add_test(NAME monster_tile_damage_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-tile-damage
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_tile_damage_original.bin)
    set_tests_properties(monster_tile_damage_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^monster_tile_damage=ok cases=1312 production_updates=1312 kinds=1..8 impact=552 fatal=96 post_motion_only=96 health_byte=36 position_velocity_fraction_rng_health_animation_descriptor=1 seeded_original=1 natural_route_claim=0 visual_claim=0 tile_sound_request=0 latch_profiles=3 scratch_aliases=3 request_attempts=0 wrapped_updates=14 wrapped_pickups=2 wrapped_edge_cases=8192")

    add_test(NAME monster_tile_damage_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_tile_damage_fixture.py)
    set_tests_properties(monster_tile_damage_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^monster_tile_damage_fixture=ok cases=1312 bytes=105024 kinds=1..8 glyphs=8 fatal=96 post_motion_only=96 original_exit=0x777f")

    add_test(NAME monster_tile_damage_fixture_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_tile_damage_fixture.py --self-test)
    set_tests_properties(monster_tile_damage_fixture_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^monster_tile_damage_fixture_selftest=ok byte_mutations=105024 truncated=1 trailing=1 original_mutation=1")

    add_test(NAME monster_tile_damage_replay_guard
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_tile_damage_fixture.py
                --replay-exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(monster_tile_damage_replay_guard PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^monster_tile_damage_replay_guard=ok positive=1 rejected=18 audio=dummy")

    add_test(NAME monster_tile_damage_retained_archive
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_tile_damage_fixture.py --archive)
    set_tests_properties(monster_tile_damage_retained_archive PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^monster_tile_damage_retained_archive=ok captures=2 cases_each=1312 members=33 byte_verified=1 negative_preserved=1")

    add_test(NAME monster_tile_damage_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_monster_tile_damage.py --self-check)
    set_tests_properties(monster_tile_damage_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "monster_tile_damage_self_check=ok cases=1312 kinds=1..8 glyphs=8 footprint_masks=16 profiles=4 live=0")

    add_executable(spawner_storage_test tests/spawner_storage_test.cpp)
    target_link_libraries(spawner_storage_test PRIVATE lezac_resources)
    add_test(NAME spawner_storage COMMAND spawner_storage_test)
    set_tests_properties(spawner_storage PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^spawner_storage=ok roundtrips=7680 releases=2304 ticks=24576 invalid_sources=10")

    add_executable(monster_object_consume_test tests/monster_object_consume_test.cpp)
    target_include_directories(monster_object_consume_test PRIVATE src)
    add_test(NAME monster_object_consume_original COMMAND monster_object_consume_test
        ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_object_consume_original.bin)
    set_tests_properties(monster_object_consume_original PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^monster_object_consume_original=ok cases=6400 glyphs=256 word_boundaries=5 above_boundaries=5 cursor_wrap=1")

    add_test(NAME monster_object_branch_original COMMAND lezac_cpp --debug-monster-object-branch-original
        ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_object_branch_original.bin)
    set_tests_properties(monster_object_branch_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^monster_object_branch_original=ok cases=1024 compared_bytes=18432 production_app=1 first_seeder_gate=0 sound_requests_checked=1 seeded=1 natural_route=0 whole_game_claim=0")

    add_executable(lezac_falling_fragment_seed_test tests/gameplay/falling_fragment_seed_test.cpp)
    target_include_directories(lezac_falling_fragment_seed_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME falling_fragment_seed COMMAND lezac_falling_fragment_seed_test)
    set_tests_properties(falling_fragment_seed PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^falling_fragment_seed=ok queues=2 cases=48 retained_candidate=1 capacity_boundary=1 flagged_rejection=1")

    add_executable(lezac_falling_fragment_physical_test tests/gameplay/falling_fragment_physical_test.cpp)
    target_include_directories(lezac_falling_fragment_physical_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME falling_fragment_physical COMMAND lezac_falling_fragment_physical_test)
    set_tests_properties(falling_fragment_physical PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy")
    add_test(NAME wrapped_debris_capture_adapter COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_wrapped_debris.py --self-check)
    set_tests_properties(wrapped_debris_capture_adapter PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")

    add_test(NAME wrapped_debris_fixture COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_wrapped_debris.py)
    add_test(NAME wrapped_debris_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_wrapped_debris.py --self-check)
    add_test(NAME wrapped_debris_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_wrapped_debris.py --exe $<TARGET_FILE:lezac_cpp>
        --out ${CMAKE_CURRENT_BINARY_DIR}/wrapped-debris-app)
    set_tests_properties(wrapped_debris_fixture wrapped_debris_checker wrapped_debris_original PROPERTIES
        TIMEOUT 180 ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(wrapped_debris_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^wrapped_debris_original=ok scenes=2 compared_bytes=315592 masks=0 production_app=1 natural_route=0 whole_game_claim=0")

    add_executable(lezac_collapse_removal_test tests/gameplay/collapse_removal_test.cpp)
    target_include_directories(lezac_collapse_removal_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME collapse_removal_unit COMMAND lezac_collapse_removal_test)
    add_test(NAME collapse_removal_fixture COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_removal.py)
    add_test(NAME collapse_removal_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_removal.py --self-check)
    add_test(NAME collapse_removal_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_removal.py --exe $<TARGET_FILE:lezac_cpp>
        --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-removal-app)
    set_tests_properties(collapse_removal_unit collapse_removal_fixture collapse_removal_checker collapse_removal_original
        PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1" TIMEOUT 180)
    set_tests_properties(collapse_removal_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "^collapse_removal_unit=ok signed_endpoints=1 mixed_units=1 actor_wrap=1 fixed_columns=1 unclamped_cycle=1")
    set_tests_properties(collapse_removal_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^collapse_removal_original=ok scenes=7 compared_bytes=1104572 masks=0 production_app=1 natural_route=0 whole_game_claim=0")

    add_executable(lezac_physical_collapse_seed_test tests/gameplay/physical_collapse_seed_test.cpp)
    target_include_directories(lezac_physical_collapse_seed_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME collapse_physical_seed_unit COMMAND lezac_physical_collapse_seed_test)
    add_test(NAME collapse_physical_seed_fixture COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_outside_map_seeding.py)
    add_test(NAME collapse_physical_seed_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_outside_map_seeding.py --self-check)
    add_test(NAME collapse_physical_seed_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_outside_map_seeding.py --exe $<TARGET_FILE:lezac_cpp>
        --out ${CMAKE_CURRENT_BINARY_DIR}/physical-seed-app)
    set_tests_properties(collapse_physical_seed_unit collapse_physical_seed_fixture collapse_physical_seed_checker
        collapse_physical_seed_original PROPERTIES TIMEOUT 180
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(collapse_physical_seed_unit PROPERTIES
        TIMEOUT 10
        PASS_REGULAR_EXPRESSION "^physical_collapse_seed=ok layouts=2 wrapped=1 crossing=1 logical_adapter=1")
    set_tests_properties(collapse_physical_seed_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^collapse_physical_seed_original=ok scenes=12 compared_bytes=1893552 masks=0 production_app=1 natural_route=0 whole_game_claim=0")

    add_executable(lezac_collapse_rectangle_test tests/gameplay/collapse_rectangle_test.cpp)
    target_include_directories(lezac_collapse_rectangle_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME collapse_rectangle_unit COMMAND lezac_collapse_rectangle_test)
    add_test(NAME collapse_map_fixture COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_map.py)
    add_test(NAME collapse_map_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_map.py --self-check)
    add_test(NAME collapse_map_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_map.py --exe $<TARGET_FILE:lezac_cpp>
        --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-map-app)
    set_tests_properties(collapse_rectangle_unit collapse_map_fixture collapse_map_checker collapse_map_original
        PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1" TIMEOUT 180)
    set_tests_properties(collapse_rectangle_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "^collapse_rectangle_unit=ok fixed_dimensions=1 directional_order=1 word_cursor_wrap=1 zero_count_loop=1")
    set_tests_properties(collapse_map_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^collapse_map_original=ok scenes=19 boundaries=34 compared_bytes=5365064 masks=0 production_app=1 natural_route=0 whole_game_claim=0")

    add_executable(lezac_map_allocation_state_test tests/gameplay/map_allocation_state_test.cpp)
    target_include_directories(lezac_map_allocation_state_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME map_allocation_state_unit COMMAND lezac_map_allocation_state_test)
    add_test(NAME startup_map_fixture COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_startup_map_memory.py)
    add_test(NAME startup_map_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_startup_map_memory.py --self-check)
    add_test(NAME startup_map_rerun COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tests/test_startup_map_rerun.py)
    add_test(NAME startup_map_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_startup_map_memory.py --exe $<TARGET_FILE:lezac_cpp>
        --out ${CMAKE_CURRENT_BINARY_DIR}/startup_map_original_out)
    set_tests_properties(map_allocation_state_unit startup_map_fixture startup_map_checker startup_map_rerun startup_map_original
        PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1" TIMEOUT 180)
    set_tests_properties(startup_map_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^startup_map_original=ok original_samples=3 cpp_boundaries=6 compared_bytes=786432 masks=0 production_app=1 whole_game_claim=0")

    add_test(NAME abort_map_fixture COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_abort_map_memory.py)
    add_test(NAME abort_map_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_abort_map_memory.py --self-check)
    add_test(NAME abort_map_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_abort_map_memory.py --exe $<TARGET_FILE:lezac_cpp>
        --out ${CMAKE_CURRENT_BINARY_DIR}/abort_map_original_out)
    set_tests_properties(abort_map_fixture abort_map_checker abort_map_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1" TIMEOUT 180)
    set_tests_properties(abort_map_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^abort_map_original=ok original_images=11 cpp_boundaries=10 compared_bytes=1310720 masks=0 production_app=1 whole_game_claim=0")

    add_executable(lezac_level_rle_tail_test tests/resources/level_rle_tail_test.cpp)
    target_link_libraries(lezac_level_rle_tail_test PRIVATE lezac_rendering)
    add_test(NAME level_rle_tail_unit COMMAND lezac_level_rle_tail_test)
    add_test(NAME level_rle_tail_fixture COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_level_rle_tail.py)
    add_test(NAME level_rle_tail_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_level_rle_tail.py --self-check)
    add_test(NAME level_rle_tail_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_level_rle_tail.py --exe $<TARGET_FILE:lezac_level_rle_tail_test>
        --out ${CMAKE_CURRENT_BINARY_DIR}/level-rle-tail-app)
    add_test(NAME level_rle_tail_retention COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tests/test_level_rle_tail_retention.py)
    set_tests_properties(level_rle_tail_unit level_rle_tail_fixture level_rle_tail_checker
        level_rle_tail_original level_rle_tail_retention PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1" TIMEOUT 60)
    set_tests_properties(level_rle_tail_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "^level_rle_tail_unit=ok inclusive_runs=1 exact_tail=1 alias_order=1 retained_heap=1")
    set_tests_properties(level_rle_tail_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^level_rle_tail_original=ok cases=22.* masks=0 natural_gameplay=0 whole_game_claim=0")

    add_executable(lezac_map_plane_memory_test tests/gameplay/map_plane_memory_test.cpp)
    target_include_directories(lezac_map_plane_memory_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME map_plane_memory_unit COMMAND lezac_map_plane_memory_test)
    add_test(NAME map_plane_memory_fixture COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_map_plane_memory.py)
    add_test(NAME map_plane_memory_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_map_plane_memory.py --self-check)
    add_test(NAME map_plane_memory_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_map_plane_memory.py --exe $<TARGET_FILE:lezac_map_plane_memory_test>)
    set_tests_properties(map_plane_memory_unit map_plane_memory_fixture map_plane_memory_checker
        map_plane_memory_original PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 60)
    set_tests_properties(map_plane_memory_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "^map_plane_memory_unit=ok object_wrap=1 word_wrap=1 live_alias=1 retained_heap=1 fixture_isolation=1")
    set_tests_properties(map_plane_memory_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^map_plane_memory_original=ok scenes=12 events=168 compared_bytes=1573100 masks=0 production_accessor=1 production_app=0 natural_route=0 whole_game_claim=0")

    add_executable(lezac_collapse_magnitude_wrap_test tests/gameplay/collapse_magnitude_wrap_test.cpp)
    target_include_directories(lezac_collapse_magnitude_wrap_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME collapse_magnitude_wrap_unit COMMAND lezac_collapse_magnitude_wrap_test)
    set_tests_properties(collapse_magnitude_wrap_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "^collapse_magnitude_wrap_unit=ok cases=16842752 word_wrap=1 signed_abs=1 unsigned_threshold=1")
    add_test(NAME collapse_magnitude_wrap_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_magnitude_wrap.py)
    set_tests_properties(collapse_magnitude_wrap_fixture PROPERTIES
        PASS_REGULAR_EXPRESSION "\"cases\":17.*\"status\":\"fixture_verified\"")
    add_test(NAME collapse_magnitude_wrap_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_collapse_magnitude_wrap.py)
    set_tests_properties(collapse_magnitude_wrap_checker PROPERTIES PASS_REGULAR_EXPRESSION "OK")
    add_test(NAME fracture_credit_wrap_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_fracture_credit_wrap.py
                --exe $<TARGET_FILE:lezac_cpp>)
    add_test(NAME collapse_magnitude_wrap_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_magnitude_wrap.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-magnitude-wrap-app)
    set_tests_properties(collapse_magnitude_wrap_original PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 120
        PASS_REGULAR_EXPRESSION "\"cases\":17.*\"status\":\"match\"")
    add_executable(lezac_damage_lane_bytes_test tests/gameplay/damage_lane_bytes_test.cpp)
    target_include_directories(lezac_damage_lane_bytes_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME damage_lane_bytes_unit COMMAND lezac_damage_lane_bytes_test)
    add_test(NAME damage_lane_bytes_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_damage_lane_bytes_checker.py -v)
    add_test(NAME damage_lane_bytes_fixture COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_damage_lane_bytes.py)
    add_test(NAME damage_lane_bytes_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_damage_lane_bytes.py --exe $<TARGET_FILE:lezac_damage_lane_bytes_test>
        --out ${CMAKE_CURRENT_BINARY_DIR}/damage-lane-bytes-app)
    set_tests_properties(damage_lane_bytes_unit damage_lane_bytes_checker damage_lane_bytes_fixture
        damage_lane_bytes_original PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(damage_lane_bytes_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "^damage_lane_bytes_unit=ok wrap=1 seeder_branches=6 stale_seed_phase=1 division_by_zero=1")
    set_tests_properties(damage_lane_bytes_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^damage_lane_bytes_original=ok cases=176 compared_bytes=11534336 masks=0 production_app=0 seeded=0 whole_game_claim=0")

    add_executable(lezac_retained_record_queue_test tests/gameplay/retained_record_queue_test.cpp)
    add_executable(lezac_damage_lane_memory_test tests/gameplay/damage_lane_memory_test.cpp)
    add_test(NAME damage_lane_history_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_damage_lane_history_checker.py -v)
    add_test(NAME damage_lane_history_fixture COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_damage_lane_history.py)
    add_test(NAME damage_lane_history_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_damage_lane_history.py --exe $<TARGET_FILE:lezac_cpp>
        --out ${CMAKE_CURRENT_BINARY_DIR}/damage-lane-history-app)
    set_tests_properties(damage_lane_history_checker damage_lane_history_fixture damage_lane_history_original PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(damage_lane_history_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^damage_lane_history_original=ok cases=112 compared_bytes=2993088 production_app=1 masks=0 prior_phase=1 low_data=2 seeded=1 natural_route=0 whole_game_claim=0")
    target_include_directories(lezac_damage_lane_memory_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME damage_lane_memory_unit COMMAND lezac_damage_lane_memory_test)
    add_test(NAME damage_lane_memory_initial_data COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/generate_initial_damage_data.py)
    add_test(NAME damage_lane_memory_initial_data_checker COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_initial_damage_data.py -v)
    add_test(NAME damage_lane_memory_original COMMAND ${Python3_EXECUTABLE} -S -B
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_damage_lane_bytes.py --exe $<TARGET_FILE:lezac_damage_lane_memory_test>
        --out ${CMAKE_CURRENT_BINARY_DIR}/damage-lane-memory-app)
    set_tests_properties(damage_lane_memory_unit damage_lane_memory_initial_data damage_lane_memory_initial_data_checker damage_lane_memory_original PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    set_tests_properties(damage_lane_memory_unit PROPERTIES
        PASS_REGULAR_EXPRESSION "^damage_lane_memory_unit=ok typed_banks=3 shared_cursor=1 low_data_history=1 caller_alias=1 stack_value=1")
    set_tests_properties(damage_lane_memory_original PROPERTIES
        PASS_REGULAR_EXPRESSION "^damage_lane_bytes_original=ok cases=176 compared_bytes=11534336 masks=0 production_app=0 seeded=0 whole_game_claim=0")
    target_include_directories(lezac_retained_record_queue_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    add_test(NAME retained_record_queue COMMAND lezac_retained_record_queue_test)
    set_tests_properties(retained_record_queue PROPERTIES
        ENVIRONMENT "SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^retained_record_queue=ok live_order=1 stale_tail=1 clear_retains=1 dormant_excluded=1")

    add_test(NAME multicell_seeder_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_multicell_seeder_checker.py -v)
    set_tests_properties(multicell_seeder_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")

    add_test(NAME collapse_retirement_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_collapse_retirement_checker.py -v)
    set_tests_properties(collapse_retirement_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    add_test(NAME collapse_retirement_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_retirement.py)
    set_tests_properties(collapse_retirement_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^collapse_retirement_fixture=ok cases=176 state_bytes=6027 retained_records=5")
    add_test(NAME collapse_retirement_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_retirement.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-retirement-app)
    set_tests_properties(collapse_retirement_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^collapse_retirement_original=ok cases=176 compared_bytes=1060752 production_app=1 masks=0 retained_records=5 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME fracture_retirement_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_fracture_retirement_checker.py -v)
    set_tests_properties(fracture_retirement_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    add_test(NAME fracture_retirement_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_fracture_retirement.py)
    set_tests_properties(fracture_retirement_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^fracture_retirement_fixture=ok cases=288 state_bytes=7664 complete_physical_banks=1")
    add_test(NAME fracture_retirement_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_fracture_retirement.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/fracture-retirement-app)
    set_tests_properties(fracture_retirement_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^fracture_retirement_original=ok cases=288 compared_bytes=2207232 production_app=1 masks=0 complete_physical_banks=1 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME fracture_capacity_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_fracture_capacity_checker.py -v)
    set_tests_properties(fracture_capacity_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    add_test(NAME fracture_capacity_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_fracture_capacity.py)
    set_tests_properties(fracture_capacity_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^fracture_capacity_fixture=ok cases=96 state_bytes=26721 capacity_guards=1")
    add_test(NAME fracture_capacity_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_fracture_capacity.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/fracture-capacity-app)
    set_tests_properties(fracture_capacity_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^fracture_capacity_original=ok cases=96 compared_bytes=2565216 production_app=1 masks=0 capacity_guards=1 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME contact_staging_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_contact_staging_checker.py -v)
    set_tests_properties(contact_staging_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    add_test(NAME collapse_contact_pools_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_contact_pools.py)
    set_tests_properties(collapse_contact_pools_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^collapse_contact_pools_fixture=ok cases=96 state_bytes=26721 capacity_guards=1")
    add_test(NAME collapse_contact_pools_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_collapse_contact_pools.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/collapse-contact-pools-app)
    set_tests_properties(collapse_contact_pools_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^collapse_contact_pools_original=ok cases=96 compared_bytes=2565216 production_app=1 masks=0 capacity_guards=1 seeded=1 natural_route=0 whole_game_claim=0")
    add_test(NAME contact_staging_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_contact_staging.py)
    set_tests_properties(contact_staging_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^contact_staging_fixture=ok cases=96 state_bytes=26721 guard_bytes=11")
    add_test(NAME contact_staging_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_contact_staging.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/contact-staging-app)
    set_tests_properties(contact_staging_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^contact_staging_original=ok cases=96 compared_bytes=2565216 production_app=1 masks=0 guard_bytes=11 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME above_contact_staging_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_above_contact_staging_checker.py -v)
    set_tests_properties(above_contact_staging_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    add_test(NAME above_contact_staging_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_above_contact_staging.py)
    set_tests_properties(above_contact_staging_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^above_contact_staging_fixture=ok cases=96 state_bytes=26721 guard_bytes=11 seed_above=1")
    add_test(NAME above_contact_staging_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_above_contact_staging.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/above-contact-staging-app)
    set_tests_properties(above_contact_staging_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^above_contact_staging_original=ok cases=96 compared_bytes=2565216 production_app=1 masks=0 guard_bytes=11 seed_above=1 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME debris_contact_pools_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_debris_contact_pools_checker.py -v)
    set_tests_properties(debris_contact_pools_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    add_test(NAME debris_contact_pools_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debris_contact_pools.py)
    set_tests_properties(debris_contact_pools_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^debris_contact_pools_fixture=ok cases=96 state_bytes=26721 direct_impacts=1")
    add_test(NAME debris_contact_pools_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_debris_contact_pools.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/debris-contact-pools-app)
    set_tests_properties(debris_contact_pools_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^debris_contact_pools_original=ok cases=96 compared_bytes=2565216 production_app=1 masks=0 direct_impacts=1 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME multicell_seeder_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_multicell_seeder.py)
    set_tests_properties(multicell_seeder_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^multicell_seeder_fixture=ok cases=384 state_bytes=5972 complete_input_planes=1")
    add_test(NAME multicell_seeder_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_multicell_seeder.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/multicell-seeder-app)
    set_tests_properties(multicell_seeder_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^multicell_seeder_original=ok cases=384 compared_bytes=2293248 production_app=1 masks=0 complete_input_planes=1 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME seeder_capacity_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_seeder_capacity_checker.py -v)
    set_tests_properties(seeder_capacity_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")
    add_test(NAME seeder_capacity_fixture
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_seeder_capacity.py)
    set_tests_properties(seeder_capacity_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^seeder_capacity_fixture=ok cases=448 state_bytes=5972 inactive_salted=1")
    add_test(NAME seeder_capacity_original
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_seeder_capacity.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/seeder-capacity-app)
    set_tests_properties(seeder_capacity_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^seeder_capacity_original=ok cases=448 compared_bytes=2675456 production_app=1 masks=0 inactive_salted=1 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME monster_object_seeder_checker
        COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_monster_object_seeder_checker.py -v)
    set_tests_properties(monster_object_seeder_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")

    add_test(NAME monster_object_seeder_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_object_seeder.py)
    set_tests_properties(monster_object_seeder_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^monster_object_seeder_fixture=ok cases=896 state_bytes=5983 first_seeder_calls=256")

    add_test(NAME monster_object_seeder_original
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_monster_object_seeder.py
            --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/monster-object-seeder-app)
    set_tests_properties(monster_object_seeder_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^monster_object_seeder_original=ok cases=896 compared_bytes=5360768 production_app=1 masks=0 first_only=1 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME fatal_entry_checker
        COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_fatal_entry_checker.py)
    set_tests_properties(fatal_entry_checker PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1")

    add_test(NAME fatal_entry_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_fatal_entry_original.py)
    set_tests_properties(fatal_entry_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^fatal_entry_fixture=ok cases=1152 operations=3456 state_bytes=1864")

    add_test(NAME fatal_entry_original
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_fatal_entry_original.py
                --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/fatal-entry-app)
    set_tests_properties(fatal_entry_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^fatal_entry_original=ok operations=3456 compared_bytes=6441984 production_app=1 masks=0 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME spawner_construction_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_spawner_construction_storage.py)
    set_tests_properties(spawner_construction_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^spawner_construction_fixture=ok cases=1620 bytes=6055944")

    add_test(NAME spawner_construction_storage_original
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_spawner_construction_storage.py
                --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(spawner_construction_storage_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 180
        PASS_REGULAR_EXPRESSION "^spawner_construction_storage=ok cases=1620 successful=720 physical_storage_bytes=2551500 physical_spawner_bytes=437400 rng_and_roll_bytes=8100 sound_requests=0 legacy_adoptions=0 legacy_retirements=0 production_app=1 raw_spawner_bank=1 seeded=1 natural_route=0 whole_game_claim=0")

    add_test(NAME shipped_monster_profiles_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-shipped-monster-profiles
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/shipped_monster_profiles_original.bin)
    set_tests_properties(shipped_monster_profiles_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^shipped_monster_profiles=ok profiles=15 constructors=45 updates=2880 motion_animation_rng_descriptor=1 controlled_room=1 exogenous_player_targets=1 natural_route_claim=0 visual_claim=0")

    add_test(NAME shipped_monster_profiles_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_shipped_monster_profile_fixture.py)
    set_tests_properties(shipped_monster_profiles_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^shipped_monster_profile_fixture=ok profiles=15 constructors=45 updates=2880 bytes=659772")

    add_test(NAME shipped_monster_profiles_replay_guard
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_shipped_monster_profile_fixture.py --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(shipped_monster_profiles_replay_guard PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^shipped_monster_profile_replay_guard=ok positive=1 rejected=16 audio=dummy")

    add_test(NAME shipped_monster_profiles_archive
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_shipped_monster_profile_fixture.py --archive)
    set_tests_properties(shipped_monster_profiles_archive PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^shipped_monster_profile_archive=ok captures=2 constructors_each=45 updates_each=2880 failed_captures_preserved=2 byte_verified=1")

    add_test(NAME shipped_monster_profiles_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_shipped_monster_profiles.py --self-check)
    set_tests_properties(shipped_monster_profiles_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^shipped_monster_profiles_self_check=ok profiles=15 cases=45 ticks=64 live=0")

    add_test(NAME original_shipped_profile_cpu_capture_contract
        COMMAND ${Python3_EXECUTABLE} -B tools/check_original_shipped_profile_native.py --self-check)
    set_tests_properties(original_shipped_profile_cpu_capture_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "^original_shipped_profile_self_check=ok profiles=15 constructors=45 updates=2880 executor_required=0 live=0")

    add_test(NAME original_shipped_profile_native_contract_regression
        COMMAND ${Python3_EXECUTABLE} -B tools/test_original_shipped_profile_native_contract.py)
    set_tests_properties(original_shipped_profile_native_contract_regression PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
        PASS_REGULAR_EXPRESSION "original_shipped_profile_native_contract=ok tests=23 executor_required=0")

    add_test(NAME timed_writeback_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-timed-actor-writeback
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/timed_actor_writeback_original.bin)
    set_tests_properties(timed_writeback_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^timed_actor_writeback=ok cases=1184 helper_updates=1184 caller_updates=1184 kinds=12,13 motion_timer_rng_descriptor=1 seeded_original=1 natural_route_claim=0 visual_claim=0")

    add_test(NAME timed_writeback_fixture
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_timed_writeback_fixture.py)
    set_tests_properties(timed_writeback_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^timed_writeback_fixture=ok cases=1184 bytes=94784 kinds=12,13 profiles=10 timer_parities=2 original_exit=0x777f")
    add_test(NAME bomb_owned_writeback_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-timed-actor-writeback
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/timed_actor_writeback_original.bin)
    set_tests_properties(bomb_owned_writeback_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "owned_bomb_writeback=ok records=592 record_bytes=38 visual_bytes=8 legacy_adapter=0")

    add_test(NAME timed_writeback_fixture_selftest
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_timed_writeback_fixture.py --self-test)
    set_tests_properties(timed_writeback_fixture_selftest PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 90
        PASS_REGULAR_EXPRESSION "^timed_writeback_fixture_selftest=ok byte_mutations=94784 truncated=1 trailing=1 original_mutation=1")

    add_test(NAME timed_writeback_replay_guard
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_timed_writeback_fixture.py --replay-exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(timed_writeback_replay_guard PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^timed_writeback_replay_guard=ok positive=1 rejected=18 audio=dummy")

    add_test(NAME timed_writeback_retained_archive
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_timed_writeback_fixture.py --archive)
    set_tests_properties(timed_writeback_retained_archive PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^timed_writeback_retained_archive=ok captures=4 cases_each=1184 byte_verified=1 negative_preserved=1")

    add_test(NAME timed_writeback_capture_self_check
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/capture_original_timed_writeback.py --self-check)
    set_tests_properties(timed_writeback_capture_self_check PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "timed_writeback_self_check=ok cases=1184 kinds=12,13 profiles=10 live=0")

    add_test(NAME actor_constructor_velocity_original
        COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_constructor_velocity.py
                --exe $<TARGET_FILE:lezac_cpp> --out "${CMAKE_CURRENT_BINARY_DIR}/actor-constructor-velocity-checks")
    set_tests_properties(actor_constructor_velocity_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 60
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "actor_constructor_velocity_original=ok axis_cases=131072 x_transient_path=65536 y_transient_path=65536 original_complete_constructor=1 natural_reachability=0 whole_game_parity=0")
    add_test(NAME actor_constructor_velocity_contract
        COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_constructor_velocity.py --self-check)
    set_tests_properties(actor_constructor_velocity_contract PROPERTIES
        PASS_REGULAR_EXPRESSION "actor_constructor_velocity_contract=ok source_mutations=10 comparator_mutations=12 compiled_claim=0")
    add_test(NAME actor_constructor_velocity_checker_failures
        COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_constructor_velocity_checker.py -v)

    add_test(NAME bomb_launch_word
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_bomb_launch_word.py --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(bomb_launch_word PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^bomb_launch_word=ok inputs=65536 constructors=524288 weapons=4 owners=2 guarded_static_oracle=1 mutants_discriminated=4 live_original_inputs=0")

    add_test(NAME actor_floor_friction_word
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_floor_friction.py --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(actor_floor_friction_word PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^actor_floor_friction_word=ok inputs=65536 compiled_helper=1 compiled_idle_player=1 guarded_static_oracle=1 mutants_discriminated=3 live_original_inputs=0")

    add_test(NAME behavior4_motion_evidence
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-behavior4-motion-evidence
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/behavior4_motion_original_level2.txt)
    set_tests_properties(behavior4_motion_evidence PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^behavior4_motion_evidence=ok fixture=level2 ticks=666 actor_table=0x1bae stride=0x26 retarget_period=14 port_period=14 velocity_changes=73 anim_in_kind2_range=1 two_draw_ticks=48 vx_fit=47/48 vy_fit=43/48 clamp_exceptions=5 bounce_exceptions=1 selection=port_random_2ai1_minus_ai1 ai1=271 velocity_selection_recovered=1 visual_claim=0")

    add_test(NAME debris_collapse_order
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-debris-collapse-order)
    set_tests_properties(debris_collapse_order PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^debris_collapse_order=ok level=1 dissolve_tile=19,10 seeded_rest=0 rest_after_same_tick=1 debris_before_collapse=1 ghidra=1000:45fa@805d,1000:5102@8067 visual_claim=0")

    add_test(NAME debris_bounce_rng
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-debris-bounce-rng)
    set_tests_properties(debris_bounce_rng PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^debris_bounce_rng=ok draws=2 order=kick_then_sound kick=-6 sound_offset=0xea68 sound_base=0xea61 vy_cleared=1 ghidra=1000:4c2b,1000:4c4a gravity_gate=0x7b terminal_vy=124 visual_claim=0")

    add_test(NAME governed_rate
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-governed-rate 5)
    set_tests_properties(governed_rate PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION
            "^governed_rate=ok nominal_ticks_per_second=24.51 band=24.20-25.20 window_s=[0-9.]+ ticks=[0-9]+ measured_ticks_per_second=2[2-5][.][0-9][0-9] logic_ticks_match=1 max_tick_gap_ms=[0-9]+ dropped_ticks=0 drives_run_loop=1 small_fuse_s=1[.][0-9][0-9] debris_rest_retire_s=[0-9.]+ visual_claim=0")

    add_test(NAME passable_objects
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-passable-objects)
    set_tests_properties(passable_objects PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^passable_objects=ok bomb=1 portal=1 solid=1 footprint_clear=1 consumed_clear=1 level1_word_clear=1 high_word_solid=1 level1_route_clear=1")

    add_test(NAME trigger_accounting
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-trigger-accounting)
    set_tests_properties(trigger_accounting PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^trigger_accounting=ok level=6 rewrites=2")

    add_test(NAME trigger_sound
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-trigger-sound)
    set_tests_properties(trigger_sound PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "trigger_sound=ok")

    add_test(NAME portal_sound
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-portal-sound)
    set_tests_properties(portal_sound PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "portal_sound=ok")

    add_test(NAME portal_cooldowns
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-portal-cooldowns)
    set_tests_properties(portal_cooldowns PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^portal_cooldowns=ok level=3 key=31")

    add_test(NAME collision_pushout
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-collision-pushout)
    set_tests_properties(collision_pushout PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 5
        PASS_REGULAR_EXPRESSION
            "^collision_pushout=ok player_h_clear=1 player_v_clear=1 monster_h_vx=-256 monster_h_x=24 monster_h_fracx=64 monster_h_step2_x=23 monster_v_y=48 monster_ceil_vy=1 monster_b4_half=1 passable_clear=1 solid_tile=2")

    add_test(NAME monster_bomb_kill_live
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-monster-bomb-kill-live)
    set_tests_properties(monster_bomb_kill_live PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^monster_bomb_kill_live=ok bomb_type=4 initial_hp=4 seeded_monster=1 flame_updates=13 corpse_sprite=48 corpse_ticks=49 delayed_reward=1 reward_sprite=61 killed=1 removed=1 reward=1 collected=1 score_delta=2000 frames_inspected=20 frame_inspection=1 original_runtime_claim=0 reward_motion_claim=0 visual_claim=0")

    add_test(NAME monster_bomb_fallen_collector
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-monster-bomb-kill-live --fallen-collector)
    set_tests_properties(monster_bomb_fallen_collector PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^monster_bomb_fallen_collector=ok death_tick=42 contact_tick=64 marker=11 granted=0 score_delta=0 original_runtime_claim=0 visual_claim=0")

    add_test(NAME player_damage_death_live
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-player-damage-death-live)
    set_tests_properties(player_damage_death_live PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^player_damage_death_live=ok first_energy=99 frames_to_life_loss=161 lives=2 reentry_state=1 frame_inspection=1 frames_to_state2=101 delayed_life_loss=1 damage_source=monster_contact")

    add_test(NAME monster_contact_damage_live
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-monster-contact-damage-live)
    set_tests_properties(monster_contact_damage_live PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^monster_contact_damage_live=ok p1_pending=2 p2_pending=1 p1_energy=98 p2_energy=99 centre_box=19x19 dx_edge_hits=2/2 dx_edge_misses=2/2 dy_edge_hit=1 dy_edge_miss=1 dy_half_extent=weak hurt_cue=0x002d death_cue=0x0056 state2_preserved=1 fatal_dead=1 frame_inspection=1")

    add_test(NAME object_collision_jump_live
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-object-collision-jump-live)
    set_tests_properties(object_collision_jump_live PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^object_collision_jump_live=ok object_cell=17,22 object_support=0 settled_before_jump=1 jump_vy=-[0-9]+ route_clear=1 frame_inspection=1")

    add_test(NAME level_intro
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-level-intro)
    set_tests_properties(level_intro PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^level_intro=ok stripes=7 palette=176-182 exact_hash=0x85e10db60f7e89f9 exact_pixels=55025 caption_pixels=980 delay_ms=81 level_varies=1 live_flow=1 input_skip=1 escape_ack=1 blocking_wait=1 inventory_carry=1 selection_reset=1 new_game_refill=1 same_level_carry=1 two_player_inventory=1 palette_reload=256 red_phase_preserved=1 energy_carry=1 new_game_energy=1 same_level_energy=1 two_player_energy=1 objectives_before_intro=1 hud_repaint_after_ack=1 frame_inspection=1")

    add_test(NAME sound_hook_evidence
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-sound-hook-evidence
                tests/fixtures/sound_callsite_original_hooks.txt)
    set_tests_properties(sound_hook_evidence PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^sound_hook_evidence=ok hooks=2 objective_pickup=0x0000/p3 level_complete=0x003d/p10 accepted_pair=0x78c0/0x799e visual_claim=0")

    add_test(NAME player_walk_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-player-walk-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/player_walk_original)
    set_tests_properties(player_walk_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^player_walk_original=ok cases=5 samples=445 full_motion_states=445 input_responses=445 overspeed_states=16 air_coast_states=12 frame_inspection=1")

    add_test(NAME player_walk_capture_contract
        COMMAND ${Python3_EXECUTABLE} tools/capture_original_player_walk.py --self-check)
    set_tests_properties(player_walk_capture_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^player_walk_capture_self_check=ok windows=20 live=0")

    add_test(NAME player_animation_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-player-animation-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/player_animation_original)
    set_tests_properties(player_animation_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^player_animation_original=ok cases=8 samples=814 full_motion_states=814 input_responses=814 overspeed_states=19 air_coast_states=12 animation_states=814 sprite_descriptors=814 sprite_changes=161 coasting_idle=189 natural_samples=808 cursor_seeded_samples=6 frame_inspection=1")

    add_test(NAME player_posture_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-player-posture-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/player_posture_original)
    set_tests_properties(player_posture_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^player_posture_original=ok cases=5 samples=609 full_motion_states=609 input_responses=609 overspeed_states=34 air_coast_states=28 animation_states=609 sprite_descriptors=609 sprite_changes=125 coasting_idle=98 natural_samples=609 cursor_seeded_samples=0 world_states=144 initial_tile_differences=1 initial_word_differences=6 frame_inspection=1")

    add_test(NAME pickup_transients_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-pickup-transients-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/pickup_transients_original)
    set_tests_properties(pickup_transients_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "transient_states=24 rng_states=144 shake_states=144 frame_inspection=1")

    add_test(NAME fracture_actor_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-fracture-actor-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/fracture_actor_original.txt)
    set_tests_properties(fracture_actor_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^fracture_actor_original=ok samples=21 live_states=15 sprites=6 retired=1 creation_rng=1 seeded=1 frame_inspection=1")

    add_test(NAME death_transients_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-death-transients-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/death_transients_original.txt)
    set_tests_properties(death_transients_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^death_transients_original=ok cases=8 samples=328 effect_states=455 reward_presence_states=164 seeded=1 creation_frame_update=1 capacity=30 inherited_fraction=1 retired=1 reward_motion_claim=0 frame_inspection=1")

    add_test(NAME death_transients_capture_contract
        COMMAND ${Python3_EXECUTABLE} tools/capture_original_death_transients.py --self-check)
    set_tests_properties(death_transients_capture_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^death_transients_capture_self_check=ok windows=7 cases=8 live=0")

    add_test(NAME death_transients_fixture
        COMMAND ${Python3_EXECUTABLE} tools/check_death_transients_fixture.py --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(death_transients_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^death_transients_fixture=ok lf=1 crlf=1 truncated_rejected=1 timer_mutation_rejected=1 no_output_files=1")

    add_test(NAME reward_lifecycle_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-reward-lifecycle-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/reward_lifecycle_original.txt)
    set_tests_properties(reward_lifecycle_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^reward_lifecycle_original=ok cases=9 samples=2169 effect_states=438 reward_presence_states=1789 seeded=1 reward_creation_deferred=1 inherited_fraction=1 retired=1 reward_motion_claim=1 frame_inspection=1")

    add_test(NAME reward_lifecycle_capture_contract
        COMMAND ${Python3_EXECUTABLE} tools/capture_original_death_transients.py --reward-lifecycle --self-check)
    set_tests_properties(reward_lifecycle_capture_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^death_transients_capture_self_check=ok windows=12 cases=9 live=0")

    add_test(NAME reward_lifecycle_fixture
        COMMAND ${Python3_EXECUTABLE} tools/check_death_transients_fixture.py --reward-lifecycle --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(reward_lifecycle_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^reward_lifecycle_fixture=ok lf=1 crlf=1 truncated_rejected=1 velocity_mutation_rejected=1 no_output_files=1")

    add_test(NAME corpse_lifecycle_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-corpse-lifecycle-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/corpse_lifecycle_original.txt)
    set_tests_properties(corpse_lifecycle_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^corpse_lifecycle_original=ok cases=12 samples=3612 effect_states=1104 reward_presence_states=2200 seeded=1 reward_creation_deferred=1 inherited_fraction=1 retired=1 reward_motion_claim=1 corpse_states=586 fatal_cases=4 corpse_motion_claim=1 frame_inspection=1")

    add_test(NAME corpse_lifecycle_capture_contract
        COMMAND ${Python3_EXECUTABLE} tools/capture_original_death_transients.py --corpse-lifecycle --self-check)
    set_tests_properties(corpse_lifecycle_capture_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^death_transients_capture_self_check=ok windows=15 cases=12 live=0")

    add_test(NAME corpse_lifecycle_fixture
        COMMAND ${Python3_EXECUTABLE} tools/check_death_transients_fixture.py --corpse-lifecycle --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(corpse_lifecycle_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 600
        PASS_REGULAR_EXPRESSION "^corpse_lifecycle_fixture=ok lf=1 crlf=1 truncated_rejected=1 timer_mutation_rejected=1 no_output_files=1")

    add_test(NAME death_fixture_budget_contract
        COMMAND ${Python3_EXECUTABLE} -S -B tools/test_death_fixture_budget.py -v)
    set_tests_properties(death_fixture_budget_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        TIMEOUT 30
        ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};TMP=${CMAKE_CURRENT_BINARY_DIR};TEMP=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1;SDL_AUDIODRIVER=dummy")

    add_test(NAME monster_damage_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-monster-damage-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/monster_damage_original.txt)
    set_tests_properties(monster_damage_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^monster_damage_original=ok cases=11 samples=143 nonfatal_hits=12 impact_states=40 fatal_transitions=2 spawner_hp_cases=4 seeded=1 continuous=1 animation_bytes=7 map_deltas=1 frame_inspection=1")

    add_test(NAME monster_damage_capture_contract
        COMMAND ${Python3_EXECUTABLE} tools/capture_original_monster_damage.py --self-check)
    set_tests_properties(monster_damage_capture_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^monster_damage_capture_self_check=ok windows=17 live=0")

    add_test(NAME monster_damage_fixture
        COMMAND ${Python3_EXECUTABLE} tools/check_death_transients_fixture.py --monster-damage --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(monster_damage_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^monster_damage_fixture=ok lf=1 crlf=1 truncated_rejected=1 animation_mutation_rejected=1 no_output_files=1")

    add_test(NAME bomb_actor_order_observation
        COMMAND ${Python3_EXECUTABLE} tools/check_bomb_actor_order_fixture.py)
    set_tests_properties(bomb_actor_order_observation PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^bomb_actor_order_observation=ok cases=2 samples=50 first_damage_sample=2 damage=4,6,2 total_damage=12 same_phase=1 mutations_rejected=8 cpp_damage_claim=0")

    add_test(NAME flame_lifecycle_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-flame-lifecycle-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/flame_lifecycle_original.txt)
    set_tests_properties(flame_lifecycle_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^flame_lifecycle_original=ok cases=8 samples=520 records=3666 player_states=520 continuous=1 map_planes=2 actor_damage=1 rng=1 frame_inspection=1")

    add_test(NAME flame_lifecycle_capture_contract
        COMMAND ${Python3_EXECUTABLE} tools/capture_original_monster_damage.py --flame-lifecycle --self-check)
    set_tests_properties(flame_lifecycle_capture_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^monster_damage_capture_self_check=ok windows=23 live=0")

    add_test(NAME flame_lifecycle_fixture
        COMMAND ${Python3_EXECUTABLE} tools/check_flame_lifecycle_fixture.py --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(flame_lifecycle_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^flame_lifecycle_fixture=ok lf=1 crlf=1 truncated_rejected=1 mutations_rejected=8 no_output_files=1")

    add_test(NAME flame_fatal_lifecycle_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-flame-lifecycle-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/flame_fatal_lifecycle_original.txt)
    set_tests_properties(flame_fatal_lifecycle_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^flame_lifecycle_original=ok cases=8 samples=520 records=3666 player_states=520 .*corpse_states=400 reward_states=65 effect_states=1530")

    add_test(NAME flame_fatal_lifecycle_fixture
        COMMAND ${Python3_EXECUTABLE} tools/check_flame_lifecycle_fixture.py --fatal --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(flame_fatal_lifecycle_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^flame_fatal_lifecycle_fixture=ok lf=1 crlf=1 truncated_rejected=1 mutations_rejected=10 no_output_files=1")

    add_test(NAME flame_stress_lifecycle_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-flame-lifecycle-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/flame_stress_lifecycle_original.txt)
    set_tests_properties(flame_stress_lifecycle_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^flame_lifecycle_original=ok cases=8 samples=520 records=3492 player_states=520 .*effect_states=736 seeded_pool_records=970 peak_flames=198")

    add_test(NAME flame_stress_lifecycle_capture_contract
        COMMAND ${Python3_EXECUTABLE} tools/capture_original_monster_damage.py --flame-stress --self-check)
    set_tests_properties(flame_stress_lifecycle_capture_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^monster_damage_capture_self_check=ok windows=28 live=0")

    add_test(NAME flame_stress_lifecycle_fixture
        COMMAND ${Python3_EXECUTABLE} tools/check_flame_lifecycle_fixture.py --stress --exe $<TARGET_FILE:lezac_cpp>)
    set_tests_properties(flame_stress_lifecycle_fixture PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "^flame_stress_lifecycle_fixture=ok lf=1 crlf=1 truncated_rejected=1 mutations_rejected=14 no_output_files=1")

    add_test(NAME pickup_landing_original
        COMMAND lezac_cpp --debug-pickup-landing-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/pickup_landing_original.bin)
    set_tests_properties(pickup_landing_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^pickup_landing_original=ok samples=26 actor_states=48 created=2 retired=1 initial_y=370 label_y=366,378 creation_rng=1 seeded_cpp=1 frame_inspection=1 actor_only_preview=1 full_world=0")

    add_test(NAME walker_ledge_original
        COMMAND lezac_cpp --debug-walker-ledge-original
            ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/walker_ledge_original.bin)
    set_tests_properties(walker_ledge_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^walker_ledge_original=ok samples=32 first_frame=572 final_frame=603 local_map_unchanged=1 motion=1 fractions=1 animation=1 seeded_cpp=1 natural_source=1 frame_inspection=1")

    add_test(NAME pickup_post_init_original
        COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_pickup_post_init.py
            --exe $<TARGET_FILE:lezac_cpp> --out "${CMAKE_CURRENT_BINARY_DIR}/pickup-post-init-checks")
    set_tests_properties(pickup_post_init_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        TIMEOUT 45
        PASS_REGULAR_EXPRESSION "^pickup_post_init_original=ok cases=480 admissions=240 full_pool_attempts=120 pickup_cap_skips=120 natural_reachability=0 whole_game_parity=0")

    add_test(NAME pickup_post_init_contract
        COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_pickup_post_init.py --self-check)
    set_tests_properties(pickup_post_init_contract PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^pickup_post_init_contract=ok cases=480 source_mutations=14 comparator_mutations=8 compiled_claim=0")

    add_test(NAME pickup_post_init_checker_failures
        COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_pickup_post_init_checker.py -v)
    set_tests_properties(pickup_post_init_checker_failures PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy")

    add_test(NAME corpse_reward_animation_mode_original
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-original-corpse-reward-animation-mode)
    set_tests_properties(corpse_reward_animation_mode_original PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^corpse_reward_animation_mode_original=ok cases=4 mode_disabled=1 production_conversion=1 seeded=1 natural_route=0 whole_game_parity=0 rng_observables=6")

    if(Python3_Interpreter_FOUND)
        add_test(NAME corpse_reward_animation_tools_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_corpse_reward_rng_tools.py -v)
        set_tests_properties(corpse_reward_animation_tools_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30)
        set(LEZAC_REWARD_RNG_SOURCE ${CMAKE_CURRENT_BINARY_DIR}/corpse-reward-rng-mutant/app.cpp)
        add_custom_command(OUTPUT ${LEZAC_REWARD_RNG_SOURCE}
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/make_corpse_reward_rng_mutant.py
                --source ${CMAKE_CURRENT_SOURCE_DIR}/src/gameplay/gameplay_operations.cpp --out ${LEZAC_REWARD_RNG_SOURCE}
            DEPENDS src/gameplay/gameplay_operations.cpp tools/make_corpse_reward_rng_mutant.py
            VERBATIM)
        lezac_add_gameplay_mutant(lezac_corpse_reward_rng_mutant ${LEZAC_REWARD_RNG_SOURCE})
        foreach(existing_mutant IN ITEMS lezac_actor_identity_mutant lezac_corpse_animation_skip_mutant)
            if(TARGET ${existing_mutant})
                add_dependencies(lezac_corpse_reward_rng_mutant ${existing_mutant})
            endif()
        endforeach()
        add_test(NAME corpse_reward_animation_rng_mutants
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_corpse_reward_rng_mutant.py
                --exe $<TARGET_FILE:lezac_corpse_reward_rng_mutant>
                --out ${CMAKE_CURRENT_BINARY_DIR}/corpse-reward-rng-checks)
        set_tests_properties(corpse_reward_animation_rng_mutants PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 120
            PASS_REGULAR_EXPRESSION "^corpse_reward_rng_mutants=rejected controls=3 actual_app=1 equal_final_seed=1 natural_route=0 whole_game_claim=0")

        add_test(NAME actor_descriptor_bank_tools_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_actor_descriptor_bank_tools.py -v)
        set_tests_properties(actor_descriptor_bank_tools_contract PROPERTIES
            ENVIRONMENT "SDL_AUDIODRIVER=dummy" TIMEOUT 30)
        set(LEZAC_DESCRIPTOR_BANK_SOURCE ${CMAKE_CURRENT_BINARY_DIR}/actor-descriptor-bank-mutant/app.cpp)
        add_custom_command(OUTPUT ${LEZAC_DESCRIPTOR_BANK_SOURCE}
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/make_actor_descriptor_bank_mutant.py
                --source ${CMAKE_CURRENT_SOURCE_DIR}/src/gameplay/gameplay_operations.cpp --out ${LEZAC_DESCRIPTOR_BANK_SOURCE}
            DEPENDS src/gameplay/gameplay_operations.cpp tools/make_actor_descriptor_bank_mutant.py
            VERBATIM)
        lezac_add_gameplay_mutant(lezac_actor_descriptor_bank_mutant ${LEZAC_DESCRIPTOR_BANK_SOURCE})
        add_dependencies(lezac_actor_descriptor_bank_mutant lezac_corpse_reward_rng_mutant)
        add_test(NAME actor_descriptor_bank_old_bank_mutant
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_actor_descriptor_bank_mutant.py
                --exe $<TARGET_FILE:lezac_actor_descriptor_bank_mutant>
                --out ${CMAKE_CURRENT_BINARY_DIR}/actor-descriptor-bank-checks)
        set_tests_properties(actor_descriptor_bank_old_bank_mutant PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy" TIMEOUT 60
            PASS_REGULAR_EXPRESSION "^actor_descriptor_bank_mutant=rejected old_normal_bank=1 actual_app=1 unchanged_diagnostic=1 natural_route=0 whole_game_claim=0")
    endif()

    add_test(NAME transient_actor_limits
        COMMAND $<TARGET_FILE:lezac_cpp> --debug-transient-actor-limits)
    set_tests_properties(transient_actor_limits PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        ENVIRONMENT "SDL_VIDEODRIVER=dummy;SDL_AUDIODRIVER=dummy"
        PASS_REGULAR_EXPRESSION "^transient_actor_limits=ok pickup_cap=14 shared_cap=30 clockwise_cells=4 rng_gate=1 pause=1 reset=1 render_rng=0 shake_after_actors=1 pickup_origin_cases=4 static_contract=1")

    add_test(NAME route_timing_evidence
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-route-timing-evidence
                tests/fixtures/route_timing_original_level1.txt)
    set_tests_properties(route_timing_evidence PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^route_timing_evidence=ok governed_fps=24.2-25.2 walk_px_per_tick=4 jump_model=fixed_848_64 live_walk_px_per_tick=4 live_jump_peak=24 live_jump_tick_dy=-4,-3,-3,-2,-3,-2,-1,-2,-1,-1,-1,-1 live_driven=1 fuse_recovered=0 visual_claim=0")

    add_test(NAME sprite_descriptor_evidence
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-sprite-descriptor-evidence
                tests/fixtures/sprite_descriptor_original_level1.txt)
    set_tests_properties(sprite_descriptor_evidence PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^sprite_descriptor_evidence=ok entries=92 entry0_reserved=1 matched=91/91 index_base=1 payload_bytes=19985 one_based_confirmed=1 visual_claim=0")

    add_test(NAME monster_sprite_consumption_evidence
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp>
                --debug-monster-sprite-consumption-evidence
                tests/fixtures/monster_sprite_consumption_original_level1.txt)
    set_tests_properties(monster_sprite_consumption_evidence PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "monster_sprite_consumption_evidence=ok fixture=level1 ticks=110 frames=257..366 checkpoints=5 actor_rows=109/109 visual_rows=109/109 descriptor_match=1 pre_sprite=44 last_pre_fatal_sprite=43 pre_sprite_runs=44x4,43x2 impact_sprite=47 impact_equals_death=1 death_sprite_runs=47x49 death_ticks=49 reward_sprite=61 reward_visible_ticks=54 reward_actor_timer=100 reward_initial_vy=-200 reward_next_vy=-136 reward_y_step=-1 reward_motion_observed=1 score_delta=2000 rng_transitions=1/1 exogenous_input=110 exogenous_position=110 production_damage=1 production_death_timer=1 production_renderer=1 production_reward=1 production_collection=0 continuous_flame_replay=1 polling_phase_alignment=0 impact_confirmed=1 death_confirmed=1 reward_confirmed=1 original_runtime_claim=1 reward_motion_claim=0 visual_claim=0")

    if(Python3_Interpreter_FOUND)
        add_test(NAME behavior4_lockstep_guard
            COMMAND ${Python3_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_behavior4_lockstep.py
                    --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(behavior4_lockstep_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            PASS_REGULAR_EXPRESSION
                "behavior4_lockstep_guard=ok malformed=7 capture_hash=verified static_windows=6")
    endif()

    add_test(NAME behavior4_lockstep_diagonal
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-behavior4-lockstep-evidence
                tests/fixtures/behavior4_lockstep_original_level3.txt)
    set_tests_properties(behavior4_lockstep_diagonal PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^behavior4_lockstep_evidence=ok ticks=160 frames=298..457 integration_exact=159 far_retargets=5 homing_retargets=5 target_rng_seed_exact=5 off_gate_collision_changes=0 live_updateMonsters=159 retarget_clock=global_frame_mod_ai0 homing_rounding=trunc_toward_zero temp_copy=1 visual_claim=0")

    add_test(NAME behavior4_lockstep_horizontal
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-behavior4-lockstep-evidence
                tests/fixtures/behavior4_lockstep_original_level3_horizontal.txt)
    set_tests_properties(behavior4_lockstep_horizontal PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^behavior4_lockstep_evidence=ok ticks=160 frames=299..458 integration_exact=159 far_retargets=5 homing_retargets=6 target_rng_seed_exact=5 off_gate_collision_changes=1 live_updateMonsters=159 retarget_clock=global_frame_mod_ai0 homing_rounding=trunc_toward_zero temp_copy=1 visual_claim=0")

    add_test(NAME boss_lockstep_evidence
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-boss-lockstep-evidence
                tests/fixtures/boss_lockstep_original_level7.txt)
    set_tests_properties(boss_lockstep_evidence PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^boss_lockstep_evidence=ok ticks=775 frames=183..957 integration_exact=774 gravity=602 reflect=81 hold=65 rng=26 jumps=6 max_abs_vy=0xa40 old_clamp=0x7ff live_updateBossHead=774 live_edge_scan_agree=687/687 orbit_links=4 orbit_phases=512 live_updateBossLinks=512 orbit_horizontal_term=none orbit_rounding=trunc_toward_zero gravity_gate=bottom_flag_clear gravity_clamp=none link_slot0_scalars=1 visual_claim=0")

    add_test(NAME actor_contact_evidence
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-actor-contact-evidence
                tests/fixtures/actor_contact_original_level1.txt)
    set_tests_properties(actor_contact_evidence PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^actor_contact_evidence=ok ticks=1459 frames=28..1486 live_ticks=1485 spawner_cd=1459/1459 spawn_frames=257,347 first_gap=229 respawn_period=90 rng_draws_per_spawn=4 seed_checked=1454/1454 seed_exogenous=4 walker_samples=2370/2370 walkers=2 hotspot_y=6 airborne_zero_dx=14/14 fall_ticks=7,7 turns_right=4@452 turns_left=3@67 anim_changes=589 anim_mod4=589/589 anim_flip_high=9/9 anim_spawn_high=2/2 anim_period=4 energy_scored=1429/1429 contact_ticks=100 contact_half_extent_x=10 dy_half_extent=weak energy_lag_ticks=1 holes=29 visual_claim=0")

    add_test(NAME level_outro
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-level-outro)
    set_tests_properties(level_outro PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^level_outro=ok lines=4 delay_ms=81 dest_bonus=340 bomb_bonus=5000 awarded=5340 key_advance=1 next_level=2 original_runtime_claim=0")

    add_test(NAME level_completion_gate
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-level-completion-gate)
    set_tests_properties(level_completion_gate PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^level_completion_gate=ok cached_flags=1 collapse_wait=1 live_debris_allowed=1 gameplay_frozen=1 results_award=1 original_runtime_claim=0")

    add_test(NAME all_levels_render
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-all-levels-render)
    set_tests_properties(all_levels_render PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^all_levels_render=ok levels=7 world_visible=1 hud_visible=1 distinct=1")

    add_test(NAME capture_level_frames
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-level-frames
                ${CMAKE_CURRENT_BINARY_DIR}/capture_level_frames_out)
    set_tests_properties(capture_level_frames PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^capture_level_frames=ok levels=7 out=")

    add_test(NAME capture_menu_frame
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --capture-menu-frame
                ${CMAKE_CURRENT_BINARY_DIR}/capture_menu_frame_out.ppm)
    set_tests_properties(capture_menu_frame PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^capture_menu_frame=ok out=")

    add_test(NAME hud_stats_live
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-hud-stats-live)
    set_tests_properties(hud_stats_live PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^hud_stats_live=ok hp_visible=1 lives_visible=1 bombs_visible=1 progress_visible=1 frame_inspection=1")

    add_test(NAME two_player_hud_panel
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                $<TARGET_FILE:lezac_cpp> --debug-two-player-hud-panel)
    set_tests_properties(two_player_hud_panel PROPERTIES
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION
            "^two_player_hud_panel=ok split_views=2 p1_hud_visible=1 p1_world_visible=1 p2_hud_visible=1 p2_world_visible=1 objective_panel_visible=1 objective_panel_changed=1 panel_x=141 panel_w=37 p2_column_x=180 frame_inspection=1 original_art_claim=0")

    add_test(NAME render_view_ownership
        COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
            $<TARGET_FILE:lezac_cpp> --debug-render-view-ownership)
    set_tests_properties(render_view_ownership PROPERTIES WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
        PASS_REGULAR_EXPRESSION "render_view_ownership=ok phases=6 app_state_projection=1 inactive_views_retained=1 palette_indices_retained=1 palette_resolved=1 waiting_view_redrawn=1 level_initialization=1 whole_frame_claim=0")

    if(Python3_Interpreter_FOUND)
        add_test(NAME pickup_landing_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_pickup_landing_guard.py
                --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/pickup_landing_guard_out)
        set_tests_properties(pickup_landing_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "original;evidence-guard;pickup"
            PASS_REGULAR_EXPRESSION "^pickup_landing_guard=ok cases=5 rejected_before_replay=1 immutable_fixture=1 audio=dummy")
        add_test(NAME walker_ledge_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_walker_ledge_guard.py
                --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/walker_ledge_guard_out)
        set_tests_properties(walker_ledge_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "original;evidence-guard;monster"
            PASS_REGULAR_EXPRESSION "^walker_ledge_guard=ok cases=5 rejected_before_replay=1 immutable_fixture=1 audio=dummy")
        foreach(level1_case walk bomb objective held_fire rapid_fire completion_gate)
            add_test(NAME level1_original_${level1_case}
                COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                        ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_level1_original.py
                        --exe $<TARGET_FILE:lezac_cpp> --case ${level1_case})
            set_tests_properties(level1_original_${level1_case} PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                TIMEOUT 180 LABELS "level1;original;fullframe"
                PASS_REGULAR_EXPRESSION "level1_original=ok case=${level1_case} frames=[0-9]+ pixels=[0-9]+ differing_pixels=0")
        endforeach()
        add_test(NAME level1_results_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level1_results.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level1_results_original_out)
        set_tests_properties(level1_results_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 240 LABELS "level1;original;fullframe;results"
            PASS_REGULAR_EXPRESSION "\"differing_pixels\": 0.*\"result_frames\": 42.*\"status\": \"match\"")
        add_test(NAME level1_typing_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level1_typing.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level1_typing_original_out)
        set_tests_properties(level1_typing_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 240 LABELS "level1;original;fullframe;results;typing"
            PASS_REGULAR_EXPRESSION "\"differing_pixels\": 0.*\"status\": \"match\".*\"typing_frames\": 89")
        add_test(NAME bios_menu_window_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_bios_menu_window.py)
        set_tests_properties(bios_menu_window_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 30
            PASS_REGULAR_EXPRESSION "bios_menu_window_contract=ok cases=20 ownership=pid visible=1 badwindow_only=1 no_game_restart=1")
        add_test(NAME level_intro_trail_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_level_intro_trail.py
                    $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(level_intro_trail_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 90
            PASS_REGULAR_EXPRESSION "^level_intro_trail=ok italian=31 english=25 waits=2 skip=5 wrong_ink_rejected=1")
        add_test(NAME information_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_information.py
                    $<TARGET_FILE:lezac_gameplay_api_test>)
        set_tests_properties(information_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 150
            PASS_REGULAR_EXPRESSION "^information_original=ok languages=2 pages=8 steps=3360 waits=8 rgb_pixels=215552000")
        add_test(NAME records_typing_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_information.py
                    $<TARGET_FILE:lezac_gameplay_api_test> --records-typing)
        set_tests_properties(records_typing_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 150
            PASS_REGULAR_EXPRESSION "^records_typing_original=ok visits=3 scores=518 fades=192 titles=471 rgb_pixels=75584000")
        add_test(NAME game_over_return_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_information.py
                    $<TARGET_FILE:lezac_gameplay_api_test> --game-over-return)
        set_tests_properties(game_over_return_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 150
            PASS_REGULAR_EXPRESSION "^game_over_return_original=ok visits=3 intros=84 endings=79 fades=192 titles=471 rgb_pixels=52864000")
        add_test(NAME end_text_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_end_text.py
                    $<TARGET_FILE:lezac_gameplay_api_test>)
        set_tests_properties(end_text_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 60
            PASS_REGULAR_EXPRESSION "^end_text=ok italian=36 english=31 skip=27 rgb_pixels=6016000")
        add_test(NAME record_prompt_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_record_prompt.py
                    $<TARGET_FILE:lezac_gameplay_api_test>)
        set_tests_properties(record_prompt_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 60
            PASS_REGULAR_EXPRESSION "^record_prompt=ok italian=192 english_skip=181 rgb_pixels=23872000 saves=4")
        add_test(NAME intro_frame_contract
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_intro_frame.py)
        set_tests_properties(intro_frame_contract PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 30
            PASS_REGULAR_EXPRESSION "intro_frame_contract=ok cases=17 original_caption=1 failed_ci_frame=1 palette_sizes=7 typing_prefixes=26 real_menu_frames=16 real_gameplay_frames=2 synthetic_parity_claim=0 whole_game_parity=0")
        add_test(NAME two_player_handoff_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/two_player_handoff.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/two_player_handoff_out)
        set_tests_properties(two_player_handoff_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 240 LABELS "level1;level2;original;fullframe;natural-route"
            PASS_REGULAR_EXPRESSION "^two_player_handoff=ok frames=585 states=1168 waits=2 whole_game_claim=0")
        add_test(NAME level2_flyer_switches
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level2_flyer_switches.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level2_flyer_switches_out)
        set_tests_properties(level2_flyer_switches PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 480 LABELS "level2;original;fullframe;checkpoint-continuation"
            PASS_REGULAR_EXPRESSION "^level2_flyer_switches=ok routes=4 frames=1240 states=3720 checkpoint_continuation=1 fresh_dosbox=0 whole_game_claim=0 dosbox_recordings=0 damage_boundaries=0 bombs=704 transients=4296")
        add_test(NAME level2_flyer_defeat
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level2_flyer_defeat.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level2_flyer_defeat_out)
        set_tests_properties(level2_flyer_defeat PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level2;original;fullframe;checkpoint-continuation;dosbox-recording"
            PASS_REGULAR_EXPRESSION "^level2_flyer_defeat=ok routes=3 frames=1720 states=5160 checkpoint_continuation=1 fresh_dosbox=0 whole_game_claim=0 dosbox_recordings=3 damage_boundaries=3440 bombs=1834 transients=6416")
        add_test(NAME level2_flyer_contacts
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level2_flyer_contacts.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level2_flyer_contacts_out)
        set_tests_properties(level2_flyer_contacts PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 780 LABELS "level2;original;fullframe;checkpoint-continuation;dosbox-recording"
            PASS_REGULAR_EXPRESSION "^level2_flyer_contacts=ok routes=4 frames=2360 states=7080 checkpoint_continuation=1 fresh_dosbox=0 whole_game_claim=0 dosbox_recordings=4 damage_boundaries=4720 bombs=4338 transients=12775")
        add_test(NAME level2_reentry
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level2_reentry.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level2_reentry_out)
        set_tests_properties(level2_reentry PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 780 LABELS "level2;original;fullframe;checkpoint-continuation;dosbox-recording"
            PASS_REGULAR_EXPRESSION "^level2_reentry=ok routes=4 frames=2600 states=7800 checkpoint_continuation=1 fresh_dosbox=0 whole_game_claim=0 dosbox_recordings=4 damage_boundaries=5200 bombs=2549 transients=8588")
        add_test(NAME level2_shared_restart
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level2_shared_restart.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level2_shared_restart_out)
        set_tests_properties(level2_shared_restart PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 780 LABELS "level2;original;fullframe;checkpoint-continuation;dosbox-recording"
            PASS_REGULAR_EXPRESSION "^level2_shared_restart=ok routes=4 frames=3433 states=10299 checkpoint_continuation=1 fresh_dosbox=0 whole_game_claim=0 dosbox_recordings=4 damage_boundaries=6866 bombs=2376 transients=8228")
        add_test(NAME level2_restart_return
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level2_restart_return.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level2_restart_return_out)
        set_tests_properties(level2_restart_return PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 360 LABELS "level2;original;fullframe;dosbox-recording"
            PASS_REGULAR_EXPRESSION "^level2_restart_return=ok frames=993 boundaries=1986 caption=1 resumed=170 fresh_dosbox=0 wall_clock_claim=0 manual_input=0 whole_game_claim=0")
        add_test(NAME level2_weapon_phases
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level2_weapon_phases.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level2_weapon_phases_out)
        set_tests_properties(level2_weapon_phases PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 900 LABELS "level2;original;fullframe;checkpoint-continuation;dosbox-recording"
            PASS_REGULAR_EXPRESSION "^level2_weapon_phases=ok routes=13 frames=3114 states=9342 checkpoint_continuation=1 fresh_dosbox=0 whole_game_claim=0 dosbox_recordings=5 damage_boundaries=2996 bombs=7047 transients=18662")
        add_test(NAME level1_handoff_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level1_handoff.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level1_handoff_original_out)
        set_tests_properties(level1_handoff_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 240 LABELS "level1;original;fullframe;handoff"
            PASS_REGULAR_EXPRESSION "\"differing_pixels\": 0.*\"level2_frames\": 12.*\"level2_states\": 24.*\"status\": \"match\"")
        add_test(NAME natural_level2_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level2.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level2_original_out)
        set_tests_properties(natural_level2_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 240 LABELS "level2;original;fullframe;natural-route"
            PASS_REGULAR_EXPRESSION "\"boundaries\":1000.*\"collapse_records\":4151.*\"debris_records\":6050.*\"forward_debris_writes\":49.*\"monster_states\":1339.*\"status\":\"match\"")
        add_test(NAME natural_level2_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level2.py guard)
        set_tests_properties(natural_level2_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level2;original;evidence-guard;natural-route"
            PASS_REGULAR_EXPRESSION "\"field_mutations_rejected\":42.*\"fixture_mutations_rejected\":3.*\"invalid_bounds_rejected\":2.*\"producer_mutations_rejected\":5.*\"stale_tail_excluded\":true.*\"status\":\"guarded\"")
        add_test(NAME natural_debris_phase_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_debris_phase.py)
        set_tests_properties(natural_debris_phase_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level2;original;evidence-guard;natural-route")
        add_test(NAME natural_forward_writes_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_forward_writes.py)
        set_tests_properties(natural_forward_writes_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level2;original;evidence-guard;natural-route")
        add_test(NAME natural_explosion_playback
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_explosion_playback.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_explosion_out)
        set_tests_properties(natural_explosion_playback PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 240 LABELS "level2;original;fullframe;natural-route")
        add_test(NAME natural_explosion_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_explosion_playback.py)
        set_tests_properties(natural_explosion_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level2;original;evidence-guard;natural-route")
        add_test(NAME natural_forward_debris_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_forward_debris.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_forward_debris_out)
        set_tests_properties(natural_forward_debris_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 240 LABELS "level1;level2;original;fullframe;natural-route"
            PASS_REGULAR_EXPRESSION "^natural_forward_debris=ok writes=219 ticks=117 frames=585 observer_neutral=1 storage_samples=1168 storage_bytes=25182080 calls=451 targets=461 vertical_writes=240 multi_target=7 whole_game_claim=0")
        add_test(NAME natural_campaign_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_campaign.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_campaign_original_out)
        set_tests_properties(natural_campaign_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "campaign;original;fullframe;natural-route"
            PASS_REGULAR_EXPRESSION "\"boundaries\":5446.*\"frames\":2761.*\"pixels\":176704000.*\"status\":\"match\"")
        add_test(NAME natural_campaign_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_campaign.py guard)
        set_tests_properties(natural_campaign_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "campaign;original;evidence-guard;natural-route"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":10.*\"producer_mutations_rejected\":7.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level3_objective_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_objective.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level3_objective_original_out)
        set_tests_properties(natural_level3_objective_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level3;campaign;original;fullframe;natural-route"
            PASS_REGULAR_EXPRESSION "\"boundaries\":6746.*\"frames\":3411.*\"new_level3_boundaries\":1300.*\"new_level3_frames\":650.*\"pixels\":218304000.*\"status\":\"match\"")
        add_test(NAME natural_level3_objective_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_objective.py guard)
        set_tests_properties(natural_level3_objective_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level3;original;evidence-guard;natural-route"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":18.*\"producer_mutations_rejected\":10.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level3_second_objective_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_second_objective.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level3_second_objective_original_out)
        set_tests_properties(natural_level3_second_objective_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level3;campaign;original;fullframe;natural-route"
            PASS_REGULAR_EXPRESSION "\"boundaries\":7386.*\"frames\":3731.*\"new_level3_boundaries\":640.*\"new_level3_frames\":320.*\"pixels\":238784000.*\"second_pickup_tick\":4674.*\"status\":\"match\"")
        add_test(NAME natural_level3_second_objective_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_second_objective.py guard)
        set_tests_properties(natural_level3_second_objective_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level3;original;evidence-guard;natural-route"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":20.*\"producer_mutations_rejected\":14.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level3_third_objective_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_third_objective.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level3_third_objective_original_out)
        set_tests_properties(natural_level3_third_objective_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level3;campaign;original;fullframe;natural-route"
            PASS_REGULAR_EXPRESSION "\"boundaries\":8386.*\"frames\":4231.*\"new_level3_boundaries\":1000.*\"new_level3_frames\":500.*\"pixels\":270784000.*\"status\":\"match\".*\"third_pickup_tick\":5092")
        add_test(NAME natural_level3_third_objective_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_third_objective.py guard)
        set_tests_properties(natural_level3_third_objective_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level3;original;evidence-guard;natural-route"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":22.*\"producer_mutations_rejected\":12.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level3_portal_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_portal.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level3_portal_original_out)
        set_tests_properties(natural_level3_portal_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level3;campaign;original;fullframe;natural-route;portal"
            PASS_REGULAR_EXPRESSION "\"boundaries\":10326.*\"frames\":5201.*\"new_level3_boundaries\":1940.*\"new_level3_frames\":970.*\"pixels\":332864000.*\"portal_tick\":6109.*\"status\":\"match\"")
        add_test(NAME natural_level3_portal_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_portal.py guard)
        set_tests_properties(natural_level3_portal_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level3;original;evidence-guard;natural-route;portal"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":30.*\"producer_mutations_rejected\":12.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level3_portal_escape_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_portal_escape.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level3_portal_escape_original_out)
        set_tests_properties(natural_level3_portal_escape_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level3;campaign;original;fullframe;natural-route;portal"
            PASS_REGULAR_EXPRESSION "\"boundaries\":11088.*\"frames\":5582.*\"healthy_tick\":6354.*\"new_level3_boundaries\":1000.*\"new_level3_frames\":500.*\"pixels\":357248000.*\"status\":\"match\"")
        add_test(NAME natural_level3_portal_escape_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_portal_escape.py guard)
        set_tests_properties(natural_level3_portal_escape_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level3;original;evidence-guard;natural-route;portal"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":38.*\"producer_mutations_rejected\":12.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME campaign_level4_continuation_scout
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/campaign_level4_continuation_scout.py self-test)
        set_tests_properties(campaign_level4_continuation_scout PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "campaign;level4;candidate;route-integrity"
            PASS_REGULAR_EXPRESSION "campaign_level4_continuation_scout=ok checks=16 candidates=3")
        add_test(NAME campaign_boundary_checks
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_campaign_boundary_checks.py)
        set_tests_properties(campaign_boundary_checks PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "campaign;original;evidence-guard;level3;reentry")
        add_test(NAME natural_level3_return_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_return.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level3_return_original_out)
        set_tests_properties(natural_level3_return_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level3;campaign;original;fullframe;natural-route;reentry;hud"
            PASS_REGULAR_EXPRESSION "\"boundaries\":12000.*\"frames\":6038.*\"lifecycle_boundaries\":1422.*\"new_level3_boundaries\":1422.*\"new_level3_frames\":711.*\"pixels\":386432000.*\"status\":\"match\"")
        add_test(NAME natural_level3_return_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_return.py guard)
        set_tests_properties(natural_level3_return_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level3;original;evidence-guard;natural-route;reentry;hud"
            PASS_REGULAR_EXPRESSION "\"lifecycle_mutations_rejected\":4.*\"mutations_rejected\":84.*\"opcode_mutations_rejected\":14.*\"producer_mutations_rejected\":12.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level3_completion_gate_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_completion_gate.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level3_completion_gate_original_out)
        set_tests_properties(natural_level3_completion_gate_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level3;campaign;original;fullframe;natural-route;completion-gate"
            PASS_REGULAR_EXPRESSION "\"boundaries\":972.*\"cpp_projection_mutations_rejected\":9.*\"frames\":486.*\"original_gate_eligible_tick\":8905.*\"pixels\":31104000.*\"status\":\"match\"")
        add_test(NAME natural_level3_completion_gate_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_completion_gate.py guard)
        set_tests_properties(natural_level3_completion_gate_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 60 LABELS "level3;original;evidence-guard;natural-route;completion-gate"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":28.*\"producer_mutations_rejected\":22.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_corpse_countdowns
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_corpse_countdowns.py)
        set_tests_properties(natural_corpse_countdowns PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 120 LABELS "level3;level4;original;evidence-guard;natural-route")
        add_test(NAME natural_level3_handoff_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_handoff.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level3_handoff_original_out)
        set_tests_properties(natural_level3_handoff_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level3;level4;campaign;original;fullframe;natural-route;handoff"
            PASS_REGULAR_EXPRESSION "\"boundaries\":120.*\"cpp_projection_mutations_rejected\":43.*\"frames\":90.*\"pixels\":5760000.*\"status\":\"match\"")
        add_test(NAME natural_level3_handoff_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level3_handoff.py guard)
        set_tests_properties(natural_level3_handoff_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 60 LABELS "level3;level4;original;evidence-guard;natural-route;handoff"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":24.*\"producer_mutations_rejected\":25.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level4_checkout_attributes
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level4_checkout.py)
        set_tests_properties(natural_level4_checkout_attributes PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 60 LABELS "level4;original;evidence-guard;checkout"
            PASS_REGULAR_EXPRESSION "natural_level4_checkout_attributes=ok tests=7 negative_control=6")
        add_test(NAME natural_level4_first_objective_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_first_objective.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_first_objective_original_out)
        set_tests_properties(natural_level4_first_objective_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level4;campaign;original;fullframe;natural-route;objective"
            PASS_REGULAR_EXPRESSION "\"boundaries\":740.*\"cpp_projection_mutations_rejected\":43.*\"first_objective_tick\":9680.*\"frames\":400.*\"pixels\":25600000.*\"status\":\"match\"")
        add_test(NAME natural_level4_first_objective_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_first_objective.py guard)
        set_tests_properties(natural_level4_first_objective_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 60 LABELS "level4;original;evidence-guard;natural-route;objective"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":19.*\"producer_mutations_rejected\":23.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level4_portal_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_portal.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_portal_original_out)
        set_tests_properties(natural_level4_portal_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level4;campaign;original;fullframe;natural-route;portal;objective"
            PASS_REGULAR_EXPRESSION "\"boundaries\":2660.*\"cpp_projection_mutations_rejected\":43.*\"frames\":1360.*\"pixels\":87040000.*\"portal_tick\":10633.*\"second_objective_tick\":10662.*\"status\":\"match\"")
        add_test(NAME natural_level4_portal_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_portal.py guard)
        set_tests_properties(natural_level4_portal_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 60 LABELS "level4;original;evidence-guard;natural-route;portal;objective"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":23.*\"producer_mutations_rejected\":27.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level4_third_objective_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_third_objective.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_third_objective_original_out)
        set_tests_properties(natural_level4_third_objective_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level4;campaign;original;fullframe;natural-route;portal;objective"
            PASS_REGULAR_EXPRESSION "\"boundaries\":4060.*\"cpp_projection_mutations_rejected\":43.*\"frames\":2060.*\"pixels\":131840000.*\"return_portal_tick\":11301.*\"status\":\"match\".*\"third_objective_tick\":11286")
        add_test(NAME natural_level4_third_objective_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_third_objective.py guard)
        set_tests_properties(natural_level4_third_objective_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 60 LABELS "level4;original;evidence-guard;natural-route;portal;objective"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":26.*\"producer_mutations_rejected\":26.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level4_health_reward_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_health_reward.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_health_reward_original_out)
        set_tests_properties(natural_level4_health_reward_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level4;campaign;original;fullframe;natural-route;reward;animation"
            PASS_REGULAR_EXPRESSION "\"actor_boundaries\":3878.*\"boundaries\":3940.*\"frames\":2000.*\"inherited_animation_bytes\":7.*\"kind11_observations\":1590.*\"reward_observations\":552.*\"status\":\"match\"")
        add_test(NAME natural_level4_health_reward_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_health_reward.py guard)
        set_tests_properties(natural_level4_health_reward_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 60 LABELS "level4;original;evidence-guard;natural-route;reward;animation"
            PASS_REGULAR_EXPRESSION "\"animation_mutations_rejected\":7.*\"equal_size_descriptor_cases\":4.*\"status\":\"guarded\"")
        add_test(NAME campaign_destruction_frontier
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/campaign_destruction_frontier.py --self-test)
        set_tests_properties(campaign_destruction_frontier PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "campaign;level4;scout;fixture-guard"
            PASS_REGULAR_EXPRESSION "campaign_destruction_frontier=ok level=4 remaining=191 additional=61 clusters=10 mutants_rejected=5")
        add_test(NAME level4_actor_contacts
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_level4_actor_contacts.py)
        set_tests_properties(level4_actor_contacts PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level4;campaign;original;fixture-guard")
        add_test(NAME level4_flyer_motion
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_level4_flyer_motion.py)
        set_tests_properties(level4_flyer_motion PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level4;campaign;original;fixture-guard")
        add_test(NAME natural_level4_support_column_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_support_column.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_support_column_original_out)
        set_tests_properties(natural_level4_support_column_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level4;campaign;original;fullframe;natural-route;support-column"
            PASS_REGULAR_EXPRESSION "\"boundaries\":4700.*\"contact_steps\":4068.*\"cpp_projection_mutations_rejected\":43.*\"flyer_retargets\":179.*\"flyer_sprite_samples\":4199.*\"flyer_steps\":2004.*\"frames\":2380.*\"pixels\":152320000.*\"raw_coherent_boundaries\":7018.*\"spawner_boundaries\":4638.*\"status\":\"match\".*\"support_bomb_placement_tick\":11466")
        add_test(NAME natural_level4_support_column_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_support_column.py guard)
        set_tests_properties(natural_level4_support_column_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 120 LABELS "level4;original;evidence-guard;natural-route;support-column"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\":27.*\"producer_mutations_rejected\":29.*\"status\":\"guarded\".*\"typed_field_mutations_rejected\":291")
        add_test(NAME natural_level4_outside_column_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_outside_column.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_outside_column_original_out)
        set_tests_properties(natural_level4_outside_column_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level4;campaign;original;fullframe;natural-route;outside-column"
            PASS_REGULAR_EXPRESSION "\"boundaries\":1602.*\"frames\":801.*\"pixels\":51264000.*\"status\":\"match\"")
        add_test(NAME natural_level4_outside_column_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_outside_column.py guard)
        set_tests_properties(natural_level4_outside_column_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level4;original;evidence-guard;outside-column"
            PASS_REGULAR_EXPRESSION "\"status\":\"guarded\".*\"stimuli\":3.*\"typed_mutations_rejected\":53")
        add_test(NAME natural_level4_outside_column_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level4_outside_column.py)
        set_tests_properties(natural_level4_outside_column_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level4;original;fixture-guard;outside-column"
            PASS_REGULAR_EXPRESSION "OK")
        add_test(NAME natural_level4_bridge_access_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_bridge_access.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_bridge_access_original_out)
        set_tests_properties(natural_level4_bridge_access_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level4;campaign;original;fullframe;natural-route;bridge-access"
            PASS_REGULAR_EXPRESSION "\"boundaries\":1882.*\"frames\":941.*\"pixels\":60224000.*\"status\":\"match\"")
        add_test(NAME natural_level4_bridge_access_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_bridge_access.py guard)
        set_tests_properties(natural_level4_bridge_access_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level4;original;evidence-guard;bridge-access"
            PASS_REGULAR_EXPRESSION "\"status\":\"guarded\".*\"stimuli\":4.*\"typed_mutations_rejected\":66")
        add_test(NAME natural_level4_bridge_access_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level4_bridge_access.py)
        set_tests_properties(natural_level4_bridge_access_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 120 LABELS "level4;original;fixture-guard;bridge-access"
            PASS_REGULAR_EXPRESSION "OK")
        add_test(NAME natural_level4_far_span_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_far_span.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_far_span_out)
        set_tests_properties(natural_level4_far_span_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level4;campaign;original;fullframe;natural-route;far-span")
        add_test(NAME natural_level4_far_span_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level4_far_span.py)
        set_tests_properties(natural_level4_far_span_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level4;original;fixture-guard;far-span")

        add_test(NAME natural_level5_entry_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level5_entry.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level5_entry_out --first-objective)
        set_tests_properties(natural_level5_entry_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level5;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level5_turnback_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level5_turnback.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level5_turnback_out --descent)
        set_tests_properties(natural_level5_turnback_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level5;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level5_east_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level5_turnback.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level5_east_out --demolition)
        set_tests_properties(natural_level5_east_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level5;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level5_lower_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level5_turnback.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level5_lower_out --lower)
        set_tests_properties(natural_level5_lower_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level5;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level5_west_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level5_turnback.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level5_west_out --west)
        set_tests_properties(natural_level5_west_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level5;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level5_fallen_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level5_turnback.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level5_fallen_out --fallen)
        set_tests_properties(natural_level5_fallen_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level5;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level5_west_threshold_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level5_turnback.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level5_west_threshold_out --west-threshold)
        set_tests_properties(natural_level5_west_threshold_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level5;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level5_eastern_eighth_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level5_turnback.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level5_eastern_eighth_out --eastern-eighth)
        set_tests_properties(natural_level5_eastern_eighth_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level5;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level5_storage_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level5_storage.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level5_storage_out)
        set_tests_properties(natural_level5_storage_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 1200 LABELS "level5;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level5_storage_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level5_storage.py)
        set_tests_properties(natural_level5_storage_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 60 LABELS "level5;campaign;fixture-guard")
        add_test(NAME natural_level5_combined_gate_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_entry.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level5_combined_gate_out --gate)
        add_test(NAME natural_level6_entry_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_entry.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_entry_out)
        add_test(NAME natural_level6_first_objective_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_entry.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_first_objective_out
                    --first-objective)
        set_tests_properties(natural_level5_combined_gate_original natural_level6_entry_original
            natural_level6_first_objective_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level5;level6;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level6_western_objectives_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_west.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_western_objectives_out)
        set_tests_properties(natural_level6_western_objectives_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level6;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level6_western_objectives_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level6_west.py)
        set_tests_properties(natural_level6_western_objectives_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level6;original;fixture-guard")
        add_test(NAME natural_level6_upper_objectives_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_upper.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_upper_objectives_out)
        set_tests_properties(natural_level6_upper_objectives_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level6;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level6_upper_objectives_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level6_upper.py)
        add_test(NAME natural_level6_terrain_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_terrain.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_terrain_out)
        add_test(NAME natural_level6_retreat_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_terrain.py
                    --retreat --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_retreat_out)
        add_test(NAME natural_level6_frontier_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_terrain.py
                    --frontier --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_frontier_out)
        add_test(NAME natural_level6_western_shaft_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_terrain.py
                    --western-shaft --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_western_shaft_out)
        add_test(NAME natural_level6_blast_approach_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_flash.py
                    --approach --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_blast_approach_out)
        add_test(NAME natural_level6_flash_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_flash.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_flash_out)
        set_tests_properties(natural_level6_terrain_original natural_level6_retreat_original
            natural_level6_frontier_original natural_level6_western_shaft_original
            natural_level6_blast_approach_original natural_level6_flash_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
            TIMEOUT 600 LABELS "level6;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level6_storage_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level6_storage.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level6_storage_out)
        set_tests_properties(natural_level6_storage_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
            TIMEOUT 1800 LABELS "level6;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level6_storage_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level6_storage.py)
        set_tests_properties(natural_level6_storage_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 60 LABELS "level6;original;fixture-guard")
        add_test(NAME natural_campaign_clear_cpp
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_campaign_clear.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_campaign_clear_out)
        set_tests_properties(natural_campaign_clear_cpp PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
            TIMEOUT 600 LABELS "level7;campaign;fullframe;natural-route")
        add_test(NAME boss_effect_playback_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_boss_effect_playback.py)
        set_tests_properties(boss_effect_playback_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "level6;level7;campaign;evidence-guard")
        add_test(NAME natural_final_score_original
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_final_score.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_final_score_out)
        set_tests_properties(natural_final_score_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
            TIMEOUT 600 LABELS "level7;campaign;original;fullframe;natural-route")
        add_test(NAME natural_level6_terrain_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level6_terrain.py)
        add_test(NAME natural_level6_monster_projection_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_level6_monster_projection.py)
        set_tests_properties(natural_level6_upper_objectives_fixture natural_level6_monster_projection_fixture
            natural_level6_terrain_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level6;original;fixture-guard")
        add_test(NAME natural_level6_entry_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level6_entry.py)
        set_tests_properties(natural_level6_entry_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level6;original;fixture-guard")
        add_test(NAME level5_actor_contacts
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_level5_actor_contacts.py)
        set_tests_properties(level5_actor_contacts PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 60 LABELS "level5;original;fixture-guard")
        add_test(NAME level5_timed_motion
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_level5_timed_motion.py)
        set_tests_properties(level5_timed_motion PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 60 LABELS "level5;original;fixture-guard")
        add_test(NAME level5_flyer_motion
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_level5_flyer_motion.py)
        set_tests_properties(level5_flyer_motion PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level5;original;fixture-guard")
        add_test(NAME natural_level5_turnback_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level5_turnback.py)
        set_tests_properties(natural_level5_turnback_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level5;original;fixture-guard")
        add_test(NAME natural_level5_entry_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level5_entry.py)
        set_tests_properties(natural_level5_entry_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level5;original;fixture-guard")

        add_test(NAME natural_level4_bridge_escape_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_bridge_escape.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_bridge_escape_original_out)
        set_tests_properties(natural_level4_bridge_escape_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 600 LABELS "level4;campaign;original;fullframe;natural-route;bridge-escape"
            PASS_REGULAR_EXPRESSION "\"boundaries\":1522.*\"frames\":761.*\"pixels\":48704000.*\"status\":\"match\"")
        add_test(NAME natural_level4_bridge_escape_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_bridge_escape.py guard)
        set_tests_properties(natural_level4_bridge_escape_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level4;original;evidence-guard;bridge-escape"
            PASS_REGULAR_EXPRESSION "\"status\":\"guarded\".*\"stimuli\":4.*\"typed_mutations_rejected\":66")
        add_test(NAME natural_level4_bridge_escape_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level4_bridge_escape.py)
        set_tests_properties(natural_level4_bridge_escape_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 120 LABELS "level4;original;fixture-guard;bridge-escape"
            PASS_REGULAR_EXPRESSION "OK")
        add_test(NAME natural_level4_left_return_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_left_return.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_left_return_original_out)
        set_tests_properties(natural_level4_left_return_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 780 LABELS "level4;campaign;original;fullframe;natural-route;left-return"
            PASS_REGULAR_EXPRESSION "\"boundaries\":3522.*\"frames\":1761.*\"pixels\":112704000.*\"status\":\"match\"")
        add_test(NAME natural_level4_left_return_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_left_return.py guard)
        set_tests_properties(natural_level4_left_return_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level4;original;evidence-guard;left-return"
            PASS_REGULAR_EXPRESSION "\"status\":\"guarded\".*\"stimuli\":2.*\"typed_mutations_rejected\":28")
        add_test(NAME natural_level4_left_return_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level4_left_return.py)
        set_tests_properties(natural_level4_left_return_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 120 LABELS "level4;original;fixture-guard;left-return"
            PASS_REGULAR_EXPRESSION "OK")
        add_test(NAME natural_level4_cavity_bomb_original
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_cavity_bomb.py replay
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/natural_level4_cavity_bomb_original_out)
        set_tests_properties(natural_level4_cavity_bomb_original PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 780 LABELS "level4;campaign;original;fullframe;natural-route;cavity-bomb"
            PASS_REGULAR_EXPRESSION "\"boundaries\":2002.*\"frames\":1001.*\"pixels\":64064000.*\"status\":\"match\"")
        add_test(NAME natural_level4_cavity_bomb_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/natural_level4_cavity_bomb.py guard)
        set_tests_properties(natural_level4_cavity_bomb_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level4;original;evidence-guard;cavity-bomb"
            PASS_REGULAR_EXPRESSION "\"bomb_mutations_rejected\":14.*\"status\":\"guarded\"")
        add_test(NAME natural_level4_cavity_bomb_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_natural_level4_cavity_bomb.py)
        set_tests_properties(natural_level4_cavity_bomb_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 120 LABELS "level4;original;fixture-guard;cavity-bomb"
            PASS_REGULAR_EXPRESSION "OK")
        add_test(NAME literal_map_buffers_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_literal_map_buffers.py)
        set_tests_properties(literal_map_buffers_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
            TIMEOUT 30 LABELS "capture;fixture-guard;literal-buffers"
            PASS_REGULAR_EXPRESSION "OK")
        add_test(NAME flame_state_projection_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_flame_state_projection.py)
        set_tests_properties(flame_state_projection_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
            TIMEOUT 30 LABELS "capture;fixture-guard;flame-state"
            PASS_REGULAR_EXPRESSION "OK")
        add_test(NAME literal_map_observer_fixture
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_literal_map_observer.py)
        set_tests_properties(literal_map_observer_fixture PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy;PYTHONDONTWRITEBYTECODE=1"
            TIMEOUT 30 LABELS "capture;fixture-guard;literal-buffers"
            PASS_REGULAR_EXPRESSION "OK")
        add_test(NAME review_history_repair_contracts
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_review_history_repairs.py)
        set_tests_properties(review_history_repair_contracts PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 30 LABELS "review;regression;source-contract")
        add_test(NAME collapse_capture_failure_retention
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_collapse_capture_failure.py)
        set_tests_properties(collapse_capture_failure_retention PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            ENVIRONMENT "SDL_AUDIODRIVER=dummy;SDL_VIDEODRIVER=dummy"
            TIMEOUT 30 LABELS "review;regression;capture;evidence-retention")
        add_test(NAME level1_handoff_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level1_handoff.py guard)
        set_tests_properties(level1_handoff_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 90 LABELS "level1;original;evidence-guard;handoff"
            PASS_REGULAR_EXPRESSION "\"cpp_mutations_rejected\": 9.*\"frames\": 12.*\"mutations_rejected\": 30.*\"native_mutations_rejected\": 21.*\"status\": \"guarded\"")
        add_test(NAME level1_typing_guard
            COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/level1_typing.py guard)
        set_tests_properties(level1_typing_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 60 LABELS "level1;original;evidence-guard;results;typing"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\": 13.*\"samples\": 89.*\"status\": \"guarded\"")
        add_test(NAME level1_results_guard
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/level1_results.py guard)
        set_tests_properties(level1_results_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 60 LABELS "level1;original;evidence-guard;results"
            PASS_REGULAR_EXPRESSION "\"mutations_rejected\": 8.*\"samples\": 42.*\"status\": \"guarded\"")
        add_test(NAME level1_original_guard
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_level1_original.py
                    --exe $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(level1_original_guard PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 180 LABELS "level1;original;evidence-guard"
            PASS_REGULAR_EXPRESSION "level1_original_guard=ok tests=12 mutations=19 fullframe=1 late_validation=1 completion_gate=1")

        add_test(NAME level1_scout
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_level1_scout.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/level1_scout_out)
        set_tests_properties(level1_scout PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 120 LABELS "level1;replay;candidate;evidence-guard"
            PASS_REGULAR_EXPRESSION "level1_scout_tests=ok tests=5 candidate_only=1 original_fidelity_claim=0")
        add_test(NAME owned_actor_scout
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_owned_actor_scout.py
                    --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/owned_actor_scout_out)
        set_tests_properties(owned_actor_scout PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 240 LABELS "level1;replay;candidate;owned-storage;evidence-guard"
            PASS_REGULAR_EXPRESSION "owned_actor_scout_tests=ok tests=9 candidate_only=1 original_fidelity_claim=0")

        add_test(NAME level1_replay
            COMMAND ${CMAKE_COMMAND} -E env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
                    ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_level1_replay.py
                    --exe $<TARGET_FILE:lezac_cpp> --root ${CMAKE_CURRENT_SOURCE_DIR})
        set_tests_properties(level1_replay PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            TIMEOUT 240
            LABELS "level1;replay;fidelity-infrastructure"
            PASS_REGULAR_EXPRESSION "level1_replay_tests=ok tests=17 integration=1 original_fidelity_claim=0")
    endif()

    find_program(BASH_EXECUTABLE bash)
    find_program(XVFB_RUN_EXECUTABLE xvfb-run)
    find_program(XDOTOOL_EXECUTABLE xdotool)
    if(BASH_EXECUTABLE AND XVFB_RUN_EXECUTABLE AND XDOTOOL_EXECUTABLE)
        if(Python3_Interpreter_FOUND)
            set(LEZAC_BIOS_XVFB_ARGS "-screen 0 1280x1024x24 -noreset")
            add_test(NAME bios_menu_xvfb_lifetime
                COMMAND ${Python3_EXECUTABLE} -S -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_bios_menu_xvfb_lifetime.py
                    --xvfb-run ${XVFB_RUN_EXECUTABLE} "--server-args=${LEZAC_BIOS_XVFB_ARGS}"
                    --out ${CMAKE_CURRENT_BINARY_DIR}/bios-menu-server-checks)
            set_tests_properties(bios_menu_xvfb_lifetime PROPERTIES TIMEOUT 45
                ENVIRONMENT "SDL_AUDIODRIVER=dummy;TMPDIR=${CMAKE_CURRENT_BINARY_DIR}"
                PASS_REGULAR_EXPRESSION "bios_menu_xvfb_lifetime=ok retained=1 reset_control=1 silent=1")
            add_test(NAME bios_menu_input_live_xvfb
                COMMAND ${CMAKE_COMMAND} -E env SDL_AUDIODRIVER=dummy
                        ${XVFB_RUN_EXECUTABLE} -a -s "${LEZAC_BIOS_XVFB_ARGS}" ${Python3_EXECUTABLE} -B
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_bios_menu_input_xdotool.py
                        --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/bios-menu-input-checks)
            set_tests_properties(bios_menu_input_live_xvfb PROPERTIES
                ENVIRONMENT "TMPDIR=${CMAKE_CURRENT_BINARY_DIR};PYTHONDONTWRITEBYTECODE=1"
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 180
                PASS_REGULAR_EXPRESSION "bios_menu_live=ok control_noncharacters=15 enhanced_cases=8 alt_release=1 alt_modulo=1 alt_zero=1 alt_overlap=1 intro_noncharacters=1 intro_release=1 normal_entry_point=1 audio=dummy gameplay_seeded=0 whole_game_parity=0 keypad_alt=6 keypad_control=5 keypad_intro=1 alt_decimal_zero=1")
            add_test(NAME buffered_menu_repeat_live_xvfb
                COMMAND ${CMAKE_COMMAND} -E env SDL_AUDIODRIVER=dummy
                        ${XVFB_RUN_EXECUTABLE} -a ${Python3_EXECUTABLE} -B
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_buffered_menu_repeat_xdotool.py
                        --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/buffered-menu-live-checks)
            set_tests_properties(buffered_menu_repeat_live_xvfb PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 90
                PASS_REGULAR_EXPRESSION "buffered_menu_live=ok held_choices=2 consumed_intro_skip=1 modifiers_ignored=1 gameplay_observed=3 audio=dummy gameplay_seeded=0 whole_game_parity=0")
            add_test(NAME main_menu_live_xvfb
                COMMAND ${CMAKE_COMMAND} -E env SDL_AUDIODRIVER=dummy
                        ${XVFB_RUN_EXECUTABLE} -a -s "${LEZAC_BIOS_XVFB_ARGS}" ${Python3_EXECUTABLE} -B
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_main_menu_xdotool.py
                        --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/main-menu-live-checks)
            set_tests_properties(main_menu_live_xvfb PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} TIMEOUT 60
                PASS_REGULAR_EXPRESSION "main_menu_live=ok original_pixels=1 languages=2 queued_selection_consumed=1 escape_skips_consumed=1 fresh_start=1 fresh_exit=1 frames=14 audio=dummy modifiers_ignored=11 ignored_choices=25 held_return_cases=2 caps_shift_selected=1 alt_f5_selected=1 keypad_off_ignored=1 keypad_on_selected=1 keypad_num_shift_selected=1 keypad_shift_selected=1")
            add_test(NAME key_ownership_live_xvfb
                COMMAND ${CMAKE_COMMAND} -E env SDL_AUDIODRIVER=dummy
                        ${XVFB_RUN_EXECUTABLE} -a ${Python3_EXECUTABLE}
                        ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_key_ownership_xdotool.py
                        --exe $<TARGET_FILE:lezac_cpp> --out ${CMAKE_CURRENT_BINARY_DIR}/key-ownership-live-checks)
            set_tests_properties(key_ownership_live_xvfb PROPERTIES
                WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
                TIMEOUT 60
                PASS_REGULAR_EXPRESSION "key_ownership_live=ok cases=7 physical_keys=1 production_update=1 moving_players=2 inspected_frames=7 audio=dummy")
        endif()
        add_test(NAME ui_xdotool_xvfb
            COMMAND ${CMAKE_COMMAND} -E env SDL_AUDIODRIVER=dummy
                    ${XVFB_RUN_EXECUTABLE} -a
                    ${BASH_EXECUTABLE}
                    ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_ui_xdotool.sh
                    $<TARGET_FILE:lezac_cpp>)
        set_tests_properties(ui_xdotool_xvfb PROPERTIES
            WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}
            SKIP_RETURN_CODE 77)
    endif()
endif()
