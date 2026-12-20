// Bigger hashtables. Fallout 3 sizes many of its lookup tables for a much
// smaller game than it ships, never grows them, and so walks long chains on
// every lookup once the data is loaded. This gives the tables Stutter
// Remover tuned a larger bucket count, checking each address first.
#pragma once

namespace hashtables
{
    struct Counts
    {
        int groups_written = 0;
        int groups_skipped = 0;
        int live_resized = 0;
        int live_skipped = 0;
    };

    Counts apply();
}
