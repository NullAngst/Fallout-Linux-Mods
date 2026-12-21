#include "config.hpp"

#include "ini.hpp"
#include "log.hpp"

namespace config
{
    Settings load(const std::wstring& folder)
    {
        Settings s;
        Ini ini(folder + L"fo3_linux.ini");
        if (!ini.exists())
        {
            logfile::line("fo3_linux.ini not found beside the plugin, using defaults");
            return s;
        }
        s.tick_fix = ini.flag(L"TickFix", L"Enabled", s.tick_fix);
        s.timer_resolution_ms = ini.integer(L"TickFix", L"TimerResolutionMs", s.timer_resolution_ms, 0, 5);
        s.hashtables = ini.flag(L"Hashtables", L"Enabled", s.hashtables);
        s.suppress_renderer_lock = ini.flag(L"Experimental", L"SuppressRendererLock", s.suppress_renderer_lock);
        s.fast_exit = ini.flag(L"Exit", L"FastExit", s.fast_exit);
        s.debug = ini.flag(L"Log", L"Debug", s.debug);
        for (const auto& key : ini.problems())
            logfile::line("fo3_linux.ini: %s was out of range or unreadable, using the default", narrow(key).c_str());
        return s;
    }
}
