# Sims 2 Tracker

Your neighbourhood tracking spreadsheet, except it fills itself in. Leave it
running while you play The Sims 2, and every time you **save in the game** it
updates within a few seconds: households, Sims, careers, relationships,
birthdays, your rotation and more.

The tracker only **looks at** your game, unless you ask it to change something.
It can swap neighbourhood folders in and out (**Versions & backups**), put mods
aside and install updates in your Downloads folder (**Downloads check**), install
TS2 Extender (**Live**) and add things you made in **Studio**. Each happens only
when you click, with the game closed, and can be undone.

## Download

**[⬇ Download the latest version](https://github.com/Albinoboy64/sims2-tracker/releases/latest)**:
get the `.zip` file under *Assets*, unzip it anywhere (Desktop, Documents, a USB
stick) and double-click **Sims 2 Tracker.exe**. Nothing needs installing, not
even Python. Windows only.

Windows may warn that the app is from an unknown publisher (it isn't signed).
Click **More info → Run anyway**.

## Getting started

- **Start it:** double-click **Sims 2 Tracker.exe**. It opens in its own window,
  finds your games by itself and reads your neighbourhoods (the first time takes
  a minute). Close the window and the tracker stops. If it's finishing a backup
  or another job, it stops once that's done; open the window again before then
  and it stays open (since 7.02).
- **Guided tours:** the first time, a short tour shows you around. **Tours**
  (in Help, top right) has a tour for every part of the tracker (the table, a Sim's
  page, rotation, family and love, your neighbourhood, health and backups, custom
  content, settings), any time. Each tour is a few steps and puts you back where
  you were when it ends. After an update, a window shows what's new since
  the version you last used, even if you skipped several, with a tour of the new
  parts. After a big update it also offers a tour of the new tool itself, such as
  **Tour of the Lot maker** after 8.00, which opens the tool, points at each part
  and closes it again; Tours keeps it for later. A tour for a Studio tool is only
  offered with Studio on.
- **Progress bars:** anything that takes more than a moment shows a bar with what
  it's doing, and a percentage whenever the tracker can tell how far it has got
  (otherwise a moving stripe that says it's still working).
- **The layout:** everything the tracker can do is in the side bar on the left, in
  four groups (Playing, Family & love, Neighbourhood, Look after), with its key
  beside it. The neighbourhood switcher sits at the top of it and shows when each
  neighbourhood was last backed up; **‹** beside it makes the bar narrow, and on
  smaller or scaled screens it is narrow by itself. Every tool fits without
  scrolling down to 1280 × 640 (a 1080p screen at 150%). **Settings** and
  **Help** (with the tours) are at the top right, and **Export** is above the
  table. On a screen at least 1280 pixels wide, windows open beside the table
  instead of over it; Settings, which is wider, needs about 1600 pixels for that
  (since Part 8). In a window narrower than about 600 pixels, one line at the
  top points to the phone view in Settings; its **×** hides it for good.
- **Today (key Y):** a page of its own beside the side bar: who you're playing
  now (with anyone in a bad mood), when you last backed up (with Back up now),
  who's up next with their plan, birthdays coming up, challenges (with − and +
  for things the game can't tell the tracker) and what happened in the last
  session. **Arrange** moves each part up or down (Alt+↑ and Alt+↓ too) or hides
  it; a recent crash always shows. **Since you last played** lists new and
  removed custom content, changes the tracker made to the game, and new scenes,
  videos and photo Sims, each with a button to open it (Phase 5).
- **Neighbourhood health:** a part of Today with one line for each check (the Save
  check, the Downloads check, game stability and the game's memory) saying how it is
  now; each line opens its tool. Below them, each save adds a column whose squares are
  clear, something to look at, a problem or not checked then. A dot in the side bar
  marks a tool with something to look at. A crash counts for 30 days after it, or
  until a session ends without one; memory counts from 80% of what the game can use.
- **Live (key L):** every Sim on the lot you're playing, with their mood and
  needs, updated every few seconds. The dot beside it in the side bar shows
  whether it's on, waiting for the game, or needs setting up (it then shows the
  steps); **Playing now** in the top bar opens it too. It needs TS2 Extender and
  the Live link.
- **Ctrl+K** finds anything: a tool (those under More tools too), a window's tab,
  a Settings section, a Sim, a household or a lot. **/** jumps to Sim search.
  **Ctrl+B** backs up this neighbourhood, **Ctrl+Z** undoes the last change that
  offers Undo, **Ctrl+O** opens a file a friend shared and **Ctrl+,** opens
  Settings (Help lists every key).
- **← Back** goes back through windows and the full views (map, family tree,
  stats, custom content), to the tab you were on (Alt+Left or the mouse's back
  button too). Quick changes, like leaving a household out of the rotation, can
  be undone from the message at the bottom.
- **Calm:** nothing pops up by itself in the first two minutes, while you're
  typing or while the game is open; questions like "Did everything work in the
  game?" wait as notices above the table. The two exceptions are What's new,
  shown once when the page first opens after an update, and the basics tour the
  very first time you open the tracker. Rest the mouse on a Sim's or
  household's name in a window for a short card about them.
- **Shortcuts:** **Settings → Shortcuts** adds it to your desktop and Start menu.
- **New to the tracker?** A new copy starts simpler: the welcome tour ends on Today,
  where **Start here** lists the first steps (save in the game, open a Sim's page, see
  who's next, back up, try Studio and, if you like, set up Live), each ticked only
  once you've done it, and the tools you'll use less often wait under **More tools** at the
  bottom of the side bar. A tool you open from there, by its key or from Find anything
  shows while it's open. **Settings → Look & comfort → Keep every tool showing** turns
  this off; copies updated from before Phase 5 keep every tool showing. The welcome
  tour starts by itself, and then a note above the
  table offers to set up the Live link (once; **Not now** is fine, Live in the side bar has
  it any time; when the note about TS2 Extender is showing, that one note does both).
  Help starts with **Something's wrong** (a crash, missing hair or clothes, going back
  to a backup, undoing a change, an error message), and each Help page has an
  **Open** button for the tool it talks about. Long explanations in Settings and Help fold behind **More about this**
  (since 7.66).
- **Settings** (the gear at the top right, always in reach) has pages down the left, shown
  one at a time: Look & comfort, Updates, TS2 Extender & Live link, Game folders & packs,
  Your data, Phone view and Close the tracker, with a search box at the top (since 7.64).
- **Updates:** when a new version is ready, a banner above the table says so, with
  **Update now**, **What's new** and **Later** (Later hides it until the tracker next
  starts; the **Update ready** button in the top bar stays).
- **Getting around:** the side bar has every tool (each with a key, such as R for
  Rotation), and **Find anything** beside the search box (or Ctrl+K) jumps to any tool,
  tab, setting, Sim, household or lot. **Settings → Look & comfort → Open on Today** starts each
  session on Today.
- **While you play:** keep it open. Each time you save in the game, it updates.
  While The Sims 2 is open the tracker rests: it drops to below-normal priority for
  the processor, so the game comes first, its window stops checking for changes while
  minimised, and the Save check, new album pictures and automatic backups wait until
  you close the game. Saves are still read straight away: since 7.59 reading them isn't
  slowed down too (it was, behind everything else, which made a big neighbourhood's
  saves show up minutes late on a slower PC). tracker.log says when a save took more
  than 5 seconds to read, and when the game changed it mid-reading.
- **Appearance and Comfort** (Settings): light, dark or high contrast colours, or
  match Windows; text at 100, 115, 130 or 150%; easier reading (more space, no
  capital-letter labels); colour-blind safe colours (girls get a dashed ring,
  warning dots an "!"); how long messages at the bottom stay; and single-key
  shortcuts on, off, or only with Alt held (a new copy starts with them off). Windows' own high contrast mode is
  followed too. You can also hold **Ctrl** and press **+** or **−**.
- **Give the game the mouse and keyboard back after a click** (Settings → Look & comfort,
  off unless you turn it on): for a second screen, or a windowed game beside the
  tracker. A moment after you click in the tracker, the game is in front again,
  so it reacts to your next click at once. It never does it while you're typing
  or selecting text, when a dialog is open, when the game is minimised, or when
  the tracker and the game overlap (the game would cover what you just clicked).
  Why there's no "click without taking focus": Windows lets one window have the
  keyboard at a time, and the tracker's window (Edge) always takes it when
  clicked. The Legacy Collection keeps running and stays on screen while another
  window has focus (checked in game on 4 December 2026), even with the game's
  **Sim While Minimised** option off.
- **Saves while you're busy:** if a save arrives while you're choosing in a
  dropdown or typing in the table, it waits (**New save · show**), and whatever
  you were on keeps the keyboard focus. Values that changed in the last save get a
  small green dot until the next save (point at the cell for what it was).
- **Messages** at the bottom stay about a second per ten words (at least four
  seconds), pause while you point at them, and errors stay until you close them.
- **Keyboard:** **/** searches, and single letters open each tool (**R** Rotation,
  **B** Babies, **F** Faces, **T** Family tree…); **? Help** lists them all.
- **Updates:** the tracker checks for a new version a few seconds after it
  starts (and once a day while it runs, and every 10 minutes until it can reach
  GitHub if the PC wasn't online yet). When there is one, a notice above the table says so, and
  once things are quiet a window shows what's new:
  click **Update now** and it updates itself, keeping all your notes and history,
  then restarts by itself and the page comes back on the new version. If a new
  version ever fails to start, the one before is put back and the tracker says
  so once. Not now? **Update ready** stays at the top right until you update.
  It only installs a download that matches the checksum GitHub publishes for it.
  It downloads only the files that changed, checked one by one against a
  list of files GitHub also has a checksum for, and the whole update if anything
  about that doesn't check out.

## Finding your games

The tracker finds every copy of The Sims 2 on your PC by itself: the Ultimate
Collection, the original game and expansion packs, the Legacy Collection (Steam
or EA app), OneDrive copies, backups and other drives. Each one is kept separate
with its own neighbourhoods, so copies of the same neighbourhood never get mixed
up. Custom neighbourhoods are picked up like any other. A save folder it finds
whose name says it's a backup (say `TS2UC_backup_20261202`) is listed as "(a
copy)" and hidden, so its neighbourhoods don't show up twice; show it from the
game folder menu if you want it.

Saves that OneDrive keeps online only (a cloud icon in File Explorer) can't be
read until they're on the PC. The tracker says so on the neighbourhood and on
its game folder in Settings, instead of treating it as a damaged save. Choose
**Always keep on this device** on the folder. If that does nothing (often an old
OneDrive folder left on another drive, which OneDrive no longer looks after, and
where Windows answers "Invalid argument"), copy the saves back from OneDrive
online, or hide the game folder if it's an old copy you don't play.

For the Legacy Collection on Steam, the tracker looks in every Steam library
(including ones on other drives) for `steamapps\common\The Sims 2 Legacy
Collection`, and finds your saves in `Documents\EA Games\The Sims 2 Legacy`.
That layout is covered by the automatic tests, but hasn't been tried on a real
Steam copy yet; if anything doesn't show up, please open an issue.

The tracker knows which edition each save folder belongs to (the Ultimate
Collection, the Legacy Collection on Steam or the EA app, or the disc game) and
checks that game's own files for mods, the original neighbourhoods and the Health
Check. If two copies of the game share one save folder (the Legacy Collection
from both Steam and the EA app), it uses the one you played last, and asks once
which one you play until it has seen one running.

It also finds the disc game installed one folder per pack (each pack's folder
counts as part of the same game, keyed by the base game's folder), copies in
other languages (packs are told apart by their program, such as `Sims2EP3.exe`,
not by their folder names), and copies whose folder names use dots or
underscores (`The.Sims.2.Legacy.Collection`), including one with a `game`
folder inside. Copies installed through the Epic Games launcher, or kept in a
`Games` folder or straight in Program Files on any drive, are found by their
contents whatever they're called. A copy of the game the tracker didn't find by itself can be
added in **Settings → Game folders & packs → Add a copy of the game…** with a
folder picker (it needs the base game's files and a `Sims2*.exe` program); a
typed path is never accepted, and **Remove from the list** never touches its
files. That section lists every copy with its packs, whether it was found
automatically or added by you, and when the tracker last saw it running. It also
says when a copy has no save folder yet (the game makes one the first time it
starts), when a Legacy Collection has no IKEA Home Stuff (EA leaves it out; the
tracker tells by the pack's own files, not its folder number; the Downloads check,
Game mods links to the Legacy Collection Fixer, which can put it back), and when the
installer's list of packs in Windows doesn't match the pack folders. If more
than one copy could play a save folder, it also asks which one you play.

Switch neighbourhoods from the neighbourhood switcher at the top of the side
bar; the **Game** menu in it picks the game folder.

Areas you attach to a neighbourhood in the game (a University, Downtown, shopping
districts, holiday spots) are part of the same neighbourhood, so they share one
table: Sims move between them without their history splitting. Households living
in one get a label such as **At university**, college students show as
**Young Adults**, and **Who's listed ▾ → Where they live** shows one area at a
time. The switcher hangs the areas off their neighbourhood, under **Attached
to**: click one to show only the households living there (click it again for
everyone), or its **Map** button for its map. Each neighbourhood's row shows
how many areas it has, and pointing at it opens a short card that keeps three things
apart: its **attached areas** (part of the neighbourhood: same save, same Sims),
its **backups** (snapshots to go back to) and its **other versions** (separate
copies you can swap in), with **Open Versions & backups**. Since Part 8 the card
only counts them; Back up, New version and the rest are on the right-click menu. Hobby lots and the magic realm are only listed when
someone lives there. With the Live link, the switcher's second line says which
area the game is in, such as **At Downtown** (from the lot being played: the game
numbers the lots of a neighbourhood and its areas together).

While you play a lot, the top bar shows a button with the household's name:
click it to open that household, switching neighbourhood first if needed. In the
table, that household is highlighted with a **Playing now** tag (since 7.44).

**Sims**, at the top of the side bar, closes whatever is open and goes back
to the table. Clicking a side bar button a second time (or pressing its key again)
closes what it opened, and **Esc** closes one thing at a time. Esc in a box you're
typing in puts back what it had and leaves the box first; in Studio's windows Esc
steps back but never closes the window (its **×** does). **Alt+↑** and **Alt+↓** move
a part of Today, a household in Rotation or a column (since 8.37).

Every 3D view (Faces' bigger view, Scene, Make for the game's preview and the Lot
maker's 3D view) works the same way: drag to turn and tilt, the wheel or **+** and
**−** zoom one step, the arrow keys turn, **Home** goes back to the starting view and
**F** fits, with a line under the view saying so. The map is flat: its arrows move it
and Home or F shows it all (since 8.37).

## What's in it

### The table

Every household in the neighbourhood, in your rotation order: names, faces, life
stages, when each Sim grows up, zodiac, aspirations, Lifetime Wants, careers,
jobs, hobbies, Family Funds and partners, all straight from your save.

- **Click a Sim's name** for everything about them, in tabs: *Overview* (their
  goals first, then everything from the save, with links to jump to each part),
  *Relationships*, *Notes* and *History*. History's *Story view* shows every
  life-stage portrait, their family, the game's own memories and milestones,
  which you can save as a picture. The header has 💖/👎 Looks, 👑 Heir, Find a
  partner, their household and **Family tree** (Phase 5); ⋯ has Similar faces
  and **Missing custom content** (the Sims check in the Downloads check).
- **A Sim's menu in the table:** right-click a Sim's row, or press Shift+F10 (or
  the menu key) on it, to open their page, rate their looks, mark or unmark the
  heir, add a note or open their household. Arrow keys move through it and Esc
  closes it; household rows keep the browser's own menu.
- **Goals:** press **＋ Goal for …** on the goal card at the top of a Sim's
  Overview (top of their career, next promotion, get married, grow up, Family
  Funds of §100,000…, or your own words). Goals stay with the Sim: a household
  with goals can still start any challenge, which then shows them too, and
  finishing or deleting a challenge keeps them. The tracker ticks each goal off
  when it comes true. Goals stay in the tracker: they don't appear in the game.
- **Click a household name** for its members, couples, album,
  notes and history. Pets are listed there with their species and age; they
  aren't counted as Sims anywhere else (the table, Find a partner, the Baby
  Planner, stats), but they do count toward a household's 8 places.
- **Click a face** to see that Sim at every life stage.
- **Search:** if nobody listed matches but Sims who aren't listed do (townies,
  Sims who died or left the save, Family Bin households), the table says how many
  and **Show them** turns on just what's needed under Who's listed ▾.
- **Views ▾** has ready-made views (My households, Single townies, Heirs, Sims
  who died) and your own: a view keeps who's listed, the columns, the sort and the
  search. **Save this view** keeps how the table looks now.
- **Who's listed ▾** chooses which Sims are listed (Family Bin households, townies, Sims
  who died, Sims who left the save, and whether to hide townies you rated ugly)
  and whether faces show. **Columns ▾** has a tick for every column, in groups
  (Aspiration Reward Points, skills, personality, interests, hobbies, badges,
  hidden skills, school and work), and **Use the suggested columns** for a tidy
  set that fits a laptop screen.
- **Sorting:** click a column's heading to sort the Sims in each household by it
  (again to reverse, a third time for rotation order); households stay in your
  rotation order. Right-click a heading, or its ⋯, to read what it is, sort, move
  or hide it.
- **Columns:** the usual order is name, your Looks rating, life stage, next
  birthday and partner, then aspiration and Lifetime Want, then work, hobby,
  zodiac and money. Each is as wide as what's in it; Notes gets the spare
  room. **Drag a column's heading** to move it (or select it and press
  Alt + arrow keys); **Columns ▾ → Put the columns back in the usual order**
  undoes it. **Settings → Look & comfort → Table rows** makes rows 32, 40 or 48
  pixels tall.
- **Households:** each household's name stays at the top while you scroll
  through its Sims. Its rotation number opens Rotation with that household lit
  up, and its 🏆 chip shows the challenge and its score (or offers ＋ Challenge or
  goal). A small dot marks something that changed in the last save: select it for
  that Sim's History.
- **💖 Looks:** rate any Sim 💖 pretty or 👎 ugly with one click in the Looks
  column or on their page (click again to clear), handy for going through townies
  to find ones to play with. On a Sim's page, **Similar faces** lists everyone
  whose face shape is like theirs, worked out from the 3D faces saved in your game (not
  skin, hair or make-up; most townies share one of the game's ready-made face
  shapes), so you can rate them all at once. A rating you give a Sim yourself is
  never changed by that. Townies you rated pretty are listed first and ugly ones
  last. Ratings are kept in the tracker only; the game never sees them. The first
  time, comparing faces takes about 15 seconds for 350 Sims; after that only new
  or changed Sims are worked out again (kept in `face_shapes.json` in the data
  folder).
- **Search** finds Sims by name, job, Lifetime Want, turn-on, talent badge or note.
  Sims with that name in your other neighbourhoods show just above the table: click one
  to jump there.

### A Sim's Overview

Next birthday and their **age** in Sim days, then **Life & aims** (aspiration and its level at the last save:
Platinum, Gold, OK, Low or Near failure, the same words as Live; Aspiration Reward Points,
lifetime happiness with the Aspiration Benefit Points it has unlocked and how far
it is to the next one, zodiac, hobby, Lifetime Want and its points, **Permanent platinum** once the Lifetime Want
has come true, their goals), **Work & money** (career,
Family Funds, Talent Badges) and **Love & family** (partner, legacy role,
turn-ons and turn-off, an estimate of what their children with their partner
could look like, and their genes). Below that: what they still need for their
**next promotion**, their 7 skills, 5 personality traits, and current Wants &
Fears with the Aspiration points each one pays (a fear's are taken away). The tracker
doesn't say which wants come next: the game picks them from the Sim's situation. Job performance follows the game's own rules: a promotion is possible once it's above 15 and certain from 45
(with the skills and family friends), demotion is possible below −30, and −60 or lower means being fired. Half the
Sim's mood is added to it each time they leave for work. Pets are promoted for the commands they're taught: their
page shows the game's own text naming the next one, and the commands each pet knows or is learning, read from the
save for every pet in the neighbourhood (the same reading Live shows while the game runs). Teen and elder part-time jobs have 3 levels, pet jobs 4. A Sim (or pet) who is pregnant shows **Expecting a baby** (or twins),
with the father on hover; the history notes when a pregnancy starts and when
the baby is born. The page also shows the Sim's **biography** from
Create-a-Sim, **illness** (and when they've just got better), their **hobby
club**, **career rewards** and other things in their inventory, their
**school** (public or private), a PlantSim's **sunshine**, and the personality
the game stored for them at birth if it has changed since. It also lists the **lifetime benefits** they've
bought, their **vacation days** and, once retired, their **pension**, who they're **best friends for life** with
(and who they're on the way to it with), how they died when their urn or gravestone is on a lot, and a witch's
title as the game gives it; a pet's page shows its learned **habits** and **personality traits**. A household's
page shows its description, and Lots shows the neighbourhood's own story.

**Story book**, on a household's page, makes the family's story as a PDF to
print or keep: a page for each of their Sims with their portraits at each life
stage, their family, their milestones and memories in the Timeline's words, then
pictures kept with them in Studio and the household's album. It's made on this
PC from the tracker's own copies and saved to your Downloads folder; nothing is
sent anywhere.

### History from before the tracker

- **Life stories:** the first time the tracker reads a neighbourhood, it tells each
  Sim's life so far from the memories the game keeps for them: born to their
  parents, first kiss, best friends, falling in love, engagements and weddings,
  babies, learning to walk and talk, growing up, promotions, losses and their own
  death, in the order they happened, under **Before the tracker started** in
  their History tab. Where the game kept the day a memory was made, it's shown as
  **Day N** (counted in Sim days from the neighbourhood's first day); about a third
  of memories have no day, and those are listed first.
  It also gives generated townies filler memories with a Sim who doesn't exist
  (dated 15 June 1997); those are left out, and the ready-made families' backstories
  are marked as the game's own story. The Timeline ends with **Before the
  tracker**: births, deaths, marriages and moves, by household, in day order.
- **Growing up:** a Sim's History says roughly how long before the tracker they
  grew up, worked out from their age, the days left in their life stage and the
  game's usual stage lengths ("about 12 Sim days before the tracker"). Young adults,
  elders and Sims who don't age aren't counted, and grow-ups already in the game's
  own copy of the neighbourhood aren't repeated.
- **Since the neighbourhood was new:** for the neighbourhoods that come with the
  game, the tracker reads the game's original copy once and lists, under **Since
  <name> was new** at the end of the Timeline, babies born to its own Sims, deaths,
  marriages and moves between then and its first reading. Sims who moved in aren't
  listed, because they can't be told apart from the families expansion packs add.
- **Old copies:** if you kept copies of a neighbourhood (a copied neighbourhood
  or Neighborhoods folder, or a zip), **Add history from old saves you kept** (at
  the bottom of the Timeline and every History tab) reads them. Choose the folder
  they're in (it looks inside for folders and zips) or a single zip. Each copy is
  dated by when it was made, and copies from after the tracker started are left
  out. The tracker compares each copy with the one before (and the last with the
  neighbourhood as it first saw it), so History gets real dates, the Stats charts
  get earlier points and the map's time slider earlier steps. Copies are only
  read, never changed; reading again replaces what was read before, and **Take
  this history out** removes it.
- **Album pictures** appear in the Timeline and each household's History on the day
  they were taken, each day's as one row of small pictures you can scroll sideways
  (since Part 8; click one to see it bigger), so the rest of the day stays near the top.

### Playing

- **Rotation:** works by itself. A household counts as played when the game
  saves its lot. Households are numbered in the order you play them (or drag
  them into your own order). **Up next** shows who's due, with a **Plan for the next
    session** (birthdays due, promotions, goals, wants) you can save as a picture. Choose how many Sim
  days each household plays per turn, for everyone or one household. **Days
  played** shows when a household drifts ahead or behind in age, and the **Play
  log** lists every session with its real time and Sim days. Turn length, households
  living away, the automatic order, a new round and the spreadsheet are on its
  **Settings** tab.
  - **Skipping:** if you play someone else while a household is up next, the
    tracker notices and flags it **⏭ Skipped**. You choose: keep it up next,
    move it to the end, skip it this round, or leave it out.
  - **Households living away from home** (at a University, Downtown, a shopping
    district or another attached area) can stay in the rotation, have a rotation
    of their own, or be left out: choose on Rotation's Settings tab.
  - Each household's **⋯** menu (in Rotation, and **Rotation ⋯** on its
    Household page) has **Skip this round** (it comes back next round), **Move
    to the end**, **Leave out** (until you choose **Add back**) and its own turn
    length. Each can be undone straight away.
  - **Round number:** rounds are counted from the first household the tracker
    saw you play. Already further along? On Rotation's Settings tab, type which
    round this is, or let the tracker find it: **In the save** looks for "Round
    12" or "Rotation 12" in the neighbourhood and household stories, photo albums
    and captions and your notes; **In a spreadsheet** opens **Import…** with
    Household order and Round ticked, and reads your own rotation
    sheet (.xlsx, .csv, or Excel's Unicode text) for the round and the order of
    your households (years such as "Rotation 2026" and round numbers filled in
    ahead in a Round column are left out). It
    shows what it found and changes nothing until you choose what to use.
  - **What your saves show:** a neighbourhood the tracker hasn't seen you play
    yet is put in order from when the game last saved each household's lot,
    whoever has waited longest first. Rotation says whether you seem to be
    playing in rotation already (every household played once before any is
    played again). One save only shows the order of the last turns; old copies
    of the neighbourhood or the game's own backups add earlier ones (the lots'
    save times, from the files or their dates in a zip), so it can count rounds
    and suggest a round number. Lots saved within the same two seconds are the
    game saving the whole neighbourhood, not turns.
  - **Before the tracker:** with old copies, Days played also shows the Sim
    days each household played before the tracker started, from the drop in
    its Sims' age countdowns from one copy to the next (and from the last copy to the
    tracker's first reading). Saves the tracker recorded before December 2026 don't
    count: it read each stage's full length then, which never goes down. The game keeps no record of real time played, so
    real time only counts from when the tracker started.
- A household's panel lists its Sims first, with **Plan**, **Last turn** (what
  happened the last time you played them) and **While you were away** (what
  happened to them since) folded below.
- **Timeline:** promotions, birthdays, new partners, deaths, money and
  your own notes, newest first, grouped by the save they came from (game events
  by the play session they happened in). A couple's changes in one save make one
  line. Chips filter by kind of change, and a list picks one household.
- **Birthdays:** who grows up next, from each Sim's age countdown. The game takes a
  day off it at 6 pm each Sim day the household is played and changes the Sim once it
  goes below 0, so a Sim with 2 days left grows up after 3 more Sim days. "Now" means
  they're due: they grow up once they're awake, or the next time you play them. On
  their last day the Sim's page says a birthday cake works. The **Age in days** column (off at first: tick it
  under Columns ▾) shows how many Sim days old each Sim is, and is blank where the save's numbers can't be trusted
  (many of the game's premade Sims), for pets and for young adults at college. The household page shows each Sim's
  aspiration level at the last save, and Views ▾ → **Permanent platinum** lists the Sims whose Lifetime Want has
  come true.
- **Wants before a turn:** the household up next in Rotation lists each
  Sim's wants and fears from their last save. **Rotation spreadsheet** (at
  the bottom of Rotation) downloads every household laid out like
  PleasantSims' popular rotation sheet, with a cemetery tab.

### Legacy & challenges

- **🏆 Legacy & challenges:** open a household and press **🏆 Start a challenge**: the
  **Legacy Challenge (Core)**, the **Advanced Legacy Challenge** or a **Custom**
  one with your own rules. The tracker keeps the score from your saves,
  counting from the family's first day, and shows 🏆 with the challenge and its
  score on the household's row. A Sim's goals stay with the Sim; a challenge
  started later shows them too (worth no points unless you give them some), so
  they never change a legacy score. One challenge runs per household; two legacy families
  in one neighbourhood each get their own, with its own founder.
- **Legacy family** (a tab in Legacy & challenges): your legacy family in one
  place, with every generation, each generation's heir and the household's
  score. The founder is chosen here; the family tree only shows them.
- **Counted from your saves:** generations, household funds (money only: lot
  value isn't in the save), family friends, lifetime wants that came true, top
  of a career, deaths and graves, babies of close relatives, the kinds of NPC
  the family had children with, twins in the last generation, life states,
  gold talent badges, maxed hobbies and memories such as the social worker or
  the repo man. Things a Sim did only count while they lived in the household
  (what they did before moving out stays).
- **Every point says where it came from:** untick any to leave it out. Some
  need you to **confirm** them (was that grave platinum? were those two
  twins?). Points from before the tracker say **before the tracker**, because
  the game keeps no date for them. A memory from before the tracker of a Sim who
  moved in later counts from the day they moved in, marked to check, since it
  may be from before they joined.
- **Seen in the game:** with TS2 Extender and the Live link (set up in Live),
  Sim Shrink visits to the
  household's lot, reloads (the household's own lot left without saving,
  after a minute or more there) and Re-Nu-You aspiration changes count by
  themselves as you play, even when the tracker isn't open. A game that closed
  unexpectedly also looks like a reload, and so can a visit saved more than
  once while the tracker was closed (only the lot's last save time is kept):
  untick those. Growing up and University's free sophomore change aren't
  counted. Counts you kept by hand before still count beside them. Once a
  save made after it has been read, a reload is also written in the Timeline
  ("Left the lot without saving") and kept there, so it still counts after the
  Live link trims its old records or the household moves house (since 7.00).
- **Finish challenge** keeps the score as it was that day: later play doesn't
  change it. You can still untick or confirm points, and change the counts you
  keep by hand. Challenges finished before 7.00 are kept from the first time
  you open them after updating, leaving out anything dated after they ended.
- **You keep track** of what neither the saves nor the game show (Kaching and
  Motherlode, since the tracker can't see money change while you play; ghost
  colours…) with − and + or a tick. **Edit items** changes the
  points, makes an item a goal, caps it, switches it off or adds your own.
- The presets are your own copies of the official rules (linked from the
  challenge), so change them as you like. Advanced Legacy shows its
  categories out of 10, the Overflow and the final percentage, with your own
  mini-challenges. As the official rules say, Advanced money always gives at
  least 1 point.
- **History** lists each new memory a Sim gets.

### Family & love

- **Family tree:** grandparents down to grandchildren, opening on the last
  Sim you looked at; each card's **⋯** opens, centres, shows life stages or marks
  the heir. Switch to **👑 Legacy**, pick a founder and see every generation, mark
  each generation's heir, and save the tree as a picture. **Pose in Scene** sets
  out the family shown together in Studio's Scene, or a legacy's heirs in a row.
- **Relationships:** couples first, then crushes, love triangles, best
  friends, enemies and Sims without friends, with jump chips, a household filter,
  Their children (in Babies) for each couple and Find a partner for Sims with no friends.
  Friends, best friends and enemies are the game's own: it marks both Sims at once when the daily score (friends)
  or the lifetime score (best friends, enemies) reaches 50 or −50 both ways. A Sim's page shows them as that Sim's
  Relationships panel in the game does, and "Most friends" counts the game's friends, not one Sim's daily score.
- **Babies** (in the side bar's Studio group, with Faces): pick any two Sims, townies included, and see the exact
  chances for their children's hair and eye colours, skin tone and face parts.
  They are the game's own rules, read from its program and checked against a
  real birth: which colours win (by the strength the game gives each colour,
  custom colours included), how the skin tone falls between the parents' skin,
  and which parent each face part (nose, brow, mouth, eyes, jaw, ears) comes
  from. The Sim carrying the baby is the game's "parent 1": the mother, or, for
  two men, the one abducted by aliens (you choose which). The Unsavory
  Charlatans pass on no genes, so a baby with one is made from the other parent
  alone and is always the opposite sex. It also shows the hidden colours they
  could carry, whether the two can try for a baby by the game's rules, twins
  (11%, never in a household of more than 6), children they already have
  together, how they get on, how much room their household has, and **how
  they're related** (cousins, half-brother and sister, step-family, in-laws and
  so on, from the family tree; Find a partner marks relatives the same way).
  **A personality like theirs** suggests a baby's personality from the
  parents': the game itself rolls a random one, so this is for players who set
  inherited personalities by hand (like ModTheSims' Personality Inheritance
  Generator: a range between the parents, or their average).
  **First-Born fix check:** without a fix, the game restarts its genetics dice
  every time it loads, so the first baby born in each play session copies the
  couple's first child. Babies looks in your game's program folder for
  TS2 Extender or Sims2RPC, the mods that fix it (it only reads the file names
  and changes nothing), says whether one is there, and links to both. Without a
  fix, **First-Born mode** shows the likely copy in 3D: their first child's own
  genes and face, as a girl or a boy. A tick box covers a fix the tracker can't
  see. The same check is a row in the Save check, and the Downloads check
  lists these game mods too.
  **TS2 Extender, done for you:** when your game has no First-Born fix, uses
  Sims2RPC (its author now recommends TS2 Extender), or has an older TS2
  Extender, a note at the top of the main screen says so, with **What it fixes**,
  **Open in Live**, **Show me how** (the steps to do it yourself) and **Not now**
  (hidden for 30 days). Since Part 8, installing, updating and Undo live only in the
  **Live** panel; the Save check, the Downloads check, Settings and the main-screen note
  show one line with **Open in Live**, and Find anything finds it as "TS2 Extender and
  the Live link". **Install** (in Live) downloads TS2 Extender from its author's
  own GitHub page (only then), checks it against GitHub's published checksum,
  and lists exactly which files it will add, replace or set aside before you say
  yes. Everything replaced is backed up first, Sims2RPC's files are set aside (not
  deleted), and Live has **Undo**, which puts your game
  back exactly. If the game is in Program Files, Windows asks your permission
  (the prompt names Python, which the tracker runs on). The game must be closed.
  **Other copies of the game:** TS2 Extender has two downloads, one for the
  Legacy Collection and one for the Ultimate Collection and fully patched disc
  copies, and both need Mansion & Garden Stuff. It's known to run on the Steam
  Legacy Collection. On any other copy the tracker offers it only from Live
  and Babies (never as a note on the main screen),
  and first says it hasn't been tried with that copy: if the game crashes or
  won't start, come back and use **Undo** to take it out. Nothing changes
  until you choose **Install at my own risk**. On the EA app's Ultimate
  Collection the warning also says what happened when it was tried there on
  2 December 2026: the game closed before its window opened, and started again
  after **Undo**. The Live link was most likely added at the same time, so it
  isn't known which of the two caused it. On a copy TS2 Extender hasn't been
  tried with, **Also add the Live link** starts unticked, so TS2 Extender can be
  tried on its own first; add the Live link later from Live. A copy without Mansion & Garden's program (Sims2EP9.exe)
  can't have it; for the First-Born fix, Sims2RPC works there.
  **Which version is installed** (since 7.60): the version number inside TS2
  Extender's file can say 1.0 on an older build (found on a friend's copy, where the
  Live link never ran), so **Check for the latest version** also fetches the latest
  release's own file (from the author's GitHub release, checked against GitHub's
  checksum) and compares it with the installed one: Live then says "the latest
  release" or "an older or different build", with Update. Until it has checked, it
  says "its file says 1.0" rather than stating it. If the Live link is in but didn't
  start the last time the game ran, Live and the line at the top of
  the Downloads check say so: usually an older TS2 Extender, or one that isn't loading.
  That line, above the findings, shows TS2 Extender's state and the Live link's at a
  glance, with **Open in Live**. The controls are in the **Live** panel only (always one
  click away in the side bar, or the L key; Settings shows the same one line), and the
  Live button shows a badge
  when an update, a restart or a Live link that didn't start needs you.
  **Recommended fixes:** Game mods also links to the fixes most players use,
  picked from the Mod The Sims essential mods list for your copy of the game:
  Object Limit Fix and Sim Shadow Fix (Ultimate Collection and disc copies),
  Abduction Reaction Fix and Sims2Pack Clean Installer (every copy), and Body
  Shop Installer (Legacy Collection only: its page warns it stops other editions
  from starting). The tracker doesn't download or install these. It knows them
  by their files: Object Limit Fix and Body Shop Installer next to the game show as
  found straight away; Sim Shadow Fix and Abduction Reaction Fix in Downloads show
  as found after a Downloads check. A fix made for the other edition (Object Limit
  Fix or Sim Shadow Fix on the Legacy Collection, Body Shop Installer on any other)
  is marked "found, but not for this copy". Sim Shadow Fix is marked not needed
  when DXVK is next to the game. Game mods also names the other add-ons it knows
  next to the game (Visible Hood FX, the pink flashing fix, LazyDuchess' First-Born,
  make-up lag and RPCLib files, in the game's folder or Sims2RPC's mods folder),
  warns when one is made for another edition, and says when TS2 Extender already
  does its job.
  **Live link:** an optional small script for TS2 Extender (TS2Tracker.lua)
  that only reads: the status line shows whether you're on a lot or in the
  neighbourhood view, and typing `trackernote` and a note in the cheat console
  (Ctrl+Shift+C) adds it to the notes of the household you were playing (once
  the game saves them). **Live from the game:** while you play a lot, the status
  line says which household, which lot and the game's time, and a Sim on that
  lot shows their needs and mood right now, with their skills, personality, job
  performance and relationships updating as you play (shown, never stored: when
  you save, the save takes over). Household Sims the Live link can't see on the
  lot (at work or school, or not found yet) are listed under **Not seen on the
  lot**, and everyone outside the household is marked as visiting (since 7.43).
  Since 7.49 Live also shows **This turn**: the Sim days played this round against
  your turn length, counting those since the last save from how far the Sims' age
  countdowns have dropped (the way Rotation counts; Live link 19 and later, as older
  ones read the stage's length instead), and how long you've been on the lot.
  Each Sim shows their aspiration meter and Reward points, and **Since the last
  save**: whole skill points gained or lost, and relationships that moved by 5 or
  more (the biggest three). The meter is named by the game's own levels: **Platinum**
  from 75, **Gold** from 50, OK from 0, Low from −50 and **Near failure** below that
  (the game's aspiration failure comes at −99). Since 7.50 (Live link 12) the Sim you
  have selected in the game comes first with a **Selected** tag, and each Sim says
  what they're doing: who they're with, or the object they're using ("Using: Bed"),
  and "(on their own)" when they chose it themselves. Object names are the game's
  own, shortened to their first part; not yet checked in the game. Since 7.51 (Live
  link 13) the top of Live also shows the household's **Money** as it changes, with
  the difference since the last save, and with Seasons the **Weather**: the season
  and any rain, snow or hail on the lot. Falling snow was checked in the game on 17 December and
  reads as the game shows it; rain and hail haven't been seen in a test yet.
  A Sim who grew up since the save is left out of the turn's Sim days, since their
  age bar started again (since 7.52). Since 7.53 Live starts with **Needs you**:
  a need or mood in the red, someone growing up at the next 6 pm, or job performance
  low enough for a demotion (below −30) or the sack (−60) (the household's own Sims only). Then the lot at a glance (game time,
  weather, Sims here, this turn, time on the lot, money, bills, the lot's value),
  a note when ageing or free will is off, the household, **Visitors** named by
  their job (Maid, Mail Carrier, Sim Shrink...), and anyone not seen on the lot.
  "Free will" after what a Sim is doing means they chose it themselves. Live
  updates every few seconds. Since 7.54 (Live link 16) only what changes while you
  play is read live: needs, mood, aspiration, what Sims are doing, money and the
  time. Skills, personality, relationships and the rest come from your saves, so
  Sim pages show them after you save; a Sim's "Since the last save" line shows
  how far their job performance has moved (since 7.56). After you leave a lot, Today shows **Last time
  on the lot**: how long, the Sim days, the money and what changed, as Live last
  saw it (kept when the tracker restarts since 7.56; the bills and lot value aren't
  checked in the game yet). While you play, Today's **Up next** card becomes
  **This turn** when the household up next is the one on the lot.
  An older Live link gets an **Update the Live link**
  button in Live. The game loads the Live link only when it starts, and since
  8.28 the tracker puts it in, updates it or takes it out only while the game is
  closed, as it does with every other file the game uses: close the game, update
  it, then start the game again. If the game is still running an older Live link,
  Live says so (since 7.46). While the game is paused or in build mode, Live keeps showing the last
  reading. **Who they might take after** shows, for each
  likely look, the relatives who share it (the parents, their own children,
  grandparents, aunts and uncles), with every life-stage picture the tracker
  has of them. **Their children in 3D** sits at the top of Babies, straight under the couples (it was in 3D faces
  from 7.74, and in the Baby planner before that). Choosing a couple shows the chances straight away; **Show their
  children in 3D** makes the faces, with a bar in each face's place while they're made. After the first press, the
  next couples you choose get theirs by themselves; **Make their children in 3D for each couple I choose** under
  **More** turns that off or on again. It shows one possible child as a toddler, child,
  teen, adult and elder, made from the two parents' saved faces exactly the way
  the game blends them at birth (checked point for point against a real baby),
  with the game's own skin, eyes, eyebrows and hairstyles, lit, shaded and
  framed the way the game draws the portraits it saves (its own lights and
  camera, checked against 74 Sims' portraits; the parents are drawn from the
  faces the game saved for them, unchanged). The faces run from toddler to elder: every newborn has the same face in
  the game, so the baby's skin and eye colours are written under the faces instead. **Girl or boy**, **Hairstyle**
  and **Another child** change the child; **Expression**, **Bigger view** and **Save picture** sit in the row below.
  **More** has the outfit, **Show possible twins** (a second child), head poses, **Real sizes**, **Create-a-Sim
  view** and **Choose who a face part comes from**, which shows children with, say, their mum's nose. The
  parents show their stubble, beards and make-up as the game paints them, and
  their full beards and moustaches (which the game makes in 3D, like hair). They
  wear their own hairstyle and outfit, custom content included (since 7.65 custom
  hair is recognised however it's made); if their own hair can't be drawn,
  **Bigger view** says so beside the game's hairstyle shown instead. Drag a
  face to turn it all the way round (or use the left and right arrow keys on it).
  **Bigger view** (or a double-click on any face) opens
  one face large: drag it to turn it all the way round or up and down, scroll or
  use ＋ and － to zoom (arrow keys and + and − work too), **Starting view** goes back to the front, and switch
  between the parents and each age. **Whole body** shows the Sim head to toe in their outfit
  (a top gets their own saved trousers or skirt, or ones picked from the game's
  in the same colour where there are some), with a bar over the picture while it loads: drag up and down, or use
  the up and down arrow keys, to move along the body, and zoom in close. The Sim stands in
  the game's own pose for their age, and **Body pose** picks another of the
  game's: its Create-a-Sim stances (relaxed, neat, lazy and so on) and the
  photo poses it uses for its own pictures of Sims, and its camera poses (waving,
  thumbs up, ta-dah); which ones depends on the age. **Animation** plays one of
  the game's own animations on the Sim, over and over: cheering, clapping, a fist
  pump, a shrug, a yawn, dances, jumping jacks, stretches and Create-a-Sim idles
  (children have fewer, toddlers none). Since 7.82 the whole-body views draw fat, pregnant and fit Sims as the
  game does, with teens on their own skeleton and standing up straight. If the graphics card is reset (a driver
  update, say), or the browser drops a 3D picture because too many are open at once, the picture comes back on its
  own (since 7.80 and 7.81).
  **Face animation** (in the bigger view) plays one of the game's own face
  animations over and over: natural blinking and swallowing, happy, sad, a laugh,
  a wink, anger and more. A Sim's face moves with a body animation too, as in the
  game (since 7.74). **Faces** (key F, in the side bar's Studio group, or **See in 3D** on a Sim's page) shows any
  Sim, baby to elder, townies and the Social Bunny included; choose a second Sim under **Beside them** to see them
  side by side, or **Whole household** for everyone in the Sim's household. With two Sims, **Their children** opens
  Babies with them (it waits, saying why, until there's a second Sim). Beside the faces are **Clothes**,
  **Expression**, **Head**, **Bigger view**, **Save picture** and, under **More**, **Create-a-Sim view** and **Real
  sizes**. Pets are there too (since 7.75): dogs, cats,
  puppies and kittens, with their own coat, ears and tail as the game saved them; in Whole body they can stand,
  sit, lie down or sleep, and play the game's own pet animations (panting, playing, growling, meowing,
  grooming and more). The first time after the update, the tracker reads the game's 3D files again (a few minutes). **Turn slowly** turns it from side to side, as in Create-a-Sim, and
  **Save picture** keeps it as a picture. **Real sizes** draws every age to the
  same scale, as the game makes them (a toddler's head is about two-thirds the
  size of an adult's); otherwise each face is shown at an adult's size. **Create-a-Sim
  view** (since 7.82) draws each face with Create-a-Sim's own camera and
  lights; whole bodies keep their own. The Photo studio (7.73 to 7.83) has been retired: Studio's Scene does what it did,
  and more. Elder parents
  show their grey hair, as in the game. Every face has its neck and shoulders,
  dressed and framed like the game's own portraits: the parents wear their own
  outfits as the game saved them, and the child wears one of the game's outfits
  at every age. Choose everyday clothes, formal wear, pyjamas, swimwear,
  athletic wear or outerwear (the parents switch to their own saved outfit of
  that kind), and **Other outfits** for different ones. The faces can also
  pull the game's own expressions (a smile, a laugh, a wink, anger and more) and
  take its portrait head poses (looking down, or the head tilted either way),
  hair and collar moving with the head. It's laid out like
  a family tree: the two parents on top, joined by a line to their child at every
  age in one row, with which parts of the face come from whom underneath. **Save picture** saves
  them all as one picture, laid out the same way. The game picks at
  random when the baby is born, so it shows what the child could look like, not
  a promise. The first time, the tracker takes about a minute to read the
  game's 3D files; it only reads them and never changes them. After that the
  first child each time takes about a second (the face shapes it works out from
  the game are kept in `face3d_bases.bin` in its data folder, and worked out
  again only if the game's 3D files change). The faces are drawn by the
  graphics card at the size they show on screen, with smoothed edges (hair
  included) and textures that stay crisp when small.
- **Find a partner:** choose any single Sim (from your households, the
  Family Bin or a townie) to see everyone the right age they could date or marry,
  with close family left out. Sort by best match, who already likes them or name,
  or show only turn-on matches; each row opens for details. Tags show where each Sim lives, in words (household,
  Family Bin, townie). ✓ shows the
  turn-ons they share, the topics they both like talking about, and what their
  children could look like. Sims who wouldn't be attracted to each other (from the
  game's attraction scores in your save) are moved down the list. The **?** beside
  the choices says who the Sim is attracted to and lists their turn-ons.
- **Life states:** witches, PlantSims, werewolves, vampires, zombies and Bigfoot are named next to
  their name and in their panel, and you can search for them, using the game's own names for each
  (a vampire with the smoke off is still a vampire). Witches, PlantSims, vampires and Bigfoot were
  checked in the game; a pet that ran away from home says so on its page.
- **Sim panel extras** (all read from your save and checked in the game): who a
  teen or older Sim is attracted to, school grade (A to F), job performance,
  family friends, all 18 interests, and for college students their major and
  semester. Townies show their group (Socialite, Hobby Maven, Garden Club, a
  tourist) or their service job (maid, mail carrier...).
  - **Chemistry in your game** / **✗ Negative chemistry**: the game's own
    chemistry figure, read from your save, for pairs the game has worked it out
    for (it's what shows as lightning bolts in the game's Relationships panel).
    It also shows on each Sim's Relationships tab.
  - **✓ / ✗ attraction factors**: the game's rules for signs that attract or
    repel, aspirations that suit or clash, and similar personalities. The game
    also counts outfits, makeup and scent, which aren't in the save, so these
    are factors, not a bolt count.
- **Hobby enthusiasm** (Free Time): each Sim's panel shows their enthusiasm for
  every hobby as the game's 10-step bars, marked **(their hobby)** on the hobby they were born to
  love.
- **Hidden skills & abilities:** each Sim's panel shows what the game keeps out
  of sight: fitness (the Personality panel's body-shape meter, checked in game),
  dance skill, University influence, Apartment Life reputation, painting,
  writing, meditation, homework and pool practice, alien abductions, grilled
  cheese eaten, Tai Chi, breakdancing and fire dancing, a
  witch's good or evil magic, and what they've learned (walking, talking, potty
  training, studying, teleporting...) from their memories. Apart from fitness and
  the learned list, none of these show anywhere in the game, so they couldn't be
  compared with it. Chess and yoga aren't stored separately (the game uses Logic
  and Body), and since Seasons there's no romance skill: its slot holds a
  PlantSim's sunshine.
- **Columns ▾** can also add columns for all 18 interests, every hobby's
  enthusiasm, talent badges and turn-ons, and the hidden skills.

### Neighbourhood

- **Album:** snapshots from Storytelling mode and family albums, by
  household. The tracker keeps its own copy, and you can add them to notes.
- **Stats:** Family Funds over time, life events each week, population by
  life stage, singles to marry and neighbourhood records.
- **Guides:** a **Graveyard** of every Sim who has died with their family;
  **Careers** from your own game with pay, hours and what each promotion needs;
  and the **Iconic Sims** and this neighbourhood's **Local stars**.
- **Lots:** every lot in the neighbourhood and its areas (homes, apartments,
  community and hobby lots), who lives where, and each lot's description.
- **Iconic (I):** the fan favourites, by town: Bella, Mortimer, Cassandra and
  Alexander Goth, Don Lothario, the Caliente twins, the Brokes, the Pleasants and
  Darren Dreamer; Olive Specter, Nervous Subject, the Curious brothers, the Grunts,
  the Beakers, Crystal Vu and Knut Futa; Tybalt Capp and Mercutio Monty; Natasha
  Una; Stella Terrano; and the townies fans love (Goopy GilsCarbo, Sandy Bruty,
  Benjamin Long, Meadow Thayer, Marsha Bruenig, Kaylynn Langerak, Mrs.
  CrumpleBottom and the Tricou family). Each has a short bio (the game's own story,
  or what fans make of them where the game gives none) with the fan memes about
  them underneath. Any who live in your neighbourhood can be clicked, and their own
  page shows it too. **Local stars**: most friends, richest households, Sims at the
  top of their career, founders of the biggest families and the most aspiration
  points, from your save. Bios are from The Sims Wiki, TV Tropes and fan forums,
  in our own words; fan theories are called theories.
- **Map:** the whole neighbourhood drawn from your save (land, water, roads,
  bridges, trees and every lot, the way the game's camera sees it), with a tab for
  each area attached to it (University, Downtown, shopping districts, holiday
  spots, the secret society, the magic realm), even when the tracker can't read an
  area's lots (then only its land is drawn); the main map lists the areas attached
  to it, and each area's map says which neighbourhood it belongs to. It works for custom neighbourhoods
  too. **Houses from above** draws each lot the way the game shows it from far
  away (its roofs, shaded by their slope, and its paths, gardens and ponds), read
  from the lot's own file; untick it for plain colours. Click a lot for the
  game's own picture of it, who lives there, and its
  history: every household that lived there and what happened while they did. With
  Studio on, **Check this lot** and **Lot history** open the Lot maker's Lot check on
  that lot, or what was added and taken away on it across your backups. The
  **time slider** steps back through each save that moved someone in or out (and
  your backups, for earlier times, and before those, worked back from the
  tracker's own history of who joined and left each household), showing who lived where then, with the lot's
  picture from your backups. **▶ Play** runs through it. **Save as picture**
  saves the map.
- **Save check** (called Health check before Part 8): looks for the usual signs of a damaged neighbourhood
  (missing or duplicate Sims, broken family trees and more) every time you save.
  It only looks and never changes anything. It also says which game last saved
  the neighbourhood, warns if neighbourhoods in one game folder were last saved by
  different games (one copied in from another copy of the game), and warns if
  brothers and sisters born since the tracker started watching have identical
  genes (a sign the First-Born fix isn't working). If a Sim or household
  record is damaged or in a layout the tracker can't read, it's left out and
  Worth knowing says how many, while the rest of the neighbourhood reads as
  normal. The same goes for a part of the file that's cut short (it's never read
  as zeros) and for wants or genes that couldn't be read: the Sim keeps the ones
  the tracker had (since 7.01). If a household has a baby or grows up while nobody was playing it
  (only a mod such as story progression does that), the Save check says so,
  with a switch for whether those births count in challenge scores (they don't,
  unless you turn it off). History labels any change that happened "while their
  household wasn't being played", and a notice says so once per neighbourhood.
  Time mods (7.16): Community Time by Nopke or CJH puts a token on Sims while
  they're out on a community lot, and the tracker reads it from the save. A
  household with that token in a save, or the save before, counts as played, so
  ageing or a baby while out isn't put down to a story mod, and the time out
  counts towards its next session's Sim days. A visit to its own lot while it
  was out isn't counted as a reload. With TimeSync by LD, History adds that a
  lost job or a jump in money while the household wasn't being played may be
  TimeSync's doing. The Downloads check names these mods (from what's
  inside the files, not their names), warns when two that do the same job are
  both in Downloads, and the Save check has a line for a game with one.
  Findings are split into
  **Problems** and **Worth knowing**; **I know, hide this** moves one you've already
  dealt with out of the way (**Show again** brings it back).
  **Downloads check** (called Custom content before Part 8; in the side bar, key C,
  and at the top of the Save check) opens on the result of the last check. Its top bar
  keeps **Check again**, **Load order** (when files clash), **Go to ▾** (the sections)
  and **⋯** (Look inside every file and the Downloads check tour); Undo is on the
  banner after a change. It reads the whole Downloads folder of the game you pick and explains,
  item by item (a set installed twice, or several recolours missing the same
  mesh, is one item): damaged files (ones the game won't open, the rare kind that
  can crash it while it loads, and ones with only some parts damaged, which the game
  opens without those parts) and packages for The Sims 3
  or 4; .sims2pack files never installed, archives never unpacked and program
  files in the wrong place; mods that change the same game behaviour in different
  ways (listed in the order the game reads them, with which one wins and why,
  and a note when Downloads is on a FAT32 or exFAT drive, where that order can't
  be worked out); objects sharing an ID; recolours whose mesh is missing, and shapes
  and materials whose material or texture is missing (checked against Downloads
  and the game's own files); exact copies, items loaded twice and parts a file
  lists twice inside itself (the game uses only the first copy); very large
  (2048 px and up) textures and very detailed meshes; and which mods change or
  replace the game itself. **What is it?** shows a file's own texture and what
  kind of item it is (hair or clothing with its ages and gender, an object, a
  recolour, a mod and what it changes, a mesh). Files your neighbourhoods use say
  so (**worn by** Sims, **on** lots now or before), with a warning before you take
  them out. **Show in File Explorer** opens the folder with that file picked
  out. **Sims' missing custom content** (in the Downloads check for the
  neighbourhood's own game, and from a Sim's page under ⋯) lists Sims whose
  hair, clothes or accessories come from custom content missing from your
  Downloads folder, plus duplicate or unreadable files there.
  Where files clash, the fixes come gentlest first. **Load last** renames the
  file you want with `z_` in front (or `z_z_`, or `~z_` to beat names that
  start with a bracket such as `[Pfeil]`), so the game reads it after the
  others and it wins (only with the game closed; **Undo** puts the name back). Next comes
  **Check for updates** or **Update**, since a newer version often fixes a
  clash, and only then Set aside.
  **Load order** (at the top, when files clash) lists every clash and lets you
  pick the file you want from each. The tracker works out which files to rename
  so all your picks win, renaming only those it has to; clashes you leave alone
  keep today's winner. If two picks can't both work (the same files clash both
  ways, or the picks go round in a circle), it says so: no order fixes that, so
  an update, a merged file or putting one aside is the way out. One **Rename**
  click does it all, and **Undo** puts every name back.
  **Find the problem file** (called Find the troublemaker before 8.37; also **Find which one…** beside a
  crash's Set aside in Game stability) looks for one problem file by halves: the tracker sets
  half of your Downloads files aside (or only those added since your last game
  without a crash), you play, close the game and say whether the problem still
  happens, and it halves again. About ten rounds find one file in a thousand.
  Files your neighbourhoods use stay in unless you tick **Also search files your
  neighbourhoods use** (then don't save until the search ends, or Sims and lots
  lose what they use), and Stop puts everything back. If the
  problem still happens with every file set aside in turn, it says it isn't one
  of them.
  **Set aside** (on any file, or one click for the obvious fixes: extra
  copies, damaged files, files for another game, recolours missing their mesh,
  or **Keep only this one** where mods clash) moves files out of Downloads into
  the tracker's own set-aside folder, only when you click and only with the game
  closed. Nothing is deleted. Before the first change the tracker records every
  file in Downloads (and so its load order); **Undo** puts everything back
  exactly as it was and checks it. Since 8.28 Undo always asks first and names each
  file it puts back, the Undo in a message too: that one undoes every change made
  since the record, which can be more than the change the message was about. Files your neighbourhoods use need a second,
  clear yes, and Set aside names any photo Sim wearing a file's hair or clothes.
  If Downloads changes after a check, the check says so, with **Check again**. When you close the game after a change, the tracker asks whether
  everything worked: yes empties the set-aside folder, no puts everything back (or it
  asks again next time). Emptying it only sends a file to the Recycle Bin if its
  Mod The Sims page still offers it; anything that can't be downloaded again
  (from another site, of unknown origin, or from a page that's gone) is kept
  for good in the **Mod archive**, with where it came from, until you delete
  it there (**Put back in Downloads** copies one back). The same mod kept
  from two copies of the game is stored once but listed in each copy's archive. The first time you
  open the Downloads check with mods installed, the tracker asks whether to keep a
  **copy of your mod list**: your mod files and the list (load order, sizes and
  where each came from), just the list, or nothing. Copies stay until you
  delete them; **Put back what's missing** brings files back from one (and
  can be undone), and a list-only copy tells you what's missing.
  **Where's it from?** links a file to the page you got it from (package files
  don't say where they came from): paste the address, or **Find it on Mod The
  Sims**. For Mod The Sims pages, **Pictures from the page** shows its
  screenshots and **Check for updates** reads the pages you linked (only when
  you press it) and lists the mods with a new version. **Update** (or **Update
  all**) downloads them, unpacks .zip, .rar and .7z files (with Windows' own
  tools, or 7-Zip for the rest), works out which of your files each new one
  replaces (versions you didn't choose are left out), and runs the full check
  with the update in, all before anything changes; then it shows you the plan
  and any new problems, and installs only when you say so, putting the old
  files aside first. **Install an update I downloaded…** does the same with a
  file you downloaded yourself. Updates are part of the same change, so **↩
  Undo** and the question after playing cover them too.

### Changes to your game

**Changes to your game** (under Look after) lists, newest first, everything the
tracker changed in a game's folders: the Downloads check's open change set (set
aside, Load last, installs and updates, undone together as one set), TS2
Extender installs, the Live link going in or out, what Studio put in the game
(made items, photo Sims, songs and lots) and versions put in the game. Each line
has its own Undo, the same as where the change was made; a version opens
Versions & backups instead, since switching back is how a version is undone.
Undone lines stay, greyed, for 30 days. It only reads each part's own record.
Studio's own windows send you here to undo what they put in the game. An undone
hair or clothes colour, furniture colour, make-up, eye colour, skin tone,
accessory, wall or floor keeps a copy, and its line has **Put it back**: the copy
is checked again and saved as new, with the game closed. Taking out an eye colour
or skin tone first names the Sims who carry it.

### Versions & backups

**Versions & backups** (in the side bar, or press **V**) keeps
every copy of your neighbourhoods in one place, on four tabs: Versions, Backups,
Storage and Settings. **Point at any neighbourhood** to
see how many backups and other versions it has (and open Versions & backups), or
right-click it for quick actions. Making a new version never
deletes or changes the old one, and the screen shows exactly where on your PC
each version and backup is kept.

- **Versions:** a version is a whole, separate copy of a neighbourhood. One is in
  your game. Others wait in the tracker's `Neighborhood Versions` folder, next to
  its backups. Click a version's name to rename it (for example "Legacy
  challenge" or "Fresh start"). Each version keeps its own notes, history and
  backups.
  - **▶ Switch to…** puts a stored version in your game. The one that was there is
    stored first, so nothing is lost.
  - The three choices are named the same everywhere, each with what it does
    to your game:
    - **Back up:** a safety snapshot. Your game isn't changed.
    - **New version:** a second, separate copy you can swap in and play,
      made from now or from a backup. Your game isn't changed.
    - **Fresh Maxis start:** swaps the one in your game for a brand-new copy.
  - **Fresh Maxis start** (for neighbourhoods that came with the game, and
    since 7.17 only when its name matches the game's own, so a custom
    neighbourhood saved as N001 isn't offered Pleasantview) stores the version you're playing, then copies a brand-new one into your
    game from the game's own original files, just as it came. (The game itself
    only does this when the whole Neighborhoods folder is new, not for one
    neighbourhood, so the tracker does it for you.)
  - **Delete…** (under a stored version's **⋯**) is only for stored versions, and only once you type the
    version's name. It goes to the Recycle Bin, with its backups.
- **Backups:** after you play (once the game is closed), the tracker saves a
  zip copy of every neighbourhood you played, keeping the newest 3 of each and one a week for the month before
  (since 7.56; it kept only the newest before, and you can still choose how many). Older ones go to the Recycle
  Bin. **Go back to a backup** (beside Back up, New version and Fresh Maxis start) opens the Backups tab at the
  newest. Open a
  version's backups to:
  - **Restore…** a backup in place of that version. The tracker backs up what's
    there first, just in case.
  - **New version from this…**, which keeps the backup as a separate version.
  - **Check** whether anything in it is missing now.
  - **Delete this backup** (it goes to the Recycle Bin).
  - Use **Back up now** before anything risky. A bar shows how far it has got
    (by the size of the files copied so far), then a message says it's done or why
    it couldn't be.

  About once a week, with the game closed, the tracker opens each neighbourhood's
  newest backup in a folder of its own, the way Restore would, and reads it, to
  make sure it would restore. If one doesn't, **Versions & backups** gets a dot
  and says which backup and why; a new backup is made after you next play, and
  that one is checked soon after. The game's own folder isn't touched.

  When only the newest backup is kept, the tracker compares the one before with
  the new one before clearing it out (the usual choice since 7.56 keeps one from
  each of the last few weeks instead). If Sims or households have disappeared since, the older backup is kept
  (marked **kept**) and you're told, so a save that went wrong can never push
  out your last good copy (if the comparison can't be made, the older one is kept
  too). Backups made before a restore aren't cleared out by the usual rule either;
  the newest 3 kept and 3 before-restore backups stay, and older ones go to the
  Recycle Bin. If the tracker or the PC stops halfway through moving or restoring
  a neighbourhood, it finishes or undoes that the next time it starts (with the
  game closed), and clears away any half-made copies of its own files. Since
  7.01 that includes its records of which version is where, so a version stored
  or swapped when the PC stopped is listed in the right place with its history.
  **What's using space** lists backups, stored versions, the tracker's
  own data and more, with tidy-up buttons for older kept backups and backups of
  neighbourhoods that are gone (to the Recycle Bin).

  Each neighbourhood has its own backup folder. Before 7.15, two neighbourhood
  folders whose names differed only in letters other than plain A to Z, digits,
  `_` and `-` (such as `Ä001` and `Ö001`) shared one, and clearing out older
  backups of one could remove the other's. Since 7.15 such a name gets a short
  code added to its backup folder's name, and an old folder moves to it the next
  time the tracker starts (on the second backup drive too). A folder more than
  one neighbourhood already shared stays where it is with a note inside: both
  neighbourhoods still list its backups, and it's never cleared out.

  The backup settings (automatic backups, how many to keep, a second copy on
  another drive or OneDrive) are on the Settings tab.
- Swapping, restoring and storing only work while The Sims 2 is closed.
- A neighbourhood that's only stored in the tracker (for example right after a
  Fresh Maxis start) shows as a dashed **only stored** button next to the
  others.

### Export and more

- **Phone view** (in Settings, off until you turn it on): your households
  (in rotation order, with who's up next and when each last played), birthdays
  and the Timeline (grouped by save, game events in plain words), on a phone or
  tablet on the same Wi-Fi as your PC. Households start with Today: up next,
  birthdays in the next 2 days, a recent crash and when the neighbourhood was
  last backed up. While you play, an **On the lot now** tab shows who's on the
  lot with their mood and needs, from the Live link's reading on the PC. If the PC can't be reached for a moment,
  the phone keeps showing what it last had and says so. A phone left open
  doesn't keep the tracker running: it still closes by itself once no window is
  open on the PC (since 6.99). To open it, point the phone's camera at the QR code in
  Settings, or type the address shown under it. The QR code is made by the
  tracker itself, so the private address never goes to any website. It only
  shows things (nothing can be changed from the phone, and notes stay on the PC),
  only answers devices on your own home network, never the internet, and only
  with the secret key in its address (**Make a new address** stops the old one).
  The first time, Windows may ask whether to let Python through its firewall:
  choose **Private networks**. After 20 wrong addresses from one device, the
  phone view stops answering it for an hour (the icons a phone asks for by
  itself don't count, since 7.02).

- **Export ▾** (above the table) downloads the neighbourhood as an Excel spreadsheet, in the
  classic tracking-spreadsheet layout (or the PleasantSims rotation layout, from
  Rotation).
- **Import…** (next to Export, since 7.55) reads a tracking spreadsheet you kept
  before the tracker: Pleasant Sims', BellaDovah's, Sims2Squared's (with its Graveyard
  tab), Serencie93's, or the tracker's own export, as .xlsx or .csv (Google Sheets:
  File, Download, Microsoft Excel). A home-made or unknown tracker works too, within
  reason: a heading row anywhere in a tab's first 10 rows naming the Sims ("First
  name" and "Last name", "Given name" and "Surname", or one "Name" / "Sim" column
  written "Mary-Sue Pleasant" or "Pleasant, Mary-Sue"), with notes under "Notes",
  "Comments", "Remarks", "Story", "Journal", "Plans", "To do" or "Cause of death". It says which layout it found, how many Sims it
  matched by name and which names it couldn't, and adds only what your saves don't
  have: each Sim's notes, upcoming events and causes of death as notes on that Sim,
  and if you tick them the household order and round. A note already there isn't
  added twice, two Sims with the same name aren't guessed, a married name with the
  maiden name in brackets ("Lothario (nee Goth)") is tried both ways, and **Undo
  notes** takes the imported notes away. Generation, ages, careers and the like come
  from your saves (generation from the legacy founder), so they aren't imported.
- A reminder to roll the pacifier in Create-a-Sim appears when the game opens.
- **? Help** (top right) explains everything inside the app, in the same groups as the side bar, with a search box. Its **Tours** button has a short tour for each part.

### Studio

The **Studio** heading in the side bar opens Studio's own page: a line on what each
tool makes, with **Open**, and a short Studio tour (offered there until you've taken
it, and at the top of the Studio guide). Every Studio tool has a **Guide** button.

Since 7.83 **Studio** is part of the tracker (it makes the download about 120 MB,
for its face and pose models). **Faces** opens in the side drawer (Babies is with
it under Family & love), **Scene**, **Videos** and **Make for the game** fill the
window, and **Photo Sims** (Phase 5) lists every Sim made from a photo, each with
Change, Put in the game, Share, Pose in Scene and Undo, and **New from a photo**. The **Lot maker** (in
Studio's side bar) builds lots for the game's lot bin. Its tools for bringing in a
plan, photo or scan, and a family and a Sims2Pack, are folded until you open them; a
floor plan picture and its scale are kept with the lot (in this browser) and come back
with Carry on.
On the plan, **Select** picks up a wall, door, window, thing or roof to drag, turn (R)
or take away (Delete); dragging a room's wall moves that side of the room, and a click
with **Erase** takes just the one thing under it. The plan shows what a drag will make
and its size, and why before you let go if it won't be allowed; the mouse wheel zooms
and the middle button (or Space) moves the view. Walls and floors can be chosen from a
picker with pictures, in the game's own groups. The keyboard works too: number keys
for tools, Page Up and Page Down for storeys, arrows and Enter to draw.
**Make for the game** is grouped into A Sim's looks, Clothes, Homes, and Sims and
sound; each kind says if it still needs a check in the game, and a
new look can go straight onto a photo Sim with **Use on a photo Sim**. Its Start
from list has one card for each item, with its ages inside it (hair and clothes
cards show the item's picture), and **Age** and **Kind** beside Find. An item
opens in its own colour; each colour has a box for its colour code, the last
eight colours used, **Back to the game's colour** and **Hold to compare**.
**Check only** and **Put in the game** are at the top; pattern, your own picture
and painting by hand are under **More**, where **Place it by hand** lets you drag
a picture into place and size it with the mouse wheel (or press **Fit** or
**Fill**). Every Studio slider shows its number; double-click one to put it back.
Scene poses Sims, babies and pets with the game's own furniture, lots and
animations, and makes music videos from a video you choose. Create a Sim makes a
Sim from a photo.
In Scene, what's selected has an outline: drag it, nudge it with the arrow keys,
turn it with **R**, raise it with Page Up, copy furniture with Ctrl+D, or
right-click for a menu of the same. Ctrl+click adds to the selection and Ctrl+drag
on empty floor selects inside a box; Shift always means finer, and **?** lists
every key.
A photo Sim can wear custom skins, eye and hair colours, make-up, brows and beards
from your Downloads folder or made in Make for the game, as well as the game's own,
and the lipstick and facial hair Studio suggests from the photo can be one of them.
Hairstyles are offered by what the game's files say they are, so Studio's own hair
colours and Downloads hair with unusual names are in the list. **Check for closer
matches** on a saved photo Sim looks again with today's choices and shows before and
after; nothing changes until you pick.
**Find online…** beside Hairstyle and Clothes (and glasses, when the photo shows
some) looks through Mod The Sims' newest Sims 2 hair and clothes and lists the ones
closest to the photo. The first time, it asks to get its picture-matching model
(107 MB, from this tracker's GitHub page). **Try the closest 3 on them** puts each
on the Sim in 3D from a holding folder, not the game; **Keep** or **Add** then goes
through the usual Add from Mod The Sims checks, with Undo. One already in your
Downloads folder from Mod The Sims says Installed instead. **Look in other places
too** adds LeeFish, the Internet Archive and, for clothes, Around the Sims 2; those
open in your browser.
The photo window shows their Sim in 3D: drag to turn them all the way round, or
switch to the whole body. **Add photos from other angles** takes up to five more
photos of the same person (turned to the side, at an angle, or from the back), each
marked with its angle. Photos taken on other days, in other light or with another
expression are fine: each is read with its own expression, and the face is fitted
to every photo that shows it. Hair and clothes can be taken from any of them.
Studio sets Sex from the face when it's clear (change it if it's wrong), and an
extra photo that is blurred, dim, small or smiling says so on its card, as it
helps less. A hair colour made with **Hair in the photo's colour**, or an eye
colour made with **Eyes in the photo's colour**, is worn by their Sim as soon as
it's made (eye colours are genes, so their children can inherit it). Brows are
chosen by their shape in the photo, and **Brows in the photo's colour** makes
their brows in the photo's own brow colour. Under **Extras**, a mole, freckles, a
scar or a birthmark can be added by choosing it and clicking it in the photo (or with
**Place on their face**, on the 3D face), **Shadow under the eyes** darkens the skin under each eye, and
**Age lines** draws the game's own age lines (light, medium or strong) on adults
and elders, at half the game's strength.
Colours come from the best-lit of the photos. The **Colours** tab shows the
photo's cheek, hair and eye beside the colours chosen for them, and says when
none of the game's four hair colours is close. **Click something white or
grey** in the photo (a wall, paper or a grey card) to even the light for the
hair and eyes.

**Videos** puts your own video together, as a video editing program does. In
Scene, **Save picture or video** then **Add to my video** turns the timeline, what's
playing (a dance, a move, an interaction) or a still picture into a clip. In
Videos, **Add…** brings in saved scenes, music videos, your own MP4 and MOV
videos (phone videos either way up; up to 400 MB and 10 minutes each), pictures,
titles, the game's music and your own songs. **From the Timeline** turns a Sim's
or household's events (or a legacy's heirs) into title cards. Drag clips to put them in order, drag their ends
to trim them, and pick how each one joins the last (a cross-fade by default, or a
cut, a fade through black or white, or a slide). Pictures can drift or zoom
slowly, titles go over the picture, and the music fades in and out. Ends snap to
the red line and to other clips (Alt places freely), titles stay with the clip
under them as clips are trimmed or moved, Shift-click selects several, **[** and
**]** trim to the red line, Ctrl and the mouse wheel zoom (**Whole video** fits it
all), and **Split** names the clip it will cut. **Make the video** makes one MP4 in
the page and saves it straight away; a long one can be stopped and carried on
later. Videos opens straight into the editor (Scene loads quietly behind it, as it
draws the Scene clips), and the top bar says when the video is kept. **Make a
music video…** (in File, or Add's Music videos) opens Scene's music video maker,
which says up front who dances, where, and how the camera follows the song; a
music video keeps the scene it was made in, so Carry on can open it again. Scene's
button for it is now **Dance from a video**, and Scene records clips (**Record a
clip**). Videos are kept in the tracker's data folder, never in the game, and show
on the pages of the Sims in them (Remove takes one off a Sim's page, with Undo).
Songs you put on the game's radio come first in Scene's music, and a finished
music video's song can go onto the radio the same way. Scene's setting can be an
Album photo, and a scene with Sims this version of the neighbourhood doesn't have
says so and can leave them out. A few things write into the game, each only when you click,
with the game closed, and each with Undo:

- a photo Sim saved into the game's `SavedSims` folder, with their moles, freckles,
  scars, birthmarks, age lines and shadow under the eyes as one make-up of their own
  (in the blush place) in `Downloads\Sims 2 Tracker made`;
- new walls and floors for Build mode, skin tones, eye colours and hairstyles made to
  a photo, from **Make for the game**;
- a lot from the **Lot maker** into the game's lot bin, on its own or with a family
  of photo Sims;
- your own songs copied into one of the game's radio station folders;
- new colours of the game's own hair and clothes, made in **Make for the game**
  (one colour, or two as streaks, ombré or tips, with a pattern, your own picture
  or your own painting on top) and saved into `Downloads\Sims 2 Tracker made`
  (never replacing anything already there), and new colours of the game's
  furniture for Buy mode, made the same way, and new colours of the game's
  lipsticks, eyeshadows, eyeliners, blushes, eyebrows, beards and stubble for
  Create-a-Sim, and of the game's glasses, earrings and bracelets;
- an item from a Mod The Sims page you paste, into
  `Downloads\Sims 2 Tracker downloads`;
- a made item from a file a friend shared with you (see below), made again from
  your own game's files and checked like everything Studio makes.

**Sharing** (since 7.92): **Share** next to a photo Sim, a saved scene, a video
or a made colour saves one `.s2tshare` file to send to a friend who also has the
tracker. Before it's saved you see what goes in and what's left out. Kept photos
and video of real people, and your own pictures, songs and videos, go only if you
tick them. Sims from your neighbourhood stay out (a friend sees them only in the
same neighbourhood, such as a premade one), and made items travel as a recipe
rather than a file, so their game makes them again from its own files. **Open a
shared file** (in Scene, Videos, Make for the game, or Versions & backups) shows
what it holds and what you're missing before anything is added; things you have
already are skipped, and anything with an ID you already use gets a new one. Made
items wait under **From shared files** in Make for the game until you press **Put
in the game**, and they get a new name if theirs would clash with something in
your game or Downloads folder.

A video from a link you paste is fetched only when you press **Get it** (public
addresses only, MP4 or WebM, up to 200 MB and 5 minutes).

## Your data

Your notes, heirs, rotation order, challenges and goals, ratings, history and pictures
live in the `data` folder next to **Sims 2 Tracker.exe**, along with neighbourhood
backups and stored versions, mods you've put aside (until you confirm everything
works), the Mod archive and copies of your mod list, so copying that folder copies
everything. Sims who move away or are deleted from the game stay in the tracker.

Since 6.98, Album photos and Sims' portraits are picture files in the `pictures`
folder inside the data folder, each named by a checksum of its contents (so one
picture used by several versions of a neighbourhood is stored once). The database
keeps only their names. A tracker updated from an older version moves them out
of the database by itself, a few at a time, writing and checking each file before
emptying its copy in the database. Picture files are never deleted.

The tracker also makes a copy of its own data every day in `data\backups`,
keeping the last 3 days and one in each calendar week for the month before (at most 7 copies,
in case something is only noticed weeks later; before 7.56 only the newest few were really kept); **Settings → Your data** can keep
the last 3, 7 or 14 days instead.

Since 7.92 Studio's own work (scenes, photo Sims, video projects, poses and the
record of made items, in `data\studio` (each game folder's own record) and `data\made`) is in that daily copy
too, as `studio-<date>.s2tshare` beside it, without video files (they're often
large; at most 300 MB of these copies are kept). **Versions & backups → Storage →
Export all my Studio work** saves everything, videos included unless you untick
them, as one file you can open on another PC with **Open a shared file**.

The tracker never sends your data anywhere (the phone view, if you turn it on,
only answers your own devices at home). By itself it only fetches the update
check on this GitHub page (you can turn it off in Settings). Custom content
pages on Mod The Sims are read only when you press a button (link a file, check
for updates, show pictures, update), and then the tracker only tells Mod The
Sims which page it wants, as "Sims 2 Tracker"; the links you make stay in your
data folder. Studio's **Find online** reads Mod The Sims' listings, and on **Look
in other places too** LeeFish, the Internet Archive and Around the Sims 2, only when
you press those buttons, at the pace each site asks for; the photo is compared with
the pictures on this PC and never leaves it.

The tracker reads your saves without ever changing them. Since 7.29 it reads them
in a way that still lets the game rename or delete a file at that moment, so a
save made while the tracker happens to be reading can't be held up by it.

## Custom neighbourhoods and gameplay mods

- **Downloaded neighbourhoods** (Perfectwood, Open Pleasantview, Binwood, Binwood:
  Unleashed, Tinywood, Uber-Megahood and others; Tinywood and Uber-Megahood were
  tried with the real downloads for 7.31) are read like any other, whatever
  their folder number (N373, N777 and so on). Households in shopping districts and
  other attached areas are in the rotation and on the map, and several households
  on one lot (apartments, or a whole neighbourhood on one lot) all show.
- **A neighbourhood named after one of the game's own** (Uber-Megahood is called
  Pleasantview) is only compared with the game's original copy if most of its Sims
  come from it, so a remake or a megahood doesn't get a long false list under
  "Since the neighbourhood was new".
- **Lots and apartment buildings with a lot of Sims:** the Live link follows up to
  40 Sims on a lot. Since 7.32 the household you're playing always comes first.
- **Story Progression and other mods that change households you aren't playing:**
  History marks those changes, and the Save check has a switch for leaving such
  births out of challenge scores.
- **Community Time** (Nopke's or CJH's) and **TimeSync** are recognised by their
  contents, so time Sims spend out on a community lot counts towards their own
  household.
- **Visits to another household's home** (Visit Other Sims, or Story Progression's
  visits): with the Live link in, the household you were playing counts as played,
  not the one whose home it was. Without the Live link, the tracker can only go by
  which lot the game saved.
  The same goes for travel mods that take a household to another home or lot
  (Visit Other Sims Alone, Community Bus, Walk To Lot, Call Taxi for children, Lot
  Visit Mod, Local Walk-bys, Simlogical's Keys Expansion).
- **Clock and time mods** (Time Controller, Time Control Clock, Freezer Clock, Day
  Setter, Timing Fix, Go Out, No College Time Progression on Community Lots,
  Seasons and Weather Controller): the tracker goes by what the saves say, not by
  how long you played, so a stopped, faster or reset clock doesn't confuse it. The
  Live link shows the clock the game reports.
- **Mods that only change the game** (Apartments and Shopping on the Same Lot,
  Fix Subhood Selection, Visible Hood FX, clean subhood templates, open-world lots,
  community lot skilling, sleeping on community lots, Visitor Controller, the
  Phonebook and Coworkers Phonebook mods) don't change what the tracker reads, so
  nothing needs to be set up for them. Widespot, Polgannon and Tumbleton are read
  like any other downloaded neighbourhood or subhood.

## Known issues

Things the tracker can't do yet, or can only guess. Ideas left for later are in
[docs/PARKED.md](docs/PARKED.md).

- **Phone view away from home:** the phone view checks that a phone is on a
  private network, which café, hotel and campus Wi-Fi also are, and its page isn't
  encrypted. Turn it off before taking the PC onto a network you don't trust.

- **Sim days from before December 2026:** until then the tracker read each life
  stage's full length instead of the age countdown, so saves it recorded before
  that don't add to Rotation's Sim days, and "grew up about N days before the
  tracker" isn't shown for neighbourhoods it first read before then.

- **Lots made in 8.23 or 8.24 with a door, a window or a thing bigger than one tile:**
  the game can stop responding when it saves while Sims are on the lot. Those
  versions listed each thing's parts in a different order from the game's own, and
  a script the game runs on saving can go round that list for ever. 8.25 lists them
  as the game does. A lot like that already in a neighbourhood or the lot bin keeps
  the old order: undo it in the Lot maker, or bulldoze it in the game, then make
  it again and put it in.

- **Glasses and jewellery in Make for the game:** new colours are shown flat. Metal
  rings and studs coloured only by their shine aren't offered, nor is Bon Voyage
  jewellery sold only in its holiday shops, which Create-a-Sim doesn't list.

- **Building in the Lot maker:** ground-floor rooms, walls, floors, paint, roofs,
  doors, windows, things and one upstairs go in the lot bin. Rooms go on ground that isn't too steep, at least 2 tiles from the lot's
  sides and back and a tile back from the street, as near as the game's own lots build walls. Gentle slopes are
  levelled under what you build, as Build mode levels them. One storey can go above
  the ground floor, over its rooms and floors; foundations and stairs come
  later, so for now an upstairs can only be reached once you add stairs in the
  game. Room sizes printed on a floor plan are read with Windows' own text reading, which needs the English
  language pack (installed with English Windows); without it, Find the scale asks for two clicks and a length.
  Floor plans, room scans and real buildings go in at a room size, 1.5 tiles a metre unless you pick another,
  because the game's own rooms are bigger than real ones. Room checks are warnings from the game's own houses.
  Trace walls puts each wall of a floor plan on the nearest tile edge, so a room can come out a tile bigger or
  smaller than drawn; fix it with Wall and Erase.
  Roofs come in three shapes (gable either way, and hipped), all in one
  covering, as the game keeps them; Gray Slate unless you pick another. Show in 3D draws the lot in
  your game's own walls, floors and roof; it needs the game's 3D files read first,
  which takes a few minutes the first time. Its roofs are drawn by the tracker to the
  game's own measures (eaves, slope and ridge height), in Use in a scene too. In
  the game they show and hide as its own roofs do: from the floor above with walls
  up, or with the Roof tool, and not on the ground floor. The walk check
  counts the Lot maker's own doors; stairs still go in with the game's Build mode.
  Doors, windows and things come from your game's own ready-made lots, and only
  from lots no newer than the lot being made. Doors, windows and things that take
  more than one tile (beds, sofas, bathtubs) are copied whole, every part. A bath
  needs a wall across one of its ends, as the game places them; Lot check says so
  if one hasn't.
  The build cost uses build mode's full prices for walls, wallpaper and floors;
  it may differ a little from the game's own total, and what moving in charges
  hasn't been checked in the game yet. Save as a Sims2Pack takes what the lot bin
  takes, and the pack lists only the base game.
  A lot shared with Share in Lots you're making is built from your friend's own
  game: when they carry on with it, walls and floors their game hasn't got
  become the ones they've chosen, and doors, windows and things it hasn't got
  are left off, with a line saying how many. A tracker older than this one
  can't open a shared lot.
  Lot check (Lots in this neighbourhood, in the Lot maker) doesn't judge whether
  Sims can reach every room on a lot with a lift, or with stairs it
  can't follow, when something there looks shut; it says how many it left. It
  works from the lot's doors, arches, gates and stairs, not the game's own
  route finding, so what it says is worth a look in the game first.
  A lot's history (under Lot check) compares only the things placed on the lot,
  not its walls, floors or roof, and reads the newest 30 backups.
  A family for a made lot (Put in with the family, in the Lot maker) takes what
  Put in the lot bin takes.
  From a real building squares the outline to the game's 1 m tiles, so round
  or slanted walls become steps, and the building is turned so most of its walls
  line up. It builds one big room a storey, up to two storeys, with gable or
  hipped roofs over its rectangles; inside walls are yours to add (a floor plan
  picture can go under it as a guide). A building too big for your biggest lot
  at the room size chosen is refused, with the size it needs; a smaller room size
  or part of the building may fit. Finding buildings by position asks OpenStreetMap's map
  service, which can take up to a minute (an address or postcode is looked up first with
  OpenStreetMap's search, which sends it what you typed); a map file saved from
  openstreetmap.org works without it. Windows and doors from a photo of the
  front go only on the side facing the street, one game window a tile of the
  box you drag and one door a box, and doors only on the ground floor; a photo
  taken from far to one side is made flat less well.
  From a photo of a room finds walls and floors by each one's average colour,
  so a patterned or picture wallpaper can come up for a plain colour; it needs
  the game's 3D files read first. From a room scan reads Apple RoomPlan scans
  saved as JSON (other phones' scans aren't read), the ground floor only; it
  was tried with 13 real scans, not yet with one of yours. Its walls are rounded to
  whole tiles at the room size chosen; a room left open by a doorway with no door gets no floor until
  you close it.

- **Tables from sizes in Make for the game:** only end tables and low side tables
  so far, each on one tile, and their tops stay at the game table's height (80 cm
  and 50 cm) so Sims can still put things on them. Their finishes are the game's
  own floor textures or a part of your own photo. Sizes read off a photo are only
  as good as the marks: an edge seen at an angle reads short, so check them. A made
  table has held a lamp in the game and kept it through a save; a Sim eating at one
  hasn't been watched yet. Shelves, counters, beds, wardrobes and sofas come later.
- **Decor from a photo in Make for the game** is a copy of the game's Vase
  Collection, shaped from your photo and wearing it. Round things work best
  without the photo-to-3D model: the outline is spun round, so a handle or spout
  becomes a ring. The photo-to-3D model (514 MB, got once from the decor panel)
  needs a graphics card that Edge can use (WebGPU), and the back of
  the shape is its guess. The back of the picture is the front mirrored.

- **Paintings in Make for the game:** a photo goes only in the game's flat
  paintings, posters and tapestries (28 of them). Masks, fish reliefs and other
  shaped pieces keep their own pictures, though Furniture colours can still
  recolour them. All but one come with expansion or stuff packs; the base game's
  is the Central Asian wall tapestry.

- **Skin tones in Make for the game:** made tones go in the game and are
  listed under Custom Skins. A photo Sim in a made tone goes in wearing it, and
  a child made from two of them in Create-a-Sim wears it too; a baby born in
  the game hasn't been tried yet. A photo Sim in a tone from your Downloads
  folder wears the nearest of the game's own tones.

- **Sim Bin pictures of photo Sims put in before 8.13** may show another
  saved Sim's picture. Put the Sim in again to give them their own.

- **Hairstyles made to a photo** come with the teen, child and toddler
  versions of the game style they're copied from, where it has them, so a Sim
  keeps the style when their age is changed in Create-a-Sim. A real birthday
  in the game hasn't been tried yet.

- **Sims2Packs from Make for the game:** a Sims2Pack of something from You've
  made hasn't been through the Clean Installer yet. It holds only files the
  tracker made; other custom content a Sim wears from your Downloads folder is
  named, not packed.

- **New custom content on some drives:** the tracker asks Windows to tell it
  when anything in a Downloads folder changes, so 3D faces and Studio show new
  custom content straight away. Where Windows can't watch the folder (some
  network drives, or more than 60 watched game folders), it's looked at again
  every two minutes instead, as before.

- **The memory gauge is an estimate until checked in a real session:** its figures come from research. It reads
  Material Detail from the game's settings file, which the game writes only when it's quit normally (not on Apply in
  Options, and not after a crash), so a change made in Options counts from the next normal quit.
- **Old crashes from before the tracker saw the game's program:** the tracker
  records the game's 4 GB setting from the program file's date, so for a crash
  from before that date it can only say the game may have run out of memory.

- **Skin tone from photos in coloured light:** Create a Sim reads the skin as
  the photo shows it, so a light face in warm indoor light can come out a tone
  too dark, and a dark face lit hard against black a tone too light. With
  several photos the best-lit one is used, and the Colours tab shows the photo's
  cheek beside the tone chosen; choose the tone yourself if it looks wrong. A
  white or grey you click evens the hair and eyes, not the skin (it made skin
  tones worse when measured).

- **Custom colours on photo Sims put in the game:** a photo Sim with a custom
  eye or hair colour, custom make-up, or a skin tone from your Downloads folder is
  saved into the game's `SavedSims` folder with the game's nearest own colours and
  without the custom make-up, until each has been tried in the game. A skin tone
  made in Studio goes in as chosen. Studio draws them all as chosen.

- **Custom glasses and jewellery on photo Sims:** only the game's own are offered
  for now.

- **Moving house:** a household that moves to another lot, or into or out of the
  Family Bin, shows its new lot and money, but the Timeline doesn't list the move
  itself. A move is listed only when a Sim joins or leaves a household.

- **The Live link's folder** (Documents\EA Games\<game>\TS2Tracker) is trusted for
  history: a program that writes made-up lines there could add made-up reloads, Sim
  Shrink visits or aspiration changes. Anything able to do that could also change the
  tracker's own data, so it's no extra risk, but it's worth knowing.

- **Very short visits:** since 7.53 a lot saved with nothing about its household's
  Sims changed isn't counted as played, because quitting without saving rewrites the
  lot as it was. A visit so short that nothing changed at all (no age countdown, skill,
  relationship, memory or money) isn't counted either. Since 7.56 the household's
  relationships are compared too, so a short visit where they only talked counts;
  since 7.57 only when the Live link saw that household played (without it, a lot the
  game rewrote because a neighbour or a visitor was played would count).
- **Damaged files that can crash the game:** a package claiming far more contents than it holds makes the game
  set aside memory for all of them before it looks. The Downloads check says such a file may crash the game
  once the claim reaches 256 MB, and that it will from 2 GB; where in between it starts to fail depends on how
  much memory the game has free, so a smaller false claim is listed as a file the game won't open.
- **Load order on other drives:** the check works out which clashing file wins from the order Windows lists an
  NTFS drive's files in (names compared in capitals). On a FAT32 or exFAT drive, such as some memory sticks,
  Windows lists files in about the order they were added, so the winner shown there may be wrong and Load last
  may not change it. The check says so when Downloads is on such a drive.
- **TS2 Extender's install step** runs with Windows' permission from the tracker's
  own folder. A program already running as you could change that folder's files
  before you say yes to Windows; anything able to do that could already change your
  saves, so it's no extra risk, but it's worth knowing.

- **Some want names are cut short:** the game fills in parts of a want's name as you play (an object kind, a skill,
  an amount), and the save doesn't always say which, so the tracker leaves those parts out: "Buy" or "Reach Level 5".
  A number that isn't known to be money is left out too ("Buy something pricey", not "Buy at least 10045"); money keeps its sign
  ("Earn §5,000").
- **Days before the tracker:** about a third of the game's memories have no
  date, so they show without a day. Days are only compared within one household,
  since it isn't known whether every household counts days the same way.
- **Growing up before the tracker** is worked out from the game's usual life
  stage lengths, so it's roughly right, not exact. It isn't shown for young
  adults, elders, or Sims who don't age.
- **Since the neighbourhood was new** leaves out Sims who moved in: they can't
  be told apart from the families the expansion packs add.
- **TS2 Extender** is only known to run on the Steam Legacy Collection. When it
  was tried on the EA app's Ultimate Collection on 2 December 2026, the game
  closed before its window opened (**Undo** put it right); the Live link went
  in at the same time, so it isn't known which caused it.
- **The Live link in 7.30 and 7.31** (versions 4 and 5) didn't start in the game
  at all: if you updated it in one of those, update it again. Live link 6 (7.32)
  was checked in the game on 3 December 2026: it starts, looks over a family lot
  (30 by 30 tiles) in about 1 ms, and keeps the played household first on a full
  lot. The gain on a very big lot is worked out, not measured. What the game saves
  for a visit to a community lot and for apartments was checked in the game on 4
  December 2026; a visit to another household's home needs a visiting mod, so it
  hasn't been.
  Live link 7 (7.33) reads the Sims on a busy lot over several frames; it was
  checked in the game on 4 December 2026.
- **Live missing household Sims** (found in the game on 5 December 2026: two of
  the four Smiths missing for hours): Live link 8 (7.43) keeps looking for them,
  and Live lists anyone still missing under **Not seen on the lot**. Checked in
  the game on 5 December 2026: all four Smiths now show, but a Sim who was busy
  (asleep, at the computer) only appeared once they finished, and on 5 December
  Sims indoors on the Grunts' raised floor were missed until they went outside.
  That second test was still on Live link 7: the game had been open when the Live
  link was updated, and it only loads the Live link when it starts. Live link 9
  (7.45) asks the game for its own list of the Sims on the lot, which should find
  both; Live link 10 (7.46) adds keeping Live during a pause. In the game on
  17 December, Sims away at school or at work stayed listed the whole time. A Sim out
  visiting another lot, and Live during a pause, have only been tested in a pretend game.
- **Apartments:** when one apartment household is played, the game saves every
  unit in the building (seen in the game on 4 December 2026). With the Live link
  in, only the household the game was playing counts as played; without it, each
  unit's own lot file is used.
- **Gameplay mods by name:** the custom content check names Apartments and
  Shopping on the Same Lot (since 7.31) and Visible Hood FX (its program file and
  its shaders), but not Story Progression or Visit Other Sims. Story Progression
  is only shared on its author's Discord, and Visit Other Sims' own site has
  gone (only copies other people uploaded are left), so neither can be read from
  its author's own page. Fix Subhood Selection only changes the game's menus,
  which the check doesn't look at.
- **Recommended fixes, known exactly:** each fix is known by the exact files its
  author's page gave on 12 December 2026. A copy re-saved by another tool, an
  older or newer version, or a merged file isn't recognised: a program file with
  the right name shows as "another version", and a package as an ordinary file.
  Body Shop Installer is known by its folder (`EP9\CSBin`), read from its own
  install script; no copy here has it installed, so that wasn't seen for real.
- **Object Limit Fix on the Legacy Collection:** the Mod The Sims list points to
  TS2 Extender for this, but TS2 Extender's own notes never mention it, so the
  tracker doesn't say it's covered.
- **Relationship changes wait while a record can't be read:** while any Sim or household record in a
  neighbourhood can't be read (the save check lists it), the Timeline logs no relationship starting or ending there, so
  a record lost for good stops those lines until the neighbourhood reads in full again. Nothing is lost: the next full
  reading logs what changed.
- **Videos take only MP4 and MOV files the window can read:** most phone and
  camera videos are H.264 and work; a file in another kind (such as some newer
  phones' HEVC videos) is refused with a note saying to save it as H.264. Each
  Scene clip is drawn frame by frame when you add it, which takes a moment (longer
  on a slow PC), and its working copy uses about 20 MB a minute of the data folder
  until the video is deleted.
- **More from the save, not shown yet:** the tracker can also read a business owner's perks and reward points. They come from the
  game's own scripts but stay hidden until they have been compared with the game's own panel on the Legacy copy
  (`sims2data.SAVE_READINGS`).
- **Whole-body animations fade only between animations:** going back from an
  animation to a still body pose (None) in the bigger view changes straight over, because
  the still poses are drawn without bones. In Studio's Scene, Stop
  fades back.

- **Changes to your game** starts the Live link's own record with this version: a Live link put in before it is
  listed from the date of its file, and one taken out before it isn't listed. Downloads change sets you closed
  with "Everything works" aren't listed, as they can no longer be undone.

- **Game stability** opens on its own, straight away, with the last crash at the top; **Check Downloads** goes on
  to the full Downloads check (since 8.37; it ran a Downloads check first before). It reads only what the game leaves behind. Graphics memory comes from the log the game rewrites
  each time it starts, so it shows the last start. Crashes come from the game's own crash reports
  (`Logs\Sims2Exception <date>.txt`) and, on the Legacy Collection, which writes no such reports, from its crash
  dumps. A crash dump doesn't say which neighbourhood or lot was open, only how long the game had been running;
  with the Live link in, the lot visit it saw going on when the game stopped fills that in (not one a later lot or
  game start ended, and not one begun over 12 hours before). When the neighbourhood is known, the explanation says
  what the Save check found there and offers the newest backup made before the crash, which opens in Versions &
  backups with Restore's usual confirm.
  On this PC the Legacy Collection's crash dumps showed the same place nine times, each time when a test session
  ended, so the game may be crashing as it closes. That can't be told for sure from the dump, so the tracker
  doesn't say it. Object error logs are only written with cheats on. None have been seen yet, so the tracker
  shows their first lines without trying to explain them. Memory in use while playing is asked of Windows every
  30 seconds while the game runs (for the session's highest figure), and at most every 30 seconds while the
  Downloads check is open or Read again is pressed. "Arrived in the day before" uses each file's creation date on this PC: a file moved from
  another folder on the same drive keeps its old date, so it isn't listed. No guide confirms whether the
  Ultimate Collection has the 4 GB flag, so the tracker reads it from the program itself.

## If something isn't right

- **The page says the tracker has stopped:** open Sims 2 Tracker again.
- **"The previous version was put back":** an update didn't start properly, so
  the tracker went back to the version before. Nothing is lost; you can try the
  update again later.
- **A neighbourhood is missing:** open it in the game and save once.
- **A neighbourhood button is greyed out:** it isn't in your game's save folder
  right now, so the tracker shows what it remembers.
- **Career or Lifetime Want names say "Unknown" after installing a pack:**
  close the tracker and open it again. It notices new packs and reads the
  names from your game again.
- **Asking someone for help:** **Copy details for help** (under Look after, and on
  every error message) shows a short report: the tracker's version, your Windows
  version, the editions of the game it found, whether Studio is on, the last
  error and the last 40 lines of its log. User names, folder paths, neighbourhood,
  household, Sim and file names are swapped for stand-ins such as `<user>`,
  `<Sim 2>` or `<file 1>.package` (the game's own folder and file names stay, as
  they help). Nothing is copied until you press **Copy**, and nothing is sent
  anywhere.
- **Reporting a problem:** **Report a problem** (under Look after, and **Report
  it** in Copy details on every error message) shows the whole report, with the
  same stand-ins, plus a line you write about what went wrong. **Send this
  crash** in Game stability does the same for a recent crash, with its
  explanation. Nothing is sent until you press **Send**; it goes to a small
  report service that files it for the tracker's maker, with a reference you
  can quote. The report service isn't set up yet, so for now the tracker offers
  **Copy** and a link to the project's issues page instead.

---

<details>
<summary>For the technically curious</summary>

- **From the source files:** double-click **Start Tracker.bat** (needs Python 3,
  standard library only). To build the portable app: `py tools\build_portable.py`
  (it keeps an existing `dist\Sims 2 Tracker\data` folder, and the zip never
  includes it). If `dist\_runtime` holds Python's official Windows embeddable zip
  (for example `python-3.14.10-embed-amd64.zip` from python.org), the app's private
  Python is made from it; otherwise from the Python installed on the PC. The build runs the tests in `tests\` first and stops if any
  fail (it first checks the source files, then runs the tests in seven processes at once, about 22 seconds; a process still running after 5 minutes is reported as slow, not failed; only one still running after 30 minutes, set by `S2T_TEST_LIMIT`, counts as stuck, prints where it was and is stopped with any Edge windows it opened. Builds and releases take the PC's shared heavy run lock (`tools\heavylock.py`), so they wait while another project's full run or build holds it); run them yourself with `py -m unittest discover -s tests`. `py tools\release.py --bump` (or `--notes "..."`) releases the committed version: it first brings in GitHub's newer commits (stopping on a clash), with `--bump` raises the version and moves the waiting What's new lines in, then builds and tests (a stuck test group is tried once more), checks the zip, pushes, uploads it as a draft, checks GitHub's copy matches, publishes it, and finally starts the published copy on the previous version's data to check it answers (`tools\release_check.py`). They use
  temporary fake neighbourhoods, never real saves. `tests\test_page.py` also
  checks the page itself: it opens it in an invisible Microsoft Edge window with a
  made-up neighbourhood, and `tests\page_checks.js` clicks every button, panel and
  tab, tries the keyboard shortcuts and search, checks that names from a save are
  shown as text and never run, and checks the page's small helpers (skipped if Edge
  isn't installed).
- The page is served at http://127.0.0.1:8722 (or the next free port, if another
  program already uses that one) and only answers requests from its own page on
  this computer. Each tracker says which data folder it belongs to (`home` in
  `/api/ping`), so Sims 2 Tracker.exe only ever opens its own folder's tracker,
  never another copy of the tracker that happens to have the port. The window
  opens on a small "Starting Sims 2 Tracker..." page on disk, which moves on
  once the launcher marks the tracker ready in `data\starting-port.js` (Edge 158
  and later won't let that page read the tracker's answers itself). Opening the
  tracker's page from there is the one request allowed from outside its own page.
- Files: `server.py` (web page and save watcher), `phone.py` and `phone.html`
  (the phone view: a separate, read-only server on port 8780 or the next free one,
  answering only home-network addresses, asked for by IP, with its key in the
  path; the tests keep it on 127.0.0.1), `db.py` (the tracker's
  database), `sims2data.py` (reads Sims, families, relationships, wants,
  portraits, family trees, turn-ons, genes, badges and hidden skills from the save), `dbpf.py`
  (reads `.package` files), `health.py` (health check), `savebackup.py`
  (neighbourhood backups), `build_tables.py` (career and want names, pay and hours
  from the installed game), `updater.py`, `xlsx.py` (Excel export) and
  `hoodversions.py` (neighbourhood versions: the only code that changes the game's
  Neighborhoods folder, by moving whole neighbourhood folders when you ask), `modchanges.py` (the only code that changes a Downloads folder: custom content put aside, put back or cleared when you click), `ccdeps.py` (who uses each custom content file),
  `discovery.py` (finds the game's installs and save folders), `cc.py` (custom content a neighbourhood's Sims use),
  `ccscan.py` (the full custom content checker for a Downloads folder), `hoodmap.py`
  (the neighbourhood map: land, water, roads, trees and lots read from the save, and who lived where), `safefile.py`
  (safe writes of the tracker's own files, and tidying up after a crash), `face3d.py` (the
  3D faces in Faces and Babies, read from the game's own 3D files) and `index.html`
  (the page). Since 8.31-8.32 the page's styles and script are in `page/`, one file per area
  (`tracker.css`, `table.js`, `faces.js`, `whats_new.js` and so on): `index.html` has a line such as
  `<!-- include page/table.js -->` where each was, and `pagefiles.py` puts the page back together when
  it's served, so the browser gets the same single page, with one script, as before.
- How the map is read (worked out on three saves and the game's 13 neighbourhood
  templates, every one read to its last byte): the land is resource `0xABCB5DA4`
  (water level, terrain type, then 129 × 129 heights 10 units apart; since 7.17
  the map takes its size from this record, up to 1025 points, for neighbourhoods
  other tools made bigger); trees,
  decorations, road tiles (124 bytes each) and bridges (165 bytes) are sections of
  `0xABD0DC63`; each lot record (`0x0BF999E7`, SimPE's LTXT layout) gives a corner
  in 10-unit tiles and the side its road is on, which places 299 of 306 lots beside
  their road. The map is the file's x axis reversed, as the game's camera shows it.
  Houses from above come from each lot's imposter (the mesh and textures in
  `Lots\<code>_Lot<n>.package` the game shows from far away): its ground and roof
  parts, drawn from straight above. Its coordinates are lot tiles, less a 10-tile
  strip on the street side the lot's rotation gives; roofs have no texture
  coordinates of their own and use the ground's. Mirrored onto the map (checked
  against the game's photos of the lots).
- Game stability (`stability.py`, read only): the game writes `Logs\<PC name>-config-log.txt` each time it starts.
  On the Ultimate Collection and the discs it holds Graphics Rules Maker's block and a "Texture memory" line; the
  Legacy Collection writes neither and prints the card as `<<NOT FOUND IN DATABASE!>>`, which is harmless there
  because its Graphics Rules.sgr no longer looks cards up. The rules work out `$textureMemory * 1024 * 1024` in
  32 bits, so a setting of 4096 MB or more wraps round (12010 becomes 3818; 4096 and 8192 become 0), and the
  Ultimate Collection's rules fall back to 32 MB when a card isn't known. A crash report
  (`Sims2Exception yyyy.mm.dd hh.mm.ss.txt`) gives the error code, the memory in use, the neighbourhood and lot,
  the program part it stopped in and every part loaded. The 4 GB flag is bit 0x0020 of the program's header.
  Pink soup comes from objects stored above 2 GB once the game can use 4 GB (TS2MemCapRemover's findings, April
  2026); TS2 Extender fixes it from 0.8.0. Which files arrived before a crash comes from their creation dates. The
  page reads it all through `/api/stability`, never while the game runs (it shows what it read before), and
  each crash report is read once.
  The Legacy Collection writes no crash report. Its program starts Crashpad (`crashpad_handler.exe` next to it),
  which keeps a minidump of each crash in `%TEMP%\TS2Legacy\reports\<id>.dmp`; the folder name is next to
  "crashpad_handler.exe" in Sims2EP9.exe. The tracker reads only a few parts of each dump (Microsoft's
  `minidumpapiset.h` layout): the exception (code and address), the list of loaded program parts (so the address
  becomes "Sims2EP9.exe+0x56798e"), the process start time from MiscInfo (how long it ran) and the memory map
  (address space in use below 4 GB). Dumps from another copy of the game are left out.
  Memory in use while playing is the same figure taken from the running game: Windows' `VirtualQueryEx` walks the
  game's address space below 4 GB (read only; about 5 ms, nothing is read from the game's memory itself). The
  block 64-bit Windows reserves above 2 GB in a program without the 4 GB flag isn't counted; with it left out the
  figure matched Windows' own for a 32-bit program on this PC (331 MB).
  Since phase 3.2 the tracker also looks every 30 seconds while the game runs and keeps the highest figure of the
  session for each game (a new session replaces it). Game stability shows it as **Last session**, and Make for the
  game, a Mod The Sims install or update, putting files back from the archive and TS2 Extender warn when it came
  within 10% of the limit, with what usually helps: Material Detail at Medium in the game's Options (the research
  found textures are the biggest use of memory, and Medium loads each at half its width and height), or fewer
  large custom textures. No session recorded, no warning.
  **One gate into the game and the breaking-point gauge (phase 4c, research r9):** every route into the game (Make
  for the game, shared items, saved Sims, Mod The Sims installs and updates, putting a file back from the mod archive)
  goes through `gamegate.py`. It reads each package by seeking: every texture's header, every mesh's unpacked size and
  the parts listed as compressed. Textures the tracker writes must have power-of-two sides, every smaller size and be
  DXT1 or DXT5 (or 32-bit where the player chose full colour), and no compressed part may unpack to 16 MB or more
  (the game refuses it): `MadeFolder.save` refuses anything else. Since 8.28 the same holds for each texture
  **Make smaller** changes (`texshrink`): it comes out a power of two with every smaller size, in DXT1 or DXT5 (a DXT3
  or 32-bit texture becomes DXT5, a 24-bit one DXT1, made again from the size it's shrunk to), and the server checks
  the copy against these rules before it goes in. The gauge is the last session's measured peak plus
  what's added, against 4,096 MB (with the program's large-address flag) or 2,048 MB: textures by their format
  (DXT1 half a byte a pixel, DXT3/DXT5 one, 32-bit and 24-bit four, a third more for the smaller sizes), each
  distinct texture and mesh once however many copies, and 28 bytes for each part in Downloads. Material Detail only
  drops the largest sizes of power-of-two textures over 32 by 32 that have smaller sizes (Medium one, Low two), as
  the game's loader does; odd-sized textures or ones without smaller sizes keep full size. The Downloads check and
  Game stability add what arrived since the measured session. Material Detail comes from `optionMaterialDetail` in
  the user folder's `Config\userProps.xml` (1 Low, 2 Medium, 3 High, as the game's `Graphics Rules.sgr` names them;
  research r9b); a file without the line counts as High, and an unreadable one as High with a note. The crash
  explanation also lists what the tracker changed by any route in the day before a crash (Changes to your game's
  records), not only new files in Downloads.
  **A check before you play (phase 4c):** a session that ends without a crash report (or, on the Legacy Collection,
  a crash dump written after it started, looked for 30 seconds after the game closes) is kept as the last good one.
  When the game starts, the packages written to Downloads since that session started go through the gate; if one
  can't be read, would be refused in part, or takes the game near its limit, the page says so while the game loads.
  **Find the troublemaker (phase 4c):** `halves.py` keeps the count per game folder in the tracker's settings; each
  round is a change set (`modchanges.put_aside`, then Undo before the next), so one Undo always puts everything back.
  A round's set is never asked about after play ("It works" would empty its half) and can't be confirmed. If the
  last suspect was never set aside in a round where the problem went away, one more round sets it aside alone.
  Object error logs (`Logs\ObjectError_*.txt`; the program holds `ObjectError_%s_t%d.txt`) are written only with
  testingcheats on. Their first six lines are shown as text.
- How the custom content checker works: it reads each package's index, and the
  parts it needs (behaviour resources in shared groups, OBJD IDs, materials,
  textures, property sets, 3IDR lists and the links at the start of each 3D
  file). Names become resource IDs the game's way: instance = CRC-24 (OpenPGP) of
  the lower-case name OR 0xFF000000, second instance = CRC-32/MPEG-2 (checked on
  custom content from ModTheSims), so materials can be followed to textures and
  recolours to meshes. Shapes (`SHPE`) name a material for each of their parts
  (read to the last byte on all 22,186 of the game's own shapes, versions 6 to 8).
  The game's own files list a few links to nothing (and makes some materials,
  like lot walls and roofs, as it runs), so a missing texture or material is only
  "worth a look"; a missing mesh is a problem. Only an item with the same type,
  group and instance as one of the game's replaces it (a recolour's texture in its
  creator's own group doesn't, whatever its instance; checked on mods from
  ModTheSims). Who uses a file (`ccdeps.py`): a Sim's character file lists the
  parts it wears (3IDR, by group and instance); a lot's object table (`objt`)
  lists each kind of object the lot has loaded, ID, name, ID, so a custom object
  found there is on that lot now or was before. Changes to Downloads
  (`modchanges.py`) are the only place the tracker writes there: each change set
  keeps its record of Downloads and the put-aside files under
  `data\Custom Content Changes`, writes each step down before doing it (so a
  crash halfway is finished at the next start), and copies and checks a file
  before the original goes when it moves between drives. Sources and updates
  (`ccsources.py`): links are kept in `data\Custom Content Sources.json`; a Mod
  The Sims download link is `getfile.php?file=<number>&v=<upload time>`, so a
  newer upload time or a new file on a page is an update; only Mod The Sims'
  own domains (modthesims.info, and modthesims2.com, its file server) are ever
  contacted, and archives are checked so nothing unpacks outside its folder.
  The Mod Archive and backups (`modarchive.py`) are in `data\Custom Content
  Archive` (each mod once, by its SHA-256) and `data\Custom Content Backups`
  (a `list.json` per backup, and a `files.zip` if you chose the files).
- How the save is read: the age countdown is person data 91 (SDSC 0xC2), a signed
  number of days left in the stage. The game takes 1 off at 6 pm each Sim day while
  ageing is on and the household is played, and changes the Sim once it's below 0
  and they're awake (an elder dies), so each stage lasts its length plus 1 day; each
  new stage starts it at the stage's length (person data 156, SDSC 0x144: baby 2,
  toddler 3, child 7, teen 14, adult 28, elder 10-19 plus an aspiration bonus). A
  birthday cake works from 0. Before December 2026 the tracker read 0x144 as the days
  left, so its countdowns never went down: in 82 saves of the owner's game it held
  only stage lengths, while 0xC2 reads 1 for Olive Specter and 0 for Johnny Smith,
  premade Sims near the end of their stage (research note `rules_g1_g4_g5.md`, from
  the game's Age controller). Checked in the game (Legacy, 11 Dec 2026): after one Sim
  day 0xC2 went 28 → 27 (adult), 26 → 25 (elder) and 2 → 1 (baby) while 0x144 stayed;
  after the third 6 pm the baby read −1 and stayed a baby while asleep, grew up the next
  afternoon as a toddler with 3 of 3, and was at 2 after the next 6 pm. A second check
  (Ottomas, 11 Dec 2026): newborn twins started at 2 of 2 and were at 0 two 6 pms later;
  the game's notice "Tommy will grow up in just one day at 6 pm" came with Tommy at 0,
  and he grew into a child with 7 of 7. When a Sim dies the game also empties their
  partner and household in the same save. Aspiration reward points are stored divided by 10 at
  SDSC 0x14E. The aspiration meter is person data 160 (SDSC 0x14C, −100 to 100, the slot the Live link reads),
  named by the game's "Aspiration - Get Level" (platinum from 75, gold from 50, then 25, 0 and −50; research note G2).
  Permanent platinum is value 0x2 of person data 84 (SDSC 0xB4): "CT - Handle Feedback - Lifetime Want" (BHAV 0x11A7,
  group 0x7F739728) sets flag 2 there with the constant 0x119[35] = 2, and the game's flag set counts from 1
  (`1 << (flag - 1)` in its expression code), so not 0x4, which only the 4 vampires hold (with 0x8); read from the
  Legacy objects.package on 12 Dec 2026, not yet seen in a save. Person data 92 (SDSC 0xC4) is the days in earlier
  stages, set by the game's "Sub - Set Days in Previous Ages" (BHAV 0x1036) to the earlier stages' bar lengths (a
  toddler 2, child 5, teen 12, adult 26, elder 54); with one more day for each of those stages and the bar less the
  countdown that gives the whole age in Sim days. In the Legacy copies 1,874 of 2,364 Sims who age by days hold the
  game's sum; the rest (0 for many premade Sims, −100 to −190 for Strangetown's) show no age.
  Lifetime happiness (Free Time and later) is at 0x1BC (person data 216, 0 to
  30,000), the Aspiration Benefit Points it has unlocked at 0x1BE (the most reached, never
  lowered) and those spent at 0x1C0; the steps (2,000, 4,000, 6,000, 9,000, then every 3,000,
  giving 2, 3, 4 … 9, 11, 13 and 16 points) come from the game's own LongTermAspiration
  script. Checked on every save copy of both games (11 Dec 2026, 3,822 Sims): all within
  0-30,000, none holding fewer points than their happiness gives, and 903 of the 1,031
  Legacy Sims with any holding exactly one of the script's own starting values for their age.
  Checked in the Legacy game on 12 Dec 2026 (Desiderata Valley's Aspirs, 2,136 to 20,875): the game's
  Lifetime Aspiration Meter showed the same Aspiration Benefit Points (2, 5, 7 and 8) and the band each
  value falls in (the game's own names: Lifetime Loser from 0, then Depressing Dud, Shoddy Schlub,
  Amateur Aspirant, Diligent Dynamo and Amazing Achiever every 5,000, Perfect Paragon at 30,000).
  The game keeps wants and fears through a save but swaps some when a lot loads (there, every one
  of the grandfather's wants and one or two of the others'); every want and fear it kept showed
  the same points as the save. Each want and fear entry stores the points
  it pays when it comes true (after its value, then the University influence, then a flag
  byte), so a want tree's own score is already in it; turn-ons and turn-offs are bit flags at 0x178/0x17A and 0x17C/0x17E
  (bits 0–13 follow the game's own list, later ones are 2 places on); genes come
  from each Sim's DNA record (hair 1 black, 2 brown, 3 blond, 4 red; key 6 the
  skin tone shown, key 2 the two "skin range" genes, 1 light to 4 dark);
  talent badges are inventory tokens at 333/666/1000 for bronze/silver/gold.
  Each was checked in game on test Sims. Skill offsets were matched against the
  game's career requirements; personality order against zodiac signs.
- Babies genetics (`ts2gen\`), decoded from the game's program
  (Sims2EP9.exe) and checked against a real birth: parent 1 is the Sim carrying
  the baby. Each parent passes one of their two genes, 50/50. Hair (gene 1) and
  eyes (gene 3, eye overlays of subtype 3): the colour with the lower "genetic"
  value in the catalog shows (hair: black and brown 1, blond and red 2, grey 0;
  eyes: dark brown, dark blue and alien 1, light blue, green and grey 2); equal
  values, or a colour the catalog hasn't got, are a coin toss, and a value of 0
  beats everything. The catalog is read from the install and Downloads (hair
  tones 0x8C1580B5, skin tones 0x4C158081, overlays 0x2C1FD8A1), so custom
  colours follow their own values. Skin: the tone shown (gene 6) is any catalog
  tone between the tones picked from the two parents' shown tones; gene 2 (the
  "skin range") is passed on as it is. Face parts: each of nose, brow, mouth,
  eyes, jaw and ears comes whole from one parent (cheekbones go with the eyes,
  cheeks with the mouth), 50/50, except 67% from parent 2 when only parent 2's
  gene 5 lists that part as dominant. Person data 0xA5 (SDSC 0x156) set means a
  Sim passes on no genes (only the Unsavory Charlatans have it): with exactly
  one such parent, the other fills both places and the baby is the opposite sex
  to them. Boy or girl comes from separate dice. Twins: 11%, none in a household
  of more than 6, 50% with the Family "more twins" perk.
- The 3D children are made from each parent's stored face shapes (resource
  0xCCCEF852 in their character file: every age, both sexes) with the game's
  face rules (FaceInfo, 0x46414345) and region masks (the alpha of the CASFace
  meshes, found through Skins.package's property sets): the same float32 steps
  as the game, so a real baby's baby, toddler and child faces come out bit for
  bit (teen and older differ by at most one float step). The masks' weights are
  alpha / 255 in the Legacy Collection's program and alpha × (1/255) in the
  Ultimate Collection's; the tracker reads which from the program's code, or its
  layout when the code is packed. The face rig is kept in `face_rig.json` in the
  data folder (about a second to make), with which game install it was made from,
  so a PC with two installs keeps the one that plays the saves. A Sim's face at any age and sex is
  built the game's way (decompile, checked on the saves): template weights times
  each stage's own template head minus its plain head (the 42 hairneck points
  left out), plus each slider's value times that age's scale on its side times
  the slider's one delta (adult female head minus its mesh, laid on every head
  by texture place). Fitting a Sim's adult face this way predicts their other
  nine stored faces within 0.1 mm for 9 in 10 Sims made in Create-a-Sim. A Sim
  without stored shapes gets their other ages this way. First-Born Syndrome: the game seeds its
  genetics dice from the clock only when it starts, so the first genetics event
  of each session repeats; Legacy Collection patches up to Patch Notes #8 (April
  2025) don't change that. `gamemods.py` lists the file names in the `TSBin`
  folder next to Sims2EP9.exe: `TS2Extender.ini` or an `.asi` with "extender" in
  its name means TS2 Extender, `Sims2RPC.exe` means Sims2RPC. A loader DLL alone
  (dsound.dll) doesn't count. `modinstall.py` installs TS2 Extender: GitHub's
  API names the latest release and each zip's SHA-256 (`digest`); the zip for
  the Legacy Collection (`.LC.zip`: `TS2Extender.asi`, `wininet.dll`) or the
  Ultimate Collection (`.UC.zip`: `TS2ExtenderUC.asi`, `dsound.dll`; not offered
  for the EA app's Ultimate Collection, `gamemods.NO_EXTENDER`: with 1.0.0 its
  Sims2EP9.exe cleared its logs and quit before making its window, with no crash
  report, until Undo put the files back) is checked,
  unpacked (only `TSBin`, `TSData`, `Documents`), then `TSBin`/`TSData` go in the
  folder holding the real Sims2EP9.exe (Legacy `EP9`, Ultimate `Fun with
  Pets\SP9`) and `Documents` into the game's save folder. Backups go to
  `data\Game Mod Backups\<time>\` with a manifest of SHA-256s before and after.
  The installed version comes from the tracker's own record, the .asi's version
  resource, or the bridge; never a guess. TS2 Extender runs every `.lua` in the
  save folder's `Lua` folder; the bridge writes `TS2Tracker\live.json`,
  `session.jsonl` and `notes.jsonl` there, and the tracker reads them with size
  limits and strict JSON. Live data (bridge 2, `live.py`): the game's own Lua
  (not TS2 Extender's) has read functions, and on a lot, 5 s after it loads,
  the bridge uses only these: `nWorld.GetObjectsOnTile` over every tile (2,000
  objects a scan; the next scan goes on from that row, as a big lot has more) to find
  the Sims (objects for which `GetPersonData(id, 31)` gives a neighbour id, kept
  until the game stops answering for them, as busy Sims drop off the tiles),
  then every 5 s `GetPersonData` (55 values), `GetPersonMotive` (0-15),
  `GetNeighborRelationship` (index 0 daily, 1 flags, 2 lifetime, as in the save's
  relationship records) and `GetSimulatorGlobal`. The labels are the game's own
  Lua tables (`PersonData`, `MotiveIndex`, `SimulatorGlobal`, `RelFlags`):
  person data index N is the save's value at 0x0C + 2N, so the save reader's
  decoders are reused. Checked in game (2026-12-02, Pleasantview's Goths): the
  needs panel matched, the clock, household (global 9) and lot (global 10)
  matched the save, and a full read took about 1 ms. Asking the game anything
  while it starts closed it in a test, so the bridge waits for a lot; and
  leaving a lot (the game paused, global 19 "mode" 3) closed it in another, so
  bridge 3 asks about Sims and objects only while global 17 (paused) and 19
  are both 0, and otherwise reads just those two until play goes on (live
  data pauses with the game). It never
  calls a `Set…` function (a test checks), writes only in its own folder, and
  reads `want.txt` there, which the tracker writes: the lot Sims' other ties to
  follow. `live.json` is ignored once it's 30 s old. Bridge 3 (challenges)
  also writes `events.jsonl`: a Sim Shrink arriving (person data 155, the NPC
  type, is 32 for the Shrink, whose object name is "NPC - Unique - Therapist -
  AspirationFailure"; one line per arrival, a Sim the game stops answering for
  and answers again within 10 minutes isn't a new one) and a Sim's aspiration
  (46) changing between two reads from one real aspiration to another at Teen
  or older (age 58: 0x10 teen, 0x13 adult, 0x33 elder, 0x40 young adult), plus
  a `lot_ready` line in `session.jsonl` with the household and lot once the
  Sims are found. A reload is a lot visit of a minute or more with no save of
  that household's lot between `lot_ready` and the next lot, neighbourhood or
  game start (the lot file's time, up to 2 minutes after). Bridge 4 (7.30)
  looks over the lot for Sims a slice at a time, one slice a frame: at most 256
  tiles and about 2 ms each, where bridge 3 asked about every tile (up to
  128 x 128) in a single frame every 30 seconds. `live.json` then also has the
  last pass's time (`scan.pass`: in all and its longest slice, in ms) and the
  longest frame since the last write (`frame_max`). The game's Lua is 5.0, which
  refuses a whole script if any function uses more than 32 upvalues (5.1 allows
  60): bridges 4 and 5 had 34 in one function and never loaded, with no message
  (found in game on 3 December 2026). Bridge 6 (7.32) is the same with that
  function split, and `tests/test_live.py` counts every function's upvalues.
  Bridge 7 (7.33) reads the Sims and their relationships the same way, as one
  job over several frames: about 600 questions to the game a frame and about
  2 ms, where bridge 6 asked up to 8,400 in one frame on a full lot (40 Sims x 73
  values, then up to 1,560 pairs x 4). A pair whose daily relationship gets no
  answer isn't asked for the other three. A small lot is still read in one frame;
  `live.json` is written once the job is done and says how it went (`job`:
  frames, longest frame's share in ms, pairs tried). A pause or leaving the lot
  drops a half-done job, and it starts again when play goes on.
  Bridge 8 (7.43): an object that didn't answer as a Sim was never asked again
  that visit, so Sims asked while the lot was still settling could stay missing
  (two of the Smiths, for hours, in game on 5 December 2026). While a neighbour
  id from the `keep` line isn't found, every object is asked again at the next
  pass: after each of the first 10 passes of a visit, then every 10th (about
  every 5 minutes), so a Sim away at work doesn't mean asking every object every
  30 seconds. A household Sim that doesn't answer is kept for 3 live jobs in a
  row before it's dropped, since a busy Sim isn't always on a tile to be found
  again. `live.json`'s `scan` says how often (`again`) and who's missing
  (`missing`).
  Bridge 9 (7.45): a Sim busy with something isn't on any tile, so bridge 8 found
  them only once they finished (in game, 5 December 2026). Each pass now starts
  with `GlobalObjManager:getPersonIds()`, the game's own list of the people on the
  lot, which its scripts call all the time (restaurants, businesses, finding the
  nearest Sim; seen in `ObjectScripts.package`). Each id is checked the same way
  as one found on a tile. If the list is missing, fails or isn't a table, that
  visit uses only the tiles; `scan.listed` is how many it gave at the last pass
  (`false` if not used).
  Bridge 10 (7.46): while the game is paused, in build mode or leaving the lot,
  nothing is asked, so live.json used to go quiet and the tracker took the lot as
  left after 30 seconds. The last reading is now written again every 5 seconds,
  with the clock's paused (17) and mode (19) values just read. The tracker reads
  `local BRIDGE = N` from the script in the game's Lua folder and compares it with
  the `bridge` in live.json: a lower running number means the game needs a restart.
  Bridge 11 (7.47, from the audit): the last reading isn't written again while
  leaving the lot (mode 3) or when the game gives no answer, so the tracker stops
  showing a lot that's gone; and a person on the game's list is asked again even if
  an earlier answer failed while the lot was loading.
  Bridge 12 (7.50): simulator global 3 ("Selected Person ID", an object id: it held
  Tank's in the probe on 2 December 2026) is added to the clock, and person data 80
  ("ci: Current Interaction Object ID") and 166 ("Interaction Autonomous") to each
  Sim; the object's name (`GetObjectName`) goes in `act`. Three more questions a
  Sim, so a full lot's reading takes a frame or two longer, within the same budget.
  Bridge 13 (7.51): simulator globals 13 and 14 ("Budget Mod 10000", "Budget Div
  10000") give the played household's money (7,225 for the Grunts in the probe, as
  their save says). With Seasons, the game's `WeatherInfo` read functions
  (`getSeason`, `getPrecipitationType`, `getPrecipitationIntensity`,
  `getTemperature`, found in `ObjectScripts.package`) are asked once a reading with
  the lot number, and their answers sent by name from the game's own tables
  (`Seasons`, `PrecipitationType`...). The game's own "Season - Current Season - Get"
  style functions aren't called: they set values in the calling action.
  Bridge 14 (7.52, from the audit): while paused or building, the held reading also
  takes globals 3, 13 and 14 just read (the selected Sim and the money), and the
  temperature isn't asked any more. Each WeatherInfo function is asked with the lot
  number first, then as a method; if the game's functions are methods that ignore
  a wrong first value, the first answer could be wrong, which only the game can show.
  Bridge 15 (7.53): readings every 2 seconds (was 5; the tracker used to hold it to
  5 or more) and a pass over the lot every 10 (was 30), with the same limits per
  frame (about 2 ms and 600 questions); a pass over the Grunts' lot took about 1 ms
  in all in the game. The bridge already slowed itself when a frame's share went past
  4 ms; it now speeds back up a second at a time once the share is under 1 ms. A
  household Sim that doesn't answer is kept for 6 readings (was 3), still about 12
  seconds or more. Also in the clock: free will (30), the utility bills (38, 39),
  ageing (42), the lot's value (46, 47) and its objects' value (48, 49).
  Bridge 16 (7.54): a slight stutter in game with bridge 15 (about 3 ms of a frame
  per reading, every 2 s, and a 272 ms frame once). Now each Sim is 9 person data
  values (31, 46, 58, 63, 155, 156, 160, 80, 166) and 9 motives instead of 57 and
  16, no relationships at all (the tracker sends no pairs), 1 ms a frame (was 2) and
  300 questions (was 600), a reading every 3 s that can speed up to 2. Globals 30,
  38, 39, 42 and 46-49 and the weather are read every 30 s. live.json is written
  only when its clock, Sims or weather change, or every 10 s; the write's time is
  kept (`job.write_ms`) and over 8 ms slows the readings. `scan.listed_err` says why
  `GlobalObjManager:getPersonIds()` gave nothing (in game on 5 December it did); it's
  also tried as a plain call.
  Bridge 17 (7.54, safety and custom content review): an event line is queued and
  written in a frame of its own between passes and readings (rewriting events.jsonl
  mid-slice was a one-frame stutter), and the logs are trimmed at 100 KB (was 200).
  A pass over the lot runs every 30 s once the whole household has been found (every
  10 while someone is missing); readings slow down when the game's own frames go
  past 100 ms (a single frame of a second or more, loading or saving, doesn't count);
  and the list of objects that aren't Sims starts again past 5,000. Measured in a
  pretend game: about 0.1 MB kept on an ordinary lot, 1.5 MB with 15,000 objects
  before the cap, and 12-20 KB a second of short-lived memory: nothing next to the
  game's 4 GB. The Downloads folder plays no part.
  Bridge 18 (7.56, audit): the weather is asked the way the game's own scripts ask
  it, read from ObjectScripts.package (the `getSeason` script: `Neighborhood.new()`,
  its `isValidLot(lot)`, then `w = WeatherInfo.new(lot)` and `w:getSeason()`, and the
  same for `getPrecipitationType` and `getPrecipitationIntensity`); the bridge asked
  `WeatherInfo.getSeason(lot)` directly before, and the owner's live.json never had
  any weather. `GlobalObjManager:getPersonIds()` is called the way those scripts call
  it, and no longer also without its object. Paused and mode are read every frame;
  once mode 3 (leaving the lot) has been seen, nothing about Sims or objects is asked until the next lot or neighbourhood
  loads, or paused and mode have read 0 for 5 seconds (a cancelled leave). Readings
  slow down to every 15 s at most (was 32, past the tracker's 30 s for a lot left),
  want.txt can't ask for slower, and the tracker waits a minute for live.json from
  Live link 18 before taking the lot as left. want.txt has a `family` line, and its `keep`
  list is used only while simulator global 9 is that household; the tracker now
  writes want.txt from its own background check every 10 s while the game runs, so it
  stays right with no tracker page on screen. An event still queued when a lot or the
  neighbourhood loads is written first, not lost; the frame callback runs inside
  pcall; and the count of objects that aren't Sims no longer creeps up through the
  game's own list.
  Checked in the game on 5 December 2026 (Legacy Collection, the Contenders' lot in
  Belladonna Cove, left without saving): Live link 18 starts, the weather came through
  (Summer, no rain, as on screen), the money in globals 13 and 14 matched the game's
  §83,947 and followed `kaching` to §84,947 within seconds (so it is live, not only
  the saved amount), the longest frame was 14 ms, and leaving the lot wrote "hood" at
  once. Bills (§125, §5) and the lot and objects' value (§4,800 and §55,933) weren't
  compared with anything in the game yet.
  The tracker side: a live.json or log line nested very deeply is skipped (it made
  Live, Game mods and challenges fail), a line dated more than 10 minutes ahead is
  ignored (one dated 2099 held back every later event), more than 50 notes in one
  second are taken once, and adding the Live link won't replace a different
  TS2Tracker.lua already in the Lua folder.
  Bridge 19 (December 2026, Part 6 of the 3D plan) also reads person data 91, the age
  countdown: bridges 16 to 18 read only 156, the stage's full length, so Live's ages and
  Sim days since the save stood still. With an older bridge the tracker ignores its age
  reading and Live asks for the update.
  Bridge 21 (17 Dec 2026, research r64) also reads, every 30 seconds, an Open for Business
  lot's takings (`nBusiness.LotHasBusiness(lot)`, then `BusinessInfo.new(lot)`'s
  `getTotals`, `getRank` and `getCurrentPnLData`) and each pet's learned commands
  (`NeighborDataTable.new(nid)`, table 3, only when `hasTable(3)`). It calls none of
  their set, add, remove, spend, refund or new-table functions, and never
  `GenericNeighborDataTable`, which makes a missing table and would change the save. On since 8.11, after a
  sitting on the Legacy copy.
  Bridge 22 (18 Dec 2026, research r73): quitting the game from a lot left a crash dump (Sims2EP9.exe+0x56798e, the
  game's `GetSimulatorGlobal` reading a simulator already gone). The bridge asked for paused and mode every frame;
  now it asks once a second while the game is paused or not in live mode, and nothing at all for 30 seconds after
  the game shows it's leaving the lot (mode 3), or until the next lot or neighbourhood loads.
  Bridge 23 (18 Dec 2026, research r75: all 30 of the game's Lua functions that read the simulation get it the same
  unchecked way, so none can ask whether the game is still running): after a frame over a second (the save before a
  quit) nothing is asked for 2 seconds; a cancelled leave is checked every 2 seconds rather than every second; and
  while held, at most once a second, `last.txt` keeps the time, frame length, paused, mode and leaving (no game call
  of its own), which the next game start or load writes into `session.jsonl` as a `last_held` line, so a crash on
  quitting shows what the game was doing in its last second. Play going on empties it.
  Bridge 5 (7.31) reads a
  `keep` line in `want.txt`: the neighbour ids of the household being played
  (simulator global 9), which on a lot already holding 40 Sims take the place of
  another Sim. The tracker also uses the `lot_ready` lines when it counts plays:
  a household whose lot was saved while only another household was played there
  isn't counted, and a household played on a lot that isn't its own is. Checked in game
  (2026-12-02): no read function gives the household's money while playing
  (`GetLastSavedFunds` with guessed arguments closed the game, and no simulator
  global 0-63 moved with `kaching`), so the bridge never calls a money
  function. (On 5 December 2026 globals 13 and 14 did follow `kaching` with Live link 18:
  the 2 December probe likely read them before the cheat took effect.)
- The 3D viewer copies how the game draws a head: the lights of the light rig
  its saved portraits use (see below), lit per point the fixed-function way
  (colour = min(2 x texture x min(0.4 x lights, 1), 1), no shine: the
  materials' specular settings are unused there), each hair group drawn by its
  own material (blended groups without writing depth; alpha tests at 127, 110
  or 90 only where the material turns one on), the hair meshes' own normals,
  the heads' real sizes for each age, and the face's layers (skin, eyes,
  stubble, beard, make-up, brows) at the game's full 512-pixel size. Face
  normals follow the game's rule, checked bit for bit against the faces it
  stored for a born child and both parents (2026-12-02): the average of the
  unit normals of the triangles round each point, except points the rig's
  "normals" mask touches, which keep the plain head's own. Face meshes carry no
  normal moves for expressions, so an expression moves only the points. A
  Sim's stored face for their current age is the game's own and is drawn as
  is; faces stored for ages already past are stale (some even have the other
  sex's point order). Checked on every Sim in both games' saves (2026-12-02):
  every stored current face has the drawn head's triangles and the game's
  normals rule, every hair's most detailed mesh is drawn whole, and every child
  the game made from two parents rebuilds to within 0.06 mm. Maxis's own Sims
  that the game hasn't saved again keep their life-stage records (AGED) as XML
  text, not binary (317 in the Legacy Collection's saves); their sex, skin and
  outfits are read from that form too. Two of them store a young-adult face
  shape with points at exactly 0, 0, 0; those points are drawn where the plain
  head has them.
- Necks and shoulders: a Sim's character file has one record per life stage
  (AGED) whose outfit lists are keyed category << 16 | part (part 4 top, 8
  whole outfit; category 1 everyday, 8 swimwear, 16 pyjamas, 32 formal, 512
  athletic, 4096 outerwear), each pointing into the file's part list, whose
  entries are the catalog's own parts. A part leads to its mesh (cut off below
  the chest) and its texture, which is see-through where skin shows; under it
  goes the game's bare-skin body texture for the age and skin tone (for example
  `ambodynaked-nude-s3`), so the neck matches the face. The ring at the bottom of
  the face mesh (the loop of open edges through its lowest point; the mouth and
  eyes are separate loops and keep their shape) is kept where the game has it,
  so it meets the outfit's neck with no gap. Textures are sent at the game's own
  full size: 512 pixels for faces and hair, 1024 for outfits and body skin.
  Parents are drawn with the face mesh the game saved for them (the fit to the
  game's templates and sliders, which the children are mixed from, is within
  2 mm for most of the face but can be a few centimetres off for some Sims). The child's outfits come from the parts Create-a-Sim offers for
  that age and kind (no parts flagged hidden from Create-a-Sim, no costumes or
  uniforms, no university-only clothes for adults). Fat, pregnant and fit Sims are
  drawn from the save's Body Flags (person data offset 0xAE: 0x1 fat, 0x2 pregnant
  and showing, 0x4 half way, 0x8 not yet showing, 0x10 fit; checked on the saves
  against the fatness value at 0xB0): the outfit's own `fattop`/`fatbot` and
  `pregtop`/`pregbot` shapes, the maternity outfit kept in the Sim's character file
  (kind 256), and the game's `nudesoft`/`nudecut` bare skins, at the Sim's own age
  only (Studio 0.72). Teens' skeleton is the adult's stretched by 0.94 along each
  joint, as the game builds it, and adult clips on teens scale as the game's do (the hips'
  height, and the hands' height and forward reach; the feet and the travel across the floor
  stay as they are). A fat or pregnant body is lit by the outfit's own normal changes
  for those shapes. Outfits are made in the T pose (arms straight out); the tracker lowers
  the arms straight down by the sides (fitted to the game's saved portraits:
  better than 78 degrees for 30 of 48 Sims, worse for 5), elbows slightly bent, moving each point of the outfit
  by the game's own bone weights (up to 4 bones a point) about the skeleton's
  shoulder and elbow joints. The skeleton has the same 65 bones at every age
  (left arm bones 10-23, right 25-38), worked out from each mesh's bind pose.
- Speed: the first time, the game's 3D files are read by up to 8 helper processes
  at Windows' idle priority (2 while The Sims 2 runs; one core if helpers can't
  start), so it takes seconds; similar faces for a whole neighbourhood use helpers
  too. Helpers are only started when there's memory to spare: each needs about
  60 MB (measured peaks 29-56 MB), and 1 GB of memory is always left free (2 GB
  while the game runs), so a small or busy PC simply uses fewer or none; the game only ever gets processor time they
  don't. Textures are sent as the game stores them (DXT blocks) and unpacked in
  the page, and each face's fit to the game's templates and sliders reuses one
  solved matrix, so a new child takes about half a second. Hairstyles are drawn
  as the game's materials say: the solid base (no blending) solid, the strands
  blended by their own transparency.
- Custom content in the 3D faces: the game folder's Downloads folder (and its
  subfolders) is read too, in the game's own load order, so custom content
  replaces the game's parts as it does in the game. Each package's findings are
  kept in `face3d_packages.json` by its size and time, so only new or changed
  packages are read again (tested with 5,122 custom content packages, 4.7 GB:
  6 seconds the first time with helpers, 21 on one core; about a second after
  that). Custom content names drop the "##0x1c050000!" group prefix (as the game
  does), its shapes and materials are also found by type and instance (its own
  references often give no group), meshes over 65,535 points use 32-bit indices,
  textures far bigger than the game's (over 24 MB) are left out, and a damaged
  package, part or texture is skipped. Parents wear their own hairstyle and
  outfit as saved. Checked with real Mod The Sims downloads (Nouk's long wavy
  hair, the 4 o'clock hair mesh, the Outback shirt in all recolours and ages,
  Mina's custom and default skins), which showed how custom content differs
  from the game's own files: recolours often all name their texture the same
  ("top~stdMatBaseTextureName") and are told apart by the group in front of the
  name, so textures are looked up by group first; a shape's geometry node can
  point at a mesh with another name (the node's own link is followed); an
  outfit can have several materials, one per mesh group ("top", "top2"), each
  drawn with its own; names can hold dots; older files have no version in
  their header. A custom skin's own bare-body texture (its "...topnaked..."
  part with the Sim's skin tone id) goes under the clothes.
- 7.74: the neck seam is welded: the outfit's points on the head's neck ring (within 2 mm) take the
  head ring's bone weights (seam_weld), so the two rings can't drift apart when the neck turns against the
  spine (up to 9 mm in the game's animations before, 0 after). A hand's turn in an animation is the turn of
  its target (handcontrol) itself, times the hand's own rest turn when the animation keys none (-90 degrees
  about x); the median gap to the game's keyed hands went from 90 degrees to 1.5. Animations carry the face
  as "faceblends" (and teeth) channels, kind 0 with one component, on their own target: read_anim keeps them
  as morphs and the page sets the blend shapes each frame; the game's face animations (FACE_ANIMS: the
  nuexpressions loops and the facepose loops) are only these. Every life stage in 3D faces: a younger Sim is
  drawn from the face shapes the game stored for their age and their saved face for it ("buskel_cres" is the
  babies' skeleton).
- Photo studio fixes (7.80): a couple pose's two halves were each scaled to their own Sim, so a teen and an adult
  didn't line up; with the other Sim's age (the page sends their guid as `with`), both are scaled across the floor
  by one amount and up and down by their own (scaled_pair_anim), and a hand the game's pose puts on the other Sim
  (within 0.15 m of one of their bones) is moved with that bone as the other Sim is drawn (couple_contacts). The
  talking interactions (chat, joke, cheer up, apologise, yell at) stand 0.7 m apart: the game's global behaviour
  "Route - Social Distance" (objects.package, Globals group 0x7FD46CD0, instance 0x227) sends a Sim to global
  routing slot 33, else one of slots 23-30, else 34, all 0.7 tiles from the other Sim (the global SLOT resource,
  instance 0x64). Make out is made facing (0 m apart: their heads 0.10 to 0.25 m apart, not 0.65 m on one spot), and
  a pillow fight's left hand holds the far corner of the pillow, which hangs from the Sim's right hand grip
  (`r_hand_grip`) in its own animation (`o2a-`/`o2c-pillowfight-*`, PAIR_OBJECTS; before Studio 1.04 the hand went
  to the right hand itself, so the two hands almost touched). Two-Sim
  animations are kept once worked out (the latest 16), and the furniture index is saved in the data folder as
  face3d_objects.json with each Objects package's size and time. Every 3D view keeps its parts' points and
  textures so that after webglcontextlost / webglcontextrestored it rebuilds its programs, buffers and textures and
  draws again; a page check forces it with WEBGL_lose_context.
- Lining up and the studio camera (7.79): each half of a two-Sim animation was scaled to its own Sim's hip height,
  so a teen and an adult missed each other; both are scaled by one amount now (the two Sims' sizes averaged), and
  the typed distance with them. Where the contact is clear (a kiss's two head bones about 0.18 m apart, a head and
  the hand it kisses 0.12 m, two hands 0.07 m) the distance is fine-tuned within a third either way so they touch
  (pair_distance); the others keep their measured distance. Holding hands' held hands go to the other Sim's hands
  even though the arms are keyed. Only kissing a hand has halves for each sex in the game ("...kissee-accept-female"
  and "-male"). Both halves play on one clock (one request, one frame count). The studio's camera has a pan (a
  vertex shader uniform: the point looked at moved across the floor) and a pitch; draw() takes the pan as a fifth
  value and view.camera carries it, so project() and unproject() follow it. The studio keeps one 3D view: its side panel is drawn again on its own and the view is
  made again only when its Sims' meshes or the furniture change (a body pose, adding a piece), not for an
  expression, a hand shape or a drag. Saved pictures are drawn again off-screen at 1080 pixels tall or more
  (f3dView's opts.size). The decoded texture cache is limited by size (384 MB) rather than to 40 textures, so a
  household's all stay. A posed face given an expression is posed again straight after (express used to upload
  the face at rest, taking it off the body).
- Cuddles and held hands (7.78): the furniture pairs ("a2a-sofa-cuddler/cuddlee-...", "a2a-bed-...", in the
  Objects packages) were made in one space with the piece, from a sofa's first seat or a double bed's middle, and
  key only some bones (not a sofa cuddle's legs or hips): the game plays them over a sitting or lying pose, so
  they're laid over one here (over_base). Both Sims are worked out together (pair_frames): a hand target on the
  other Sim goes on the bone of theirs the clip's reach chain names (Studio 1.04, see below), and only for a clip
  that names none they have (a pillow is the game's object) is it the first of the other Sim's upper back, neck,
  collarbones, head... that keeps the keyed target within the arm's reach all through. A named bone that would
  leave the target out of reach in more than one frame in ten (the Sims not yet placed as the game places them on
  a bed or sofa) is left out, and that arm keeps its own keys.
- Furniture (7.77): the game's pieces are put together from their shapes in the Objects packages
  ("<name>_..._shpe": the mesh node, then (mesh group, material) pairs; shadows and opacity planes left out), with
  their materials' and textures' own resources there (read by name, the install index isn't needed). A piece's
  seats are the "slot_<n>" transform nodes in its scene graph (a sofa's three at 0.8 m apart); the sitting
  animation ("a-idle-outdoor-chairliving-deepbreath") has the Sim 0.18 m further forward than a living-room seat's
  slot, where its back meets the cushions; a dining chair seats at its middle. For beds the photo studio still uses
  measured spots: the sleeping animations ("a2o-bed-sleep-back-loop", "a2o-bed-relax-loop-breathe", in the Objects
  packages) lie a Sim along their x axis, head first, so the Sim stands 0.77 m from the headboard (the back, -y),
  turned to face the foot, two side by side in a double bed. The 3D views kept only 1 m either side of the middle of
  the view in depth; a Sim sitting far back was cut away from the front, so it's 8 m now.
- Furniture's own places and joints (Studio 1.05): every node of a piece's scene graph (CRES) is placed through its
  parents (face3d.object_nodes). A mesh with no joint list of its own ("<piece>_chairdining_rot_gmdc", as opposed to
  "_tslocator_gmdc", which is in the piece's own space) hangs on the node it's named for: a dining chair's
  chairdining_rot rests 0.30 m up (chairdining_trans 0.15 + chairdining_rot 0.15) and a bar stool's root_rot
  0.554 m, so both were drawn sunk into the floor until 1.05 (every dining chair, 11 of 17 bar stools and the Murphy
  bed). Seat tops then match the research's ray casts on all 46 dining chairs and 17 stools to 1 cm (median 0.492
  and 0.712 m). Beds do have places in their files; the furniture index read only the first 300 bytes of each scene
  graph for its name, and a graph lists 4 bytes per block before it (every double bed has 127 blocks, the baby
  carrier more), so 94 graphs were missed. A bed lies a Sim at "slot_N" ("slot_bedsingle_N") with the heading of the
  route spot it got in from ("route_N_e" +90°; the getin clip's 0.92 m is the gap from route to slot), mirrored on
  the west side (inferred from the paired pillows); object_stage gives these as "lie", and every slot, route, grip
  and surface node as "points" (research R4).
- Studio and two Sims (7.76): long hairstyles are weighted partly to the skeleton's hair bones (c_, f_, r_, l_ and
  b_hair, numbers 60-64 at every age, hanging from the head's "head_grip"); the game moves them with the hair's own
  motion, and at the skeleton's rest they point outwards, so posed on the skeleton the hair flicked out at the
  shoulders. Their weight is given to the head (held_hair). The fingers curl about their own z axis (the right hand
  positive, the left negative, up to about 100 degrees) and spread about x; the thumb's joints curl about x (read from
  the game's fist and clap animations). Two Sims' animations are the game's "a2a-" pairs, one for each Sim: most were
  made with each Sim at its own spot facing forward, so the second stands in front of the first facing them (0.42 m
  for a hug to 0.62 m for a chat, from where hands meet); a few (making out, a back rub, a headlock) were made in one
  space, so both stand on one spot. A hand held by its second target ("handcontrol1") on the other Sim reaches
  the bone the clip names (pair_frames). The fight loops begin and end with both Sims sunk below the
  floor (inside the game's dust cloud), so only their middle part is played. The couple poses
  ("a2a-couple-sima/simb-portraitpose-...") are played as made with the second Sim standing 0.7 m to the first
  one's left, both facing the same way, as the game stands them on its portrait marks (Studio 1.04; R8, and the
  game's own family pictures checked 11 Dec 2026): the clips' own offsets close the gap, to hips 0.32-0.48 m apart
  with the nearest hand 8-15 cm from the partner. Two elders get no couple pose, as in the game; an elder with an
  adult can have one. Until 1.04 both stood on one spot, which put them on the wrong sides.
- Changing animations (Studio 1.04, R1 and R6, checked in game 11 Dec 2026): a clip loops only when the game names
  it so ("-loop", a breathing idle, a dance: `face3d.clip_loops`, sent as "loop" with the frames); any other plays
  once and holds its last frame, as the game holds a one-off until the next move fades in (Play again plays it
  again). The next animation fades in over 233 ms (half the clip if it's shorter than 467 ms) with a straight-line
  weight, each bone's turn and place blended relative to its nearest drawn parent ("parents" with the frames), so
  limbs keep their length on the way (`F3D_FADE` in the page, `S3.fadePose` in Studio). Stop in the Photo studio
  and in Studio fades back the same way. A bone the new clip doesn't key is blended like the rest (the game keeps
  it on the old clip; our frames carry every bone).
- Pets (7.75): a pet's character file holds its own finished meshes, per life stage ("age3_<n>_gmdc" adults,
  "age4" elders, "age5" puppies and kittens; <n>: 0 head with eyes and teeth, 1 body, 2 fur cards, 3 tail, 4
  ears), with the breed's shape already in them, and a material per mesh group. Each material (SimSkin) paints the
  coat: baseTexture0 all over, then each baseTexture<k> over it where baseMask<k> is light, by baseMaskAmount<k>
  (out of 255; a full 255 isn't written), numTexturesToComposite of them; the colours and masks are the game's own
  pictures (dubodyfl-cblack, dufacefl-mbanditmask, uubody-meye for the eyes...), so the pattern the player painted
  is which colour each mask gets. Fur cards and a tail's brush also have baseMask0, whose transparency makes them
  see-through, and blend. A material's values are scene-graph strings (the long composite name has a 2-byte
  length). The meshes are already in the pet's own skeleton's shape (Sims06: "duskel" large dogs, "luskel" small
  dogs, "fuskel" cats, "wuskel" puppies of both sizes, "kuskel" kittens; posed on it at rest, nothing moves), but
  floppy ears stick out sideways until a pose lets them hang, so a pet stands in the game's "<l>-pose-neutral-stand".
  Species in the record: 2 large dog, 4 small dog, 8 cat; age bits 8 adult, 16 elder, 32 young. The pets' coat
  pictures (du..., fu...) joined the install index in version 12.
- Photo studio (7.73): a single-Sim 3D request with `studio=1` (Whole body only)
  sends the Sim at rest with each mesh's bone data, as for an animation, plus its
  skeleton in the body pose's start (studio_json: each bone's name, parent, bone
  number, and turn and place relative to its parent, parents first). The page
  walks the skeleton itself, moves the points by it (as pose_mesh does), and bends
  an arm or leg to a dragged hand or foot with the same two-bone solver as
  pose_skeleton (the joint keeps bending the way it does, the hand or foot keeps
  its turn); the head turns about its own axes. Each Sim has a place (x, y and a
  turn about the upright) the vertex shader applies; every other view's place is
  (0, 0, no turn), so they're drawn exactly as before. With more than one Sim,
  every body and face is drawn before any hair (see-through hair writes no
  depth). Positions to and from the picture use the shader's own camera maths.
- Joint orientations and smoother playback (7.72): a skeleton bone can carry a
  cBoneDataExtension: a count, 0, a kind, a weight, then a turn (x, y, z, w). Only
  the collarbones (-14 degrees about x) and thumbs (45) have one. An animation's
  keyed turn comes after it (orientation, then x, y, z); without it the game's
  standing pose rolled the collarbones 14 degrees, hunching the shoulders and
  leaving a ridge across the back of the neck; with it they sit within about a
  degree of the skeleton's rest. Animations are keyed 30 times a second; the page
  blends each bone between keys, so they play at the screen's own rate (60 a
  second on most screens).
- Animations (7.71): Whole body can play the game's animations. The tracker
  sends the one face being animated (`anim` and `only` on the 3D request) at rest,
  each mesh with its bone data (its "rig": 4 bone numbers and weights a point, and
  its bind pose), and every bone's place in the room for every frame, 30 a second
  (pose_skeleton per frame, the hands and feet bent to their targets each time).
  The page moves the points itself each frame, the same way as pose_mesh, so it
  plays without asking again. An animation is offered only if, all the way
  through (every frame played, since Studio 1.04), the hands and feet reach their
  targets (within 2 cm), the Sim stays within 35 cm of where it started and
  neither hand is held by a target on another Sim or an object (a hand on the
  Sim's own body, such as an elder rubbing their elbow, is fine). Elders also get
  the game's elder idles ("a-idle-elder-...": an elbow, a hand, a stiff neck;
  the knee rub misses its thigh by 32 mm, so it isn't offered).
  Teens and elders use the adults' animations, as in the game: elders share the
  adult skeleton, and for teens the hip and target positions are scaled by the
  two skeletons' hip heights (0.94), which puts every hand and foot exactly on
  its target (the teen skeleton's top node is called "auskel" too, so the
  skeleton is known by its file's name). The body poses do the same for teens
  and elders. An elder plays an adult's clip upright, as in the game (checked in
  the Legacy game, 11 Dec 2026): their stoop is in their own clips only, so the
  stoop 0.72 added on top of adults' poses is gone (Studio 1.04). The game's camera poses ("camerapose-...-breathe") are held poses
  with a little breathing, so they're body poses here, not animations.
- Body poses (7.70): in Whole body the Sim is posed with the game's own skeleton
  and animations. The skeletons are resources of their own (Sims3D/Sims06:
  "auskel_cres" for adults and elders, "tuskel_cres" teens, "cuskel_cres"
  children, "puskel_cres" toddlers): a tree of nodes, each with its rest place and
  turn relative to its parent and the bone number the meshes' weights use (the
  adult skeleton at rest is within 7 mm of an outfit's own bind pose, all 65
  bones). An animation (cAnimResourceConst; layout learnt from the OpenTS2
  project's notes, keyframe packing confirmed in the decompiled game: packed
  kinds 0/4/12 evenly spaced /128 /1024 /4096, 1/5/13 timed /128 /2048 /8192
  with 17-bit values, 16-18 floats, ticks in milliseconds, 30 keys a second;
  Studio 1.04: evenly spaced key i is at round(i x 33.333332 + 0.16666667) ms
  worked out in more than single precision, so 0, 33, 67, 100, 133 ms, and the
  channel's own length field is ignored, as the game ignores it; timed keys carry
  curve slopes, one used both ways for kinds 1/5/13 and 17, an in and an out slope
  for kinds 2/6/14 and 18, drawn as the game's Hermite curve; before the first key
  the first value holds, after the last the last, and a clip's clock stops at the
  length in its header, which 5,318 clips key past. Checked against the research's
  values worked out from the decompiled game (`tools/playback_check.py`, 22 checks
  within 0.00001))
  sets bones' turns as x, y, z degrees (x first) and places, replacing the rest
  values. Arms and legs mostly aren't keyed: the animation places the hand and
  foot targets in the room ("handcontrol0", "foot_ikctr") and poles for the
  elbows and knees, and they're bent to reach them (two-bone inverse
  kinematics; every standing pose's hands and feet land exactly on their
  targets). Only the adult skeleton has nodes for the hand targets, and the
  toddler's none for the feet: the animations carry them anyway. Each hand has
  up to two targets, each with a weight ("handcontrol0_a", "handcontrol1_a",
  adding up to 1), and the hand goes to the two blended by their weights, place
  and turn (Studio 1.04; before, it switched at 0.5, which left a puppy put down
  7-9 cm short). A plain "handcontrol0" weight (no "_a") brings the whole arm in
  and out of the reach; every clip that has one keys the arm too, so a let-go arm
  is back on its own keys. Which bone each target is on is in the clip's reach
  chains, after the keys: per chain a 0x46-byte record (tag f005ba11 twice, its
  target count at +10, the CRC-32/MPEG-2 of the upper joint's name at +26, the
  hand's or foot's at +36, the pole's at +46, a further root joint at +51 for the
  seated baby holds), then 0x2B bytes per target (its kind at +12: 0 free in the
  Sim's space, 1 on one of the Sim's own bones such as the belly or a hip, 2 on
  the other Sim or an object; the bone at +13, its mirror at +18, the target
  channel at +23, its turn at +28 and the channel carrying its offset at +33).
  A target the clip keys only the turn of sits on its bone itself. The forearm's
  twist bone ("l_wrist", between the elbow and the hand) takes 0.75 of the hand's
  turn about the forearm, as the game's reach does. A Create-a-Sim stance is held
  at a moment (halfway, else the nearest quarter or eighth) where neither hand
  uses a target on the other Sim. A pose is offered only if it reads and its
  hands and feet reach their targets within 2 cm on that age's skeleton (not,
  for example, a child standing on a step for a family picture). The head view
  and the small faces are unchanged: checked byte for byte against 7.69 on 96
  families and single Sims.
- Whole body (7.68): the 3D requests take `body=whole`, and then every outfit is
  sent whole instead of cut below the chest; a top (catalog outfit 4) comes with
  a bottom (outfit 16, now in the 3D index with its meshes, materials and
  textures): the Sim's own saved one with that top, else one picked by the top's
  own key (same age, sex and category, the top's colour where there is one), so
  no dice are rolled and the children and outfits picked are the same as in the
  head view. Bottoms are never offered as an outfit of their own. Checked on 96
  families and single Sims from both games: the head view is byte for byte the
  same as 7.65's. The page asks for the whole body only when Whole body is first
  switched on, and frames the whole Sim (90% of the picture's height); dragging
  up and down then moves the camera along the body, never past the head or feet.
- Custom hair (fixed in 7.65): a catalog part is custom hair when its "outfit"
  property is 1, and its name is read by its own length. Before, a part counted
  as hair only if one of its mesh groups was called exactly "hair" and its name
  was under 32 letters (a longer name's length byte is a printable letter, which
  hid the name), so most custom hair wasn't found and one of the game's
  hairstyles was drawn instead. Each mesh group uses the material its shape
  names (the shape lists group, material name and 9 more bytes after its
  geometry node names), unless the part overrides it; custom hair without any
  "override" properties is drawn from the shape alone. A material the part's
  own reference list holds comes first (a mesh's recolours often call their
  materials the same), then one of that name anywhere. Outfits follow the same
  rule (custom tops with a jacket over the shirt; in the game's own clothes only
  the Grim Reaper's lei changes, now in its own texture). Face layers (make-up,
  eyes, custom skins) keep the "##0x...!" group in front of a texture's name and
  are looked up by group first, as recolours often share one name; the game's
  own layers have none, and every saved Sim's layers read as before (3,936
  checked). The game's own parts
  are found as before, apart from those with long names: the 950 of those are
  found too (a Sim wearing one now shows it), but the 30 long-named copies
  ("..._clone") are left out of the hairstyles picked for children, so those
  picks stay as they were. When a Sim's own saved hair still can't be drawn
  (missing from Downloads, or unreadable), the Bigger view says so beside the
  game's hairstyle shown instead, and tracker.log says why.
- Hair is drawn as the game's materials say: the solid base first, then each
  see-through layer blended over it in the game's order (the number in the
  group's name: "alpha3" before "alpha5"), back faces before front ones. (The
  meshes store their layers in another order, often outer first; against the
  game's saved portraits the name order matches better, for 19 of the 23 Sims
  whose picture the order changes.) The 3D
  views have a dark backdrop like the game's portraits (over a light one the
  see-through gaps between strands showed as light streaks), and hair uses the
  most detailed mesh a shape lists. Package files are read defensively: an
  index or resource claiming more than the file holds is left out, so damaged
  or made-up custom content can't make the tracker reserve memory it doesn't
  need; one 3D request is worked on at a time.
- How the game opens a package (from the game's own loader, decompiled; research note G8, used since the
  Part 6 Downloads work): the tracker's one package reader (`dbpf.py`) and the Downloads check follow the same
  rules. The game refuses a whole package if its header doesn't add up: a version of 2 or more (The Sims 3 and
  4), an index or a list of spare space that starts at or past the end of the file or runs past it, a count of
  134 million entries or more, an index type of 0, or a spare-space list whose count isn't its size divided by
  8. Types 1 (20-byte entries) and 2 (24-byte) are read; files of version 0.x and 1.0 always use 20. Any other
  type passes the header check and then gets no room for its entries, which may crash the game. It sets aside
  memory for every entry the header claims before it reads them (plain `operator new`, which throws when it
  fails), so a header claiming far more entries than the file holds can crash it: the tracker says "may crash"
  from 256 MB and "crashes" from 2 GB, which never fits in the game's 4 GB of address space; a smaller claim is
  just refused. When a header fails, the game looks through the whole file for a 16-byte marker and opens a
  package wrapped inside from the "DBPF" after it (its offsets count from there), and so does the tracker. A
  package the game can't open is skipped without a message, and the rest of Downloads still loads. An entry that
  points past the end of the file doesn't stop the package opening: only that part is lost. A part listed twice
  in one package: the game uses the first copy (in a group of more than 32 parts of one type and group, either
  copy can win). A part is compressed only if the one compression list the game reads (type, group 0xE86B1EEF,
  instance 0x286B1F03) lists it at a bigger size than it's stored at, and then its block must unpack to exactly
  that size; both block signatures the game reads (0x10FB and 0x11FB) are read. The game's decoder doesn't check
  the end of a block or copies from before its start: such a part comes out wrong (a texture with noise, a
  broken item) and rarely crashes the game. Of two Downloads files holding the same part, the one the game
  reads last wins. It reads each folder in the order Windows lists it, going into a subfolder when its name
  comes up: on NTFS drives that's names compared in capitals, so _ [ and ~ come after the letters (research G8
  and its follow-up, 11 Dec). Across the 4,468 packages of the Legacy game and 3,239 in a copy of its saves,
  every file passes and reads exactly as before the change.
- The game's saved portraits: a character file keeps a 256 x 256 JPEG for each
  life stage the Sim has been photographed at (type 0x856DDBAC, instance the
  stage's bit: 0x20 baby, 0x01 toddler, 0x02 child, 0x04 teen, 0x40 young
  adult, 0x08 adult, 0x10 elder; most Sims keep only their current one). Its
  outline is in an "ALFA" chunk inside the JPEG (PackBits: a byte under 128 is
  followed by that many plus one plain bytes, a byte from 128 up repeats the
  next one 257 minus it times); the picture at the stage's bit x 0x100 is a soft
  glow for the interface. Fitted against 74 Sims' portraits, toddler to elder,
  both games (2026-12-02): they are lit by the "UIPieMenu" light rig with its
  tuning file (`Res/Lights/LightRigs/PieMenu.txt`), the rig `LightRig.txt` gives
  Create-a-Sim, the family view and the control panel's head (median colour
  difference 18.7 of 255 with no colour cast, against 26.7 for UIPersonHead and
  32.3 for Make-a-Baby's SimThumbnails), through the same 0.4 rule and with no
  light of their own beyond it; and seen by that rig's camera, 3.387 m in front,
  with an 8.5-degree view, looking level at the middle of the face at every age
  (a toddler's head shows smaller than an adult's), the head in one of the five
  portrait poses. A light rig is a scene graph (CRES) in
  `Sims3D/LightRigs.package`: transform nodes with a position and a rotation,
  each light node pointing (by number) at its light record, which ends with its
  strength, 1, and its colour; each light shines along its node's -z. The
  tracker reads the rig and its camera from the game's files and sends them with
  the 3D faces, and the 3D views use that camera (the picture is taller than
  the portraits, so a little more shows above and below).
- Full beards and moustaches are meshes, not face paint: the game keeps each
  one in the Sim's character file beside their face, fitted to it for each life
  stage ("...!age<N>_1_gmdc", group "beard"), with a shape naming its material
  ("beard!ss_custompart_..._cmpm", in the same file) and that material naming a
  game texture ("amfacebeardfull-grey") and blending like hair. It has the face's
  own expression shapes, so it moves with a smile. 44 of the 3,851 Sims in both
  games' saves have one (2026-12-02), mostly elder men; the parents are drawn
  with theirs. A group with the game's "Null" material isn't drawn. Glasses,
  sunglasses, bracelets and necklaces are kept the same way; the tracker draws
  only facial hair (parts named "<age><sex>face...") and leaves accessories out
  rather than draw them wrong (glasses' lenses have no texture, and jewellery
  hangs on arms the tracker poses its own way).
- How a material is drawn depends on its kind, the third name after its
  cSGResource header, as the game's material scripts (Materials.package) say:
  - "SimStandardMaterial" (hair strands, the goatee and "devil" moustache): the
    Sim material. It takes 0.4 of the light: the script dims every Sim material
    by simMaterialLightingScale 0.8, a "fudge factor" its own comment says keeps
    DirectX 8 and 9 in line with lighting tuned on DirectX 7. With simHairFlag
    (a stored moustache) a "blend" one writes depth and leaves out pixels of
    transparency 60 or less (SimHairAlphaState).
  - "StandardMaterial" (a full beard, the twain and handlebar moustaches, and a
    few hats' parts: earmuffs, crowns, bun flowers, propeller blades): the plain
    material. It isn't dimmed, so it takes 0.5 of the light. simHairFlag means
    nothing to it: a "blend" one doesn't write depth and has no cut-off. It's
    culled by its stdMatCullMode (cullClockwise unless it says otherwise), so only
    its side facing the camera shows: in all the game's meshes the triangles that
    face the viewer turn anticlockwise in the tracker's view. Its faint shine
    (stdMatSpecCoef 0.099) is left out: the portraits match better without it.
    This was why full beards came out a fifth darker than in the game: against
    the saved portraits of all four full-bearded Sims (2026-12-02), the median
    colour difference in the beard fell from about 40 to 15-28 of 255, with the
    darkness gone. Moustaches turned from bluish grey to the game's white.
  - "SimSkin" (a hairstyle's solid base): the game paints the Sim's bare scalp
    under the hair's texture, so wherever the texture is see-through the scalp
    shows. The scalp is the one the game's own bald hairstyles use: an elder's
    ("emhairbald-skin-s2"), the women's for teen and grown-up girls
    ("ufhairbald-skin-s2"), and the men's for everyone else, children and
    toddlers too ("umhairbald-skin-s2"), in the Sim's skin tone. Without it, a
    semi-bald or comb-over head showed the texture's leftover grey where the
    game shows a bald crown.
- Expressions: a head mesh carries its own blend shapes (the names after its
  bones: 27 "faceblends" and teeth shapes for children, teens, adults and elders,
  12 different ones for toddlers), and each point says which 4 of them move it and
  by how much. The game's "a-facepose-<name>-loop" animations (in Sims00.package)
  set them: one key per shape, a signed 16-bit value where 4096 is full strength
  (format 0x0c: one value; format 0x0d: keys of time, value, curve). The tracker
  reads the 18 of them and moves the face's points the same way, in the page.
  Toddlers have no such animations, so they keep a resting face. A "-loop" pose
  holds still, but a few shapes ease in from a first key (laugh, surprise, horror
  and the embarrassed smile), so each shape's value is taken at the clip's middle
  tick, the held pose the game shows. A time's top bit is a flag; the tick is
  its low 15 bits. Negative weights run a shape backwards.
- Head poses: the game's portrait poses ("a-face-thumbnail-<name>" animations:
  down, downright, tiltleft, tiltright and default) hold the neck's and head's
  rotations, one signed 16-bit key per axis in degrees x 128. "default" is exactly
  the skeleton's resting angles (neck 12.00, head -24.99), so the tracker turns
  each bone by a pose's difference from it, about the bone's own axes, moving
  each point of the face, hair and outfit by its own bone weights. Body poses
  (the game's Create-a-Sim idles) aren't used: they place the hands with the
  game's own reaching (IK) controls, which the tracker can't reproduce faithfully.
- Known gaps: the newest
  supernatural turn-ons aren't read. The lightning bolts themselves aren't stored
  (the tracker shows the game's stored chemistry figure instead), and grave
  locations aren't stored in a way the tracker can read. Wants and fears are
  stored for most Sims (each entry carries its Sim's own number: until v6.71 the
  tracker only recognised one Sim's). A record starts with how many lifetime wants
  it holds (0 or 1); until December 2026 the tracker always skipped one, so children
  and adults without a lifetime want showed no wants. Pregnancy: the "Controller - Pregnancy"
  token (0xED4CB1A4) in the expecting Sim's inventory holds the father's Sim
  number (value 2) and how many babies (value 4), checked on a save made just
  before a birth. Base-game records (version 0x20, the Legacy Collection's
  untouched premade townies) don't keep a career at 0xBE (it holds a running
  number there), so those Sims show no career.
- More from the save (v6.72): the biography is the second text in each
  character file's name record (CTSS), a household's description the second text
  of its STR# record, and the neighbourhood's story the second text of the
  neighbourhood file's CTSS; EA's premade texts are in Windows-1252, the rest
  UTF-8. The game that last saved a neighbourhood is in its version record
  (0xEBFEE342): key "0" the game's name, "1" its version. Person data 0x6A-0x72
  is the "genetic" personality (neat, nice, active, outgoing, playful), 0xE2 the
  school (Public d06788b5, Private cc8f4c11) and 0xEA a PlantSim's sunshine. A
  Sim's inventory is named from the game's own object names: "Disease - Token"
  (ill), "Token - Disease Immunity", "Token - Hobby - Membership" (value 1 is the
  club's hobby, 0xCC + its number) and "Career - ..." rewards. Not done yet:
  Seasons weather (0xB21BE28B), pet training (0x3053CF74) and business details
  need a check in the game first (the aspiration meter is read since December 2026).
- Two layouts (v6.73): neighbourhoods still in the base game's format (memory
  record version 0x6F, wants record version 1: the premade neighbourhoods until
  they're played in a newer game) store memories without the newer per-slot
  marker and per-item 8 bytes, and wants without a lifetime want, each entry
  starting with 7 or 8 instead of 0x0A. The tracker tries each known layout and
  only accepts one that reads the whole record; if none does, the Health check
  says the memories can't be read.
- Saves from any copy (v6.96): each Sim and household record is read on its own,
  so one damaged record is left out (and counted for the Health check) instead of
  stopping the whole neighbourhood. For a Sim record version the tracker doesn't
  know, the Sim's ID is taken from the offset where most of that neighbourhood's
  records hold a known character ID (at least 3, or all of them if fewer), worked
  out again for each neighbourhood.
- Changes nobody played (v6.96): a change to a household that already lived on
  its lot and whose lot the game didn't save is stored as off-screen. A birth or a
  growing-up there is something only a mod (such as story progression) can do;
  once one is seen, births like that aren't counted as the player's in Challenges,
  unless that's turned off for the neighbourhood. Several households on one lot
  are all kept on the map (`homes_more`), and a Sim on another household's lot
  shows as visiting in the Live link.
- History from before the tracker, part 2 (7.25): a memory's date is held in its
  token values 1-3 as year, month and day of the game's calendar, starting at
  15 June 1997; the tracker stores it as a day number (`changes.day`, added by a
  migration; stories told by 7.24 get their days filled in once, matched in order).
  About a third of memories carry 0/0/0. Whether households share one calendar
  isn't known, so days are only compared within a household. Grow-ups are counted
  back from the first reading's age and days left with stage lengths of 3 (baby), 4
  (toddler), 8 (child), 15 (teen) and 29 (adult) (a stage's countdown starts at its
  length less 1 and runs to -1; only first readings from December 2026 on, when the
  tracker started reading the real countdown), trimmed to the number of grow-up
  memories the Sim gained since the game's original copy. The original copy is read
  once per neighbourhood after a save (`hood:<id>:template_read`); its differences
  are stored as `source='template'` rows that only the Timeline shows.
- History from before the tracker (7.24): a Sim who turns up after the first reading
  (moved in, or a townie made playable) gets their life so far from their memories,
  "already true when the tracker first saw them"; Challenges count those memories just
  as before. "Add history from old copies" lists the game's own backup save folders
  (`..._backup_<date>`), dated by their name, to read with a tick; copies read before
  are read again with new ones instead of being dropped. The neighbourhood Timeline
  ends with "Before the tracker": births, deaths, marriages and moves the game
  remembers, by household, parents first. Life-stage portraits from stages a Sim had
  already left when the tracker first saw them say "before the tracker". Empty
  history screens say when history starts and link to old copies.
- Page polish (7.23): anything that can't load (a history, a story, the Timeline,
  Health check, Settings, Versions, Stats, the map) says what went wrong in its place,
  with a Try again button; Versions keeps what it was showing and offers Try again in a
  message. Deleting a note can be undone, and the note comes back with its own date.
  After a save, Health check keeps its last answer on screen, with "Checking again…",
  instead of going blank, and stays where you'd scrolled. A Sim found in another
  neighbourhood says "Opening <name> in <neighbourhood>…", or why it couldn't. Add a
  Sims 2 folder shows a folder that's already in the tracker straight away, and says so
  when a new one has no neighbourhoods. Reading at start-up names the folder: "Reading
  N001 (1 of 3)…".
- Safer behind the scenes (7.22): the daily copy of `tracker.db` is checked with
  SQLite's `quick_check` before older copies are removed; a copy that fails is kept
  as `tracker-<date>-damaged.db`, the older ones stay, and Health check says so.
  Getting TS2 Extender ready asks Windows whether the game folder can be written
  (its permissions, read only) instead of writing a test file there. The game
  mods list is read fresh each time, so a TS2 Extender updated in place shows its
  new version (from `TS2Extender.ini` too). Moves of neighbourhood folders and
  mods follow junctions to the drive the files are really on, so a Documents
  folder moved to another drive is copied instead of failing with "close the
  game". An Undo of put-aside custom content that's cut short (a crash, a power
  cut) leaves a mark: its half-copied files are removed at the next start and a
  note offers to finish it. A preview of a big texture stored at one size only
  reads the pixels it shows (a 4096-pixel texture: 0.6 s instead of 9 s).
- Recommended fixes (7.26): `gamemods.RECOMMENDED` lists each fix's page, the
  editions it suits and why not the others, checked on 3 December 2026 against
  the Mod The Sims "Essential Mods Masterlist" and each fix's own page, without
  downloading anything. The separate First-Born, pink flashing, make-up lag and
  "too many iterations" fixes aren't listed because TS2 Extender covers them.
  Object Limit Fix's page was archived on 24 November 2026. When the edition
  can't be told, only fixes for every edition are listed.
- The Legacy Collection Fixer (7.21): on a Legacy Collection, Game mods (in the
  Downloads check, beside Recommended fixes, since 8.37; Live keeps only putting
  TS2 Extender right after it) links to
  this community installer, which puts back IKEA Home Stuff and the radio songs
  EA cut. The tracker never runs it: it can't be undone (it keeps no copies of
  what it replaces), Steam's file check or the EA app's repair takes it out, and
  its DXVK files don't work on AMD graphics cards. It's spotted by its extra store
  items (`Base\TSData\Res\Catalog\Bins\Extra-Items*.package`). It also puts in
  TS2 Extender 0.40 and a second ASI loader (`winmm.dll`); if that leaves an older
  TS2 Extender, one the tracker can't read the version of, or two loaders, Game
  mods and the main-screen note offer to put TS2 Extender right: the usual install
  with backups and Undo, which sets the extra loader aside when TS2 Extender's own
  is already there.
- Copied neighbourhood folders (7.21, GH8): a folder whose files are named after
  another one (Windows' "N001 - Copy") shows as "probably a copy of N001". Players'
  guides agree the game only uses a copied neighbourhood once the folder and every
  file in it have one new name, so it's most likely a backup the game doesn't load.
  It's still read like any other.
- 3D faces and the map at scale (7.19): custom content that's an object or an
  object recolour (an object definition or MMAT and no Sim part) adds only its
  colours to the 3D index; mesh-only object files can't be told from hair meshes
  by their contents, so they're still read. The per-package findings are saved
  every minute while the index is read, and each batch on a helper process has its
  own 15-minute limit (a batch that fails is read on one core, the rest kept).
  Similar faces are signed with the game's own packages and any custom content
  that replaces a head mesh, so new hair or clothes don't mean working out every
  Sim's shape again; above 1,500 Sims, the "alike" levels come from an even spread
  of 1,500 of them. At most two lots are drawn from above at once, a found
  neighbourhood folder is remembered for 2 seconds, and the Versions list adds up
  a neighbourhood's size again only when its save changes. The 3D output is the
  same byte for byte (checked on 417 faces, 179 textures and similar faces).
- Big custom content collections (7.18): the custom content check reads each
  package by seeking (header, index, then only the parts it looks at), hashes
  whole files 1 MB at a time and doesn't look inside a part over 64 MB, so a
  multi-gigabyte merged file can't run it out of memory (one it still can't hold is
  listed as "too big to check"). What it read from each file is kept in
  `data\ccscan_cache-<n>.json` (by path, size and modified time) and reused while
  the file is unchanged, saved every 30 seconds so Stop keeps what's done; the
  update preview reads only the update's own files. Since 7.38 the game's own
  index (about 4,400 packages, 6-7 seconds to read) is kept in
  `data\game_index.bin` and read again only when a package's name, size or time
  changes, so a check with nothing new takes about a second; new packages are read
  ahead on several threads, big meshes are read only as far as their list of parts
  (the same result, 1.7× faster), and the progress bar is weighted by each step's
  real time (bytes still to read, packages to look over). The record of Downloads that
  put aside, Undo and mod-list backups make reuses each unchanged file's SHA-256
  (`data\sha256_cache-<n>.json`). Since 8.28 the parts each Sim wears, for "who
  uses this file", are kept in `data\ccdeps_parts.json` (by path, size and modified
  time), so a check reads only the character files changed since the last one: 0.6
  seconds instead of 5.6 on a Legacy save folder with 2,568 Sims. Put aside and Undo show progress, put aside can
  be stopped until the first file moves (Undo can't: halfway, Downloads would be
  neither as it was nor as it is), and backups show their progress and can be
  stopped. Both caches are throwaway: anything unexpected in them is ignored.
- Custom neighbourhoods (7.17): neighbourhood files are found in any letter case
  (`n001_neighborhood.package` from a Mac or zip copy); a neighbourhood's file
  prefix comes from its own file (`sims2data.file_prefix`), not the folder's name;
  the Live link reads any prefix in a Sim's name but matches it only against
  neighbourhoods the tracker lists; a Sim carrying thousands of things no longer
  makes the memories section unreadable (the limits are the record's own length);
  careers and majors from custom content are named from Downloads by the custom
  content check, else shown as "Custom career" (the stored value doesn't change).
- Fixes and gameplay mods known by their files (12 Dec 2026, I-GF2, I-CC9; each
  author's file read once with the owner's yes, never kept or shipped). In
  Downloads, `knownmods.py` knows Sim Shadow Fix's four shades, both versions of
  Abduction Reaction Fix and Visible Hood FX's three shader sets by "variants":
  the hashes of their parts (read_package's BLAKE2b of each stored part). Sim
  Shadow Fix replaces the game's material shader 0xFF03CFFC in group 0x1C0532FA,
  and Visible Hood FX's shaders replace 0xFF439C10 and 0xFF9BE488 in the same
  group (all in every pack's `Materials.package`), so `read_package` now keeps
  material shaders (0xCD7FE87A) too, with a key and a hash each (cache version 4).
  Each entry says which editions it suits; the Downloads check is told the copy's
  edition and the program files next to it (`Handler._game_copy`). Next to the
  game, `gamemods.PLUGINS` knows Object Limit Fix, TS2MemCapRemover (GitHub's
  published SHA-256), Randomizer Fixes, CAS Makeup Lag Fix, RPCLib and Visible
  Hood FX (read once) by SHA-256, then by file name, in TSBin and TSBin\mods;
  all are made for the Ultimate Collection and disc copies' Mansion & Garden
  program. Body Shop Installer (Inno Setup, Update 6) puts `TS2BodyShop.exe` in
  `<game>\EP9\CSBin`, with `BodyShopHack.dll` and `BodyShopLauncher.exe` as
  options and `unins000.exe` in the game folder; on a copy other than the Legacy
  Collection only those two option files count, since that copy's own Body Shop
  may have a CSBin too. Game mods marks a fix in Downloads found from the last
  Downloads check's kept result (`Handler._downloads_known`).
- Known mods (7.16, `knownmods.py`): the one table that recognises mods by their
  contents (object GUIDs and resource keys only they have), never by file name.
  Each entry lists the game resources it replaces, so a copy of the game without
  them gets "made for a pack this copy doesn't have", which other mods do the
  same job, and the files it comes with. The away tokens are 0x008ED409 (Nopke)
  and 0xEC191A3C (CJH); their values aren't decoded, only that a Sim carries one.
</details>

## Licence

Free to use and change under the [MIT Licence](LICENSE). The icons are from
Microsoft's [Fluent System Icons](https://github.com/microsoft/fluentui-system-icons)
(MIT Licence, © Microsoft Corporation). Everything else from other people (Python, Studio's
libraries and models, OpenStreetMap data and more) is listed with its licence in the app, under
Help → *Whose work does the tracker use?* (`CREDITS` in `index.html`), and each vendored
library's licence file sits beside it in `studio/vendor`. The Sims is a trademark of Electronic Arts; this is a fan-made tool and isn't made or endorsed by EA.
