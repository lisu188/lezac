# Ubuntu 24.04 lacks a native SDL3 development package. Keep this explicit
# bootstrap separate from normal, offline project configuration.
cmake_minimum_required(VERSION 3.20)
if(NOT DEFINED SDL3_WORK OR NOT IS_ABSOLUTE "${SDL3_WORK}")
    message(FATAL_ERROR "Pass -DSDL3_WORK=/absolute/path/to/private/build-directory")
endif()

set(version 3.4.22)
set(archive "SDL3-${version}.tar.gz")
file(MAKE_DIRECTORY "${SDL3_WORK}")
file(DOWNLOAD
    "https://github.com/libsdl-org/SDL/releases/download/release-${version}/${archive}"
    "${SDL3_WORK}/${archive}"
    EXPECTED_HASH SHA256=60311d7eb782ba4db8dcf29c01c25e04071973a464a31dd96016dcdbe3ec9427
    TLS_VERIFY ON TIMEOUT 180)
file(ARCHIVE_EXTRACT INPUT "${SDL3_WORK}/${archive}" DESTINATION "${SDL3_WORK}")
execute_process(COMMAND "${CMAKE_COMMAND}" -G Ninja
    -S "${SDL3_WORK}/SDL3-${version}" -B "${SDL3_WORK}/build"
    "-DCMAKE_INSTALL_PREFIX=${SDL3_WORK}/prefix" -DCMAKE_INSTALL_LIBDIR=lib
    -DCMAKE_BUILD_TYPE=Release -DSDL_SHARED=ON -DSDL_STATIC=OFF
    -DSDL_TEST_LIBRARY=OFF -DSDL_TESTS=OFF -DSDL_EXAMPLES=OFF -DSDL_X11=ON
    COMMAND_ERROR_IS_FATAL ANY)
execute_process(COMMAND "${CMAKE_COMMAND}" --build "${SDL3_WORK}/build" --parallel 3
    COMMAND_ERROR_IS_FATAL ANY)
execute_process(COMMAND "${CMAKE_COMMAND}" --install "${SDL3_WORK}/build"
    COMMAND_ERROR_IS_FATAL ANY)
