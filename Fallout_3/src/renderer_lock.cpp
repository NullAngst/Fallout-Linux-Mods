#include "renderer_lock.hpp"

#include "addresses.hpp"
#include "iat.hpp"
#include "log.hpp"

#include <windows.h>
#include <atomic>

namespace renderer_lock
{
    namespace
    {
        std::atomic<CRITICAL_SECTION*> skipped{nullptr};

        using InitFn = void(WINAPI*)(CRITICAL_SECTION*);
        using InitSpinFn = BOOL(WINAPI*)(CRITICAL_SECTION*, DWORD);
        using EnterFn = void(WINAPI*)(CRITICAL_SECTION*);
        using TryEnterFn = BOOL(WINAPI*)(CRITICAL_SECTION*);

        InitFn realInit = nullptr;
        InitSpinFn realInitSpin = nullptr;
        EnterFn realEnter = nullptr;
        EnterFn realLeave = nullptr;
        TryEnterFn realTryEnter = nullptr;

        void note(CRITICAL_SECTION* cs, void* caller)
        {
            if (reinterpret_cast<std::uintptr_t>(caller) == addr::RendererLockInitCaller)
            {
                skipped.store(cs, std::memory_order_release);
                logfile::line("Renderer lock: created at %p, now skipped", static_cast<void*>(cs));
            }
        }

        void WINAPI init(CRITICAL_SECTION* cs)
        {
            realInit(cs);
            note(cs, __builtin_return_address(0));
        }

        BOOL WINAPI init_spin(CRITICAL_SECTION* cs, DWORD spin)
        {
            const BOOL ok = realInitSpin(cs, spin);
            note(cs, __builtin_return_address(0));
            return ok;
        }

        void WINAPI enter(CRITICAL_SECTION* cs)
        {
            if (cs != skipped.load(std::memory_order_acquire))
                realEnter(cs);
        }

        void WINAPI leave(CRITICAL_SECTION* cs)
        {
            if (cs != skipped.load(std::memory_order_acquire))
                realLeave(cs);
        }

        BOOL WINAPI try_enter(CRITICAL_SECTION* cs)
        {
            return cs == skipped.load(std::memory_order_acquire) ? TRUE : realTryEnter(cs);
        }

        template <typename Fn>
        bool hook(const char* name, Fn replacement, Fn& original)
        {
            original = reinterpret_cast<Fn>(iat::hook("kernel32.dll", name, reinterpret_cast<void*>(replacement)));
            return original != nullptr;
        }
    }

    bool install()
    {
        // Enter and leave first, so the lock is never entered through the
        // real function and left through ours
        const bool enterOk = hook("EnterCriticalSection", &enter, realEnter);
        const bool leaveOk = hook("LeaveCriticalSection", &leave, realLeave);
        hook("TryEnterCriticalSection", &try_enter, realTryEnter);
        if (!enterOk || !leaveOk)
        {
            logfile::line("Renderer lock: the exe does not import Enter/LeaveCriticalSection, left off");
            return false;
        }
        const bool initOk = hook("InitializeCriticalSection", &init, realInit);
        const bool spinOk = hook("InitializeCriticalSectionAndSpinCount", &init_spin, realInitSpin);
        if (!initOk && !spinOk)
        {
            logfile::line("Renderer lock: no InitializeCriticalSection import, left off");
            return false;
        }
        logfile::line("Renderer lock: watching for it (experimental)");
        return true;
    }

    bool active()
    {
        return skipped.load(std::memory_order_acquire) != nullptr;
    }
}
