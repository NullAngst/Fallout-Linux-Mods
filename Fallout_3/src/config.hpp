// fo3_linux.ini, read once at load. Defaults here match the shipped ini.
#pragma once

#include <string>

namespace config
{
    struct Settings
    {
        bool tick_fix = true;
        int timer_resolution_ms = 1;      // 0 leaves the system timer alone
        bool hashtables = true;
        bool suppress_renderer_lock = false;  // experimental, off by default
        bool fast_exit = true;
        bool debug = false;
    };

    // folder: the folder holding fo3_linux.ini, with a trailing backslash
    Settings load(const std::wstring& folder);
}
