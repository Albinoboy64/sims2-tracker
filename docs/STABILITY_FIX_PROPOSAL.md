# Fixing graphics memory and the 4 GB flag: proposal (not built)

**Decided 12 Dec 2026: (a).** The owner chose to keep the instructions only. Nothing here is to be built.

Game stability already tells the player when the game can only use 2 GB, or when its graphics memory is wrong, and
says how to fix it. This is about whether the tracker should make those fixes itself. It would write game files, so
it needs the owner's yes first (CLAUDE.md "Safety").

## What it would do

**1. Let the game use 4 GB.** Only for the Ultimate Collection and disc copies. The Legacy Collection's program
already has the flag.
- It would change one bit in `Sims2EP9.exe`: bit 0x0020 of the program header's Characteristics field, plus the
  header's checksum. This is what the usual "4GB Patch" tool does.
- It would only run when the player clicks, with the game closed.
- The program sits in Program Files, so Windows' own administrator prompt would ask first.
- It would follow the same steps as installing TS2 Extender (`modinstall.py`):
  - a confirmed list of what changes;
  - a backup copy of the program with its fingerprint;
  - a record of each step, so a half-finished change is put right when the tracker next starts;
  - the fingerprint checked again afterwards;
  - Undo.

**2. Set graphics memory.** The fix is a setting in Graphics Rules Maker, which players install themselves and the
check already names. The tracker would either change Graphics Rules Maker's files for the player, or open the
right folder and say which setting to change.

## What could go wrong

- An EA app Repair puts the original program back, which undoes part 1. The tracker would notice and say so, as
  the check already does.
- Some antivirus programs flag a game program that has been changed.
- If the write went wrong, the game wouldn't start until Undo. A backup and a fingerprint check make that unlikely,
  but not impossible.
- Different releases of the program differ. The tracker would have to refuse any program it doesn't recognise.
- Part 1 can't be tested on this PC. There's no Ultimate Collection copy here, and the Legacy copy already has the
  flag. It could only be tried on made-up files until someone tests it on a copy of the Ultimate Collection.
- Part 2 depends on another tool's file layout, which can change with any of its updates. The tracker has no test
  copy of Graphics Rules Maker's files.

## Recommendation

Build neither for now. Keep the plain instructions, which already say what to do and link to the sources.

- Part 1 would help only Ultimate Collection and disc players, and it can't be tested here.
- Part 2 would mean writing another tool's settings.

If the owner wants part 1 anyway, the safest way is to build it switched off. It would be checked on made-up
programs only and stay off until an in-game test on a copy of the Ultimate Collection passes, as Studio's items
did.

## Decision needed

- (a) Keep the instructions only (recommended).
- (b) Build part 1 switched off, waiting for an in-game test on an Ultimate Collection copy.
- (c) Build both.
