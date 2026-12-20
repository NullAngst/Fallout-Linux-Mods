// Experimental, off by default: the renderer's lock at Renderer+0x180 is
// never taken. Stutter Remover found most of its Fallout 3 gain here, and it
// is also the part reported to crash some systems since a Windows 10 update.
// It has not been tested under Wine, which is why it stays opt-in.
//
// How: the game's InitializeCriticalSection imports are watched, the lock is
// recognised by the address it was set up from, and from then on entering
// and leaving that one lock does nothing. Every other lock is untouched.
#pragma once

namespace renderer_lock
{
    bool install();

    // True once the renderer has created the lock and it is being skipped
    bool active();
}
