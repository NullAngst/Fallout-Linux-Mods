#include "addresses.hpp"

namespace addr
{
    namespace
    {
        // Stutter Remover's list for 1.7.0.3, regrouped by table. Its two
        // entries that changed nothing (1001 to 1001 and 4001 to 4001) and
        // its 8-bit 37 to 37 entry are left out.
        constexpr SizeOperand g498[] = {
            {0x004989D2, 32, 37, 177},
            {0x004989D7, 32, 148, 708},
            {0x00498A0D, 32, 148, 708},
            {0x00498A3E, 32, 148, 708},
            {0x00498A73, 32, 148, 708},
        };
        constexpr SizeOperand g4C0[] = {
            {0x004C0B04, 32, 148, 708},
            {0x004C0B11, 32, 37, 177},
        };
        constexpr SizeOperand g505[] = {
            {0x00505AAA, 32, 37, 471},
            {0x00505AAF, 32, 148, 1884},
            {0x00505AED, 32, 148, 1884},
            {0x00505B92, 32, 148, 1884},
        };
        constexpr SizeOperand g612[] = {
            {0x00612256, 32, 37, 421},
            {0x0061225B, 32, 148, 1684},
            {0x00612298, 32, 148, 1684},
        };
        // Stutter Remover gave these two 8333 and 8339. They are listed as
        // the same callers, so both get the same size here.
        constexpr SizeOperand g6CF[] = {
            {0x006CFBC7, 32, 5039, 8339},
            {0x006D0A52, 32, 5039, 8339},
        };
        constexpr SizeOperand g82C[] = {
            {0x0082CE97, 32, 236, 1652},
            {0x0082CEA4, 32, 59, 413},
        };
        constexpr SizeOperand g8A9[] = {
            {0x008A9338, 32, 148, 1084},
            {0x008A9346, 32, 37, 271},
        };
    }

    const SizeGroup size_groups[] = {
        {"table built near 0x498A04", g498, sizeof(g498) / sizeof(g498[0])},
        {"table built near 0x4C0B34", g4C0, sizeof(g4C0) / sizeof(g4C0[0])},
        {"table built near 0x505ADC", g505, sizeof(g505) / sizeof(g505[0])},
        {"table built near 0x61228D", g612, sizeof(g612) / sizeof(g612[0])},
        {"tables built near 0x6CE22C", g6CF, sizeof(g6CF) / sizeof(g6CF[0])},
        {"table built near 0x82CEC2", g82C, sizeof(g82C) / sizeof(g82C[0])},
        {"table built near 0x8A9364", g8A9, sizeof(g8A9) / sizeof(g8A9[0])},
    };
    const std::size_t size_group_count = sizeof(size_groups) / sizeof(size_groups[0]);

    const LiveTable live_tables[] = {
        {"form table (vtable 0xDBD2D0)", 0x0106DD14, true, 131213, 161213},
        {"table at 0x106A3D8 (vtable 0xEA96AC)", 0x0106A3D8, false, 37, 5701},
        {"table at 0x106A3C8 (vtable 0xEA970C)", 0x0106A3C8, false, 37, 59},
        {"table at 0xF4FA78 (vtable 0xDCD35C)", 0x00F4FA78, false, 37, 493},
    };
    const std::size_t live_table_count = sizeof(live_tables) / sizeof(live_tables[0]);
}
