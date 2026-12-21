// Every fixed address in Fallout3.exe that fo3_linux touches, for 1.7.0.3:
// the build the Fallout Anniversary Patcher produces from current Steam, GOG
// and Epic copies, and the one FOSE 1.3 supports. Nothing else in the plugin
// holds an address.
//
// The hashtable sizes and the renderer lock come from Fallout Stutter Remover
// 4.1.36 by SkyRanger-1 (its sr_Fallout_Stutter_Remover.ini and hooks.cpp),
// which found them. RE_NOTES.md says what each one is and what changed here.
#pragma once

#include <cstddef>
#include <cstdint>

namespace addr
{
    // Game heap allocation, the function FOSE itself calls for every 1.x
    // build: void* __cdecl FormHeap_Allocate(std::uint32_t size)
    constexpr std::uintptr_t FormHeap_Allocate = 0x00401000;

    // A size written into the code as an instruction's operand: a hashtable's
    // bucket count, or that count times 4 for the bucket array's byte size.
    struct SizeOperand
    {
        std::uintptr_t address;
        int bits;            // operand width: 8, 16 or 32
        std::uint32_t old_size;
        std::uint32_t new_size;
    };

    // One table: every operand that has to change together. If any operand
    // does not hold its old size, none are written, so a table never gets a
    // bucket count that disagrees with its array size.
    struct SizeGroup
    {
        const char* name;
        const SizeOperand* operands;
        std::size_t count;
    };

    // A table that already exists when the plugin loads, reached through a
    // global. indirect: the global holds a pointer to the table.
    struct LiveTable
    {
        const char* name;
        std::uintptr_t address;
        bool indirect;
        std::uint32_t old_buckets;
        std::uint32_t new_buckets;
    };

    extern const SizeGroup size_groups[];
    extern const std::size_t size_group_count;

    extern const LiveTable live_tables[];
    extern const std::size_t live_table_count;

    // Return address of the InitializeCriticalSection call that sets up the
    // renderer's lock at Renderer+0x180. Stutter Remover's notes say most of
    // its gain on Fallout 3 came from skipping this lock.
    constexpr std::uintptr_t RendererLockInitCaller = 0x00828509;
}
