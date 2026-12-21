# fo3_linux: reverse engineering notes

Everything at a fixed address is for Fallout3.exe 1.7.0.3 (FOSE runtime `0x01070030`), the build the Anniversary Patcher produces. The no-LIVE "ng" build (`0x01070031`) has every address shifted (FOSE's `GameRTTI_1_7_3ng.inl` differs from `GameRTTI_1_7_3.inl` on every line), so on it the plugin keeps to the parts that need no address: the tick fix and fast exit.

## Where the values come from

Fallout Stutter Remover 4.1.36 by SkyRanger-1: its `hooks.cpp` (`init_FO3_1_7_0_3`) and its default `sr_Fallout_Stutter_Remover.ini`. That is the only list of Fallout 3 hashtable sizes anyone published. Its code is not used; the values are.

## Imports (no addresses)

`common/iat.cpp` walks the exe's import directory to find `kernel32!GetTickCount` and the critical section functions. Stutter Remover hard coded the same slots for 1.7.0.3:

| Import | 1.7.0.3 slot |
|---|---|
| GetTickCount | 0x00D9B090 |
| InitializeCriticalSection | 0x00D9B094 |
| DeleteCriticalSection | 0x00D9B098 |
| EnterCriticalSection | 0x00D9B09C |
| LeaveCriticalSection | 0x00D9B0A0 |
| TryEnterCriticalSection | 0x00D9B108 |
| InitializeCriticalSectionAndSpinCount | 0x00D9B1AC |

If a debug log ever shows a different slot from `iat::slot()` on 1.7.0.3, the exe is not the one these notes describe.

## Hashtables

The game's NiTMap: vtable at +00, bucket count at +04, bucket array at +08, item count at +0C. Lookups take `hash % buckets`, and the tables never grow.

### Sizes in the code

Each table is built by code that pushes its bucket count and allocates `count * 4` bytes, so both numbers sit in the instruction stream as 32-bit operands. `addresses.cpp` groups every operand of one table; `hashtables.cpp` reads them all and writes the group only when every one holds its old value.

| Group (Stutter Remover's caller note) | Operands | Old | New |
|---|---|---|---|
| 0x498A04, 0x498A3A, 0x498A6B, 0x498AAC | 0x4989D2 (count), 0x4989D7, 0x498A0D, 0x498A3E, 0x498A73 (bytes) | 37 / 148 | 177 / 708 |
| 0x4C0B34 | 0x4C0B04 (bytes), 0x4C0B11 (count) | 148 / 37 | 708 / 177 |
| 0x505ADC, 0x505B29, 0x505BBA | 0x505AAA (count), 0x505AAF, 0x505AED, 0x505B92 (bytes) | 37 / 148 | 471 / 1884 |
| 0x61228D | 0x612256 (count), 0x61225B, 0x612298 (bytes) | 37 / 148 | 421 / 1684 |
| 0x6CE22C, 0x6CE25B | 0x6CFBC7, 0x6D0A52 | 5039 | 8339 |
| 0x82CEC2 | 0x82CE97 (bytes), 0x82CEA4 (count) | 236 / 59 | 1652 / 413 |
| 0x8A9364 | 0x8A9338 (bytes), 0x8A9346 (count) | 148 / 37 | 1084 / 271 |

`Fallout_3/tests/addresses_test.cpp` checks on Linux that every operand in a group is the count or four times the count, before and after.

### Live tables

Four tables already exist when FOSE loads the plugin. For these the bucket array is swapped for a bigger, empty one, only if the table still has its original bucket count, has an array, and holds nothing yet.

| Table | Address | Old | New |
|---|---|---|---|
| vtable 0xDBD2D0, through a pointer | 0x0106DD14 | 131213 | 161213 |
| vtable 0xEA96AC | 0x0106A3D8 | 37 | 5701 |
| vtable 0xEA970C | 0x0106A3C8 | 37 | 59 |
| vtable 0xDCD35C | 0x00F4FA78 | 37 | 493 |

### What changed from Stutter Remover

- **Groups are all or nothing.** Stutter Remover checked and wrote each operand on its own. If another patch had changed one operand of a table, it would still rewrite the others and leave a bucket count that disagrees with the array size it allocates: memory past the end of the array. Here a group is written whole or skipped whole.
- **8333 and 8339.** Stutter Remover gave 0x6CFBC7 the size 8333 and 0x6D0A52 the size 8339, both "callers 0x6CE22C and 0x6CE25B". If those are two sides of one table, the mismatch would index past the array, so both get 8339 here. If they are two tables, either size is fine.
- **The game's heap.** Live tables got their new array from `malloc`. If the game ever frees that array (on a teardown it reaches), it frees it through its own heap, which does not own `malloc` memory. Here the array comes from `FormHeap_Allocate` (0x00401000, the function FOSE itself calls on every 1.x build), so the game can free it like any other. The old, empty array is left alone rather than freed, as Stutter Remover did.
- **No-op entries dropped.** 1001 to 1001, 4001 to 4001, and the 8-bit 37 to 37 operand at 0x6CFBF7 changed nothing.

## Renderer lock

Stutter Remover's override list names three locks by the return address of the `InitializeCriticalSection` call that creates them:

| Return address | Lock | Its recommendation |
|---|---|---|
| 0x00828509 | Renderer+0x180 | suppress |
| 0x008284F7 | Renderer+0x80 | fair or suppress |
| 0x0086E55A | memory manager | stagger |

fo3_linux only offers the first, off by default. It watches the game's initialize imports, records the lock created from 0x828509, and from then on enter, try-enter and leave on that one lock do nothing. If the renderer is created before FOSE loads the plugin, the lock is never seen; the log then never shows "Renderer lock: created", and the option does nothing.

## Fast exit

FOSE dispatches `kMessage_ExitGame` (quit from a menu) and `kMessage_ExitGame_Console` (`qqq`) from its own hooks. fo3_linux listens for both, runs `con_SaveINI` through FOSE's console interface (what the game does on a normal exit), gives the timer resolution back, and calls `TerminateProcess`. This is Stutter Remover's `bFastExit`, which never had a Fallout 3 hook point (`Hook_ExitPath` was unset for 1.7.0.3); FOSE's messages give it one without an address.

## Tick fix

Stutter Remover replaced `GetTickCount` with `timeGetTime` minus a bias, plus `timeBeginPeriod(1)`. fo3_linux uses the performance counter instead: it does not depend on the timer resolution being granted, it is exact over any uptime (whole seconds and the remainder are converted apart, so nothing overflows), and it starts from the real tick count so the game never sees a jump. `Fallout_3/tests/tick_math_test.cpp` checks the arithmetic on Linux, including that 60 FPS frames always measure 16 or 17 ms.
