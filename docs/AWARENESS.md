# Everything tied together: what's there, what players do, and what each part knows

End-of-work plan, phase 5, steps 1-5 (13 Dec 2026). This is the groundwork for the layout step, which is designed
once for the finished app (the Lot maker of Phase 6 and a simple start for new players included); Phase 7 reruns this
map at the end. It lists every control, the common jobs as journeys with clicks counted, and a map of what each part
of the app knows that another could use. Links players wouldn't see are built; links they would see are proposals for
the layout step, to be agreed with the owner first (part 3c). Parts 4 and 5 describe the change notice and the shared
Downloads reading.

**Phase 7 (16 Dec 2026)** ran the map again with everything added since: Phase 4b (photo likeness, Find online, custom
skins and hairstyles), Phase 4c (the one gate, the memory gauge, check before play, Report a problem), Phase 5's own
additions (Today's health card, sharing) and Phase 6 (the Lot maker and its extras). Eight parts were added and the
Lot maker's placeholder row and column filled in; the codes under the table (E32-E45, V1-V2, N8-N16) say what was
found and what was built.

**Phase 7, last run (20 Dec 2026)** looked again at what came in from 8.10 to 8.26. Nothing new needs a link that
isn't there:

- The Lot maker's lot sizes, roofs, doors, windows, things, made tables, decor from a photo, levelled ground, slopes,
  upstairs, Find the scale (the floor plan's room sizes) and Put in with the family are all inside the Lot maker.
  N8 to N10 still hold. The switches N10 names are now on, and the one gate (E33) and Lot check cover the lots once
  they're in the game.
- The new save readings (pension, best friends for life, vacation days, witch titles, pets' habits and traits,
  benefits) show on each Sim's page with the rest of what's read. The cause of death also reaches Challenges (the
  Platinum Graves rules) through `graves.py`, and a rotation spreadsheet's Graveyard tab turns into notes.
- Live link 21 to 23 (a business's takings, pets' commands) only add to Live, which already links to the Sim and the
  lot.
- The player's guide in Help, the credits page and the saved Sims' own group change no part's knowledge.

How often a player needs each control is judged from the journeys in part 2. The app keeps no usage data and none is
added. **O** = most play sessions, **S** = now and then (a new save, a problem, a project), **R** = rarely (setting
up, once per game copy, or a one-off).

Click counts start from the first screen (the table of Sims with the side bar). Opening a side-bar item is 1 click;
every side-bar item also has a key, and Find anything (Ctrl+K) reaches any tool, tab or setting in one step plus
typing.

## 1. What's there now

### 1a. The tracker

**Always on screen (0 clicks).** Search (O), Find anything (S), "New save · show" (O), the Playing jump (O), Update
ready (R), Settings (R), Help (S). The neighbourhood switcher at the top of the side bar (O) has a filter, a row per
neighbourhood (switch; a backup-only one opens Versions), a right-click menu (back up, new version, fresh Maxis start,
backups by date, other versions) (S), areas and their maps (S), game folders, "Add a game folder…" and "Manage game
folders" (R), and the fold button (R).

**Side bar** (1 click each; key in brackets). Playing: Main screen, Today (Y), Live (L), Rotation (R), Timeline (N),
Challenges (E); Birthdays (D) is a tab of Rotation. Family & love: Family tree (T), Relationships (O), Find a partner
(P). Studio: Faces (F), Babies (B), and with Studio on, Scene (D), Videos, Make for the game. Neighbourhood: Map (M),
Album (A), Stats (S), Guides (G); Lots and Iconic (I) are tabs. Look after: Save check (H), Downloads check (C), Game
stability, Changes to your game, Versions & backups (V), Copy details for help.

**Notices above the table** (0 clicks when shown): the update banner (Update now, What's new, Later) (R), rolled-back
notice (R), Live link offer (R), low space (R), pacifier tip (R), the mods note (copy fix files, What it fixes, Open in
Live, How to do it, Not now) (R), the after-play mods question (S), off-screen births note (S), "N more notices" (S),
"Playing now" and "Open the Save check" in the status line (O), the phone hint (R).

| Panel (how reached) | Controls, with how often they're needed |
|---|---|
| Main table (0) | Views menu: six ready views, own views, Save this view (S). Show menu: Family Bin, townies, the dead, those who left, hide 👎 townies, where they are, faces, back to the usual view (S). Columns menu: base columns, Reward points, skills, personality, interests, hobbies, badges and turn-ons, hidden skills, school/work/love, suggested set, usual order (R). Import… with Notes, Household order, Round and Undo notes (R). Export: spreadsheet, rotation spreadsheet (R). Column headers sort and have a menu; drag to move (S). Household rows: position (opens Rotation), name, challenge badge, ＋ Challenge or goal, rotation tags, notes, Playing now (O). Sim rows: name, right-click menu (open, rate, heir, note, household), 💖/👎, notes, changed dot (O). Matches in other neighbourhoods (S). Welcome screen: add a folder, search again, tour (R). |
| Sim's page (1, from any name) | 💖/👎, Mark as heir, Find a partner, See in 3D (S); household link (O); ⋯ Similar faces with bulk rating, Family tree, Missing custom content (R). Tabs Overview, Relationships, Notes, History (O). Goals: ready-made goals, the goal form, change/remove with Undo (S). Live: Everyone on the lot (S). Notes: write, add photos, edit, delete with Undo (S). History: Everything / Story view, Save as a picture (S), Add history from old saves you kept (R). With Studio on: Pose in Scene, the Studio pictures strip (open, open the scene, remove with Undo) (S). |
| Household page (1) | Rotation menu (skip, move to end, leave out, add back, turn length) (S), Family tree, Challenge, Plan next turn, Show on map (S). Tabs Members, Album, Notes, History (O). Members: folds Plan for their next turn (Save as a picture), Last turn, While you were away (O); babies line (S). With Studio on: Pose in Scene (S). |
| Today (1) | Back up now / Try again (S), crash card (Open game stability, Not now) (S), Playing now (Open Live, How to set it up) (O), Up next (Open household, Rotation) (O), birthday links (O), Worth a look (S), goals close to done (S), last session (O, no controls). |
| Live (1) | Show the neighbourhood, Sim links (O). Live link setup or update (R). TS2 Extender card: finish an undo, check for the latest, install/update/reinstall/switch/put right with its dialog, What it fixes, Turn off, Undo the install, fix links, open the downloaded files (R). |
| Rotation (1; tabs 2) | Passed-over card (S), drag and ▲▼ to reorder (S), row menu (S), Add back (S), links (O). Tabs: This round (O), Birthdays (O), Keeping in step (Add old saves you kept) (R), Play log (S), Settings (turn length, away mode, automatic order, new round, round number and how to find it, spreadsheet) (R). |
| Timeline (1) | Kind chips (S), household filter (S), ⋯ Add history from old saves (R), links and pictures (O), And N more, Show more (S), before-the-tracker folds (R). |
| Challenges (1; tabs 2) | Challenge rows, start a challenge (preset, founder) (S), official rules link (R), finish/delete (R), Score: −/+, done, awards, confirm (O while in a challenge), mini-challenges (S), Edit items (R). Legacy family tab: keep, tree, change founder, heir, start a challenge (S). |
| Family tree (1, full view) | Close family / Legacy (S), centre on a Sim (S), faces (S), previous Sim (S), Save as picture (S), close (O); cards: open, centre, menu (life stages, heir) (S), founder buttons (R). |
| Relationships (1) | Find a partner, jump chips, household filter, links, Their children, Find a partner per lonely Sim, empty sections (S). |
| Find a partner (1) | Picker search and rows (S); list: details, choose someone else, show/from/sort filters, turn-on matches only, ?, Details folds, links (S). |
| Babies (1) | Two parent lists, couple chips (O when planning), jump chips, links, alien carrier, First-Born controls (S/R), folds, Roll one within the range (S). 3D: Show their children in 3D, Try again (S); sex, hairstyle, Another child, expression, Bigger view, Save picture (S); More: outfit, other outfits, head, twins, real sizes, Create-a-Sim view, face part from, auto for each couple (R). With Studio on: "My photo Sims" as parents, Pose in Scene (S). |
| Faces (1) | Sim, beside them, whole household, Their children (S), Try again (R), clothes, other outfits, expression, head (S), Save picture (S), More: Create-a-Sim view, Real sizes (R), drag to turn (S), double-click or Pose in Scene for head to toe (S). |
| Bigger 3D view (from Babies, 2-3) | Who chips and previous/next, head and shoulders / whole body, zoom, starting view, turn slowly, body pose, animation, play again, face animation, Save picture (S); Add to my video with what and where (Studio) (R). |
| Map (1, full view) | Area tabs, houses from above / lots, Save as picture, zoom, earlier/play/time slider/later, the side panel (lot, household, Go to now, Sim links) (S). Lots (tab): open the map, households, on the map (S). |
| Album (1) | Household filter, heading links, photos, viewer arrows and Save (S). |
| Stats (1, full view) | Jump chips, headline tiles, charts, record links, population table, Find a partner, close (S). |
| Guides (1; tabs 2) | Graveyard search and This legacy only (S), careers (S), Iconic (R). |
| Save check (1) | Back up now (S), Open the Downloads check (S), hide/show a finding (S), Why it crashed (S), Open in Live (S), off-screen births rule (R), Sims' missing custom content (S), about (R). |
| Downloads check (1, full view) | Game copy, close, Check again, Load order, Go to menu, ⋯ look inside every file / tour (S); Stop, Try again (S); filter tiles, Show everything, search (S); per file: What is it?, Load last, Update / Check for updates, Set aside, Show in File Explorer, Where's it from? (link, find on MTS, install a downloaded update, unlink, pictures), Keep only this one (S); bulk: set aside extra copies / all, Why that one wins, Pick winners, What exactly (S); change banner Undo / Everything works (S); backup question (R); Updates: check, update, update all (S); Mod archive: put back, delete (R); copies of the mod list: stop, put back what's missing, what's missing now, delete, copy now, list only (R); Sims' missing CC: check, check again (S); Game mods status → Open in Live (R). |
| Game stability (1, a section of the Downloads check) | Read again, The logs, What to do, Which files, Set aside these files, Open the Save check, Details from the report, Other crashes (S, after a crash). |
| Changes to your game (1) | Game copy, Everything works, Undo all, Undo per row, Open Versions & backups (S). |
| Versions & backups (1; tabs 2) | Neighbourhood rows, back up, new version (from now or a backup, with a name), fresh Maxis start, rename (S); stored versions: Switch to, back up, delete (type the name), history, backups, files (S); backups: Restore, Check, new version from it, delete, folder (S); Storage: open folders, clear older backups, clear gone neighbourhoods' backups (R), Export all my Studio work, Open a shared file (R, Studio); Settings: automatic backups, how many to keep, folder, stop copying (R). |
| Old copies dialog (2-3) | Tick backups and read them, choose a zip, choose a folder, take this history out (R). |
| Settings (1; pages 2) | Search. Look & comfort: colours, text size, rows, messages stay, single-key shortcuts, easier reading, colour-blind colours, open on Today, give the game the mouse back, reminders, shortcuts (R). Updates: update now/download, check, GitHub page, automatic updates (R). TS2 Extender & Live link: Open in Live (R). Game folders & packs: name, watch for new saves, open, hide, show again, add, search again, copies of the game (remove, game used for, add), packs (R). Your data: open data folder, Versions & backups, data copies (R). Phone view: on/off, QR, copy, new address (R). Close the tracker (R). |
| Help (1) | Tours, What's new, search, topic chips, Choose a tour, tour bubble controls (S). |
| Copy details for help (1) | Include recent log lines, Close, Copy (R). Error cards everywhere: Try again, Copy details (S). |
| Phone view (phone.html, from Settings → Phone view) | Neighbourhood list, tabs Households / Birthdays / Timeline, Show older (O for phone users). Read only; refreshes every 15 s. |

Shared dialogs everywhere: confirm boxes, the Undo message (deleted notes, removed goals and others), and the
picture viewer.

### 1b. Studio (with Studio on), and Faces and Babies

Studio's screens are built by `studio/web/*.js` into the tracker's page. Scene opens in its own window (or the same
page if pop-ups are blocked). Faces and Babies are in 1a.

| Screen (how reached, clicks) | Controls, with how often they're needed |
|---|---|
| Sharing (from Scene's Open a scene, the photo Sim window, Make for the game's "You've made", the video editor's Open a video, Versions → Storage) | Share box: include photos of real people, include your own photos, Save the file (S). Open a shared file, Add to my Studio (S). |
| Scene top bar (Scene, 1) | In the scene menu: select, hide, lock, Add… (O). Tools Select / Pose / Camera (O), Undo / Redo (O). View: front, side, top, close-up, Create-a-Sim, game portrait, fit everyone, starting view, follow (S). Copy from a video (S), Timeline (S), Save picture (O). File: save, save as new, open or start (O). More: put a song in the game, Make for the game, add from Mod The Sims, what the tracker put in the game, quality, keys and help (R). Close (O). Empty scene: Add…, Open a scene (O). |
| Add to the scene (2) | Neighbourhood, A household…, A Sim from a photo…, find, Sims by group, ghosts, pets, photo Sims, furniture, dining set, sectional sofa, Downloads furniture (O). Add a household: legacy line-up, couple with children, whole household (S). |
| Scene tab (nothing selected) | Setting: plain colour, picture, own picture, a lot's picture, a room, each lot, a lot choosing where and turn (O); backdrop, choose another, change the room (S); Light (7 kinds incl. As in the game), Weather, Shadows (S); Bring in the household being played (S); Frame, grid (S). The lot: where, turn, things on the lot, walls, stand on, show up to, add who lives here, put back (S). Music: choose, starts at, volume, hear it, remove (S). Captions and bubbles (S). Camera effects: look, bloom, vignette, grain, letterbox (S). Room box, lot box, lot picture box (S). |
| One Sim: Pose tab | Body pose, hands, holding and which hand, on furniture (O); joint sliders, reset joint, same on the other side, rings (S); turn (O); quick poses (O); saved poses: list, save, manage with Undo (S); handles, mirror, bend further, reset pose, copy side to side (S). |
| One Sim: Face tab | Expression (O), look at (S), face sliders and back to the expression (S). |
| One Sim: Clothes tab | Possible child: life stage, another child, keep and add another, through the ages (S). Photo Sim: change face and colours (S). Ghost colour (R). Life stage, outfit, Try on… (tops/bottoms/full outfits/hair, find, custom only, wear, their own), other outfits, their own, through the ages (S). |
| One Sim: Moves tab | Dances / other moves (S); dance as the game does: dance, skill, Dance, stop (S); find a move, stop, hold this moment, put it on the timeline (S); Sound: choose, starts at, lip sync, hear it, remove (S); Copied from a video: starts at, copy a move, Smooth and fix (a preview, which movement, 5 ticks and smoothing), Make it loop, remove (S). |
| Two or more Sims | Couple pose, interaction with play/stop/swap roles (S), add their possible child (S), arrange (rows, half circle, by height, family portrait, wedding, team photo, party, everyone looks at the camera), copy a pose to the others (S), per-Sim buttons, expression for everyone (S). |
| Furniture / lot things | Style, turn, who's on it (S); a lot thing: make it a scene piece, take it away (S). Remove from scene (O). |
| Save / open a scene (2) | Name, save, save as new; open (back to the last one), share, delete with Undo, open a shared file, new empty scene (O). |
| Keys and help (3) | Keys, More about this, About Studio (version, what's new, Studio's files), clear / clear unused (R). |
| Save picture (2) | Picture or video; size, height, format; keep it with the Sims (S); Save picture (O); story page (S); add to my video (S); what to record, Record the video (S). Story page box (S). |
| Timeline bar (2) | Play/stop, moment, loop, pose here, camera point here, record, length, breathing and blinking, remove pose/camera point (S). |
| Sound picker (from Music or Sound) | Their voice (voice, mood, length, lines), the game's sounds (sets, earlier/later/any), your own (add a file, record from the microphone) (S). |
| Copy from a video (2) | Choose a video or photo, a link and Get it (S), Choose the song's video (S), carry on / remove kept music videos (S). Copy a move: trim, set start/end, cuts, speed, find the people, pick who to follow, keep going in the background, capture helper, camera stays still; person → Sim, check them, swap from here, hands, face, Make the copy; preview: play, move along, as copied / with your choices, turn the view, whose fixes, smoothing and 5 ticks, hands, face, game's own way, when they turn, camera, lighting, starts at, with movement they already have, Back, Discard, Add to the scene; a photo: Use the pose (S). |
| Add to my video (from Save picture) | What to add, length, held for, add it to, Add to my video / put it back / as a new clip, stop (S). |
| Photo Sim window (3) | Steps; choose a photo, sex, age (O when making); other angles, keep the photos (S); 3D view controls (O); tabs Face (name, Sims-style face, how closely, find a closer likeness, slider groups), Colours (skin, eyes, hair, brows, facial hair, make-up), Hair and clothes (hairstyle, closest, look again, clothes, closest, body), Extras (glasses and jewellery, skin marks) (S); check for closer matches (S); Save and add to the scene (O), Share (S), remove with Undo (R). In the game: age, Put in the game, Put them in, Undo, hair/clothes in the photo's colour (S). |
| Put a song in the game (2) | Choose a song, station, Put in the game, Undo per song (S). |
| What the tracker put in the game (3, or Make for the game's home) | Lists of Sims, songs, colours; Undo each (S). |
| Add from Mod The Sims (3) | Page address, read the page, pick downloads, get it ready, Install / Cancel (S). |
| Make for the game (1) | All kinds, Undo/Redo, Check, Put in the game…, Close (O); kind cards (5 ready, 2 that open Scene, 3 later) (O); You've made: Undo, Share (S); From shared files: put in the game, remove, open a shared file (S); Start from: the game, Downloads, a Sim in Scene, a photo, find (O); editor: part, start from, keep the game's colours, style, colours, how much, colour from a photo, pattern, own picture, paint by hand (O); 3D view (O); name, smaller file, Check it now (S). |
| Music video maker (3) | Choose the song's video, carry on, cast (click dancers, played by, remove), find them in every shot, asked moments, options (hands, faces, Sims 2 style, feet, camera, size, joins), change the cast, Make the video, stop, draw again, save to Downloads (S). |
| Video editor (Videos, 1) | Scene, rename, Undo/Redo, Add…, Make the video (O); File: new, open (open, share, open a shared file), delete with Undo (S); help tour (R); close (O); play, pause, home, full screen (O); split, duplicate, remove, zoom, drag (O); joins and how long (S); video settings (S); clip, title and sound settings (O); Change it in Scene (S). Add box tabs: saved scenes, music videos, video files, pictures, a title, music and sound (O). Make box: size, name, make, stop, make it again, save to Downloads (O). |

### 1c. The same thing done two ways in the code

(From a read-only survey of the code on main, 13 Dec 2026. Each line: what, the ways, and whether merging is safe.
Steps 4-5 merged the Downloads readings; the rest are for step 7, "the duplicates merged".)

| # | What | The ways it's done | Merge |
|---|---|---|---|
| D1 | **Walking Downloads** | ccscan, modchanges, stability, the 3D index, Studio's clash check, the parts check (cc), the dependency check (ccdeps) and Studio's saved-Sim check each walked and stat'ed the folder themselves, in four different orders | **Merged now** (ccfolder.py, part 5): one walk and one set of dates; each keeps its own order |
| D2 | Finding the game install | `discovery.game_installs` (30 s), `cached_installs` (5 min), `face3d.install_for` and `server.install_of_location` (one each), `discovery.install_of` vs `stability.game_root` (a lookup vs reading the path) | **Merged now** (step 7): `discovery.install_for(location, cached=)` is the one way (cached=True for the few-minute list); `face3d.install_for` and `server.install_of_location` stay as one-line names the tests stand in for; both caches keep their timings; `game_root` kept for copies the tracker hasn't found |
| D3 | Finding the game program and edition | `rig.game_exe or discovery.game_exe` written out three times; `modinstall.edition` only checks for "legacy" in the path, the mistake Part 9 fixed in `gamemods.install_kind` (only a fallback today) | **Merged now** (step 7): `discovery.game_program(install)` is the one lookup (server, gamemods); `modinstall.edition` asks `discovery.edition_of`, so a Legacy copy not named "legacy" is still LC |
| D4 | A neighbourhood's user folder and Downloads | `dirname(dirname(hood_dir))` in about ten places, `join(game, "Downloads")` in about fifteen; Windows' own Downloads folder looked up two ways (`studio_server.downloads_folder`, `server.pick_file` using `~\Downloads`) | **Merged now** (step 7): `discovery.user_dir_of`, `downloads_of` and `windows_downloads` (Studio's `downloads_folder` gone; the update file picker now opens in a moved Downloads folder). Left: `_first_born` and `_ingame_place`'s made folder, beside other merges, as follow-ups |
| D5 | Listing the game's own packages | cc, face3d, savedsim (one install only), Studio's catalogue and sounds; the game's original neighbourhoods found twice (`hoodversions.find_maxis_originals`, `health._find_templates`) | **Kept apart** (step 7), with comments: `_find_templates` also takes template sub-neighbourhoods and keeps the first copy; `find_maxis_originals` keeps the newest and checks the file name. Their search step could be shared later |
| D6 | Name keys and checksums | CRC-32/MPEG-2 table built three times (ccscan, face3d, studio_server); voices has its own CRC-24/32 (ascii, not latin1); Studio's per-game id worked out in `madefiles.game_id` and again inline in `_ingame_place` | **Merged now** (step 7): one table, `dbpf.crc32_mpeg2` (ccscan, face3d and Studio use it; 45,045 old-against-new checks identical); `_ingame_place` uses `madefiles.game_id`; voices left as they are (letters like é differ) |
| D7 | Reading the made-items record | `MadeFolder.manifest` (strict), `madefiles.all_made` and `made_in_downloads` (the same open-and-parse twice); `changed_since_made` checks `sha256` only, Undo also accepts `sha256_on_disk` | **Merged now** (step 7): one loose reader, `madefiles._rows`, for `all_made`, `every_record` and `made_in_downloads`; `MadeFolder.manifest` stays strict on purpose; `changed_since_made` still checks `sha256` only, as a file written wrong (`sha256_on_disk`) isn't the one Studio meant to write: Undo takes either hash to move its own file, a different question |
| D8 | Is the game running? | `server.running_game`, `modinstall._game_running` (a deliberate copy for the elevated helper), the watcher's 10-second flag, and three mixes of "flag", "flag or a fresh look" and "fresh look" across the server | **Merged now** (step 7): `App.game_open()` is the flag, `game_open(fresh=True)` the flag or a fresh look, and `server.game_open_now()` the fresh look alone (modchanges, modinstall, Versions and crash recovery keep using only that); each place keeps its old mix. Kept apart: modinstall's copy, and Studio's `_game_running` (a fresh look through `running_game`, which its tests replace on their own) |
| D9 | Live link status | `bridge.read_live` ("fresh" = 30 minutes) and `live.read` ("fresh" = 30-60 seconds) read the same file | **Merged now** (step 7): one reader, `bridge.read_live_file`; each keeps its own "fresh", and live.read also its cache and its last good reading for a file caught half written (bridge.read_live has neither, as before) |
| D10 | Is this a neighbourhood folder? | `Watcher._hood_dirs`, `discovery.is_location`, `health.check_location`, `hoodversions.is_hood_folder`, `sims2data.hood_file`, and zip readers | **Merged now** (step 7) for folders: `discovery.is_hood_file` / `has_hood_file`. Zip readers, `main_package_time`, `online_only` and `fingerprint` find the file inside, so they stay |
| D11 | Which backups to keep | `db.keep_copies` (local weeks, Monday start) and `savebackup.keep_backups` (UTC weeks, Thursday start); free space and folder size worked out three ways | Safe once the owner picks a week edge (it changes which old copy survives) |
| D12 | Progress | five server shapes (`busy/message/pct`, `pct/text`, a fraction, `pct`, `pct/message`) and a polling loop per job in the page | **Page merged** (step 7): `progOf` reads every shape (save scan, `pct/text`, a fraction), `progOfHtml` draws it. The server's shapes stay, as the phone page and old pages read them |
| D13 | Error wording | `errWhy`/`couldnt` in the page, `errorCard`, `errReason`; each Studio file has its own `why`; the server's `friendly`, `modinstall._reason` and `dbpf_write._reason`; "Close The Sims 2 first" in five forms | **Merged now** (step 7): Studio's `why` helpers call the page's `errWhy`; the page's three "Close The Sims 2 first" are one `CLOSE_FIRST`. The server's own wordings stay (each names its job) |
| D14 | Asking the server | `api()` and raw fetches for binary files; phone.html has its own | **Merged now** (step 7): `apiRaw` for files (spreadsheets, sounds, videos), the same errors as `api()`. phone.html keeps its own (a separate page) |
| D15 | Dates on screen | `vDate` and `longDate` are the same format, repeated inline twice more; Studio uses "en-GB" in places and its own month names in shell.js | **Merged now** (step 7): `vDate` and `dayMonth`, in the PC's own way of writing dates, for the tracker and Studio (`longDate`, `shortDay`, Studio's en-GB dates and month names gone) |
| D16 | Folder keys in settings | `normcase(realpath)` in some places, `normcase(abspath)` in others, so a folder reached through a junction gets two keys | Needs the stored keys moved |
| D17 | Waiting for the 3D faces | `ready3d` in scene.js and maker.js and three loops in index.html poll `/api/face3d/status`; the Mod The Sims download is polled by both index.html and scene.js; the capture helper's status twice in scene.js | **Merged now** (step 7): `face3dReady` is the one wait for the 3D files (Faces, Babies, Scene, Make for the game); Scene's `helperWait` for the capture helper. The Mod The Sims job: the Downloads check and Scene each follow it only while on screen, so both stay |

**Found on the way, not a duplicate:** sharing a made item reads `<data>\made\manifest.json`
(`studio_server._share_made_rows`, `studio/sharing.plan_for`), but the record is kept per game under
`<data>\studio\games\<id>\made\` (`MadeFolder`, `madefiles.record_path`). Left for the sharing work to check (a
follow-up in the report), as it's outside this step.

## 2. What players do: the common jobs, with clicks

Clicks are counted from the first screen, by the shortest way the page offers today (a key press counts as a click;
typing a name and choosing a file in Windows' own box are noted, not counted). "Target" is the layout step's aim: no
journey longer than today, and the common ones shorter.

| # | Job | How, today | Clicks |
|---|---|---|---|
| J1 | See what changed after playing | "New save · show" in the header, or Timeline | 1 |
| J2 | Find out who to play next | Today (Up next), or Rotation | 1 |
| J3 | Look up a Sim | type in Search, click the name | 1 + typing |
| J4 | Rate a Sim's looks | 💖 or 👎 on their row | 1 |
| J5 | Write a note on a household | the note button on its row, type, Add note | 2 + typing |
| J6 | Plan a baby and see the children | Babies, one parent, the other parent, Show their children in 3D | 4 |
| J7 | Back up a neighbourhood now | Today's Back up now (when shown), or right-click it in the switcher, Back up | 1-2 |
| J8 | Restore a backup | Versions & backups, Open, Restore…, confirm | 4 |
| J9 | Switch to another version | right-click in the switcher, the version, confirm | 3 |
| J10 | Check Downloads | Downloads check (C), Check again | 2 |
| J11 | Set aside a broken file | Downloads check, the file's Set aside, confirm | 3 (more to find it) |
| J12 | **Find out why the game crashed** | Today's crash card, Open game stability (or Game stability in the side bar); Which files; Set aside these files, confirm | 2 to read, 4 to act |
| J13 | **Undo something the app changed** | Changes to your game, Undo on its row, confirm. Studio's own items also: Scene, More, What the tracker put in the game, Undo | 3 (Studio's other way: 4) |
| J14 | Install TS2 Extender | Live, Install it for me…, confirm (then Windows' own prompt) | 3 |
| J15 | Add the Live link | Live, Add the Live link | 2 |
| J16 | Keep a challenge's score | Challenges, the challenge, − / + | 3 |
| J17 | See the family tree of a Sim | their name, ⋯, Family tree | 3 (or T, pick the Sim: 2) |
| J18 | Pose a household and save a picture | household name, Pose in Scene, Save picture, Save picture | 4 |
| J19 | Make a Sim from a photo | Scene, Add…, A Sim from a photo…, Choose a photo… (Windows' box), Save and add to the scene | 5 |
| J20 | Put a photo Sim in the game | after J19: Put in the game, Put them in | 7 in all |
| J21 | **Make an item and use it on a photo Sim** | Make for the game, Hair colours, an item, paint it, Put in the game…, confirm; then Scene, In the scene, the photo Sim, Clothes, Change their face and colours…, Hair and clothes, Hairstyle list, the made colour | about 13 |
| J22 | **Share a Sim** | Scene, In the scene, the photo Sim, Clothes, Change their face and colours…, Share, Save the file (a whole scene: Scene, File, Open or start a scene, Share, Save the file) | 7 (scene: 5) |
| J23 | Open a file a friend shared | Make for the game, Open a shared file (Windows' box), Add to my Studio | 3 |
| J24 | Put a song on the radio | Make for the game, Songs on the radio, Choose a song… (Windows' box), station, Put in the game | 5 |
| J25 | Copy a dance from a video | Scene, Add…, a Sim, Copy from a video, Choose a video or photo… (Windows' box), Find the people, Make the copy, Add to the scene | 8 |
| J26 | Make a video from saved scenes | Videos, Add…, Saved scenes, Add, Make the video, Make the video, Save to your Downloads folder | 7 |
| J27 | **Get help** | Help, type a question; for a problem: Copy details for help, Copy (or Copy details on the error itself) | 1 + typing; 2 to copy |
| J28 | Check a Sim on the phone | open the phone address, the household | 1 |

Longest today: J21 (making an item and using it on a photo Sim) and J22 (sharing a Sim) both go through Scene's
photo Sim window, and J13 has two separate places. These are the first targets for the layout step (proposals P19-P21
below).

## 3. The awareness map

### 3a. The parts

Save side: SR, TD, LV, TL, PL, RO, LC, FT, AL. The checks: SC, DC, KM, ST, VB, MI. Live and the phone: LL, PH. Studio: FB, SN, PS, SS, MG, SO, CV, MV, VE. Lots (Phase 6): LM, LK, LH, SP, FH. Added in Phase 7: FO, GA, RP, SH.

- **SR** Save reader
- **TD** Today
- **LV** Live (panel)
- **TL** Timeline
- **PL** Playing
- **RO** Rotation
- **LC** Legacy and challenges
- **FT** Family trees
- **AL** Album and pictures
- **SC** Save check
- **DC** Downloads check
- **KM** Known mods
- **ST** Stability check
- **VB** Versions and backups (with Changes to your game)
- **MI** Mod installer (TS2 Extender)
- **LL** Live link
- **PH** Phone view
- **FB** Faces and Babies
- **SN** Scene
- **PS** Photo Sims
- **SS** Saved Sims
- **MG** Make for the game
- **SO** Songs
- **CV** Copy from video
- **MV** Music videos
- **VE** Video editor
- **LM** Lot maker (the builder, from a floor plan, a real building or photos, things, kept and shared lots)
- **LK** Lot check (Phase 6 extra)
- **LH** Lot history (Phase 6 extra)
- **SP** Sims2Pack (lots, saved Sims and made items for a friend without the tracker)
- **FH** A family and their home (Phase 6 extra)
- **FO** Find online (Phase 4b: hair, clothes and glasses from Mod The Sims for a photo Sim)
- **GA** The one gate and the memory gauge (Phase 4c, with the check before play)
- **RP** Report a problem (Phase 4c, with Send this crash)
- **SH** Sharing (a file for a friend with the tracker: photo Sims, scenes, videos, made items, lots)

### 3b. The map

A row is the part that knows something; a column is the part that could use it. Each cell has one or more outcomes:
**B** built now (no change players see), **E** built earlier, **P** proposed for the layout step (players would see
it; all agreed and built in Phase 5), **V** built in Phase 7 (players see it), **N** no use, with the reason. The
codes are explained under the table.

| knows ↓ / could use → | SR | TD | LV | TL | PL | RO | LC | FT | AL | SC | DC | KM | ST | VB | MI | LL | PH | FB | SN | PS | SS | MG | SO | CV | MV | VE | LM | LK | LH | SP | FH | FO | GA | RP | SH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **SR** | · | B5 | E24 | E24 | E24 | E24 | E24 | E24 | E24 | N1 | N1 | N1 | N1 | B5 | N1 | N1 | E21 | E1 | E22 | E1 | N1 | N1 | N1 | N1 | N1 | N1 | N8 | V1 | V1 | N8 | N8 | N13 | N1 | N12 | N9 |
| **TD** | N2 | · | N2 | N2 | N2 | N2 | N2 | N2 | N2 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | P12 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N8 | N8 | N8 | N8 | N8 | N13 | N1 | N12 | N9 |
| **LV** | N2 | N2 | · | N2 | N2 | N2 | N2 | N2 | N2 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N5 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N8 | N8 | N8 | N8 | N8 | N13 | N1 | N12 | N9 |
| **TL** | N2 | N2 | N2 | · | N2 | N2 | N2 | N2 | N2 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | E21 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | P3 | N8 | N8 | N8 | N8 | N8 | N13 | N1 | N12 | N9 |
| **PL** | N2 | E18 | E18 | N2 | · | E18 | N2 | N2 | N2 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N5 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N8 | N8 | N8 | N8 | N8 | N13 | N1 | N12 | N9 |
| **RO** | N2 | E24 | N2 | N2 | N2 | · | N2 | N2 | N2 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | E21 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N8 | N8 | N8 | N8 | N8 | N13 | N1 | N12 | N9 |
| **LC** | N2 | N2 | N2 | N2 | N2 | N2 | · | E20 | N2 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N5 | N1 | E20 | N1 | N1 | N1 | N1 | N1 | N1 | P3 | N8 | N8 | N8 | N8 | N8 | N13 | N1 | N12 | N9 |
| **FT** | N2 | N2 | N2 | N2 | N2 | N2 | E20 | · | N2 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N5 | E31 | P4 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N8 | N8 | N8 | N8 | N8 | N13 | N1 | N12 | N9 |
| **AL** | N2 | N2 | N2 | E19 | N2 | N2 | N2 | E19 | · | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N5 | N1 | P13 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N8 | N8 | N8 | N8 | N8 | N13 | N1 | N12 | N9 |
| **SC** | N1 | E43 | E3 | N1 | N1 | N1 | E25 | N1 | N1 | · | B1 E3b | N6 | B1 E3b | N6 | N6 | N1 | N5 | B1 P16 | N3 | N3 | B1 | B1 | N3 | N3 | N3 | N3 | N10 | N6 | N10 | N10 | N10 | N13 | N1 | E42 | N9 |
| **DC** | N1 | E43 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | B1 | · | N6 | B1 E4 | E12 | E5 | N1 | N5 | B1 | B3 | B3 | B1 | B1 | N3 | N3 | N3 | N3 | N10 | E35 | N10 | N10 | N10 | N13 | E44 | E42 | N9 |
| **KM** | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N6 | E5 | · | E5 | N6 | N6 | N1 | N5 | N3 | N3 | N3 | N3 | P6 | N3 | N3 | N3 | N3 | N10 | N10 | N10 | N10 | N10 | N13 | N1 | N12 | N9 |
| **ST** | N1 | E2 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | B1 P2 | B1 E4 E16b | N6 | · | P1 | N6 | N1 | N5 | B1 | N3 | N3 | B1 E16b | B1 E16b | E16 | N3 | N3 | N3 | N10 | E35 V2 | N10 | N10 | N10 | N13 | E34 E44 | E42 | N9 |
| **VB** | N1 | E27 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | E27 | N6 | N6 | N6 | · | N6 | N1 | P17 | N3 | P14 | N3 | N3 | N3 | N3 | N3 | N3 | N3 | N10 | N10 | E36 | N10 | N10 | N13 | N1 | N12 | E15 |
| **MI** | N1 | N1 | E28 | N1 | N1 | N1 | N1 | N1 | N1 | B4 | B4 | B4 | B4 | E12 | · | N1 | N5 | B4 | N3 | N3 | N3 | N3 | N3 | N3 | N3 | N3 | N10 | N10 | N10 | N10 | N10 | N13 | N1 | N12 | N9 |
| **LL** | N1 | B6 | E18 | N1 | E18 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | P15 | E12 | N1 | · | P11 | N1 | E6 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N8 | V2 | N8 | N8 | N8 | N13 | N1 | N12 | N9 |
| **PH** | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | · | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 | N7 |
| **FB** | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | B1 | B1 | N3 | B1 | N3 | N3 | N1 | N5 | · | E7 | N4 | B1 | B1 | N4 | N4 | N4 | E14 | N4 | N4 | N4 | N4 | N4 | N13 | N1 | N12 | N9 |
| **SN** | N1 | P5 | N1 | N1 | N1 | N1 | N1 | N1 | E29 | N3 | N3 | N3 | N3 | E15 | N3 | N1 | N5 | N4 | · | N4 | N4 | N4 | N4 | E30 | N4 | E14 | E37 | N4 | E36 | N4 | N4 | N13 | N1 | N12 | E38 |
| **PS** | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N3 | P8 | N3 | N3 | E15 | N3 | N1 | N5 | E8 | N4 | · | E9 | E10 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N9 | E40 | N13 | N1 | N12 | E38 |
| **SS** | N1 | P5 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | B1 | B1 | N3 | B1 | E12 | N3 | N1 | N5 | B1 | N4 | N4 | · | B1 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | E39 | E40 | N13 | N1 | N12 | N9 |
| **MG** | N1 | P18 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | B1 | B1 E17 | N3 | B1 E17 | E12 | N3 | N1 | N5 | B1 | B2 | B2 | B1 | · | E11 | N4 | N4 | N4 | N4 | N4 | N4 | E39 | N4 | N13 | N1 | N12 | E38 |
| **SO** | N1 | P5 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N3 | N3 | N3 | N3 | E12 | N3 | N1 | N5 | N4 | P9 | N4 | N4 | E11 | · | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N13 | N1 | N12 | N9 |
| **CV** | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N3 | N3 | N3 | N3 | N3 | N3 | N1 | N5 | N4 | E30 | N4 | N4 | N4 | N4 | · | E13 | N4 | N4 | N4 | N4 | N4 | N4 | N13 | N1 | N12 | N9 |
| **MV** | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N3 | N3 | N3 | N3 | N3 | N3 | N1 | N5 | N4 | N4 | N4 | N4 | N4 | P9 | E13 | · | E14 | N4 | N4 | N4 | N4 | N4 | N13 | N1 | N12 | N9 |
| **VE** | N1 | P5 | N1 | N1 | N1 | N1 | N1 | N1 | P10 | N3 | N3 | N3 | N3 | E15 | N3 | N1 | N5 | N4 | E14 | N4 | N4 | N4 | N4 | N4 | N4 | · | N4 | N4 | N4 | N4 | N4 | N13 | N1 | N12 | E38 |
| **LM** | N8 | E32 | N8 | N8 | N8 | N8 | N8 | N8 | N8 | N10 | N10 | N10 | E32 | E32 | N10 | N8 | N5 | N4 | E37 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | · | N9 | N9 | E39 | E40 | N13 | N1 | N12 | E38 |
| **LK** | N8 | N14 | N8 | N8 | N8 | N8 | N8 | N8 | N8 | N14 | N14 | N10 | N14 | N10 | N10 | N8 | N5 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N9 | · | E45 | N9 | N9 | N13 | N1 | N12 | N9 |
| **LH** | N8 | N8 | N8 | N8 | N8 | N8 | N8 | N8 | N8 | N10 | N10 | N10 | N10 | N15 | N10 | N8 | N5 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N9 | N9 | · | N9 | N9 | N13 | N1 | N12 | N9 |
| **SP** | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N5 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | N16 | · | N16 | N16 | N16 | N16 | N16 |
| **FH** | N8 | E32 | N8 | N8 | N8 | N8 | N8 | N8 | N8 | N10 | N10 | N10 | E32 | E32 | N10 | N8 | N5 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N4 | N9 | N9 | N9 | N9 | · | N13 | N1 | N12 | N9 |
| **FO** | N11 | N11 | N11 | N11 | N11 | N11 | N11 | N11 | N11 | N11 | E41 | N11 | N11 | E41 | N11 | N11 | N5 | E41 | E41 | E41 | N11 | E41 | N11 | N11 | N11 | N11 | N11 | N11 | N11 | N11 | N11 | · | N11 | N12 | N11 |
| **GA** | N1 | E43 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | N1 | E33 | N1 | E34 | N1 | E34 | N1 | N5 | N1 | N1 | N1 | E33 | E33 | N1 | N1 | N1 | N1 | E33 E34 | N1 | N1 | N1 | E33 | E33 | · | N12 | E33 |
| **RP** | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N5 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | N12 | · | N12 |
| **SH** | N9 | P18 | N9 | N9 | N9 | N9 | N9 | N9 | N9 | N9 | N9 | N9 | N9 | E15 | N9 | N9 | N5 | N9 | E38 | E38 | N9 | E38 | N9 | N9 | N9 | E38 | E38 | N9 | N9 | N9 | N9 | N13 | N1 | N12 | · |

**In all** (Phase 7, 35 parts, 1,190 cells): 42 built in Phase 5 (B), 125 built earlier (E), 23 from Phase 5's
proposals (P), 4 built in Phase 7 (V), 1,010 no use (N): 1,204 outcomes, as some cells have two. Every cell has an
outcome and none is left planned. (Phase 5's map, 27 parts: 42 B, 69 E, 22 P, 528 N, 52 planned for the Lot maker.)

**Built now (phase 5; nothing players see changes):**
- **B1** One reading of each Downloads folder, shared by the Downloads check, the Save check's "Sims' missing custom
  content", the stability check's "what arrived before the crash", the 3D faces' index, Studio's clash check (Make for
  the game) and its saved-Sim check. What one has read, the others reuse until the folder changes (part 5).
- **B2** A made item added or undone tells the 3D index at once, and every list made from it is made again: the hair
  lists, outfits, colour chips and textures, photo matching's hair list, and Scene's Try on and Downloads furniture.
  Before, this waited up to 2 minutes, and the 3D faces' own lists only changed when they were let go.
- **B3** The same when custom content is set aside, put back, renamed or installed through the Downloads check.
- **B4** TS2 Extender installed, updated or undone: everything that remembers the game (program versions, packs, the
  Save check's original neighbourhoods, the custom content check's game parts) looks again.
- **B5** A save read tells the page, which then asks for the neighbourhood list (and with it Versions & backups'
  counts and Today); otherwise it asks once a minute instead of every 5 seconds.
- **B6** When a Live link visit ends, Today's "Last time on the lot" is kept at once (it was written at most once a
  minute, so closing the tracker straight after could lose the end of the visit).

**Built earlier (kept as they are):**
- **E1** Faces, Babies and photo Sims read the neighbourhood's Sims through the save reader. **E22** Studio's game
  dances use each Sim's dance skill from the save. **E24** Rotation, Timeline, challenges, trees, the Album, Today
  and Live all read the stored neighbourhood.
- **E2** Today's crash card. **E3**, **E3b** The Save check links to Live, the stability check ("Why it crashed")
  and the Downloads check. **E4** Game stability is a section of the Downloads check and sets files aside through it.
  **E5** Known mods are found by the Downloads check and the stability check; the Downloads check's Game mods goes to
  TS2 Extender in Live.
- **E6** The Live link in Scene: light and weather as in the game, Bring in the household being played, Add who lives
  here. **E18** The household being played shows in Today, Live, Rotation's play log and the status line. **E28**
  TS2 Extender's card is in Live.
- **E7** Pose in Scene from Faces, Babies, Sims' and households' pages. **E31** Babies picks couples the family tree
  and relationships know. **E8** Photo Sims as parents in Babies. **E9** Photo Sims put in the game as saved Sims.
  **E10** "Hair/clothes in the photo's colour" opens Make for the game, and what it makes is offered to photo
  matching. **E11** Songs and Sims from photos are cards in Make for the game.
- **E12** Changes to your game lists custom content changes, TS2 Extender, the Live link, made items, saved Sims,
  songs and versions, each with Undo. **E15** Versions & backups exports Studio's work and opens shared files.
- **E13** Copy from video and music videos share their people-finding. **E30** Copy from video works on a Scene's
  Sims. **E14** Scene, the bigger 3D view and music videos add to the video editor, which sends a clip back to Scene.
- **E16**, **E16b** The memory warning (the last session's peak) before Put in the game, songs, saved Sims and mod
  updates. **E17** Made files are named in the crash explanation and the Downloads check (madefiles).
- **E19** Album photos in the Timeline and on notes. **E20** The legacy line-up in Scene's Add a household, and the
  legacy tree. **E21** The phone view shows households, birthdays and the Timeline. **E25** The Save check's
  off-screen births rule feeds challenge scores. **E27** Today's back-up strip and the Save check's Back up now.
  **E29** Studio's pictures kept on Sims' pages.

**Built since Phase 5's map** (Phase 4b, 4c, Phase 5's own work and Phase 6; Phase 7 found them in the code):
- **E32** A lot put in the lot bin, and a family and their home, are made items (`gamechanges`, place "lotcatalog"):
  Changes to your game lists them with Undo, the crash explanation's "changed in the day before" names them, and
  Today's Since you last played counts them with the other game changes.
- **E33** The one gate (Phase 4c, `gamegate.py`): everything Studio writes through `MadeFolder` (made items, shared
  items, saved Sims, lots, a family and their home) meets its rules for written textures, and mod installs, updates,
  files put back from the mod archive and online finds kept through Add from Mod The Sims get its checks and gauge.
- **E34** The memory gauge (the last session's peak plus what's being added, by Material Detail) in the Lot maker's
  memory line, Make for the game, mod installs, TS2 Extender and Game stability.
- **E35** Lot check counts each lot's crashes from the stability check's crash reports, judged near the memory limit
  the same way, and finds missing content through the 3D index, which follows the shared Downloads reading.
- **E36** Lot history reads the neighbourhood's backups (Versions & backups) and draws each version through Scene's
  own lot reading.
- **E37** Use in a scene: the lot being made as Scene's set; the Lot maker's 3D view is drawn by Scene's lot reading.
- **E38** Sharing carries photo Sims, scenes, videos, made items and lots; a friend's lot uses this game's walls and
  floors where it lacks theirs; made items go in only through Make for the game's Put in the game.
- **E39** Sims2Pack: saved Sims, made items and lots, only kinds switched on for this game, with the Legacy Clean
  Installer warning.
- **E40** A family and their home puts photo Sims (as saved Sims) and the Lot maker's lot in together, one Undo.
- **E41** Find online's Keep goes through Add from Mod The Sims, so a kept find is an ordinary Downloads file: the
  Downloads check knows where it's from, Changes to your game has its Undo, and Faces, Scene's Try on and Make for
  the game's Start from Downloads see it at once (B2, B3).
- **E42** Report a problem and Copy details carry the Save check's, the Downloads check's and the stability check's
  summaries; Game stability has Send this crash.
- **E43** Today's health card: the Save check, Downloads, crashes and the memory gauge, one square a day.
- **E44** The check before play compares Downloads with the last session that didn't crash and warns while the game
  loads; the gauge reads the memory record.
- **E45** Lot history is picked from Lot check's list of the neighbourhood's lots.
- **P18** (row SH) Made items from a friend's shared file that aren't in the game yet are on Today.

**Built in Phase 7 (players see these):**
- **V1** The Map's lot panel (a lot of the main area, at the latest time, with Studio on) has Check this lot and Lot
  history. Each opens the Lot maker on Lot check with that lot marked, or straight on its history.
- **V2** The crash explanation, when it knows the lot (the game's report, or the Live link's visit for a crash dump),
  has "Check <lot> in Lot check", which opens the Lot maker's Lot check with that lot marked, or says when nothing
  was found on it.

**No use, and why:**
- **N1** Different subjects: one is about the neighbourhood's story or the screen in front of the player, the other
  about files or tools that don't change it; neither holds anything the other would show or act on.
- **N2** Already shared: both read the same stored neighbourhood through the save reader, so there's nothing more to
  pass between them.
- **N3** Studio's pictures, scenes and videos don't change the game, so the checks have nothing to say about them,
  and the checks' findings don't change what Studio draws (where they do, the cell is B1, E16 or P8).
- **N4** Studio's tools already reach each other through Scene (everything is drawn, posed and kept in a scene), so
  a direct link would be a second way to the same place.
- **N5** The phone view is a small read-only page for checking the neighbourhood away from the PC; this part has
  nothing a phone needs (the useful ones are E21, P11, P12 and P17).
- **N6** Two checks about different things (saves, Downloads, crashes, versions, the game's program) that already
  link where their findings meet (E3b, E4, E5, B4); nothing else of one is useful to the other.
- **N7** The phone view only shows; it knows nothing the PC doesn't already know.
- **N8** The Lot maker and its extras are about lots; the save side is about Sims and households, their turns, stories
  and trees, and shows lots only on the Map, where V1 is the link. A lot being made isn't in the neighbourhood.
- **N9** Already reached another way: each part with something to share has its own Share (E38), Sims2Pack is in
  You've made and the Lot maker (E39), a family and their home is in the Lot maker, and the lot parts open from each
  other in the Lot maker.
- **N10** A lot in the lot bin isn't in a neighbourhood or Downloads until the player places it, so the checks have
  nothing to say about it before then (the one gate checks it on the way in, E33); afterwards it's one of the
  neighbourhood's lots and Lot check covers it. Links that would only show the lot bin, things, tables, decor or a
  family and their home stay behind the same switches until their sittings.
- **N11** Find online is a search inside the photo window; what it finds becomes an ordinary Downloads file once kept
  (E41), and from then on every part sees it as Downloads.
- **N12** A report goes out of the app on the player's click; it carries the error, the log and the checks' summaries
  (E42), and nothing comes back for another part to use.
- **N13** Find online ranks Mod The Sims' newest listings by likeness to a photo; it can't look up a named item, so a
  missing item elsewhere (Lot check, the Save check) can't be sent to it.
- **N14** Lot check needs the game's 3D files read and a pass over every lot, so it runs only when asked; Today, the
  checks and the phone show only quick checks. Where its findings meet a crash, V2 links them.
- **N15** Restoring is a whole-neighbourhood step; Lot history names each backup by its date, as Versions & backups
  lists it, and the crash explanation already offers the backup from before a crash (P1).
- **N16** A Sims2Pack is only written as a file to send; nothing else reads it back.

### 3c. Proposals for the layout step (players would see these; agree with the owner first)

All of these were agreed by the owner (15 Dec 2026) and built in Phase 5 step 7. Each says what changes on screen
and where the knowledge comes from. As built: P6 names the mod from the kept Downloads check or its file name (the
known mods list has no hair or clothes); P18 lists made items from friends' shared files, as everything made in Make
for the game goes in when it's made; P14 only offers to leave the missing Sims out; P15 fills in only a crash dump,
as the game's own reports say where they were.

| # | Proposal | From → to | What the player would see |
|---|---|---|---|
| P1 | A crash offers the neighbourhood from before it | stability → Versions & backups | On the crash explanation, when the game crashed while a neighbourhood was open and a backup or version from before the crash exists: "Restore the backup from before the crash" (opens Restore, with its usual confirm) |
| P2 | The Save check and the stability check show each other's findings | stability ↔ Save check | A line in each: "The game crashed on 12 Dec: see why" in the Save check, and "The Save check found 2 things in this neighbourhood" in the explanation |
| P3 | Life events as a video's titles | Timeline, Legacy → video editor | In the editor's Add box, a "From the Timeline" tab: pick a Sim or household and a stretch of time, and each event becomes a title card ("Lilith grew up", "Married Don"); a legacy gives one card per heir |
| P4 | Pose a family tree in a scene | family tree → Scene | "Pose in Scene" on the tree view, putting the people shown in a family layout (the legacy line-up already exists in Scene's Add a household) |
| P5 | Today shows what Studio made | Studio → Today | A short "Since you last played" line: scenes saved, videos made, Sims and items put in the game, each linking to it |
| P6 | A made item a known mod would hide | known mods → Make for the game | On Put in the game, when a known default replacement in Downloads replaces the same item (hair or clothes): "A mod in your Downloads changes this item, so the game may not show your colour", with its name |
| P7 | The Downloads check says when Downloads changed | change notice → Downloads check | While the check is open or after it ran: "Downloads has changed since this check" and Check again (from the Downloads notice; nothing is read until then) |
| P8 | Before setting aside, say which photo Sims wear it | photo Sims → Downloads check | In Set aside's confirm: "Wendy (a photo Sim) wears this hair; she'll show the closest game hair instead" |
| P9 | Songs and scenes | songs, music videos → Scene, songs | Songs put on the radio listed first in Scene's music picker; "Put this song on the radio" in a finished music video |
| P10 | Videos kept with the Sims | video editor → Album | A made video shown on the Sims' pages beside their Studio pictures (open, remove with Undo), as pictures are today |
| P11 | Live on the phone | Live link → phone view | A "On the lot now" tab on the phone while the game is played (who's there, their needs), read only |
| P12 | Today on the phone | Today → phone view | Up next, birthdays and any crash card at the top of the phone's Households tab |
| P13 | Album photos as a Scene background | Album → Scene | In Scene's Setting list, "A photo from the Album…" beside "Your own picture…" |
| P14 | Scenes after a version switch | Versions & backups → Scene | Opening a scene that names Sims who aren't in the neighbourhood any more (after a switch or restore): "2 Sims in this scene aren't in this version of the neighbourhood" with the choice to leave them out |
| P15 | Where the game was when it crashed | Live link → stability | The crash explanation names the lot and household being played, from the Live link visit that ended with the crash |
| P16 | Faces note missing custom content | Save check → Faces and Babies | Under a face drawn without its custom hair or clothes: "Drawn with the game's own hair: hers is missing from Downloads", linking to Sims' missing custom content |
| P17 | Backups on the phone | Versions & backups → phone view | "Last backup: today 14:02" on the phone, so a player away from the PC can see a save was kept |
| P18 | Make for the game on Today | Make for the game → Today | With P5: a made item that's waiting (made but not yet put in the game) is listed with Put in the game |
| P19 | Shorter: use a made item on a photo Sim | journeys J21 | "Use on a photo Sim…" right after Put in the game, opening the photo Sim window on the Hair and clothes tab with the new item chosen (from about 13 clicks to about 5) |
| P20 | Shorter: share a Sim | journey J22 | Share on My photo Sims' rows (Scene's Add list and Babies' parent list), not only inside the photo window (from 7 to about 3) |
| P21 | One place to undo | journey J13 | Studio's "What the tracker put in the game" becomes a link to Changes to your game, which already lists the same items with Undo (one list instead of two) |

### 3d. What the Lot maker (Phase 6) could use

Found while making Phase 5's map, before Phase 6; Phase 6 used most of it (E32-E40 above).
- **Lot reading in Studio:** Scene already reads a lot's walls, floors, roofs, fences, terrain paint and objects
  (`studio_server` lot routes, `lot_planner`, the lot tables kept in `studio_lot_tables.json`), places things in their
  slots (phase 3.5) and walks round a lot. The builder's view, and lot history's pictures, can start from it.
- **The game's furniture index:** `face3d.Planner._objects` indexes every Objects package's meshes, materials and
  textures (`face3d_objects.json`, made once), and Studio's Downloads furniture list (`_cc_furniture`) covers custom
  content; both follow the change notice now.
- **The made-items record and writer:** `MadeFolder` (one way to write, checked twice, Undo, the record and its
  backup) and `madefiles` (read without Studio) are where lot-bin files and new kinds should go; Changes to your game
  already lists every record kind with its Undo. Furniture recolours (`studio/furniture.py`, MMATs checked against the
  game's) are the start for walls, floors and paintings from photos.
- **Sharing:** `studio/share.py` and `sharing.py` carry recipes, not package bytes, and remake items from the friend's
  own game files; a lot can travel the same way. (The record path noted after the duplicates table needs checking first.)
- **The memory record and the stability check:** the last session's peak (`memory_peak`) and the crash explanation
  give the "heavy lot" warning and the lot check's memory part; the stability check already names made files.
- **The change notice:** a lot written into the lot bin is a new kind of change for `notices.py` (alongside a made
  item), so the Downloads check, Changes to your game and the 3D index hear about it the same way.
- **The shared Downloads reading:** the lot check's "custom content they need that's missing" can use `ccfolder` and
  the parts check (`cc.scan_downloads`) rather than a walk of its own, as the Save check's "Sims' missing custom
  content" does.
- **Versions and backups:** lot history across saved neighbourhood versions can read each version's lot files
  through `hoodversions` (the stored versions and backups already list them).
- **Photo work:** photo Sims, photo colours and the picture layers in Make for the game (`studio/paint.py`) are
  the start for "a family and their home" and for walls and paintings from photos.

## 4. The change notice (step 4)

`notices.py` has one notice for each of the five changes. Whoever makes or notices a change says so once; everything
that depends on it listens.

| Change | Told by | Listeners |
|---|---|---|
| Game folders (`game_folder`) | `db.Store.add_instance` (a folder added or shown again), `update_instance` (turned on or off, hidden), the game copies routes (added, removed, chosen for a folder), and TS2 Extender's install, update, undo and crash recovery (`modinstall`) | the App (`forget_game_caches`, and the custom content check's game parts looked at again), the shared Downloads readings (dropped), the 3D index (checks its files again) |
| Downloads (`downloads`) | Windows' own watch on each watched Downloads folder (`notices.WATCH`, any file added, removed, renamed or rewritten inside it), custom content changes (`modchanges`: set aside, install, rename, undo, crash recovery), and Studio's made items | the shared Downloads readings, the 3D index and through it every list made from it (hair, outfits, colour chips, textures, photo matching's lists, Scene's Try on and Downloads furniture) |
| A save (`save`) | the watcher, once per neighbourhood after each save it reads (3 s after the last write; `played` says whether it was a save made in play, see below) | the page's neighbourhood list (through `/api/changes`) |
| A made item (`made`) | `MadeFolder`, each time its record changes (before and after each file moves, for a save or an Undo) | the 3D index (with its Downloads notice) |
| A Live link session (`live`) | `App.live_view`, when a lot visit starts or ends (a new lot, household or load time) | the App (the last visit kept at once) |

**What it replaces:**
- **Downloads looked at every 2 minutes** (`Install.ready`): the 3D index now looks again after a notice (and, in
  case a notice comes late, after 10 minutes). Where
  Windows can't watch a folder (not Windows, a drive that refuses, more than 60 folders), it looks every 2 minutes as
  before.
- **Caches that never refreshed:** the 3D faces' `_hair_names`, `_hair_tex`, `_hdb`, `_outfit_choices`,
  `_swatches` and their texture cache lasted until the 3D faces were let go; they're now made again from a new index.
  `_hair_db`'s own refresh from Phase 2 (`photo_hair_db`, by the index itself) now follows the notice too, as the
  index is read again at once. The custom content check's list of the game's parts waited up to 10 minutes after a
  game change; a notice brings it forward.
- **Page re-asks:** the neighbourhood list was asked for every 5 seconds; now when a save or the game folders change,
  and once a minute for the rest (backups made, free space).
- `forget_game_caches` was called by hand in three routes; those routes now send the notice, and the App listens.

**How the game writes a save** (research R7, `TS2Anthropometry\notes\r7_save_write_order.md`) and what the notice
does about it:
- The game swaps a package through two temp files (`TempDBSegmentPackedFile_*.tmp`, `RZ_*.tmp`), so for a moment the
  package isn't there. The save stamp counts only `.package` files and the Characters and Storytelling folders, so
  the temp files never count; a package missing for a moment makes that round skip the neighbourhood, never treat it
  as gone; and a save that changes while it's read is read again.
- A big neighbourhood's save takes 2-3 s, so the watcher now waits 3 s after the last write (was 1.5 s) and sends one
  notice per neighbourhood.
- Starting the game rewrites every neighbourhood. The notice's `played` is true only when the neighbourhood's main
  package changed since the last read and it wasn't one of several rewritten within 5 s of each other.
- The game's rename fails if another program holds the package open without delete sharing, and that package goes
  unsaved. Every save read goes through `safefile.open_shared` (`dbpf.Package`, the hood picture, the 3D index,
  lots, backups); the one plain `open()` left inside a live neighbourhood folder, the Storytelling pictures in
  `db.Store.add_pictures`, now uses it too. The lower-risk ones followed in phase 4c: `hoodversions.copy_tree`
  (`safefile.copy_shared`, as `shutil.copy2`) and the Downloads reads in `ccdeps.downloads_index`, `ccscan.describe`
  and `read_package` (unbuffered, as before), `modchanges.sha256` and `madefiles.changed_since_made`
  (`tests/test_shared_reads.py` renames each file while it's read).

**Left as they are, with the reason:** the other timers in part C of the survey ask about jobs in progress (a
backup, a check, an update), which a notice wouldn't make shorter; `poll()` already asks only for a save's stamp
before loading anything; the phone view refreshes itself every 15 seconds on a page with no notices; and Studio's
page timers are in the files Phase 4b is changing (scene.js), so they wait for the layout step.

**Tests:** `tests/test_notices.py` makes each change (a folder added and turned off, custom content set aside and
undone, a made item recorded, TS2 Extender's apply, a Live visit started, moved and ended, a file written into a
watched folder) and checks every listener reacted. It also checks a failing listener doesn't stop the others and that
a listening object isn't kept alive by listening.

## 5. Shared readings (step 5)

`ccfolder.py` keeps one reading of each Downloads folder: the folder exactly as `os.walk` saw it (each folder's
subfolders and files in the order Windows listed them, and the folders it couldn't open), with each file's dates and
size read once. `walk()` plays it back as `os.walk` did, sorting subfolders only if the reader asks (as its own
`dirs.sort()` did), so each reader's order and results are unchanged.

| Reader | Before | Now |
|---|---|---|
| Downloads check (`ccscan._files`, `plan`) | its own walk and stats | the shared reading |
| Record before custom content moves (`modchanges.snapshot`) | its own walk, folders sorted by lower case | the shared reading, **read again first** (it's the record Undo goes back to) |
| What arrived before a crash (`stability.added_before`) | its own walk, folders sorted | the shared reading |
| 3D index (`face3d.Install`) | its own walk every 2 minutes | the shared reading, looked at again after a notice (every 2 minutes where unwatched) |
| Studio's clash check (`cc_check.World.from_install`) | its own walk | the shared reading, **read again first** (it guards a write) |
| Saved-Sim check (`studio_server._saved_sim_world`) | its own walk and stats | the shared reading, **read again first** |
| Parts check (`cc.scan_downloads`) and dependency check (`ccdeps.downloads_index`) | their own walks | the shared reading |

**When a reading is reused:** while Windows watches the folder and no Downloads notice has come since it was read
(a notice that comes during the reading counts), for up to 10 minutes: Windows reports a file rewritten in place only
once its cache is written out, so a late notice can't leave a reading out of date for long. An unwatched folder is read again every time a reader looks (the 3D
index still looks only every 2 minutes there), so nothing reads an older folder than it did before.

**Proved unchanged:** see the commit message and the hand-over note for the regression runs (app_regress,
reader_regress, face_regress and the writer fingerprints).
