// The parts of the FOSE plugin interface this repo's plugins use, declared
// here so the build needs no FOSE source tree. These match FOSE 1.2 and 1.3
// (PluginAPI.h in FOSE's own source); FOSE keeps them stable across versions.
//
// FOSE calls two exported functions in every DLL under Data\fose\plugins:
//   bool FOSEPlugin_Query(const FOSEInterface*, PluginInfo*)  - fill in info, say yes or no
//   bool FOSEPlugin_Load(const FOSEInterface*)                - start working
#pragma once

#include <cstdint>

namespace fose
{
    using PluginHandle = std::uint32_t;

    // FOSEInterface::QueryInterface ids
    enum : std::uint32_t
    {
        kInterface_Console = 0,
        kInterface_Serialization = 1,
        kInterface_StringVar = 2,
        kInterface_IO = 3,
        kInterface_Messaging = 4,
        kInterface_CommandTable = 5,
    };

    // Runtime versions FOSE reports. 1.7.0.3 is what the Fallout Anniversary
    // Patcher turns every current Steam, GOG and Epic copy into; "ng" is the
    // older no-Live build some stores sold before that.
    constexpr std::uint32_t kRuntime_1_7_0_3 = 0x01070030;
    constexpr std::uint32_t kRuntime_1_7_0_3_ng = 0x01070031;

    struct Interface
    {
        std::uint32_t foseVersion;
        std::uint32_t runtimeVersion;
        std::uint32_t editorVersion;
        std::uint32_t isEditor;
        bool (*RegisterCommand)(void* info);
        void (*SetOpcodeBase)(std::uint32_t opcode);
        void* (*QueryInterface)(std::uint32_t id);
        PluginHandle (*GetPluginHandle)();
        bool (*RegisterTypedCommand)(void* info, std::uint32_t returnType);
        const char* (*GetRuntimeDirectory)();
        std::uint32_t isNogore;
    };

    struct PluginInfo
    {
        enum : std::uint32_t
        {
            kInfoVersion = 1
        };
        std::uint32_t infoVersion;
        const char* name;
        std::uint32_t version;
    };

    struct ConsoleInterface
    {
        std::uint32_t version;
        void (*RunScriptLine)(const char* line);
    };

    struct MessagingInterface
    {
        struct Message
        {
            const char* sender;
            std::uint32_t type;
            std::uint32_t dataLen;
            void* data;
        };
        using EventCallback = void (*)(Message* msg);

        enum : std::uint32_t
        {
            kMessage_PostLoad = 0,
            kMessage_ExitGame = 1,          // quit to the desktop from a menu
            kMessage_ExitToMainMenu = 2,
            kMessage_LoadGame = 3,
            kMessage_SaveGame = 4,
            kMessage_Precompile = 5,
            kMessage_PreLoadGame = 6,
            kMessage_ExitGame_Console = 7,  // the qqq console command
            kMessage_PostLoadGame = 8,
            kMessage_PostPostLoad = 9,
        };

        std::uint32_t version;
        bool (*RegisterListener)(PluginHandle listener, const char* sender, EventCallback handler);
        bool (*Dispatch)(PluginHandle sender, std::uint32_t type, void* data, std::uint32_t dataLen, const char* receiver);
    };
}
