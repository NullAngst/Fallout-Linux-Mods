// Import address table hooks on the game executable.
//
// The game calls Windows functions such as GetTickCount through a table of
// pointers in its own image. Swapping one pointer redirects every call the
// game makes, and only the game's: other DLLs and Wine keep the real one.
// The table is found by walking the PE headers, so no game addresses are
// needed and it works on any build of the exe.
#pragma once

namespace iat
{
    // Replaces the game executable's import of dll!function with replacement.
    // The original goes to *original (when given) before the swap, so a
    // replacement that calls it can run at once. False when the exe does not
    // import the function. dll is matched without regard to case.
    bool hook(const char* dll, const char* function, void* replacement, void** original);

    // The address of the table slot for dll!function, or nullptr. For logs.
    void** slot(const char* dll, const char* function);
}
