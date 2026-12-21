// Linux test for the tick fix arithmetic. No game or Windows needed.
#include "tick_math.hpp"

#include <cstdio>
#include <cstdlib>

static int failures = 0;

static void expect(bool ok, const char* what)
{
    if (!ok)
    {
        std::printf("FAIL %s\n", what);
        ++failures;
    }
}

int main()
{
    using tick_math::ms_at;
    const std::int64_t f = 10'000'000; // a common QPC frequency

    expect(ms_at(5000, 100, f, 100) == 5000, "no time passed keeps the start value");
    expect(ms_at(5000, 0, f, f) == 6000, "one second adds 1000 ms");
    expect(ms_at(0, 0, f, f / 1000) == 1, "one millisecond is visible");
    expect(ms_at(0, 0, f, f / 1000 - 1) == 0, "just under one millisecond rounds down");
    expect(ms_at(0, 0, f, 16 * f / 1000) == 16, "16 ms reads as 16, not a 15.6 ms step");

    // Every frame of a steady 60 FPS reads 16 or 17 ms apart, never 31
    std::uint32_t last = ms_at(0, 0, f, 0);
    bool steady = true;
    for (int frame = 1; frame <= 600; ++frame)
    {
        const std::uint32_t now = ms_at(0, 0, f, frame * f / 60);
        const std::uint32_t delta = now - last;
        if (delta < 16 || delta > 17)
            steady = false;
        last = now;
    }
    expect(steady, "60 FPS frames measure 16 or 17 ms");

    // Wraps like GetTickCount after 49.7 days, without overflow on the way
    const std::uint32_t near_wrap = 0xFFFFFF00u;
    expect(ms_at(near_wrap, 0, f, f) == static_cast<std::uint32_t>(near_wrap + 1000u), "wraps at 2^32");
    const std::int64_t year = 365LL * 24 * 3600 * f;
    expect(ms_at(0, 0, f, year) == static_cast<std::uint32_t>(365ULL * 24 * 3600 * 1000), "a year of uptime stays exact");

    expect(ms_at(42, 0, 0, 12345) == 42, "zero frequency is handled");
    expect(ms_at(42, 1000, f, 10) == 42, "a counter that goes backwards never goes back in time");

    if (failures)
        return EXIT_FAILURE;
    std::printf("tick_math: all checks passed\n");
    return EXIT_SUCCESS;
}
