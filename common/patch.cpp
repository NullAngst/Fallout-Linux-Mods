#include "patch.hpp"

#include <windows.h>
#include <cstring>

namespace patch
{
    bool write(void* address, const void* data, std::size_t size)
    {
        DWORD old = 0;
        if (!VirtualProtect(address, size, PAGE_EXECUTE_READWRITE, &old))
            return false;
        std::memcpy(address, data, size);
        DWORD unused = 0;
        VirtualProtect(address, size, old, &unused);
        FlushInstructionCache(GetCurrentProcess(), address, size);
        return true;
    }

    namespace
    {
        bool readable(std::uintptr_t address, std::size_t size)
        {
            MEMORY_BASIC_INFORMATION info{};
            if (!VirtualQuery(reinterpret_cast<void*>(address), &info, sizeof(info)))
                return false;
            if (info.State != MEM_COMMIT || (info.Protect & (PAGE_NOACCESS | PAGE_GUARD)))
                return false;
            const auto end = reinterpret_cast<std::uintptr_t>(info.BaseAddress) + info.RegionSize;
            return address + size <= end;
        }
    }

    bool read_uint(std::uintptr_t address, int bits, std::uint32_t& out)
    {
        const std::size_t size = static_cast<std::size_t>(bits / 8);
        if ((bits != 8 && bits != 16 && bits != 32) || !readable(address, size))
            return false;
        out = 0;
        std::memcpy(&out, reinterpret_cast<const void*>(address), size);
        return true;
    }

    Result write_if(std::uintptr_t address, int bits, std::uint32_t expected, std::uint32_t value, std::uint32_t* found)
    {
        if (bits != 8 && bits != 16 && bits != 32)
            return Result::BadWidth;
        if (bits < 32 && value >= (1u << bits))
            return Result::BadWidth;
        std::uint32_t current = 0;
        if (!read_uint(address, bits, current))
            return Result::Unreadable;
        if (found)
            *found = current;
        if (current != expected)
            return Result::Mismatch;
        return write(reinterpret_cast<void*>(address), &value, static_cast<std::size_t>(bits / 8)) ? Result::Written : Result::Unreadable;
    }

    const char* describe(Result r)
    {
        switch (r)
        {
        case Result::Written: return "written";
        case Result::Mismatch: return "skipped, the address holds something else";
        case Result::Unreadable: return "skipped, the address cannot be read";
        case Result::BadWidth: return "skipped, bad width or value";
        }
        return "?";
    }
}
