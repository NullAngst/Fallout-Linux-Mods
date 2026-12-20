// Other plugins that do the same jobs. Two tick fixes on one import fight
// each other, so fo3_linux steps aside when a maintained one is turned on.
#pragma once

#include <string>

namespace coexist
{
    struct Others
    {
        bool stewie_tick_fix = false;      // lStewieAl's Tweaks with bTickFix = 1
        bool stutter_remover = false;      // sr_Fallout_Stutter_Remover.dll present
        bool stutter_remover_ticks = false; // ...and replacing GetTickCount
        std::string tick_plugin;           // another DLL with "tick" in its name
    };

    // plugins: Data\fose\plugins\ with a trailing backslash
    Others scan(const std::wstring& plugins);

    // True when something else already replaces GetTickCount
    bool tick_taken(const Others& o);
}
