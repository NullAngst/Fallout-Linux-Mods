// The arithmetic behind the tick fix, kept free of Windows so the Linux test
// build can check it.
//
// The game reads GetTickCount for its frame time. That count moves in steps
// of about 15.6 ms (the 64 Hz system tick, on Windows and on current Wine
// alike), so at 60 FPS most frames measure 15 or 16 ms but every few frames
// one measures 31: the "64 Hz microstutter". The replacement counts
// milliseconds from the high resolution performance counter instead, starting
// from the real GetTickCount value so the game sees no jump.
#pragma once

#include <cstdint>

namespace tick_math
{
    // Milliseconds for a performance counter reading: start_ms plus the
    // counts elapsed since start_counter, converted at frequency counts per
    // second. Wraps at 2^32 like GetTickCount. Exact for any uptime: whole
    // seconds and the remainder are converted separately, so the product
    // never overflows 64 bits.
    inline std::uint32_t ms_at(std::uint32_t start_ms, std::int64_t start_counter, std::int64_t frequency, std::int64_t counter)
    {
        if (frequency <= 0)
            return start_ms;
        std::int64_t elapsed = counter - start_counter;
        if (elapsed < 0)
            elapsed = 0;
        const std::int64_t whole = elapsed / frequency;
        const std::int64_t rest = elapsed % frequency;
        const std::int64_t ms = whole * 1000 + (rest * 1000) / frequency;
        return start_ms + static_cast<std::uint32_t>(ms);
    }
}
