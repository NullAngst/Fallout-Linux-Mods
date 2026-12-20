// Tick fix: the game's GetTickCount import answers in whole milliseconds
// from the performance counter (tick_math.hpp says why), and the system
// timer is asked for resolution_ms so Sleep and frame pacing wake on time.
#pragma once

namespace tickfix
{
    // Returns false when the exe does not import GetTickCount.
    bool install(int resolution_ms);

    // Gives the timer resolution back. Safe to call more than once.
    void release();
}
