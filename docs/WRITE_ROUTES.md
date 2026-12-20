# Every way the tracker writes to the game

Phase 7, item 9 (20 Dec 2026). The safety check of every route that changes a file the game reads, in one place.
CLAUDE.md's Safety section says which routes the owner has agreed to; this page says how each one writes, what
protects it, and which test proves it. Read it before adding a route or changing one.

## The routes

| Route | Where it writes | How the file goes in | Game closed | Record and Undo | Proved by |
|---|---|---|---|---|---|
| Make for the game, Lot maker, shared made items, photo Sims as saved Sims | Downloads\Sims 2 Tracker made, LotCatalog, SavedSims | `MadeFolder.save` (studio/dbpf_write.py): the gate's checks, then a temp file and a rename. The manifest notes the file as pending first, so a cut is tidied at start. Never over a file. | Checked first (`MadeFolder.game_open`) | Manifest; Undo removes it | test_write_faults MadeFolderFaults, test_madefiles, test_writer_prints |
| Songs | A station's folder in the game's Music folder | `MadeFolder.save_song`, the same way | Checked first | Manifest; Undo | test_write_faults SongFaults |
| Downloads: put aside, put back, rename, Undo | Downloads | `modchanges.Changes`. A record of Downloads first (snapshot.json), the step noted as pending, then moves. Never deletes: a file put aside is kept in the tracker's data. | Checked first, and between files during Undo | state.json; Undo, checked against the record | test_write_faults ModChangesFaults and ModChangesMoreFaults, test_modchanges |
| Updates and Mod The Sims downloads | Downloads | `Changes.install` for each file; the file it replaces is put aside first. A download goes in whole or not at all (`take_back`), and the room for all of it is checked first. | Checked first | As above | test_ccsources (whole or not at all, plain-words errors), test_write_faults |
| Versions and backups: restore, switch, fresh start | Neighborhoods | `hoodversions.Manager`. The journal (_in-progress.json) first, then whole-folder moves (`move_tree`). A swap item names the version to put back if it's cut short. | Checked first | Stored versions; "(before restoring)" zip | test_write_faults RestoreFaults and the switch and fresh-start tests, test_versions, test_recovery |
| TS2 Extender: install, update, Undo | The game's TSBin (Program Files through Windows' own prompt) | `modinstall.run_job`. A confirmed file list, every replaced file backed up with a manifest and journal, hashes checked after. | Checked first | Backups; Undo; recovered at start | test_modinstall |
| Tracker data the game never reads | The tracker's data folder | `safefile.write_bytes`: temp file, fsync, replace with retries | Not needed | Not needed | test_write_faults SafeFileFaults |
| Live link script and request file | The game's Lua\TS2Tracker.lua and TS2Tracker\want.txt | bridge.py | Checked for the script since 8.28 (owner, 20 Dec 2026); the request file is the Live link's own, read by the game while it runs | Removed by turning the link off | test_live, test_server (the Live link waits for the game to close) |

## What was tested (20 Dec 2026)

- **A cut at every step.** tests/test_write_faults.py stops each route at each of its file steps in turn: a power
  cut, a full disk, Windows refusing access (as with a read-only or OneDrive folder), and the folder vanishing. Each
  time, the old file or the new one is there, never neither, and starting again tidies what was left.
- **Put in, then Undo.** Each route's Undo leaves the folder byte-identical to its record from before.
- **Backups restore.** Every neighbourhood in the Legacy test copy was backed up and checked the way Restore unpacks
  it (`savebackup.restore_check`): 7 of 7 pass.
- **The game saving while the tracker works.** A script saved the neighbourhood files over and over for 90 seconds,
  in the game's own order (research r7: write a temp file, rename the old one aside, rename the temp file in, delete
  the old one), while the tracker read, watched and made backups. No game write failed and no file differed from the
  game's last write. The tracker's errors were all handled ones (a file missing mid-swap, a backup tried again).
- **The research list of crash damage.** Every writer's output passes the game's loader rules (dbpf), the deep
  check (cc_deep) and the gate's rules for written textures (gamegate, research r9).
- **Shares and online finds.** A Mod The Sims download is checked against Downloads before it goes in (conflicts,
  damage inside, the gate's memory gauge) and the player sees the result. A shared made item is made again from this
  PC's own game files, so it can't need content the PC doesn't have.

## Left for the owner

- Three files are deleted rather than kept, each after a copy is safe: the work folder after a good restore (the
  "(before restoring)" zip keeps the old one), a folder put aside on another drive after its copy was counted and
  sized (PARKED F4), and TS2 Extender's set-aside file after its backup was checked.

## Owner's answers (20 Dec 2026), built in 8.28

- The Live link script goes in, is updated or comes out only while the game is closed, with the same refusal as the
  other routes (`/api/gamemods` action "bridge").
- Undo in the Downloads check always asks first and names each file it puts back, the Undo in a message too.
- Make smaller holds each texture it changes to the rules above: power of two, every smaller size, DXT1 or DXT5, and
  no compressed part over 16 MB unpacked; the server checks the copy again before it goes in.
