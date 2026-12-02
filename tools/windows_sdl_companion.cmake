function(lezac_windows_sdl_companion output sdl2_dll)
    get_filename_component(bin_dir "${sdl2_dll}" DIRECTORY)
    # MSYS2 sdl2-compat provides sdl2 via pkg-config, but loads SDL3 by name.
    # Keep both DLLs in the selected provider's prefix, never another SDK on PATH.
    if(EXISTS "${bin_dir}/../lib/pkgconfig/sdl2-compat.pc")
        set(companion "${bin_dir}/SDL3.dll")
        if(NOT EXISTS "${companion}" OR IS_DIRECTORY "${companion}")
            message(FATAL_ERROR "Selected sdl2-compat runtime is missing its sibling SDL3.dll: ${companion}")
        endif()
    else()
        set(companion "")
    endif()
    set(${output} "${companion}" PARENT_SCOPE)
endfunction()
