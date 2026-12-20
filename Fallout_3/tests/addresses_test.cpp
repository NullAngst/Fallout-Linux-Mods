// Linux test for the address table: every group must describe one table
// consistently, or a resize could leave a bucket count that disagrees with
// its array size. No game needed.
#include "addresses.hpp"

#include <cstdio>
#include <cstdlib>
#include <set>

int main()
{
    int failures = 0;
    std::set<std::uintptr_t> seen;
    for (std::size_t g = 0; g < addr::size_group_count; ++g)
    {
        const auto& group = addr::size_groups[g];
        // In each group the smallest old size is the bucket count n; every
        // operand must be n or the array's byte size 4n, before and after
        std::uint32_t count_old = 0xFFFFFFFFu, count_new = 0;
        for (std::size_t i = 0; i < group.count; ++i)
        {
            const auto& op = group.operands[i];
            if (!seen.insert(op.address).second)
            {
                std::printf("FAIL %s: 0x%08X listed twice\n", group.name, static_cast<unsigned>(op.address));
                ++failures;
            }
            if (op.bits != 32 || op.new_size == op.old_size)
            {
                std::printf("FAIL %s: 0x%08X changes nothing or is not 32-bit\n", group.name, static_cast<unsigned>(op.address));
                ++failures;
            }
            if (op.old_size < count_old)
            {
                count_old = op.old_size;
                count_new = op.new_size;
            }
        }
        for (std::size_t i = 0; i < group.count; ++i)
        {
            const auto& op = group.operands[i];
            const bool is_count = op.old_size == count_old && op.new_size == count_new;
            const bool is_bytes = op.old_size == count_old * 4 && op.new_size == count_new * 4;
            if (!is_count && !is_bytes)
            {
                std::printf("FAIL %s: 0x%08X (%u to %u) does not match the group's count %u to %u\n", group.name,
                    static_cast<unsigned>(op.address), op.old_size, op.new_size, count_old, count_new);
                ++failures;
            }
        }
    }
    for (std::size_t i = 0; i < addr::live_table_count; ++i)
    {
        const auto& t = addr::live_tables[i];
        if (t.new_buckets <= t.old_buckets)
        {
            std::printf("FAIL %s: does not grow\n", t.name);
            ++failures;
        }
    }
    if (failures)
        return EXIT_FAILURE;
    std::printf("addresses: %zu groups and %zu live tables consistent\n", addr::size_group_count, addr::live_table_count);
    return EXIT_SUCCESS;
}
