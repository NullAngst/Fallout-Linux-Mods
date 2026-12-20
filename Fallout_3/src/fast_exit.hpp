// Fast exit: when the player quits to the desktop (menu or qqq), save the
// game's ini the way the game would, then end the process at once instead of
// letting Fallout 3 tear itself down. The teardown is where the game hangs or
// crashes on quit for many people, and there is nothing left to save by then.
// Uses FOSE's own exit messages, so no game addresses are needed.
#pragma once

#include "fose_api.hpp"

namespace fast_exit
{
    // on_exit runs first (logs, timer resolution)
    bool install(const fose::Interface* fose, fose::PluginHandle self, void (*on_exit)());
}
