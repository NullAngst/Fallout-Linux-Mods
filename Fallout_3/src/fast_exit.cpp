#include "fast_exit.hpp"

#include "log.hpp"

#include <windows.h>

namespace fast_exit
{
    namespace
    {
        fose::ConsoleInterface* console = nullptr;
        void (*beforeExit)() = nullptr;

        void on_message(fose::MessagingInterface::Message* msg)
        {
            if (!msg)
                return;
            if (msg->type != fose::MessagingInterface::kMessage_ExitGame &&
                msg->type != fose::MessagingInterface::kMessage_ExitGame_Console)
                return;
            // The game writes its ini on a normal exit; do the same first
            if (console && console->RunScriptLine)
                console->RunScriptLine("con_SaveINI");
            if (beforeExit)
                beforeExit();
            logfile::line("Fast exit: ending the process");
            TerminateProcess(GetCurrentProcess(), 0);
        }
    }

    bool install(const fose::Interface* fose, fose::PluginHandle self, void (*on_exit)())
    {
        beforeExit = on_exit;
        console = static_cast<fose::ConsoleInterface*>(fose->QueryInterface(fose::kInterface_Console));
        auto* messaging = static_cast<fose::MessagingInterface*>(fose->QueryInterface(fose::kInterface_Messaging));
        if (!messaging || !messaging->RegisterListener || !messaging->RegisterListener(self, "FOSE", &on_message))
        {
            logfile::line("Fast exit: FOSE has no messaging interface, left off");
            return false;
        }
        if (!console)
            logfile::line("Fast exit: no console interface, the ini is left to the game");
        logfile::line("Fast exit: on");
        return true;
    }
}
