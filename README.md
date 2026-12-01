# Sims 2 Tracker

Your neighborhood tracking spreadsheet, except it fills itself in. Leave it
running while you play The Sims 2, and every time you **save in the game** it
updates within a few seconds: households, Sims, careers, relationships,
birthdays, your rotation and more.

The tracker only **looks at** your game. It never changes your saves.

## Download

**[⬇ Download the latest version](https://github.com/Albinoboy64/sims2-tracker/releases/latest)**:
get the `.zip` file under *Assets*, unzip it anywhere (Desktop, Documents, a USB
stick) and double-click **Sims 2 Tracker.exe**. Nothing needs installing, not
even Python. Windows only.

Windows may warn that the app is from an unknown publisher (it isn't signed).
Click **More info → Run anyway**.

## Getting started

- **Start it:** double-click **Sims 2 Tracker.exe**. It opens in its own window,
  finds your games by itself and reads your neighborhoods (the first time takes
  a minute). Close the window and the tracker stops.
- **Shortcuts:** **⚙ Settings → Shortcuts** adds it to your desktop and Start menu.
- **While you play:** keep it open. Each time you save in the game, it updates.
- **Text size:** hold **Ctrl** and press **+** or **−**.
- **Updates:** the tracker checks for a new version once a day. When there is
  one, a green bar appears. Click **Update Now**: it updates itself and keeps
  all your notes and history.

## Finding your games

The tracker finds every copy of The Sims 2 on your PC by itself: the Ultimate
Collection, the original game and expansion packs, the Legacy Collection (Steam
or EA app), OneDrive copies, backups and other drives. Each one is kept separate
with its own neighborhoods, so copies of the same neighborhood never get mixed
up. Custom neighborhoods are picked up like any other.

Switch between games with the 🎮 button at the top, and between neighborhoods
with the round picture buttons next to it.

## What's in it

### The table

Every household in the neighborhood, in your rotation order: names, faces, life
stages, when each Sim grows up, zodiac, aspirations, Lifetime Wants, careers,
jobs, hobbies, Family Funds and partners, all straight from your save.

- **Click a Sim's name** for everything about them, in tabs: *Overview*,
  *Relationships*, *Notes*, *Custom Goal* and *History*.
- **Custom Goal (tracker only):** pick a goal for any Sim from the drop-down in
  the table (top of their career, next promotion, get married, grow up, Family
  Funds of §100,000…) or write your own. The tracker ticks it off when it
  happens. Custom goals stay in the tracker: they don't appear in the game.
- **Click a household name** (in capitals) for its members, couples, album,
  notes and history.
- **Click a face** to see that Sim at every life stage.
- **☰ Sims & Columns** chooses which Sims are listed (Family Bin households,
  townies, Sims who died, Sims who left the save) and which extra columns show
  (faces, Aspiration Reward Points, skills, personality).
- **Search** finds Sims by name, job, Lifetime Want, turn-on, talent badge or note.

### A Sim's Overview

Next birthday, then **Life & aims** (aspiration, Aspiration Reward Points,
zodiac, hobby, Lifetime Want, your custom goal), **Work & money** (career,
Family Funds, Talent Badges) and **Love & family** (partner, legacy role,
turn-ons and turn-off, an estimate of what their children with their partner
could look like, and their genes). Below that: what they still need for their
**next promotion**, their 7 skills, 5 personality traits, and current Wants &
Fears.

### Playing

- **🔄 Rotation:** works by itself. A household counts as played when the game
  saves its lot. Households are numbered in the order you play them (or drag
  them into your own order). **Up next** shows who's due. Choose how many Sim
  days each household plays per turn, for everyone or one household. **Age
  Balance** shows when a household drifts ahead or behind in age, and the **Play
  Log** lists every session with its real time and Sim days.
- A household's panel shows **Last turn** (what happened the last time you
  played them) and **While you were away** (what happened to them since).
- **🕘 What's New:** promotions, birthdays, new partners, deaths, money and
  your own notes, newest first.
- **🎂 Birthdays:** who grows up next, from each Sim's age bar.

### Family & love

- **🌳 Family Tree:** grandparents down to grandchildren. Switch to
  **👑 Legacy**, pick a founder and see every generation, mark each generation's
  heir, and save the tree as a picture.
- **💞 Relationships:** couples, crushes, love triangles, best friends, enemies
  and Sims without friends.
- **👶 Baby Planner:** pick any two Sims, townies included, and see the chances
  for their children's hair and eye colours and skin, the hidden colours they
  could carry, whether the two can try for a baby by the game's rules, children
  they already have together, how they get on and how much room their household
  has.
- **💍 Find a Partner:** choose any single Sim (from your households, the
  Family Bin or a townie) to see everyone the right age they could date or marry,
  with close family left out. Tags show where each Sim lives: 🏠 household,
  📦 Family Bin, 🚶 townie. ⚡ shows the
  turn-ons they share, and 👶 what their children could look like.

### Neighborhood

- **📷 Album:** snapshots from Storytelling mode and family albums, by
  household. The tracker keeps its own copy, and you can add them to notes.
- **📈 Stats:** Family Funds over time, life events each week, population by
  life stage, singles to marry and neighborhood records.
- **📚 Guides:** a **Graveyard** of every Sim who has died with their family;
  **Careers** from your own game with pay, hours and what each promotion needs;
  and **Checklists** (babies, private school, play sessions) with each line
  marked as confirmed, reported or a myth.
- **🩺 Health Check:** looks for the usual signs of a damaged neighborhood
  (missing or duplicate Sims, broken family trees and more) every time you save.
  It only looks and never changes anything.

### Backups and export

- **💾 Neighborhood backups:** after you play (once the game is closed), the
  tracker saves a zip copy of every neighborhood you played, keeping the last 3
  of each. **⚙ Settings** has **Back Up Now**, a second copy to another drive or
  OneDrive, **Check** (is anything in a backup missing now?) and how to put a
  backup back.
- **⬇ Export** downloads the neighborhood as an Excel spreadsheet, in the
  classic tracking-spreadsheet layout.
- A 🍼 reminder to roll the pacifier in Create-a-Sim appears when the game opens.
- **? Help** explains everything inside the app.

## Your data

Your notes, heirs, rotation order, custom goals, history and pictures live in the
`data` folder next to **Sims 2 Tracker.exe**, so copying that folder copies
everything. The tracker also makes a copy of its own data every day (the last 7
are kept in `data\backups`). Sims who move away or are deleted from the game
stay in the tracker.

The tracker never sends your data anywhere. The only thing it fetches from the
internet is the update check on this GitHub page (you can turn it off in
⚙ Settings).

## If something isn't right

- **The page says the tracker has stopped:** open Sims 2 Tracker again.
- **A neighborhood is missing:** open it in the game and save once.
- **A neighborhood button is greyed out:** it isn't in your game's save folder
  right now, so the tracker shows what it remembers.
- **Career or Lifetime Want names say "Unknown" after installing a pack:**
  close the tracker and open it again. It notices new packs and reads the
  names from your game again.

---

<details>
<summary>For the technically curious</summary>

- **From the source files:** double-click **Start Tracker.bat** (needs Python 3,
  standard library only). To build the portable app: `py tools\build_portable.py`
  (it keeps an existing `dist\Sims 2 Tracker\data` folder, and the zip never
  includes it).
- The page is served at http://127.0.0.1:8722 and only answers requests from its
  own page on this computer.
- Files: `server.py` (web page and save watcher), `db.py` (the tracker's
  database), `sims2data.py` (reads Sims, families, relationships, wants,
  portraits, family trees, turn-ons, genes and badges from the save), `dbpf.py`
  (reads `.package` files), `health.py` (health check), `savebackup.py`
  (neighborhood backups), `build_tables.py` (career and want names, pay and hours
  from the installed game), `updater.py`, `xlsx.py` (Excel export) and
  `index.html` (the page).
- How the save is read: aspiration reward points are stored divided by 10 at
  SDSC 0x14E; turn-ons and turn-offs are bit flags at 0x178/0x17A and 0x17C/0x17E
  (bits 0–13 follow the game's own list, later ones are 2 places on); genes come
  from each Sim's DNA record (hair 1 black, 2 brown, 3 blond, 4 red; skin 1–4);
  talent badges are inventory tokens at 333/666/1000 for bronze/silver/gold.
  Each was checked in game on test Sims. Skill offsets were matched against the
  game's career requirements; personality order against zodiac signs.
- Known gaps: the secondary aspiration hasn't been checked against a real one
  yet; grey and light blue eye colours were matched from portraits; the newest
  supernatural turn-ons aren't read. Lightning bolts and grave locations aren't
  stored in a way the tracker can read. Wants and fears are only stored for
  households that have been played.
</details>

## Licence

Free to use and change under the [MIT Licence](LICENSE). The Sims is a trademark of Electronic Arts; this is a fan-made tool and isn't made or endorsed by EA.
