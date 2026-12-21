cmake_minimum_required(VERSION 3.20)

project(Fallout_Linux_Mods LANGUAGES C CXX)

if(NOT CMAKE_SIZEOF_VOID_P EQUAL 4)
    message(FATAL_ERROR "These plugins are 32-bit only. Configure with -DCMAKE_TOOLCHAIN_FILE=cmake/mingw-i686.cmake")
endif()

if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Version shown in the logs. CI passes the tag; local builds say "dev".
set(MODS_VERSION "dev" CACHE STRING "Version string compiled into the plugins")

# Shared code for every plugin in this repo
add_library(mods_common STATIC
    common/iat.cpp
    common/ini.cpp
    common/log.cpp
    common/patch.cpp
)
target_include_directories(mods_common PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/common)
target_compile_definitions(mods_common PUBLIC
    WIN32_LEAN_AND_MEAN NOMINMAX UNICODE _UNICODE _WIN32_WINNT=0x0601
    MODS_VERSION="${MODS_VERSION}"
)
target_compile_options(mods_common PUBLIC -O2 -Wall -Wextra -Wno-cast-function-type)

# Builds a 32-bit FOSE/NVSE plugin DLL, statically linked so no MinGW runtime
# DLLs have to ship beside it, with undecorated exports.
function(add_se_plugin name)
    add_library(${name} SHARED ${ARGN})
    target_link_libraries(${name} PRIVATE mods_common)
    set_target_properties(${name} PROPERTIES PREFIX "" SUFFIX ".dll")
    target_link_options(${name} PRIVATE
        -static -static-libgcc -static-libstdc++ -Wl,--kill-at -s
    )
endfunction()

add_subdirectory(Fallout_3)
