# Sims 2 Tracker

Your neighborhood tracking spreadsheet, but it fills itself in. Leave it
running while you play The Sims 2, and every time you **save in the game** it
updates within a few seconds.

The tracker only **looks at** your game. It never changes your saves.

## Download

**[⬇ Download the latest version](https://github.com/Albinoboy64/sims2-tracker/releases/latest)**:
get the `.zip` file under *Assets*, unzip it anywhere (Desktop, Documents, a USB
stick) and double-click **Sims 2 Tracker.exe**. Nothing needs installing, not
even Python. Windows only.

Windows may warn that the app is from an unknown publisher (it isn't signed).
Click **More info → Run anyway**.

## Starting it

Double-click **Sims 2 Tracker.exe**. It opens in its own window. Close the
window and the tracker stops. Your data lives in that folder's `data` folder,
so copying the folder copies everything. **⚙ Settings → Shortcuts** adds it to
your desktop and Start menu.

The window opens at a size that suits your screen (1080p, 1440p or 4K). If the
table has more columns than fit, a **More Columns ›** button appears at the
bottom right, and the Sims' names stay pinned on the left while you scroll. To
make text bigger or smaller, hold **Ctrl** and press **+** or **−**.

The first time, it reads the career and want names from your own copy of the
game (a few seconds), so they always match the packs you have.

**Updates:** the tracker checks this GitHub page once a day. When there's a new
version, a green bar appears. Click **Update now** and it updates itself, keeping
all your notes and history. You can also check in **⚙ Settings → Updates**.

**From the source files instead:** double-click **Start Tracker.bat** (needs
Python 3 installed). Leave the black window open while you play.

To build the portable app yourself: `py tools\build_portable.py`.

## Finding your games

The tracker finds every copy of The Sims 2 on the PC by itself: the Ultimate
Collection, the original game, the Legacy Collection (Steam or EA app: saves in
`Documents\EA Games\The Sims 2 Legacy`, game in any Steam library), OneDrive copies, backups
and other drives. Each one is a separate **game folder** with its own
neighborhoods, so copies of the same neighborhood never get mixed up. Custom
and modded neighborhoods are picked up like any other. Switch game folders with
the 🎮 button, and manage them in ⚙ Settings.

## What you can do

- **See every household at a glance:** names, faces, ages, zodiac,
  aspirations, LTWs, careers, jobs, hobbies, bank accounts and partners, all
  taken straight from your game.
- **Switch neighborhoods** with the round picture buttons at the top.
- **Click a Sim's name** to open their details:
  - *Overview:* everything about them, plus your own details (role, generation…)
  - *Notes:* write as many notes as you like, and edit or delete them any time
  - *Custom LTW:* make up your own lifetime goal; the tracker ticks it off when it happens
  - *History:* everything that has changed for them since the tracker started watching
- **Click a household name** (in capitals) for its members, notes and history.
- **Click a face** to see that Sim at every life stage.
- **Nothing to type in:** every column comes from your save. Role and Gen
  appear once you pick a legacy founder, and follow the heirs you mark.
- **Aspiration points:** the points each Sim can spend in the Aspiration
  Rewards catalog, in their own column (turn it off under **Show ▾**).
- **Skills, personality and promotions:** each Sim's Overview shows their 7
  skills, 5 personality traits, current wants and fears, and exactly what they
  still need for their **next promotion** (skills and household friends, from
  the game's own career rules). **Show ▾** adds skill or personality columns.
- **🌳 Family Tree:** grandparents down to grandchildren. Point at someone
  for a quick summary, or click them for their details. Switch to **👑 Legacy**,
  pick a founder, and see every generation of descendants. Mark each
  generation's heir (Role and Gen fill themselves in), and **🖼 Save as
  Picture** to keep the tree as a PNG.
- **💞 Relationships:** couples, crushes, love triangles, best friends, enemies
  and Sims without friends, plus a Relationships tab for every Sim. New crushes,
  best friends and enemies appear in What's new.
- **💍 Find a Partner** (in the toolbar): choose a single teen or older Sim to
  see every single Sim of the right age in the neighborhood (townies too), with
  close family up to cousins left out and Sims they already like listed first.
  ⚡ shows turn-on matches the tracker can see (natural hair colour, no job,
  skills of 5+), and 👶 estimates their children's hair and eye colours from the
  genes in your save. Couples already together get the same estimate on each
  partner's Overview, in their household's panel and in 💞 Relationships.
- **Toolbar in three groups:** Playing (Rotation, What's New, Birthdays),
  Family & love (Family Tree, Relationships, Find a Partner) and Neighborhood
  (Album, Stats, Guides, Health Check).
- **Talent badges, turn-ons, turn-off and genes** on every Sim's Overview, read from the save
  (checked in game on test Sims).
- **🔄 Rotation, all automatic:** households are numbered for you in the order
  you play them, and the main table lists them in that order, each with its
  number in a circle. A household counts as played when
  the game saves its lot. Rounds end once every household has been played and the next
  one starts by itself. The order repeats how you played last round (or drag
  households into your own order in 🔄 Rotation), and **Up next** shows who's due.
  **Keeping in step** counts the Sim days each household has played (from the
  age bars) and warns when one drifts ahead or behind. **Play log** lists every
  session with its real time and Sim days. The game doesn't record play time,
  so the tracker measures it while it's running. **Turn length:** choose how
  many Sim days each household plays per round (one for all, or per household);
  rows show progress and Up next waits until a turn is done.
- **While you were away:** a household's Members tab lists what happened to
  its Sims while you were playing other households, and **Last turn** recaps
  what happened the last time you played them (Sim days, money, life events).
- **📷 Album:** snapshots from Storytelling mode and family albums, grouped
  by household. Add them to any note. The tracker keeps its own copy.
- **📈 Stats (Statistics):** household wealth over time, life events per week, population,
  and neighborhood records (richest household, most skilled Sim…). **Population**
  counts everyone by life stage, women and men, singles to marry, and elders
  near the end of their age bar.
- **🕘 What's New:** promotions, birthdays, new partners, deaths, money and
  your own notes, newest first.
- **🎂 Birthdays:** the *Grows up in* column shows the Sim days left on each
  Sim's age bar, and the Birthdays list shows who grows up next. The badge
  counts birthdays in the next 2 days.
- **📚 Guides:** a **Graveyard** of every Sim who has died with their parents,
  partners, children and legacy generation; **Careers** from your own game
  with pay, hours, days a week and promotion needs per level; and **Checklists**
  (private school, babies, play sessions) with each line marked confirmed,
  reported or myth. A 🍼 reminder to roll the pacifier appears when the game opens.
- **🩺 Health Check:** a read-only check for the usual signs of a damaged
  neighborhood (missing or duplicate Sims, broken family trees, Sims in two
  households, unreadable data, empty neighborhood folders). It runs every time
  you save. EA's own neighborhoods ship with some leftovers, so the tracker
  compares with the game's original copy and marks those "came with the game".
- **💾 Neighborhood backups:** after you play (once the game is closed), the
  tracker zips a full copy of every neighborhood you saved into its own
  *Neighborhood Backups* folder, keeping the last 3 of each. **Back Up Now** in
  ⚙ Settings makes one whenever you like. It only reads the game's files; to
  restore, close the game and copy the folder from the zip back into your
  Neighborhoods folder. Choose a **second copy** folder (another drive, a USB
  stick or OneDrive) to keep each backup there too, and select **Check** on a
  backup to see whether any Sims, households or family links in it are missing now.
- **Search** for any Sim by name, job, LTW, turn-on, badge or note, and use **Show ▾** to
  include family-bin households, townies, Sims who died or Sims who left the save.
- **⬇ Export** downloads the neighborhood in the original spreadsheet layout (plus turn-ons and badges),
  if you ever want a copy. You don't need it: everything stays in the tracker.
- **? Help** explains all of this inside the app.

## Your data

Everything the tracker knows (your notes, heirs, rotation order, custom LTWs,
history and Sim pictures) is kept in one file called **tracker.db**, in this
folder. Sims who move away or are deleted from the game stay in the tracker.

**To back up:** close the tracker, then copy `tracker.db` somewhere safe.

## If something isn't right

- **The page says the tracker has stopped:** double-click Start Tracker.bat again.
- **A neighborhood is missing:** open it in the game and save once.
- **A neighborhood button is greyed out:** it isn't in your game's save folder
  right now. The tracker is showing what it remembers.
- **Job titles or LTW names say "Unknown":** you've installed new packs. Run
  `build_tables.py` once (double-click it, or run `py build_tables.py`).

---

<details>
<summary>For the technically curious</summary>

- Needs Python 3 (already installed on this PC). No other software.
- Finds `Documents\EA Games\The Sims™ 2 …\Neighborhoods` by itself. To use
  another folder: `py server.py "D:\path\to\Neighborhoods"`.
- The page is served at http://localhost:8722 and only answers requests from
  its own page on this computer.
- Files: `server.py` (web page and save watcher), `db.py` (tracker.db),
  `sims2data.py` (reads Sims, families, relationships, wants, portraits and
  family trees from the save), `dbpf.py` (reads `.package` files),
  `build_tables.py` (career and want names from the installed game),
  `xlsx.py` (Excel export), `index.html` (the page).
- Known gaps: 2nd Asp is read from the game's secondary-aspiration token, which
  hasn't been checked against a real one yet. Family trees and LTWs only show
  what the game itself records. Aspiration reward points are stored divided
  by 10 at SDSC 0x14E (checked in game on two Sims).
  Wants and fears are only stored by the game for households that have been
  played, and wants about another Sim don't name that Sim.
- Skill offsets were matched against the game's career requirements (career
  townies are created with exactly the skills their level needs); personality
  order was matched against zodiac signs. Promotion requirements come from the
  careers' BCON tables (`build_tables.py` writes them into careers.json).
- Rebuilding the portable app (`py tools\build_portable.py`) keeps an existing
  `dist\Sims 2 Tracker\data` folder, and the zip never includes it.
</details>
