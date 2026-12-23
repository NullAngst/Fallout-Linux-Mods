#include "tickfix.hpp"

#include "iat.hpp"
#include "log.hpp"
#include "tick_math.hpp"

#include <windows.h>
#include <mmsystem.h>

namespace tickfix
{
    namespace
    {
        std::uint32_t startMs = 0;
        std::int64_t startCounter = 0;
        std::int64_t frequency = 0;
        UINT resolution = 0;

        DWORD WINAPI precise_tick_count()
        {
            LARGE_INTEGER now;
            QueryPerformanceCounter(&now);
            return tick_math::ms_at(startMs, startCounter, frequency, now.QuadPart);
        }

        using TimePeriodFn = MMRESULT(WINAPI*)(UINT);

        // winmm is loaded by the game already; looked up at run time so the
        // plugin's own import list stays kernel32 and msvcrt only
        TimePeriodFn winmm(const char* name)
        {
            HMODULE module = GetModuleHandleW(L"winmm.dll");
            if (!module)
                module = LoadLibraryW(L"winmm.dll");
            return module ? reinterpret_cast<TimePeriodFn>(reinterpret_cast<void*>(GetProcAddress(module, name))) : nullptr;
        }
    }

    bool install(int resolution_ms)
    {
        LARGE_INTEGER f, c;
        if (!QueryPerformanceFrequency(&f) || f.QuadPart <= 0)
        {
            logfile::line("Tick fix: no performance counter, left off");
            return false;
        }
        frequency = f.QuadPart;
        // Start from the real count so the game sees no jump
        startMs = GetTickCount();
        QueryPerformanceCounter(&c);
        startCounter = c.QuadPart;

        if (!iat::hook("kernel32.dll", "GetTickCount", reinterpret_cast<void*>(&precise_tick_count), nullptr))
        {
            logfile::line("Tick fix: Fallout3.exe does not import GetTickCount, left off");
            return false;
        }
        logfile::line("Tick fix: GetTickCount now counts single milliseconds (performance counter at %lld Hz)",
            static_cast<long long>(frequency));

        if (resolution_ms > 0)
        {
            if (auto begin = winmm("timeBeginPeriod"); begin && begin(static_cast<UINT>(resolution_ms)) == TIMERR_NOERROR)
            {
                resolution = static_cast<UINT>(resolution_ms);
                logfile::line("Tick fix: timer resolution set to %d ms", resolution_ms);
            }
            else
                logfile::line("Tick fix: could not set the timer resolution to %d ms", resolution_ms);
        }
        return true;
    }

    void release()
    {
        if (!resolution)
            return;
        if (auto end = winmm("timeEndPeriod"))
            end(resolution);
        resolution = 0;
    }
}
