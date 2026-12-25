# Game stability check: proposal (12 Dec 2026)

Your request: "warn users when their game is unstable, and give clear reasons for crashes or pink soup, without
affecting performance or stability, tied into the mod checker."

**Built and released in 7.85.** This is the design as it was agreed, kept for its reasons. Mock-ups are in
`docs/stability-proposal/mockups.html` (and `all.png`).

## In short

- A **Game stability** summary at the top of the **Downloads check**: one line for each thing that can make the game
  crash or show pink soup, each saying whether it's fine, how sure the tracker is, and what to do.
- **The last crash, explained.** The game writes its own crash report when it closes with an error. The tracker reads
  it and says, in plain words, where it happened, whether the game ran out of memory, which mods were running, and
  what changed in Downloads just before.
- **Pink soup.** New this year: the community found that most pink soup on 64-bit Windows comes from a check in the
  game itself once it can use 4 GB, and TS2 Extender (0.8.0 and later) fixes it. So the tracker checks for that fix
  first, then reads the game's config log for graphics memory set wrongly (too high for Graphics Rules Maker, or the
  game's 32 MB fallback). The Ultimate Collection and the Legacy Collection are treated differently, because they
  work differently.
- **Today** shows a card only after a crash. The **Save check** links to the crash when it happened in that
  neighbourhood, and the stability summary links back to the Save check.
- **It only reads.** It never changes the game, its settings or graphics files. Every fix is a plain instruction, or
  an existing tracker button (Set aside, Load last, TS2 Extender in Live) you click yourself.
- **Nothing runs inside the game.** The reading is a few small text files and one 4 KB look at the game's program
  file. It happens when you open the Downloads check and after the game closes, never while you play.

## What the tracker can read (found on this PC)

| File | Where | What's in it | Used for |
|---|---|---|---|
| `<PC name>-config-log.txt` | `Documents\EA Games\<game>\Logs` | Written by the game each time it starts: graphics card, the graphics memory it decided on, Graphics Rules Maker's settings if used | Graphics memory |
| `Sims2Exception <date> <time>.txt` (+ `.mdmp`) | same `Logs` folder | Written when the game crashes: the time, error code, memory in use, neighbourhood and lot, every program part loaded, where it stopped | The last crash |
| `ObjectError_<lot>_t<n>.txt` | same `Logs` folder | Written when an object hits an error with testing cheats on | Later (see the end) |
| `CustomContentObjects.txt` | same `Logs` folder | The game's own list of packages that change its behaviour | A cross-check of global mods |
| `Sims2EP9.exe` (first 4 KB) | the game folder | Whether it may use 4 GB of memory (the "large address" flag) | Memory limit, pink soup |
| File names next to the game | the game folder's `TSBin` (and `TSBin\mods`) | TS2 Extender (version, as now), TS2MemCapRemover, DXVK | Pink soup |
| `Graphics Rules.sgr` | the game folder, `TSData\Res\Config` | How the game works out graphics memory | The rules behind the graphics memory warnings (read once for research; the app doesn't need to read it) |

Seen on this PC: the Ultimate Collection's user folder has a real crash report from 30 November (at start-up, 148 MB
in use, not memory) and a config log with Graphics Rules Maker set to 12,010 MB. The Legacy Collection's log says the
RTX 4070 is "NOT FOUND IN DATABASE", which on the Legacy Collection does no harm (below). The Legacy program has the
4 GB flag set and contains the same crash report and object error file names, so it writes the same files.

The `AppErrors.log` and `AudioErrors.log` files aren't used: on the Legacy Collection they're thousands of sound
errors from EA's own files, even in a game that plays fine, so they would only scare.

## Each warning, its source, and how sure it is

How sure, in the app's words:
- **Sure**: read straight from the game's own files, or worked out from them with simple arithmetic.
- **Likely**: what well-known community guides agree on.
- **Possible**: worth trying, but the evidence is thin. Never shown as a problem, only "For your information".

| # | Warning | Edition | How it's found | Source | How sure |
|---|---|---|---|---|---|
| G1 | **The pink soup fix isn't installed** (the game uses 4 GB but has no fix) | All on 64-bit Windows | The 4 GB flag (below), and TS2 Extender's version (0.8.0 or later) or TS2MemCapRemover next to the game | [TS2MemCapRemover](https://github.com/spockthewok/TS2MemCapRemover) (April 2026: the game stops drawing things kept above 2 GB once it may use 4 GB); [TS2 Extender](https://github.com/LazyDuchess/TS2-Extender) 0.8.0 "fixes pink flashing" | Likely (one author's finding, adopted by a second) |
| G2 | Graphics Rules Maker's texture memory set above 4,095 MB | Ultimate, discs | Config log: the Graphics Rules Maker block, and the memory the game ended up with | The game's own Graphics Rules (MB × 1024 × 1024 in a 32-bit number: 12,010 became 3,818 here); 2,048 recommended by [PF's Sims 2](https://pforestsims.tumblr.com/post/811355004087697408/poll-ts2-dxvk) (2026), Leefish (2022) and DXVK's own 2,048 cap | Sure it's over; Likely that 2,048 is best |
| G3 | The game thinks the card has 32 MB | Ultimate, discs | Config log: `Texture memory: 32MB <<OVERRIDE>>` | The game's Graphics Rules ("force to 32MB"); [SimsWiki](https://simswiki.info/wiki.php?title=Graphics_Rules_%28for_The_Sims_2%29) | Sure |
| G4 | Texture memory very low or very high for the card (0, 512 or less on a big card; 4,096 on built-in graphics) | Ultimate, discs | Config log | PF's Sims 2 (2026); the osab setup guide (built-in graphics: 512-1,024) | Likely |
| G5 | "Not found in database" | Legacy | Config log | Legacy's Graphics Rules no longer use the card list (read on this PC) | Sure it's harmless: never a warning |
| G6 | Graphics Rules Maker on the Legacy Collection | Legacy | Config log has its block | Graphics Rules Maker's site says it isn't made for Legacy (seen only in a search result) | Possible: "For your information" only |
| G7 | DXVK in use | All | `d3d9.dll` next to the game (as now) | DXVK's own source: for Sims 2 it shows the game 2,048 MB and an old card, whatever Graphics Rules Maker says | Sure (shown as a fact) |
| M1 | The game can only use 2 GB | Ultimate, discs | The 4 GB flag in the program's header (Legacy has it: checked) | Microsoft's program file format; community guides (pleasantsims, osab): apply the 4GB Patch; a Repair in the EA app undoes it | Sure (the 2 GB crash: Likely) |
| M2 | The last crash ran out of memory | All | Crash report's `MemoryUsage` within about 10% of 2 GB or 4 GB | The report; the limits from TS2MemCapRemover's notes | Sure of the number; "ran out of memory": Likely |
| M3 | Big Downloads folder | All | Packages and size (as now: 8,000 or 6 GB) | No source gives a number | Possible |
| O1 | Object Limit Fix recommended | Ultimate, discs | Existing recommended list | [TS2ObjectLimitFix](https://github.com/spockthewok/TS2ObjectLimitFix): Build/Buy crashes past 32,767 loaded objects | Likely |
| C1 | Damaged package that can crash loading | All | Existing check | The game's own loader (research G8) | Sure |
| C2 | Damaged inside (Look inside every file) | All | Existing deep check | Research G8 | Sure |
| C3 | Two default replacements of the same thing; clashing mods; objects sharing an ID | All | Existing checks | The game reads the last one (load order) | Sure |
| C4 | Very large textures (2,048 or more) | All | Existing check, now counted | Leefish (HugeLunatic): over 1,024 "will contribute to the pink flashing"; MTS advice to resize to 1,024 | Likely |
| C5 | Very detailed meshes (20,000+ triangles) | All | Existing check | Leefish (same post) | Possible |
| C6 | Program files in Downloads | All | Existing check | The game never loads them there | Sure |
| P1 | Needs a mesh you don't have (often from a pack) | All | Existing check | Downloads and game indexes | Sure; it shows invisible. No source says it crashes, so it isn't called a crash cause |
| P2 | A known mod made for a pack this copy doesn't have | All | Existing (known mods) | The mod's own contents | Sure |
| F1 | TS2 Extender out of date, older than 0.8.0 (no pink soup fix), or two mod loaders | All | Existing (Live, Game mods) | GitHub releases; the Legacy Collection Fixer installs 0.40 | Sure |
| X1 | The last crash: when, where, memory, mods running, what changed in Downloads before | All | Crash report + when files arrived in Downloads + the tracker's own records | The game's crash report (same layout in both editions' programs) | Sure for each fact; any "so" is marked Likely |
| X2 | The same crash again and again | All | Same place in the program in several reports | Crash reports | Sure |
| X3 | The crash happened inside a mod, overlay or graphics driver | All | The report's "Exception module" | Crash report | Sure where; Possible that it's the cause |
| N1 | Damage in the neighbourhood the crash happened in | All | Save check findings for that neighbourhood | Existing Save check | As the Save check says |

No source explains the crash report's error codes for this game (0xC0000005 just means it read memory it
shouldn't), so the tracker never guesses a reason from the code alone. When nothing else points anywhere, it says
"Reason not known".

The tracker never names a file as dangerous without one of the sure checks above. "Heavy" items stay "Worth a look".

## Where it sits

- **Downloads check (recommended home):** the summary at the top (mock-up 1), with "Game stability" added to Go to.
  "Show" jumps to the findings below; "Explain" opens the crash (mock-up 2); "Graphics memory" opens mock-up 3.
- **Today:** a card only after a crash the tracker hasn't shown you yet (mock-up 4). "Not now" hides it until the
  next crash.
- **Save check:** one line when the last crash was in this neighbourhood, linking to the stability summary.
- The numbers in the side bar stay as now (problems only).

## Performance and safety

- Reads only: about 30 KB of text and 4 KB of the program file per check. Crash reports are read once each and
  remembered.
- Read when the Downloads check opens or runs, and after the game closes (the tracker already notices this). Never
  while the game is running, at the same low disk priority the save reading uses.
- No Live link changes. Nothing new runs in the game.
- A damaged or half-written log is skipped with "Couldn't read the game's crash report: it's incomplete." No guesses.

## Research

Full notes with every source: `stability-research.md` in the shared notes folder. Sites that wouldn't open for the
research (Reddit, the EA forums, PCGamingWiki, SimsNetwork) are only cited where a second source agrees.

## Left for later (each needs your yes first)

- **Reading object error logs** (`ObjectError_…txt`) and naming the custom object that caused them. The file names
  are confirmed in the Legacy program, but their layout needs checking on the Legacy test copy first.
- **Legacy crash dumps.** The Legacy Collection also ships Google's crash reporter (crashpad). Where it keeps its
  dumps wasn't found on this PC; only the plain text report is used.
- **Fixing things for you:** setting graphics memory or the 4 GB flag in the game's files. That writes to game files,
  so it would follow CLAUDE.md "Safety" with its own backup and Undo, and only if you want it.
- **Memory while you play:** showing how close the game is to its memory limit, read from Windows (not the game)
  once a minute. Cheap and outside the game, but it's new, so it's your call.

## Decisions for you

1. Approve the design as it stands?
2. Home: Downloads check only, or also its own entry in the side bar under "Look after"?
3. Today card after a crash: yes or no?
