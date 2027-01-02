# Sims 2 Tracker

Your neighbourhood tracking spreadsheet, except it fills itself in. Leave it
running while you play The Sims 2, and every time you **save in the game** it
updates within a few seconds: households, Sims, careers, relationships,
birthdays, your rotation and more.

The tracker only **looks at** your game, unless you ask it to change something.
It can swap neighbourhood folders in and out (**Versions & backups**), set custom content
aside and install updates in your Downloads folder (**Downloads check**), install
TS2 Extender (**Live**) and add things you made in **Studio**. Each happens only
when you click, with the game closed, and can be undone.

![The table: every household with its Sims, their life stage, partner, aspiration and Lifetime Want](docs/pictures/table.jpg)

| A Sim's page | A family tree | The map |
|---|---|---|
| ![Mortimer Goth's page beside the table](docs/pictures/sim-page.jpg) | ![Mortimer Goth's parents, grandparents, wife and children](docs/pictures/family-tree.jpg) | ![Pleasantview drawn from above, with who lives where](docs/pictures/map.jpg) |

*Pictures from a downloaded neighbourhood, the Uber-Megahood.*

## Download

**[⬇ Download the latest version](https://github.com/Albinoboy64/sims2-tracker/releases/latest)**:
get the `.zip` file under *Assets*, unzip it somewhere OneDrive doesn't look after (such as
`C:\Sims 2 Tracker` or a USB stick; Windows often puts the Desktop and Documents
inside OneDrive) and double-click **Sims 2 Tracker.exe**. Nothing needs installing, not
even Python.

**What it needs:** Windows 10 or 11 (64-bit), Microsoft Edge or Google Chrome for
its window, and about 1.5 GB of free space for updates. It reads The Sims 2 in any
edition: discs, the Ultimate Collection or the Legacy Collection.

Windows may warn that the app is from an unknown publisher (it isn't signed).
Click **More info → Run anyway**.

## Getting started

- **Start it:** double-click **Sims 2 Tracker.exe**. It opens in its own window,
  finds your games by itself and reads your neighbourhoods (the first time takes
  a minute). Close the window and the tracker stops. If it's finishing a backup
  or another job, it stops once that's done; open the window again before then
  and it stays open.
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
  instead of over it; Settings, which is wider, needs about 1600 pixels for that. In a window narrower than about 600 pixels, one line at the
  top points to the phone view in Settings; its **×** hides it for good.
- **Today (key Y):** a page of its own beside the side bar: who you're playing
  now (with anyone in a bad mood), when you last backed up (with Back up now),
  who's up next with their plan, birthdays coming up, challenges (with − and +
  for things the game can't tell the tracker) and what happened in the last
  session. **Arrange** moves each part up or down (Alt+↑ and Alt+↓ too) or hides
  it; a recent crash always shows. **Since you last played** lists new and
  removed custom content, changes the tracker made to the game, and new scenes,
  videos and photo Sims, each with a button to open it.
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
- **Shortcuts:** **Settings → Look & comfort → Desktop and Start menu** adds it to your desktop and Start menu.
- **New to the tracker?** A new copy starts simpler: the welcome tour ends on Today,
  where **Start here** lists the first steps (save in the game, open a Sim's page, see
  who's next, back up, try Studio and, if you like, set up Live), each ticked only
  once you've done it, and the tools you'll use less often wait under **More tools** at the
  bottom of the side bar. A tool you open from there, by its key or from Find anything
  shows while it's open. **Settings → Look & comfort → Keep every tool showing** turns
  this off; copies updated from an older version keep every tool showing. The welcome
  tour starts by itself, and then a note above the
  table offers to set up the Live link (once; **Not now** is fine, Live in the side bar has
  it any time; when the note about TS2 Extender is showing, that one note does both).
  Help starts with **Something's wrong** (a crash, missing hair or clothes, going back
  to a backup, undoing a change, an error message), and each Help page has an
  **Open** button for the tool it talks about. Long explanations in Settings and Help fold behind **More about this**.
- **Settings** (the gear at the top right, always in reach) has pages down the left, shown
  one at a time: Look & comfort, Updates, TS2 Extender & Live link, Game folders & packs,
  Your data, Phone view and Close the tracker, with a search box at the top.
- **Updates:** when a new version is ready, a banner above the table says so, with
  **Update now**, **What's new** and **Later** (Later hides it until the tracker next
  starts; the **Update ready** button in the top bar stays).
- **Getting around:** the side bar has every tool (each with a key, such as R for
  Rotation), and the search box at the top lists what it finds under itself: any tool,
  tab, setting, household or lot, and Sims when a page covers the table. **Esc** closes that list, and **Esc** again empties the box. **Ctrl+K** opens **Find anything** from anywhere.
  Studio's tools fold under **Studio**, and Birthdays, Find a partner, Lots, Iconic Sims and Game stability are tabs of the
  tools they belong to. **Settings → Look & comfort → Open on Today** starts each
  session on Today.
- **While you play:** keep it open. Each time you save in the game, it updates.
  While The Sims 2 is open the tracker rests: it drops to below-normal priority for
  the processor, so the game comes first, its window stops checking for changes while
  minimised, and the Save check, new album pictures and automatic backups wait until
  you close the game. Saves are still read straight away: reading them isn't
  slowed down too (it was, behind everything else, which made a big neighbourhood's
  saves show up minutes late on a slower PC). The tracker's log says when a save took more
  than 5 seconds to read, and when the game changed it mid-reading.
- **Look & comfort** (Settings): light, dark or high contrast colours, or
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
  **B** Babies, **F** Faces, **T** Family tree…); **Help and tours** (the ? button) lists them all.
- **Updates:** the tracker checks for a new version a few seconds after it
  starts (and once a day while it runs, and every 10 minutes until it can reach
  GitHub if the PC wasn't online yet). When there is one, a notice above the table says so, and
  once things are quiet a window shows what's new:
  click **Update now** and it updates itself, keeping all your notes and history,
  then restarts by itself and the page comes back on the new version. If a new
  version ever fails to start, the one before is put back and the tracker says
  so once. Not now? **Update ready** stays at the top right until you update.
  Each new version is tried out before it goes to everyone. To help, tick **Try
  new versions first** in Settings, under Updates; it's off unless you choose it.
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

If your saves move (another drive, a new Documents folder, a new PC), the tracker looks
for them. When every neighbourhood's save time matches, it carries on by itself with your
notes, rotation, history and backups, and says so. When it can't be sure (you've played
since, say, or the old drive is unplugged) it asks **Have your saves moved?** If you say yes, notes
from both places are kept, and where you gave an answer in both (a rating, an heir, a goal, who's left
out), the new folder's is kept. Either can be undone for two weeks in **Settings → Game folders & packs**, and every backup from both folders is kept until then. A folder
with only a few of the same Sims isn't asked about, but is listed there, so you can still join the two.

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
checks that game's own files for mods, the original neighbourhoods and the Save
check. If two copies of the game share one save folder (the Legacy Collection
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
automatically, while you played it or by you, and when the tracker last saw it
running. It also
says when a copy has no save folder yet (the game makes one the first time it
starts), when a Legacy Collection has no IKEA Home Stuff (EA leaves it out; the
tracker tells by the pack's own files, not its folder number; Game mods, in the
Downloads check, links to the Legacy Collection Fixer, which can put it back), and when the
installer's list of packs in Windows doesn't match the pack folders. If more
than one copy could play a save folder, it also asks which one you play.

Switch neighbourhoods from the neighbourhood switcher at the top of the side
bar; the **Game** menu in it picks the game folder.

Areas you attach to a neighbourhood in the game (a University, Downtown, shopping
districts, holiday destinations) are part of the same neighbourhood, so they share one
table: Sims move between them without their history splitting. Households living
in one get a label such as **At university**, college students show as
**Young Adults**, and **Who's listed ▾ → Where they live** shows one area at a
time. The switcher hangs the areas off their neighbourhood, under **Attached
to**: click one to show only the households living there (click it again for
everyone), or its **Map** button for its map. Each neighbourhood's row shows
how many areas it has, and pointing at it opens a short card that keeps three things
apart: its **attached areas** (part of the neighbourhood: same save, same Sims),
its **backups** (snapshots to go back to) and its **other versions** (separate
copies you can swap in), with **Open Versions & backups**. The card
only counts them; Back up, New version and the rest are on the right-click menu. Hobby lots and the magic realm are only listed when
someone lives there. With the Live link, the switcher's second line says which
area the game is in, such as **At Downtown** (from the lot being played: the game
numbers the lots of a neighbourhood and its areas together).

While you play a lot, the top bar shows a button with the household's name:
click it to open that household, switching neighbourhood first if needed. In the
table, that household is highlighted with a **Playing now** tag.

**Sims**, at the top of the side bar, closes whatever is open and goes back
to the table. Clicking a side bar button a second time (or pressing its key again)
closes what it opened, and **Esc** closes one thing at a time. Esc in a box you're
typing in puts back what it had and leaves the box first; in Studio's windows Esc
steps back, then asks you to press it again to close the window (or use its **×**). **Alt+↑** and **Alt+↓** move
a part of Today, a household in Rotation or a column.

Every 3D view (Babies' bigger view, Scene, Make for the game's preview and the Lot
maker's 3D view) works the same way: drag to turn and tilt, the wheel or **+** and
**−** zoom one step, the arrow keys turn, **Home** goes back to the starting view and
**F** fits, with a line under the view saying so. The map is flat: its arrows move it
and Home or F shows it all.

## What's in it

### The table

Every household in the neighbourhood, in your rotation order: names, faces, life
stages, when each Sim grows up, zodiac, aspirations, Lifetime Wants, careers,
jobs, hobbies, Family Funds and partners, all straight from your save.

- **Click a Sim's name** for everything about them, in tabs: *Overview* (their
  goals first, then what you play with, like work, skills and wants, and their story
  last, with links to jump to each part),
  *Relationships*, *Notes* and *Timeline*. The Timeline's *Story view* shows every
  life-stage portrait, their family, the game's own memories and milestones,
  which you can save as a picture. A heart and a thumb by their name
  rate their looks. Under it are **Pose in Scene**, **Family tree** and Find a
  partner; ⋯ has their household, See in 3D, Mark as heir, Similar faces
  and **Missing custom content** (the Sims check in the Downloads check).
- **A Sim's menu in the table:** right-click a Sim's row, or press Shift+F10 (or
  the menu key) on it, to open their page, rate their looks, mark or unmark the
  heir, add a note or open their household. Arrow keys move through it and Esc
  closes it. A household's row has its own: open it, add a note, show it in
  Rotation or see its Stats.
- **Goals:** press **＋ Goal for …** on the goal card at the top of a Sim's
  Overview (top of their career, next promotion, get married, grow up, Family
  Funds of §100,000…, or your own words). Goals stay with the Sim: a household
  with goals can still start any challenge, which then shows them too, and
  finishing or deleting a challenge keeps them. The tracker ticks each goal off
  when it comes true; one of your own words has a **Done** box to tick. Goals stay in the tracker: they don't appear in the game.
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
  or hide it. **All Sims in one list**, in a heading's ⋯ or under Who's listed ▾,
  sorts everyone together instead, with a Sim's household beside their name when
  it isn't their surname, its number in the rotation, and its notes.
- **Columns:** the usual order is name, your Looks rating, life stage, next
  birthday and partner, then aspiration and Lifetime Want, then work, hobby,
  zodiac and money. Each is as wide as what's in it; Notes gets the spare
  room. **Drag a column's heading** to move it (or select it and press
  Alt + arrow keys); **Columns ▾ → Put the columns back in the usual order**
  undoes it. **Settings → Look & comfort → Table rows** makes rows 32, 40 or 48
  pixels tall.
- **Households:** each household's name stays at the top while you scroll
  through its Sims. Its rotation number opens Rotation with that household lit
  up, and its trophy chip shows the challenge and its score (or offers ＋ Challenge or
  goal). A small dot marks something that changed in the last save: select it for
  that Sim's Timeline.
- **Looks:** rate any Sim pretty (the heart) or ugly (the thumb) with one click in the Looks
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
- **Search** finds Sims by name, household, job, Lifetime Want, turn-on, talent badge or
  note: the words in any order, with or without accents ("quotes" for an exact phrase).
  **Find anything** finds jobs, Lifetime Wants and notes as well.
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
PC from the tracker's own copies and saved to Windows' Downloads folder; nothing is
sent anywhere.

### History from before the tracker

- **Life stories:** the first time the tracker reads a neighbourhood, it tells each
  Sim's life so far from the memories the game keeps for them: born to their
  parents, first kiss, best friends, falling in love, engagements and weddings,
  babies, learning to walk and talk, growing up, promotions, losses and their own
  death, in the order they happened, under **Before the tracker started** in
  their Timeline tab. Where the game kept the day a memory was made, it's shown as
  **Day N** (counted in Sim days from the neighbourhood's first day); about a third
  of memories have no day, and those are listed first.
  It also gives generated townies filler memories with a Sim who doesn't exist
  (dated 15 June 1997); those are left out, and the ready-made families' backstories
  are marked as the game's own story. The Timeline ends with **Before the
  tracker**: births, deaths, marriages and moves, by household, in day order.
- **Growing up:** a Sim's Timeline says roughly how long before the tracker they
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
  the bottom of the Timeline, and of each Sim's or household's own) reads them. Choose the folder
  they're in (it looks inside for folders and zips) or a single zip. Each copy is
  dated by when it was made, and copies from after the tracker started are left
  out. The tracker compares each copy with the one before (and the last with the
  neighbourhood as it first saw it), so the Timeline gets real dates, the Stats charts
  get earlier points and the map's time slider earlier steps. Copies are only
  read, never changed; reading again replaces what was read before, and **Take
  this history out** removes it. A whole drive can take minutes: it says how many
  folders it has looked in, and **Stop** ends it with nothing changed.
- **Album pictures** appear in the Timeline and each household's own on the day
  they were taken, each day's as one row of small pictures you can scroll sideways
  (click one to see it bigger), so the rest of the day stays near the top.

### Playing

- **Rotation:** works by itself. A household counts as played when the game
  saves its lot. Households are numbered in the order you play them (or drag
  them into your own order). **Up next** shows who's due, with a **Plan for the next
    session** (birthdays due, promotions, goals, wants) you can save as a picture. Choose how many Sim
  days each household plays per turn, for everyone or one household. **Days
  played** shows when a household drifts ahead or behind in age, and the Timeline's **Play
  sessions** list every session with its real time and Sim days. Turn length, households
  living away, the automatic order, a new round and the spreadsheet are on its
  **Rounds and turns** tab.
  - **Moving in and out:** a finished round stays finished, whoever moves in,
    moves out or is left out later. A household that moves in joins the round
    you're on, or the next one if it's finished (**Joins next round**).
  - **Skipping:** if you play someone else while a household is up next, the
    tracker notices and flags it **Passed over**. You choose: keep it up next,
    move it to the end, skip it this round, or leave it out.
  - **Households living away from home** (at a University, Downtown, a shopping
    district or another attached area) can stay in the rotation, have a rotation
    of their own, or be left out: choose on Rotation's Rounds and turns tab.
  - Each household's **⋯** menu (in Rotation, and **Rotation ⋯** on its
    Household page) has **Played, move on** (it counts as their turn), **Skip this round** (it comes back next round), **Move
    to the end**, **Leave out** (until you choose **Add back**; a round that ended
    without it stays finished, and it joins the next) and its own turn length. Each can be undone straight away.
  - **Round number:** rounds are counted from the first household the tracker
    saw you play. Already further along? On its Rounds and turns tab, type which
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
- **Timeline** (with a **Find** box for a Sim or a word): promotions, birthdays, new partners, deaths, money and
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
  PleasantSims' rotation sheet, with a tab for the Sims who have died.

### Legacy & challenges

- **Legacy & challenges:** open a household and press **Start a challenge**: the
  **Legacy Challenge (Core)**, the **Advanced Legacy Challenge** or a **Custom**
  one with your own rules. The tracker keeps the score from your saves,
  counting from the family's first day, and shows a trophy with the challenge and its
  score on the household's row. A Sim's goals stay with the Sim; a challenge
  started later shows them too (worth no points unless you give them some), so
  they never change a legacy score. One challenge runs per household; two legacy families
  in one neighbourhood each get their own, with its own founder.
- **Legacy family** (a tab in Legacy & challenges): your legacy family in one
  place, with every generation, who they married, each generation's heir and the
  household's score. The founder is chosen here. **Save picture** lays the family
  out by generation, and **Pose in Scene** stands the founder and heirs in a row.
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
  Live link trims its old records or the household moves house.
- **Finish challenge** keeps the score as it was that day: later play doesn't
  change it, and its counts, ticks and confirmed points are locked. **Carry on
  with it** opens it again, scored from your saves from its first day, unless the
  household has started another. Challenges finished before 7.00 are kept from
  the first time you open them after updating, leaving out anything dated after
  they ended.
- **You keep track** of what neither the saves nor the game show (Kaching and
  Motherlode, since the tracker can't see money change while you play; ghost
  colours…) with − and + or a tick. **Edit items** changes the
  points, makes an item a goal, caps it, switches it off or adds your own. It
  also changes the founder the generations count from, and the number of
  expansion packs the money score uses (the tracker counts yours by itself).
- The bonus for twins in the last generation counts once there is a last one:
  the generation the challenge runs to (the 10th in the official rules), or the
  youngest when you finish it.
- The presets are your own copies of the official rules (linked from the
  challenge), so change them as you like. Advanced Legacy shows its
  categories out of 10, the Overflow and the final percentage, with your own
  mini-challenges. As the official rules say, Advanced money always gives at
  least 1 point.
- Their **Timeline** lists each new memory a Sim gets.

### Family & love

- **Family tree:** grandparents down to grandchildren, opening on the last
  Sim you looked at; each card's **⋯** opens, centres, shows life stages or marks
  the heir. **Legacy family** goes to every generation of a founder's family.
  Save the tree as a picture, or use **Pose in Scene** to set out the family shown
  together in Studio's Scene.
- **Relationships:** couples first, then crushes, love triangles, best
  friends, enemies and Sims without friends, with jump chips, a household filter,
  Their children (in Babies) for each couple and Find a partner for Sims with no friends.
  Friends, best friends and enemies are the game's own: it marks both Sims at once when the daily score (friends)
  or the lifetime score (best friends, enemies) reaches 50 or −50 both ways. A Sim's page shows them as that Sim's
  Relationships panel in the game does, and "Most friends" counts the game's friends, not one Sim's daily score.
- **Babies** (under Family & love in the side bar): pick any two Sims, townies included, and see the exact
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
  inherited personalities by hand (like Mod The Sims' Personality Inheritance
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
  (hidden for 30 days). Installing, updating and Undo live only in the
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
  **Which version is installed**: the version number inside TS2
  Extender's file can say 1.0 on an older build (found on a friend's copy, where the
  Live link never ran), so **Check for the latest version** also fetches the latest
  release's own file (from the author's GitHub release, checked against GitHub's
  checksum) and compares it with the installed one: Live then says "the latest
  release" or "not the latest release", with Update. Until it has checked, it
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
  lot**, and everyone outside the household is marked as visiting.
  Since 7.49 Live also shows **This turn**: the Sim days played this turn against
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
  age bar started again. Since 7.53 Live starts with **Needs you**:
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
  how far their job performance has moved. After you leave a lot, Today shows **Last time
  on the lot**: how long, the Sim days, the money and what changed, as Live last
  saw it (kept when the tracker restarts; the bills and lot value aren't
  checked in the game yet). While you play, Today's **Up next** card becomes
  **This turn** when the household up next is the one on the lot.
  An older Live link gets an **Update the Live link**
  button in Live. The game loads the Live link only when it starts, and since
  8.28 the tracker puts it in, updates it or takes it out only while the game is
  closed, as it does with every other file the game uses: close the game, update
  it, then start the game again. If the game is still running an older Live link,
  Live says so. While the game is paused or in build mode, Live keeps showing the last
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
  wear their own hairstyle and outfit, custom content included (custom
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
  own.
  **Face animation** (in Babies' bigger view, and under More in Faces) plays one of the game's own face
  animations over and over: natural blinking and swallowing, happy, sad, a laugh,
  a wink, anger and more. A Sim's face moves with a body animation too, as in the
  game. **Faces** (key F, in the side bar's Studio group, or **See in 3D** under ⋯ on a Sim's page) shows any
  Sim, baby to elder, townies and the Social Bunny included (a baby as a head only; Scene draws the whole baby). Type in
  the box above a long list of Sims to find one. Choose a second Sim under **Beside them** to see them
  side by side, or **Whole household** for everyone in the Sim's household. With two Sims, **Their children** opens
  Babies with them (it waits, saying why, until there's a second Sim). Beside the faces are **Clothes**
  (**Other outfits** shows the next of the game's, **Their own** goes back),
  **Expression**, **Head**, **Save picture** and, under **More**, **Create-a-Sim view** and **Real
  sizes**. Pets are there too: dogs, cats,
  puppies and kittens, with their own coat, ears and tail as the game saved them. **Pose in Scene** (or a double-click on a face)
  shows any of them head to toe in Scene, where Sims and pets can be posed and play the game's own animations. The first time after the update, the tracker reads the game's 3D files again (a few minutes). In Babies' bigger view, **Turn slowly** turns it from side to side, as in Create-a-Sim, and
  **Save picture** keeps it as a picture. **Real sizes** draws every age to the
  same scale, as the game makes them (a toddler's head is about two-thirds the
  size of an adult's); otherwise each face is shown at an adult's size. **Create-a-Sim
  view** draws each face with Create-a-Sim's own camera and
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
  with close family left out. Sort by best match, who already likes them or name
  (the choice is remembered), or show only turn-on matches; each row opens for details. Tags show where each Sim lives, in words (household,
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
  life stage, singles to marry and neighbourhood records, for everyone or for one
  household.
- **Graveyard**, under Family & love: every Sim who has died, with their family.
- **Careers & Iconic Sims:** **Careers** from your own game with pay, hours and what each promotion needs;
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
  picture from your backups. **▶ Play** runs through it. **Save picture**
  saves the map.
- **Save check:** looks for the usual signs of a damaged neighbourhood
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
  the tracker had. If a household has a baby or grows up while nobody was playing it
  (only a mod such as story progression does that), the Save check says so,
  with a switch for whether those births count in challenge scores (they don't,
  unless you turn it off). The Timeline labels any change that happened "while their
  household wasn't being played", and a notice says so once per neighbourhood.
  Time mods (7.16): Community Time by Nopke or CJH puts a token on Sims while
  they're out on a community lot, and the tracker reads it from the save. A
  household with that token in a save, or the save before, counts as played, so
  ageing or a baby while out isn't put down to a story mod, and the time out
  counts towards its next session's Sim days. A visit to its own lot while it
  was out isn't counted as a reload. With TimeSync by LD, the Timeline adds that a
  lost job or a jump in money while the household wasn't being played may be
  TimeSync's doing. The Downloads check names these mods (from what's
  inside the files, not their names), warns when two that do the same job are
  both in Downloads, and the Save check has a line for a game with one.
  Findings are split into
  **Problems** and **Worth knowing**; **I know, hide this** moves one you've already
  dealt with out of the way (**Show again** brings it back).
  **Downloads check** (in the side bar, key C,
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
  an update, a merged file or setting one aside is the way out. One **Rename**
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
  clear yes, and Set aside names any photo Sim wearing a file's hair or clothes (a chosen bottom counts).
  If Downloads changes after a check, the check says so, with **Check again**. When you close the game after a change, the tracker asks whether
  everything worked: yes empties the set-aside folder, no puts everything back (or it
  asks again next time). Emptying it only sends a file to the Recycle Bin if its
  Mod The Sims page still offers it; anything that can't be downloaded again
  (from another site, of unknown origin, or from a page that's gone) is kept
  for good in the **Mod archive**, with where it came from, until you delete
  it there (**Put back in Downloads** copies one back). The same mod kept
  from two copies of the game is stored once but listed in each copy's archive. The first time you
  open the Downloads check with mods installed, the tracker asks whether to keep a
  **saved mod list**: your mod files and the list (load order, sizes and
  where each came from), just the list, or nothing. Saved lists stay until you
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

### Tracker's changes

**Tracker's changes** (under Look after) lists, newest first, everything the
tracker changed in a game's folders: the Downloads check's open change set (set
aside, Load last, installs and updates, undone together as one set), TS2
Extender installs, the Live link going in or out, what Studio put in the game
(made items, photo Sims, songs and lots) and versions put in the game. Each line
has its own Undo, the same as where the change was made; a version opens
Versions & backups instead, since switching back is how a version is undone.
Undone lines stay, greyed, for 30 days. It only reads each part's own record.
A Downloads folder Studio made for a game without one is listed too; its Undo
takes it away with the game closed, and only while it's still empty.
Studio's own windows send you here to undo what they put in the game. Everything
Studio made keeps a copy when it's undone (photo Sims, songs and lots included),
and its line has **Put it back**: the copy is checked again and saved as new, with
the game closed. A lot takes the lot bin's next free number. Taking out an eye colour
or skin tone first names the Sims who carry it.

### Versions & backups

**Versions & backups** (in the side bar, or press **V**) keeps
every copy of your neighbourhoods in one place, on four tabs: Backups, Versions,
Storage and Automatic backups. **Point at any neighbourhood** to
see how many backups and other versions it has (and open Versions & backups), or
right-click it for quick actions. Making a new version never
deletes or changes the old one, and the screen shows exactly where on your PC
each version and backup is kept.

- **Versions:** a version is a whole, separate copy of a neighbourhood. One is in
  your game. Others wait in the tracker's `Neighborhood Versions` folder, next to
  its backups. Click a version's name to rename it (for example "Legacy
  challenge" or "Fresh start"). Each version keeps its own notes, history and
  backups.
  - **▶ Switch to…** puts a version in your game. The one that was there is
    stored first, so nothing is lost.
  - The three choices are named the same everywhere, each with what it does
    to your game:
    - **Back up:** a copy to go back to. Your game isn't changed.
    - **New version:** a second, separate copy you can swap in and play,
      made from now or from a backup. Your game isn't changed.
    - **Fresh Maxis start:** swaps the one in your game for a brand-new copy.
  - **Fresh Maxis start** (for neighbourhoods that came with the game, and
    only when its name matches the game's own, so a custom
    neighbourhood saved as N001 isn't offered Pleasantview) stores the version you're playing, then copies a brand-new one into your
    game from the game's own original files, just as it came. (The game itself
    only does this when the whole Neighborhoods folder is new, not for one
    neighbourhood, so the tracker does it for you.)
  - **Delete…** (under a version's **⋯**) is only for versions that aren't in your game, and only once you type the
    version's name. It goes to the Recycle Bin, with its backups.
- **Backups:** after you play (once the game is closed), the tracker saves a
  zip copy of every neighbourhood you played, keeping the newest 3 of each and one a week for the month before
  (you can choose how many). Older ones go to the Recycle
  Bin. **Go back to a backup** (beside Back up, New version and Fresh Maxis start) opens the Backups tab at the
  newest. Open a
  version's backups to:
  - **Restore…** a backup in place of that version. The tracker backs up what's
    there first.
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
  the new one before clearing it out (the usual choice keeps one from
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
  **What's using space** (the Storage tab) lists every part of the tracker's data
  folder, the tracker itself and the version before it, with what clears each. It
  has buttons for older kept backups, backups of neighbourhoods that are gone,
  things you deleted in Studio and copies of made items you undid. Everything
  cleared goes to the Recycle Bin. Once a week, with the game closed, the tracker
  clears the last two by itself once they've been there 30 days, and photos and
  portraits that neither its data nor any daily copy of it has used for as long.
  On a drive with no Recycle Bin (a network or removable one) nothing goes by
  itself, and the buttons say first that they delete for good.

  Each neighbourhood has its own backup folder. Before 7.15, two neighbourhood
  folders whose names differed only in letters other than plain A to Z, digits,
  `_` and `-` (such as `Ä001` and `Ö001`) shared one, and clearing out older
  backups of one could remove the other's. Since 7.15 such a name gets a short
  code added to its backup folder's name, and an old folder moves to it the next
  time the tracker starts (on the second backup drive too). A folder more than
  one neighbourhood already shared stays where it is with a note inside: both
  neighbourhoods still list its backups, and it's never cleared out.

  The backup settings (automatic backups, how many to keep, a second copy on
  another drive or OneDrive) are on the Automatic backups tab.

  A neighbourhood with no backup yet gets one straight away, once the game is
  closed. A new copy backs up every neighbourhood this way, the one you played
  last first, and says how many there are and how much space they take.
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
  open on the PC. To open it, point the phone's camera at the QR code in
  Settings, or type the address shown under it. The QR code is made by the
  tracker itself, so the private address never goes to any website. It only
  shows things (nothing can be changed from the phone, and notes stay on the PC),
  only answers devices on your own home network, never the internet, and only
  with the secret key in its address (**Make a new address** stops the old one).
  It knows your home network by the ID Windows gives it, so on any other network
  (a café, a hotel) it waits, and it comes back by itself at home. A network
  Windows calls private is taken as home when you turn the phone view on; for one
  it calls public, as many homes' are, it asks you first. **Use this network
  instead** changes it. The first time, Windows may ask whether to let Python
  through its firewall: choose the kind Settings names. After 20 wrong addresses from one device, the
  phone view stops answering it for an hour (the icons a phone asks for by
  itself don't count).

- **Export ▾** (above the table) downloads the neighbourhood as an Excel spreadsheet, in the
  classic tracking-spreadsheet layout (or the PleasantSims rotation layout, from
  Rotation).
- **Import…** (next to Export) reads a tracking spreadsheet you kept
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
window, and **Sim maker** (Photo Sims before this release) lists every Sim you've made with
their face, each with Change and Pose in Scene, and Put in the game (or Undo), Share,
Find a partner and See their children (teens and older) under ⋯, and has **New Sim…**, **From a photo…** and
**Copy a Sim…**. The **Lot maker** (in
Studio's side bar) builds lots for the game's lot bin. Its tools for bringing in a
plan, photo or scan, and a family and a Sims2Pack, are folded until you open them; a
floor plan picture and its scale are kept with the lot (in this browser) and come back
with Carry on.
On the plan, **Select** picks up a wall, door, window, thing or roof to drag, turn (R)
or take away (Delete); dragging a room's wall moves that side of the room, and a click
with **Erase** takes just the one thing under it. **Plan**, **3D** and **Both** choose what you see, and **Roof over the
whole house** roofs every closed room at once. The plan shows what a drag will make
and its size, and why before you let go if it won't be allowed; the mouse wheel zooms
and the middle button (or Space) moves the view. Walls and floors can be chosen from a
picker with pictures, in the game's own groups. The keyboard works too: number keys
for tools, Page Up and Page Down for storeys, arrows and Enter to draw.
**Make for the game** is grouped into A Sim's looks, Clothes, Homes, and Sims and
sound; each kind says if it still needs a check in the game. With a Sim or household chosen, their own hair and
clothes are listed first. A
new look can go straight onto a photo Sim with **Use on a photo Sim**. Its Start
from list has one card for each item, with its ages inside it (hair and clothes
cards show the item's picture), and **Age** and **Kind** beside Find. Furniture
is listed as Buy and Build mode has it, with names, prices, groups and pictures. An item
opens in its own colour; **Each part on its own** gives a top, bottom and shoes a colour each; each colour has a box for its colour code, the last
eight colours used, **Back to the game's colour** and **Hold to compare**.
Names and descriptions keep their accents in the game ("Nan's café"); letters it can't show, such as Greek or Chinese, are left
out, and the window says so.
**Hair from a photo** makes a new hairstyle from the hair in your photo, in its own colour, for adults, elders, teens,
children and toddlers. The first time it needs a download of about 4 GB from the tracker's GitHub, on its button; the photo
never leaves your PC. A hair takes about a minute with a graphics card that has 8 GB of memory or more, and about twenty
minutes without one. It goes in the game with Undo, and photo Sims can wear it.
**You've made** shows a picture of each thing, with **Change it again…** and Undo. If you changed one and took both out,
Undo offers either back.
**Check only** and **Put in the game** are at the top; pattern, your own picture
and painting by hand are under **More**, where **Place it by hand** lets you drag
a picture into place and size it with the mouse wheel (or press **Fit** or
**Fill**). Every Studio slider shows its number; double-click one to put it back.
Scene poses Sims, babies and pets with the game's own furniture, lots and
animations, and makes music videos from a video you choose.
**New Sim…** in Sim maker makes a Sim from nothing: their sex and age, then the plain face, one of the game's 26 faces, **Random face** or
**Random Sim**, and everything else the window has for a Sim from a photo. **Copy a Sim…** (or **Copy this Sim** under ⋯ on a Sim's page) starts
from anyone in your game from child to elder: their face, skin, eyes, hair, make-up, glasses, jewellery and all their clothes, with what couldn't be copied
listed. The Sim you copy is never changed. About one Sim in five, such as the Goths, has a face no sliders make; the copy keeps its shape,
and the sliders change it from there. **Clothes for** (on Hair and clothes) chooses an outfit for every day, formal wear, pyjamas, underwear,
swimwear, athletic wear and outerwear. **Wider sliders**, off to start with, lets each face slider go as far as it still looks right, up to
twice as far, here and in Scene's Face; 100 is about two thirds of the way along the same slider in Create-a-Sim. **From a photo…** makes a
Sim from a photo.
In Scene, what's selected has an outline: drag it, nudge it with the arrow keys,
turn it with **R**, raise it with Page Up, copy furniture with Ctrl+D, or
right-click for a menu of the same, with **Do**, **Sit down on**, **Hold**, **Look at**, **Change outfit** and **With another Sim**
for a Sim. **Do** lists what they can do with things: read the newspaper, eat a meal, paint, play the piano, the drums or the guitar,
run on a treadmill and more. Studio uses what's in the scene or on the lot, adds what's missing and plays the game's own animation;
**Hold this moment** keeps it as a pose. Dropped on a seat, they sit down. What they hold is held the game's own way, and poses can be chosen by picture.
Ctrl+click adds to the selection and Ctrl+drag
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
Once the photo is read, Studio looks for the closest hairstyle by itself and puts it on, and the closest clothes too (a top with the bottom that suits it best, or a full outfit) when the
photo shows them from the shoulders to the hips (up to half a minute the first time). Anything you choose meanwhile is kept.
Tick **Match the shape, whatever its colour** to have the clothes chosen by their shape alone (it needs the picture-matching model),
then press **In the photo's colours…** to see the top, bottom and shoes each in the photo's colour on your Sim. Change or untick
any, then **Put in the game…** makes them, with Undo, and your Sim wears them. Patterns and prints aren't copied.
**Choose a top, bottom or outfit…** lists every top, bottom and full outfit you have, so a top and a
bottom can be chosen apart; **Worn for** changes from everyday clothes to formal wear, pyjamas, swimwear or outerwear, which
in the game they put on for that (with outerwear the game may give them other hair). The game's own bottoms are all for every
day, so a top from Downloads for anything else needs a bottom from there too; the window says when clothes won't go into the
game. **Try on…** lists the same clothes all together, and hairstyles, for any Sim in Scene. In the game a photo Sim wears the
bottom you chose too.
The photo window shows their Sim in 3D: drag to turn them all the way round, or
switch to the whole body. **Add photos from other angles** takes up to five more
photos of the same person (turned to the side, at an angle, or from the back), each
marked with its angle. Photos taken on other days, in other light or with another
expression are fine: each is read with its own expression, and the face is fitted
to every photo that shows it. Hair and clothes can be taken from any of them.
Studio sets Sex from the face when it's clear (change it if it's wrong), and an
photo that is blurred, dim, lit from one side, small, tilted or smiling says so, as it
helps less. If an extra photo's angle was read wrongly, choose the right one on its card.
Closing with something unsaved offers **Save and close**. Hair made with **Hair in the photo's colour**, or an eye
colour made with **Eyes in the photo's colour**, is worn by their Sim as soon as
it's made (eye colours are genes, so their children can inherit it). A hair colour you made goes into the game with them. It
isn't a gene, so children they have get one of the game's own hair colours. As an elder they keep the style, in grey,
if the game has a grey one (for a colour made before 8.79, Undo it and make it again). A new shape of hair goes in with them too, and so does
hair from Downloads, in a colour of its own as well (an elder's is always grey). Their glasses and
jewellery go in with them, the jewellery with everyday clothes and any other kind you chose for them, no others. Some glasses don't go with every outfit, as in the
game. Anything not made for their age is left off, as is blush under face details, and the window says so. Brows start
as Combed, and can be changed under Brows; **Brows in the photo's colour** makes
their brows in the photo's own brow colour, and **Lipstick**, **Eyeshadow**, **Eyeliner**, **Blush** and **Facial hair in the photo's colour** do the same for
those, once your Sim wears some. When a man's photo shows **facial hair**, it's painted on your Sim as in the photo: a moustache, the sides of the mouth, under the lip, chin,
jaw and cheeks each on or off, how thick, and in its colour. Change any of it under Colours, or pick one of the game's own. A beard that ends well
below the chin gets a **Solid beard** instead: the game's own full one, in the photo's outline, which you can drag into place on the photo or change with sliders. Where only its outline can be made out, as with some white beards,
a button offers one. Ticking **Glasses and jewellery** when the photo shows glasses picks the game's pair nearest theirs (rimless, thick, thin or
round; sunglasses by their shape), and **Glasses in the photo's colour** makes that pair in the frame's own colour. **Shape the glasses to the photo** gives that pair
the photo's lenses: their outline is found and drawn on the photo close up, to drag into place or change with sliders. It's best from a photo that faces the camera. Earrings seen in the photo
are picked too: studs and hoops, in gold, silver or the nearest stone. For hanging ones the window offers the game's nearest (there are none for men). They're only
looked for once Studio has its picture-matching model. A **Necklace** menu has the ones Create-a-Sim lists: chains, chokers, beads and pendants. Pick one yourself:
it isn't read from the photo, and a high collar covers it, as in the game. Under **Extras**, a mole, freckles, a
scar or a birthmark can be added by choosing it and clicking it in the photo (or with
**Place on their face**, on the 3D face), **Shadow under the eyes** darkens the skin under each eye, and
**Age lines** draws the game's own age lines (light, medium or strong) on adults
and elders, at half the game's strength.
Colours come from the best-lit of the photos. Skin tone and hair colour are judged
from the whole face, so shine on dark skin or a dim room misleads them less. When the
skin itself looks much lighter than that (about 1 photo in 28), you're shown the Sim in both and can
click the closer. They're still wrong for some people: change them under **Colours** if so. The **Colours** tab shows the
photo's cheek, hair and eye beside the colours chosen for them, and says when
none of the game's four hair colours is close. **Click something white or
grey** in the photo (a wall, paper or a grey card) to even the light for the
hair and eyes.

**Videos** puts your own video together, as a video editing program does. In
Scene, **Save picture or video** then **Add to my video** turns the timeline, what's
playing (a dance, a move, an interaction) or a still picture into a clip. In
Videos, **Add…** brings in saved scenes, music videos, your own MP4 and MOV
videos (phone videos either way up; up to 400 MB and 10 minutes each), pictures,
titles, the game's music and your own songs and sound files (**Music and sound**, **Your own**, **Add a sound
file…**; about 3 MB at most). **From the Timeline** turns a Sim's
or household's events (or a legacy's heirs) into title cards. Drag clips to put them in order, drag their ends
to trim them, and pick how each one joins the last (a cross-fade by default, or a
cut, a fade through black or white, or a slide). Pictures can drift or zoom
slowly, titles go over the picture, and the music fades in and out. Ends snap to
the red line and to other clips (Alt places freely), titles stay with the clip
under them as clips are trimmed or moved, Shift+click selects several, **[** and
**]** trim to the red line, Ctrl and the mouse wheel zoom (**Whole video** fits it
all), and **Split** names the clip it will cut. **Make the video** makes one MP4 in
the page and saves it straight away; a long one can be stopped and carried on
later. Copying a video file in can be stopped too. A video you delete is kept until you press **Clear them…**
under **Open a video**. In Scene, **Videos…** under the scene's name opens the editor. Videos opens straight into the editor (Scene loads quietly behind it, as it
draws the Scene clips), and the top bar says when the video is kept. **Make a
music video…** (in Videos' File menu, or Add's Music videos) opens Scene's music video maker,
which says up front who dances, where, and how the camera follows the song; a
music video keeps the scene it was made in, so Carry on can open it again. Scene's
button for it is **Movement → Dance from a video…**, which says how each movement was copied; **Make it loop** trims a copied movement so its end meets its start (one that starts late comes forward to the start, and its music and lights with it), **Add it to a
video** puts a finished music video at the end of one of your videos, and Scene records clips (**Record a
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

**Sharing**: **Share** next to a photo Sim, a saved scene, a video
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
addresses only, MP4 or WebM, up to 200 MB; the download is stopped after 5 minutes).

## Your data

Your notes, heirs, rotation order, challenges and goals, ratings, history and pictures
live in the `data` folder next to **Sims 2 Tracker.exe**, along with neighbourhood
backups and versions, mods you've set aside (until you confirm everything
works), the Mod archive and saved mod lists, so copying that folder copies
everything. Sims who move away or are deleted from the game stay in the tracker.

Since 6.98, Album photos and Sims' portraits are picture files in the `pictures`
folder inside the data folder, each named by a checksum of its contents (so one
picture used by several versions of a neighbourhood is stored once). The database
keeps only their names. A tracker updated from an older version moves them out
of the database by itself, a few at a time, writing and checking each file before
emptying its copy in the database. Picture files nothing has used for 30 days go to the Recycle Bin.

The tracker also makes a copy of its own data every day in `data\backups`,
keeping the last 3 days and one in each calendar week for the month before (at most 7 copies,
in case something is only noticed weeks later; before 7.56 only the newest few were really kept); **Settings → Your data** can keep
the last 3, 7 or 14 days instead.

Since 7.92 Studio's own work (scenes, photo Sims, video projects, poses and the
record of made items, in `data\studio` (each game folder's own record) and `data\made`) is in that daily copy
too, as `studio-<date>.s2tshare` beside it, without video files (they're often
large; at most 300 MB of these copies are kept). **Versions & backups → Storage →
Export all my Studio work** saves everything, videos included unless you untick
them, as one file you can open on another PC with **Open a shared file…**.

### What goes over the internet

Your notes, saves, photos and neighbourhoods never leave this PC, and nothing counts or follows
what you do. The phone view, if you turn it on, answers only your own devices at home. By
itself the tracker fetches one thing:

- **The update check** on this GitHub page (and TS2 Extender's latest version, when its note or
  tool is open). GitHub sees the tracker's version. Turn the check off in Settings → Updates.

Everything else happens only when you press the button for it:

- **Update now:** the new version, from this project's GitHub releases.
- **TS2 Extender:** the mod, from its author's own GitHub releases.
- **Custom content pages** (link a file, check for updates, show pictures, update): the pages on Mod
  The Sims, asked for as "Sims 2 Tracker". The links you make stay in your data folder.
- **Find online** in Studio: Mod The Sims' listings and pictures, and on **Look in other places too**
  LeeFish, the Internet Archive and Around the Sims 2, at the pace each site asks for. Your photo
  is compared with the pictures on this PC.
- **Two picture models too big for the download** (for Find online, and for making furniture shapes
  from a photo): once each, from this project's GitHub releases.
- **Hair from a photo:** its hair maker (about 4 GB), once, from this project's GitHub releases.
- **From a real building** in the Lot maker: the address or postcode you type goes to OpenStreetMap's
  search (Nominatim), and the position to its map service (Overpass), which send back the
  buildings nearby. A map file you saved is read without the internet.
- **A video from a link you paste:** the address you gave, fetched from the site it points to.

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
  The Timeline marks those changes, and the Save check has a switch for leaving such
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

- **Phone view isn't encrypted:** it answers only on the home network you chose, but its page is plain
  HTTP, so someone already on that network who can watch its traffic could read it.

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
  doors, windows, things and storeys upstairs go in the lot bin. Rooms go on ground that isn't too steep, at least 2 tiles from the lot's
  sides and back and a tile back from the street, as near as the game's own lots build walls. Gentle slopes are
  levelled under what you build, as Build mode levels them. Up to three storeys can go above
  the ground floor, and its walls show dashed while you place things below it (a big house of four storeys has its walls drawn less finely in the neighbourhood view; its storeys need about the same walls and its roofs no upright sides or ends, and any other house with more walls than have been tried in the game is refused), each over the one below, reached by the game's own straight,
  spiral or sweeping stairs, or ones built step by step (under Things). A house can stand on a foundation 75 cm high, with a porch and porch steps; steps are two
  tiles wide, and a porch facing the street needs two clear tiles in front for them. A made house
  costs a family what its land, walls, floors and things are worth. A made house shows in the neighbourhood view with its walls, roof,
  doors and windows (one without a roof has a flat top); the things on the lot show there once you've built on it in the
  game. One you placed before 8.44 shows as bare ground until you build something on it. Room sizes printed on a floor plan are read with Windows' own text reading, which needs the English
  language pack (installed with English Windows); without it, Find the scale asks for two clicks and a length.
  Floor plans, room scans and real buildings go in at a room size, 1.5 tiles a metre unless you pick another,
  because the game's own rooms are bigger than real ones. Room checks are warnings from the game's own houses.
  Trace walls puts each wall of a floor plan on the nearest tile edge, so a room can come out a tile bigger or
  smaller than drawn; fix it with Wall and Erase.
  Roofs come as gables (either way), hipped, or sheds (with straight or sloping ends), all in one
  covering, as the game keeps them; Gray Slate unless you pick another. Show in 3D draws the lot in
  your game's own walls, floors and roof; it needs the game's 3D files read first,
  which takes a few minutes the first time. Its roofs are drawn by the tracker to the
  game's own measures (eaves, slope and ridge height), in Use in a scene too. In
  the game they show and hide as its own roofs do: from the floor above with walls
  up, or with the Roof tool, and not on the ground floor. The walk check
  counts the Lot maker's own doors and stairs.
  Doors, windows and things come from your game's own ready-made lots, and only
  from lots no newer than the lot being made. Doors, windows and things that take
  more than one tile (beds, sofas, bathtubs) are copied whole, every part. A bath
  needs a wall across one of its ends, as the game places them; Lot check says so
  if one hasn't.
  The build cost uses build mode's full prices for walls, wallpaper and floors;
  it may differ a little from the game's own total. Moving a family in was tried
  once in the game and cost what the Lot maker said. Save as a Sims2Pack takes what the lot bin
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
  openstreetmap.org works without it. Its answers are kept for two weeks; if it isn't answering
  after that, the last one is used, with its date. Windows and doors from a photo of the
  front go only on the side facing the street, one game window a tile of the
  box you drag and one door a box, and doors only on the ground floor; a photo
  taken from far to one side is made flat less well.
  From a photo of a room finds walls and floors by each one's average colour,
  so a patterned or picture wallpaper can come up for a plain colour; it needs
  the game's 3D files read first. From a room scan reads Apple RoomPlan scans
  saved as JSON (other phones' scans aren't read), up to three storeys over the
  lowest; it was tried with 13 real scans, not yet with one of yours. Its walls are rounded to
  whole tiles at the room size chosen; a room left open by a doorway with no door gets no floor until
  you close it.

- **Furniture from sizes in Make for the game:** tables, desks, chairs, sofas,
  bookcases, wardrobes and chests of drawers, each a copy of one of the game's, so its seat and top stay at the
  heights Sims use. Finishes are the game's own floor textures or a part of your
  own photo. Sizes read off a photo are only as good as the marks: an edge seen at
  an angle reads short, so check them. Sims have sat on a made sofa, used a made
  bookcase and eaten at a made table. The small dining
  table can't go on a Lot maker lot, as none of the game's own lots has one.
  Sims have changed clothes at a made wardrobe and a made chest of drawers, a child
  at the drawers too. The wardrobe's two doors are always 1.3 m
  across together and the drawer that opens keeps its height, where the game puts
  a Sim's hand; a wider wardrobe gets wider sides. Neither has clothes inside.
  Sims have slept in made single beds and made double beds, alone and two at once;
  one damaged by fire hasn't been watched yet. Only the frame is yours to set. The
  mattress, its size and the bedding stay the game's. Shelves and counters aren't there.
- **Tables and decor made before 8.47** can be placed but not clicked, moved or sold
  in the game. They're marked under You've made: undo each and make it again.
- **Decor from a photo in Make for the game** is a copy of the game's Vase
  Collection, shaped from your photo and wearing it. Round things work best
  without the photo-to-3D model: the outline is spun round, so a handle or spout
  becomes a ring. The photo-to-3D model (514 MB, got once from the decor panel)
  needs a graphics card that Edge can use (WebGPU), and the back of
  the shape is its guess. The back of the picture is the front mirrored.

- **Hair from a photo in Make for the game** guesses the back of the hair, which
  a photo from the front can't show, and hair cut off by the photo's edge is
  carried on by guesswork. Fine partings and beads aren't made, and a big fringe
  comes out simpler.
  Its download (4 GB, got once on its button) has been
  tried on one kind of graphics card; without a card that can do it, a hair takes
  about twenty minutes. Hair made this way has been seen on Sims who swim and
  sleep; a hat takes its place, as the game's hats are hairstyles themselves.

- **Paintings in Make for the game:** a photo goes only in the game's flat
  paintings, posters and tapestries (28 of them). Masks, fish reliefs and other
  shaped pieces keep their own pictures, though Furniture colours can still
  recolour them. All but one come with expansion or stuff packs; the base game's
  is the Central Asian wall tapestry.

- **Skin tones in Make for the game:** made tones go in the game and are
  listed under Custom Skins. A photo Sim in a made tone goes in wearing it, and
  a child made from two of them in Create-a-Sim wears it too; a baby born in
  the game hasn't been tried yet. The same goes for a tone from your Downloads
  folder.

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

- **Skin tone from photos in coloured light:** New photo Sim reads the skin as
  the photo shows it, so a light face in warm indoor light can come out a tone
  too dark, and a dark face lit hard against black a tone too light. You're
  asked which of two is closer only when they're two or more tones apart and the
  skin looks the lighter; in a dim photo it usually isn't. With
  several photos the best-lit one is used, and the Colours tab shows the photo's
  cheek beside the tone chosen; choose the tone yourself if it looks wrong. A
  white or grey you click evens the hair and eyes, not the skin (it made skin
  tones worse when measured).

- **A made Sim's clothes in the game:** choose each kind in **Clothes for**. If the everyday outfit you pick is formal wear,
  pyjamas, swimwear or outerwear, the game picks their everyday clothes. With a coat it may
  give them other hair, such as a style with earmuffs, as it does for its own Sims. Both can
  be changed in Create-a-Sim.
- **Copied Sims:** alien, vampire, witch and other special skins and eyes become the nearest ordinary ones, and a Sim with a beard and stubble
  together keeps the beard. Their name comes with them, but not their personality, aspiration or memories, as the game's Sim Bin has no place
  for those. If the game kept only a Sim's grown-up face, the copy has the same face at every age. In Create-a-Sim the copy's sliders
  work as usual, but picking one of its ready-made faces there replaces a shape that was kept.
- **Sims made from a photo and put in the game before this release** look much stronger-featured from across the room than close to. Put them in again to mend it.
- **Custom colours on photo Sims put in the game:** custom eye colours, make-up,
  eyebrows, facial hair, hair and skin tones go in as chosen. Eyebrows, facial hair and
  some blush are made for one hair colour or skin tone, and the game takes them off a
  Sim who has another, so those are left off and Studio says so. Eyebrows and facial
  hair you make in Make for the game come in every hair colour, grey for elders, so
  they stay on; ones you made before that come in one, until you make them again. If you take an item's
  file out of Downloads, the Sim goes back to the game's own colours.

- **Facial hair as in the photo:** it's painted flat on the face, as the game's stubble is, so a long or thick one needs **Solid beard**, which comes in
  the game's four hair colours and grey for elders.
  Pale beards, light stubble and a beard in warm or dim light are sometimes missed. Studio says when it saw none; pick As in the photo under Facial hair if they have some. It goes into the game the same way, except with a
  hair colour of your own, when they have the nearest of the game's. A solid beard goes in painted, as the game can't keep its shape (the window says so).
- **Custom glasses and jewellery on photo Sims:** the game's own are offered, and new
  colours of them you made in Make for the game; others from Downloads aren't yet. If you take
  the file of a colour you made out of Downloads, the glasses turn plain white in the game. The game's thin frames, and
  its thin rims for men and teens, can't be made in another colour. Glasses shaped
  to a photo go into the game with the game's own shape, as it can't keep the photo's yet.

- **The Live link's folder** (Documents\EA Games\<game>\TS2Tracker) is trusted for
  history: a program that writes made-up lines there could add made-up reloads, Sim
  Shrink visits or aspiration changes. Anything able to do that could also change the
  tracker's own data, so it's no extra risk, but it's worth knowing.

- **Very short visits:** a lot saved with nothing about its household's
  Sims changed isn't counted as played, because quitting without saving rewrites the
  lot as it was. A visit so short that nothing changed at all (no age countdown, skill,
  relationship, memory or money) isn't counted either. Since 7.56 the household's
  relationships are compared too, so a short visit where they only talked counts;
  only when the Live link saw that household played (without it, a lot the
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
- **Gameplay mods by name:** the Downloads check names Apartments and
  Shopping on the Same Lot, Visible Hood FX (its program file and its shaders),
  Story Progression (known from its January 2023 version) and Visit Other Sims
  (known from a copy someone else uploaded, as its own site has gone). A much
  older or newer version may not be recognised. Story Progression's small extras,
  such as the one that hides the new baby message, show as ordinary files. Fix
  Subhood Selection only changes the game's menus, which the check doesn't look at.
- **Recommended fixes, known exactly:** each fix is known by the exact files its
  author's page gave on 12 December 2026. A copy re-saved by another tool, an
  older or newer version, or a merged file isn't recognised: a program file with
  the right name shows as "another version", and a package as an ordinary file.
  Body Shop Installer is known by its folder (`EP9\CSBin`), read from its own
  install script; it hasn't been tested with a copy that has it installed.
- **Object Limit Fix on the Legacy Collection:** the Mod The Sims list points to
  TS2 Extender for this, but TS2 Extender's own notes never mention it, so the
  tracker doesn't say it's covered.
- **Relationship changes wait while a record can't be read:** while any Sim or household record in a
  neighbourhood can't be read (the save check lists it), the Timeline logs no relationship starting or ending there, so
  a record lost for good stops those lines until the neighbourhood reads in full again. Nothing is lost: the next full
  reading logs what changed.
- **Videos the window can't read** (such as some newer phones' HEVC videos, or AVI and
  WMV files) are converted by Windows first, once you say yes. It takes about as long
  as the video, and Windows itself has to be able to play it. Each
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

- **Tracker's changes** starts the Live link's own record with this version: a Live link put in before it is
  listed from the date of its file, and one taken out before it isn't listed. Downloads change sets you closed
  with "Everything works" aren't listed, as they can no longer be undone.

- **Game stability** opens on its own, straight away, with the last crash at the top; **Check Downloads** goes on
  to the full Downloads check. It reads only what the game leaves behind. Graphics memory comes from the log the game rewrites
  each time it starts, so it shows the last start. Crashes come from the game's own crash reports
  (`Logs\Sims2Exception <date>.txt`) and, on the Legacy Collection, which writes no such reports, from its crash
  dumps. A crash dump doesn't say which neighbourhood or lot was open, only how long the game had been running;
  with the Live link in, the lot visit it saw going on when the game stopped fills that in (not one a later lot or
  game start ended, and not one begun over 12 hours before). When the neighbourhood is known, the explanation says
  what the Save check found there and offers the newest backup made before the crash, which opens in Versions &
  backups with Restore's usual confirm.
  In testing, the Legacy Collection's crash dumps showed the same place nine times, each time as a session
  ended, so the game may be crashing as it closes. That can't be told for sure from the dump, so the tracker
  doesn't say it. Object error logs are only written with cheats on. The tracker says what each one means and names a file
  in Downloads that changes the steps the game was running, as far as the last Downloads check read it. That's a pointer, not proof,
  and it can't tell which file a Lua script came from. Where several change the same step, it names the one the game reads last, as that's the one it uses. It says so when a file that changed the step, or the one the game was using for it, has left Downloads since,
  or when the log or the last check says too little to tell. Memory in use while playing is asked of Windows every
  30 seconds while the game runs (for the session's highest figure), and at most every 30 seconds while the
  Downloads check is open or Read again is pressed. "Arrived in the day before" uses each file's creation date on this PC: a file moved from
  another folder on the same drive keeps its old date, so it isn't listed. No guide confirms whether the
  Ultimate Collection has the 4 GB flag, so the tracker reads it from the program itself.

## If something isn't right

- **The page says the tracker has stopped:** open Sims 2 Tracker again.
- **"The previous version was put back":** an update didn't start properly, so
  the tracker went back to the version before. Nothing is lost; you can try the
  update again later.
- **An update works, but something in it isn't right for you:** **Settings →
  Updates → Go back to version …** opens the version you had before. Your notes
  and history stay, and you can change back in the same place. It's there when the
  tracker still has that version and it can read your data as it's kept now.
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
- **Reporting a problem:** the same window links to the project's issues page:
  paste the copied details into a new issue there (it needs a GitHub account).
  **Report this crash** in Game stability makes the same kind of report for a
  recent crash, with its explanation. The tracker can also send a report itself
  (**Report a problem**), but only once its small report service is set up; it
  isn't yet, so that button stays hidden.

## Technical details

How the save files are read, how it's built and what was checked in the game:
[docs/TECHNICAL.md](docs/TECHNICAL.md).

The tracker's code is written with an AI assistant, Claude Code, under the direction of its owner, who plays
the game, chooses what's built and tests it. To help or to report a security problem, see
[CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## Licence

Free to use and change under the [MIT Licence](LICENSE). The icons are from
Microsoft's [Fluent System Icons](https://github.com/microsoft/fluentui-system-icons)
(MIT Licence, © Microsoft Corporation). Everything else from other people (Python, Studio's
libraries and models, OpenStreetMap data and more) is listed with its licence in the app, under
Help → *Whose work does the tracker use?* (`CREDITS` in `page/help.js`), and each vendored
library's licence file sits beside it in `studio/vendor`. The Sims is a trademark of Electronic Arts; this is a fan-made tool and isn't made or endorsed by EA.
