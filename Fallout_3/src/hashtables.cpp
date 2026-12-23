#include "hashtables.hpp"

#include "addresses.hpp"
#include "log.hpp"
#include "patch.hpp"

#include <cstring>

namespace hashtables
{
    namespace
    {
        // The game's NiTMap layout, as Stutter Remover mapped it
        struct Table
        {
            void** vtable;           // 00
            std::uint32_t buckets;   // 04
            void** bucket_array;     // 08
            std::uint32_t items;     // 0C
        };

        using Allocate = void*(__cdecl*)(std::uint32_t);

        bool group_matches(const addr::SizeGroup& g)
        {
            for (std::size_t i = 0; i < g.count; ++i)
            {
                const auto& op = g.operands[i];
                std::uint32_t found = 0;
                if (!patch::read_uint(op.address, op.bits, found) || found != op.old_size)
                {
                    logfile::line("Hashtables: %s skipped, 0x%08X holds %u, expected %u",
                        g.name, static_cast<unsigned>(op.address), found, op.old_size);
                    return false;
                }
            }
            return true;
        }

        // Every size in a group belongs to one table, so a group that cannot
        // be written whole is put back whole
        bool write_group(const addr::SizeGroup& g)
        {
            for (std::size_t i = 0; i < g.count; ++i)
            {
                const auto& op = g.operands[i];
                const auto result = patch::write_if(op.address, op.bits, op.old_size, op.new_size);
                if (result == patch::Result::Written)
                    continue;
                logfile::line("Hashtables: %s put back, 0x%08X %s", g.name, static_cast<unsigned>(op.address), patch::describe(result));
                while (i-- > 0)
                    patch::write_if(g.operands[i].address, g.operands[i].bits, g.operands[i].new_size, g.operands[i].old_size);
                return false;
            }
            return true;
        }

        bool resize_live(const addr::LiveTable& t)
        {
            std::uint32_t at = static_cast<std::uint32_t>(t.address);
            if (t.indirect && !patch::read_uint(t.address, 32, at))
                return false;
            if (!at)
            {
                logfile::line("Hashtables: %s skipped, not created yet", t.name);
                return false;
            }
            std::uint32_t buckets = 0, array = 0, items = 0;
            if (!patch::read_uint(at + 4, 32, buckets) || !patch::read_uint(at + 8, 32, array) || !patch::read_uint(at + 12, 32, items))
            {
                logfile::line("Hashtables: %s skipped, cannot read it", t.name);
                return false;
            }
            if (buckets != t.old_buckets || !array || items)
            {
                logfile::line("Hashtables: %s skipped (%u buckets, %u items, expected %u and empty)",
                    t.name, buckets, items, t.old_buckets);
                return false;
            }
            // Allocated from the game's own heap, so the game can free it
            // later like any other bucket array. Stutter Remover used malloc.
            auto allocate = reinterpret_cast<Allocate>(addr::FormHeap_Allocate);
            const std::uint32_t bytes = t.new_buckets * 4;
            void* fresh = allocate(bytes);
            if (!fresh)
            {
                logfile::line("Hashtables: %s skipped, the game heap refused %u bytes", t.name, bytes);
                return false;
            }
            std::memset(fresh, 0, bytes);
            auto* table = reinterpret_cast<Table*>(at);
            table->bucket_array = static_cast<void**>(fresh);
            table->buckets = t.new_buckets;
            return true;
        }
    }

    Counts apply()
    {
        Counts c;
        for (std::size_t g = 0; g < addr::size_group_count; ++g)
        {
            const auto& group = addr::size_groups[g];
            if (!group_matches(group))
            {
                ++c.groups_skipped;
                continue;
            }
            if (!write_group(group))
            {
                ++c.groups_skipped;
                continue;
            }
            ++c.groups_written;
            logfile::debug_line("Hashtables: %s resized", group.name);
        }
        for (std::size_t i = 0; i < addr::live_table_count; ++i)
        {
            const auto& t = addr::live_tables[i];
            if (resize_live(t))
            {
                ++c.live_resized;
                logfile::debug_line("Hashtables: %s now has %u buckets", t.name, t.new_buckets);
            }
            else
                ++c.live_skipped;
        }
        logfile::line("Hashtables: %d of %d code sizes changed, %d of %d live tables resized",
            c.groups_written, c.groups_written + c.groups_skipped, c.live_resized, c.live_resized + c.live_skipped);
        return c;
    }
}
