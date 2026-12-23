// fo3_linux: a FOSE plugin with the parts of Fallout Stutter Remover that
// still help on a modern system, rewritten, plus a fast exit. This file owns
// the order things start in; each feature lives in its own file.
//
//   tickfix.cpp        GetTickCount in single milliseconds, 1 ms timer
//   hashtables.cpp     larger lookup tables, checked before writing
//   renderer_lock.cpp  experimental, off: skip the renderer's lock
//   fast_exit.cpp      quit without the game's hang-prone teardown
//   coexist.cpp        step aside for lStewieAl's tick fix and the like

#include "coexist.hpp"
#include "config.hpp"
#include "fast_exit.hpp"
#include "fose_api.hpp"
#include "hashtables.hpp"
#include "log.hpp"
#include "renderer_lock.hpp"
#include "tickfix.hpp"

#include <windows.h>

#ifndef MODS_VERSION
#define MODS_VERSION "dev"
#endif

namespace
{
    // Bumped by hand with each release that changes the plugin
    constexpr std::uint32_t kPluginVersion = 2;

    config::Settings settings;

    std::wstring plugin_folder()
    {
        return logfile::module_folder(reinterpret_cast<const void*>(&plugin_folder));
    }

    void before_exit()
    {
        tickfix::release();
    }
}

extern "C" __declspec(dllexport) bool FOSEPlugin_Query(const fose::Interface* fose, fose::PluginInfo* info)
{
    info->infoVersion = fose::PluginInfo::kInfoVersion;
    info->name = "fo3_linux";
    info->version = kPluginVersion;

    if (fose->isEditor)
        return false;

    logfile::open(logfile::game_folder() + L"fo3_linux.log");
    logfile::line("fo3_linux %s, FOSE %08X, Fallout 3 runtime %08X",
        MODS_VERSION, static_cast<unsigned>(fose->foseVersion), static_cast<unsigned>(fose->runtimeVersion));
    return true;
}

extern "C" __declspec(dllexport) bool FOSEPlugin_Load(const fose::Interface* fose)
{
    const std::wstring folder = plugin_folder();
    settings = config::load(folder);
    logfile::set_debug(settings.debug);

    const bool knownBuild = fose->runtimeVersion == fose::kRuntime_1_7_0_3;
    if (!knownBuild)
        logfile::line("This is not Fallout 3 1.7.0.3 (the Anniversary Patcher's build), so the fixes at fixed addresses stay off");

    const coexist::Others others = coexist::scan(folder);
    if (others.stutter_remover)
        logfile::line("Fallout Stutter Remover is installed. It does what this plugin does and is known to crash on current systems; remove one of the two");

    if (settings.tick_fix)
    {
        if (coexist::tick_taken(others))
            logfile::line("Tick fix: left to %s, which already replaces GetTickCount",
                others.stewie_tick_fix ? "lStewieAl's Tweaks (bTickFix)"
                : others.stutter_remover_ticks ? "Fallout Stutter Remover"
                : others.tick_plugin.c_str());
        else
            tickfix::install(settings.timer_resolution_ms);
    }
    else
        logfile::line("Tick fix: off in fo3_linux.ini");

    if (settings.hashtables && knownBuild)
        hashtables::apply();
    else if (!settings.hashtables)
        logfile::line("Hashtables: off in fo3_linux.ini");

    if (settings.suppress_renderer_lock && knownBuild)
        renderer_lock::install();

    if (settings.fast_exit)
        fast_exit::install(fose, fose->GetPluginHandle(), &before_exit);
    else
        logfile::line("Fast exit: off in fo3_linux.ini");

    logfile::line("Loaded");
    return true;
}

BOOL WINAPI DllMain(HINSTANCE, DWORD reason, LPVOID process_ending)
{
    // Only when unloaded on its own. While the process ends, winmm may be
    // gone already, and the system drops the timer request by itself.
    if (reason == DLL_PROCESS_DETACH && !process_ending)
        tickfix::release();
    return TRUE;
}
