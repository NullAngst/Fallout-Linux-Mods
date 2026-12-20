// Writing to the game's memory, with a check first.
//
// Every patch at a fixed address says what it expects to find there. When
// the bytes differ (another exe build, another mod got there first) the
// patch is skipped and logged instead of written over something unknown.
#pragma once

#include <cstddef>
#include <cstdint>

namespace patch
{
    // Copies size bytes to address, lifting page protection for the write.
    bool write(void* address, const void* data, std::size_t size);

    // Reads an unsigned value of width bits (8, 16 or 32) at address.
    // Returns false when the memory cannot be read.
    bool read_uint(std::uintptr_t address, int bits, std::uint32_t& out);

    // Writes value of width bits at address only when it currently holds
    // expected. Returns what happened, for the log.
    enum class Result
    {
        Written,
        Mismatch,     // the address held something else; nothing written
        Unreadable,   // not mapped or not readable
        BadWidth,     // bits not 8, 16 or 32, or value too large for it
    };
    Result write_if(std::uintptr_t address, int bits, std::uint32_t expected, std::uint32_t value, std::uint32_t* found = nullptr);

    const char* describe(Result r);
}
