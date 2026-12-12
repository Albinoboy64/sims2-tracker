# Parked ideas and work left for later

Ideas that aren't being built now, and why. Known problems a player might meet are in the README's
**Known issues** section instead. When something here is built, take it off this list in the same commit; when an
idea is turned down, move it to "Not doing" with the reason, so it isn't suggested again.

Last checked: 6 December 2026, at 7.80.

## What's new, ready for the next release

Lines for `WHATS_NEW` in `index.html` at the next release (the owner decides when). Take each off when it's used.
- A Sim's page shows their lifetime happiness, with how far it is to the next Aspiration Benefit Point, and the
  points each want and fear pays. Children's wants now show too.
- 3D animations play with the game's own timing and smooth curves, so dances, poses and interactions move as they
  do in the game. (Studio 1.04)
- Hands in two-Sim poses go where the game puts them: on the other Sim's back, neck, shoulder or hand, and a puppy or
  kitten is put down without the hand falling short. Relaxing in bed and lounging rest the hands on the Sim's own
  tummy, hip or head. (Studio 1.04)
- Elders stand upright in the poses they borrow from adults, as they do in the game, and can rub an elbow, rub a hand
  or ease a stiff neck. Adults and elders can cry. (Studio 1.04)
- More Body poses in 3D faces: the personality poses (active, mean, nice, serious, shy, sloppy) where a hand rests on
  the Sim's own hip or thigh, and two-Sim moves play in full at the first Sim's pace. (Studio 1.04)
- Animations change smoothly, fading into the next over a quarter of a second as in the game, and a one-off (a shrug,
  a hug) holds its last pose until you play it again. Couple portraits stand as the game stands them, the second Sim
  on the first one's left. (Studio 1.04)
- Hands resting on a knee or thigh land on it (sitting with legs crossed, praising a pet), and elders can rub a sore
  knee. A baby held up to bounce, nuzzle or pat on the back sits up on the shoulder, where the game holds it. (Studio 1.04)
- Children sit on chairs in their own seated poses in the photo studio, and a pet's back leg swings from the hip
  when you drag its paw. (Studio 1.04)
- A pillow fight in Scene has the game's own pillows, held by both corners, rather than two empty hands held together.
  (Studio 1.04)
- Scene has a crib: a baby can lie in it awake, asleep or crying, as in the game. (Studio 1.04)
- In Scene a teen or older can put a baby in the crib, lift them out and carry them, or tuck them in, with the
  game's own animations. (Studio 1.05)
- Tossing a cat, puppy or kitten in the air plays the whole toss, as the game does: picked up, thrown twice and put
  down. A cat can play dead, which used to fail. (Studio 1.05)
- A puppy or kitten can be carried against the chest, as the animal officer carries them. (Studio 1.05)
- Small fixes in Studio: the song upload and Mod The Sims bars show their real progress, Scene's busy bar no longer
  shows made-up percentages, the photo box shows the height of the size chosen, Babies has one First-Born mode box,
  Back says Babies and Faces, and a music video asks before a change throws away copied movement. (Studio 1.04)
- Fixes from a code review: a child sitting on a chair no longer has both hands turned the wrong way round; Stop
  ends a game-style dance from the pose the Sim is really in; a scene with an old couple pose whose partner has
  gone saves again; lots read again after a game file couldn't be read; a music video keeps the same grain when
  carried on later. (Studio 1.05)
- Dining chairs, bar stools and the Murphy bed stand on the floor at the game's own height, in Scene and on lots;
  they were drawn sunk into it. Six pieces that gave an error when picked (two double beds, a single bed, a
  fireplace and two floor lamps) now draw. (Studio 1.05)
- Lots saved by the base game show all their furniture, doors and windows (they store things the older way, which
  was skipped). The first lot opened after a start is as quick as the ones after it. (Studio 1.05)
- Double-clicking a lot moves the scene to the ground or floor under the pointer, on any storey: a slope, a porch
  on a foundation or a balcony upstairs. A bowl being eaten from sits on the table's own place for it. (Studio 1.05)
- Scene has a hot tub. Sims can soak, chat, lean back or float in any of its four corner seats, as the game seats them.
  Sims can also sit cross-legged on the floor, as at a campfire. (Studio 1.05)
- At sunset or night, a lot's lamps are switched on: their shades and bulbs show the game's lit pictures.
  (Studio 1.05)
- A door on a lot opens as a Sim stands in the doorway and shuts again when they move off. Ceiling fans turn, and
  flames, stereo lights and pinball scores move. (Studio 1.05)
- Custom content on a lot is drawn: things, floors, wallpapers, fences and roofs from your Downloads folder.
  (Studio 1.05)
- Floors beside a diagonal wall are drawn in both their coverings, so they meet along the wall instead of in steps.
  (Studio 1.05)
- **Part 6 of the 3D plan (the game's own rules):**
  - "Ages and birthdays now count down the way the game does. The tracker was reading each life stage's full length
    instead of the days left, so "grows up in" never went down. A Sim with 2 days left grows up after 3 more Sim
    days, and "now" means they're due. Rotation's Sim days and Live's days since the save count properly too."
  - "Live link 19 reads the age countdown while you play. Press “Update the Live link”, then restart the game."
  - "Job performance words follow the game's rules: promotion possible above 15 and certain from 45, demotion below
    −30, fired at −60. Teen and elder part-time jobs show their 3 levels, pet jobs their 4, and a pet's page shows
    the game's own text for the command it needs next."
  - "Friends, best friends and enemies follow the game's own marks, so a Sim's page matches their Relationships
    panel in the game."
  - "Live names each Sim's aspiration meter by the game's levels: Platinum, Gold, OK, Low and Near failure."
  - "The Timeline says “New baby” for a newborn, and a Sim who dies no longer also shows as leaving their partner
    and household."

## Small tidy-ups

- **For the next release, from the Part 6 Downloads work:** add to What's new: "Custom content: the Damaged files
  check now follows the game's own loader. It says which files the game won't open, which can crash it while it
  loads, and which open with only some parts missing." and "Small fixes: a damaged backup file now says it's
  damaged when you compare or restore it, one damaged record no longer blanks a neighbourhood map, and one
  damaged Sim no longer makes a neighbourhood take minutes to open." and "Custom content: the check now knows
  which of two clashing files the game really uses (names in brackets or with _ load later than it used to say),
  and Load last picks names that really load last. It also points out a file that lists the same part twice,
  and a Downloads folder on a memory stick, where it can't tell which clashing file wins." Take this off when that release is made.

## What's new lines ready (3D plan, B: faces and photo Sims)

For the next release that includes Studio; the owner decides when. Take each off when it's released.
- "Studio: Create-a-Sim view opens where the game's own camera does for each age, toddlers included, zooms in and
  out as far as the game's, and is kept with a saved scene."
- "Studio: changing a photo Sim's hair colour keeps their hairstyle, in the new colour."
- "Studio: a photo Sim put in the game with no hairstyle chosen goes in with the one Studio shows, never a hat."
- "Studio: Babies lists photo Sims as parents and opens their possible child in Scene."
- "Studio: Scene's View has Game portrait, framed as the game frames a Sim's saved portrait."
- "Studio: short grey hair in a photo is found, so an elder's crop gets a matching hairstyle."

## What's new lines ready (3D plan, A: dances and copying from video)

For the next release that includes Studio; the owner decides when. Take each off when it's released.
- "Studio: Dance as the game does, in Animate's Dances: the game's own rave, couples, slow, close, classic, slap,
  goofy, fire, poplocking, hula and hobby practice dances, each move picked as the game picks it, with a dance skill
  to set. Shy Sims dance the shy moves, and dancers near each other turn and step together."
- "Studio: Sims blink at the same moments every time a scene or music video is made, and lip sync is worked out from
  the sound before it plays, so a recording comes out the same each time."
- "Studio: copied movements in the Sims' style join, and switch between the game's moves, with the game's own fade."
- "Studio: music videos show the scene's camera effects, captions and speech bubbles."
- "Studio: copying a dance in the Sims' style in Scene puts its poses on the song's beat, as music videos do."
- "Studio: dances copied in the Sims' style move more briskly, holding each pose before moving on, as the game's own
  dancers do."
- "Studio: a partner dance can no longer move the wrong Sim if you press Undo while it's getting ready."
- "Studio: a couple from a scene made before Studio 1.04 is no longer left out of place if the scene is saved while
  it's still opening."
- "Studio: putting a baby in the crib or lifting one out no longer makes the baby or the Sim carrying them jump when
  it starts or stops."
- "Studio: camera points and music videos made with the Create-a-Sim camera show the face at the size you saw it."
- "Studio: if carrying a baby can't start after lifting them out of the crib, Studio no longer stays stuck playing."
- "Studio: choosing another move while one plays carries on from where the Sim is, with no snap back while the new
  one loads."
- "Studio: wedding guests stand where their faces show beside the couple's heads, not behind them."
- "Studio: two copies of one Sim dancing as the game does no longer dance exactly in step."
- "Studio: candle flames and other moving textures in a music video move at the video's own speed."

## Waiting on a later turn (3D plan A: dances)

- **Sims-style heads still slower than the game's** (1.06, STAGE_LEDGER): with the pace at 0.5 (on, the owner's
  choice) a copied head turns at 106 degrees a second against the game's 154. The rest comes from the matched game
  moves, which keep their own timing; speeding those up would play the game's moves faster than the game does, so
  it's left.
- **Quick sits under 1.2 s** (README Known issues): no clip to measure a change on. The CDC chair-stand clip's sits
  all last 27-32 frames (1.8-2.1 s, all copied seated); the only shorter seated run on the clips at hand is Hiplet's
  misread (8 frames at 32.2 s, a dancer on her toes seen from behind). The hips' drop doesn't tell them apart (hip
  height over leg length: Hiplet's misread 0.72, the real sits 0.80-0.89), so the 18-frame rule stays.
- **Part 3A items not reached in plan A's turn** (each needs a full Vroom Vroom remake, a new song or new clips):
  quick sits under 1.2 s (README Known issues), game moves stretched to land on the beat, dancers crossing in a
  shot, the people search's 1 in 6, the dark shot at 1:48, Sims drawn 3% short, the held-out song, and 1.02's
  facing carry on a full remake (quick sits and peak speeds: above). Copy from video's hard cases (a limb pointing at the camera, people half out of
  the picture, fast spins, walking away) need clips: a close-up dancer filmed from behind wasn't found on
  Wikimedia Commons in a first search.
- **Tried, not adopted: the closest match for questions left unanswered** (music videos). A button gave each
  performer still asked about to the closest person in that shot. On Vroom Vroom's 143 questions (labels from the
  hand-checked 0.84 make), the performer wasn't in the shot for 94; where they were (49) the closest was right 36
  times. So it would put the right person in 36 of 143 and a wrong one in 107: leaving them out stays the rule.
  Worth trying again only with a test for "not here" that beats the present cal.lo bar.
- **Children's dances:** the game has its own child clips (`c-solodance-*`, `c2c-slowdance-*`), but Scene's moves
  list doesn't offer children at all yet; add them with the moves list for children, not before.
- **The rave's electric sphere and the fire dance's sticks:** the clips play, but Studio has no sphere object and
  draws no sticks or flames, so a fire dancer's hands hold nothing.
- **Tired dancing:** the game lays a tired face over rave moves when Energy is under 25; Scene has no Energy setting
  to take it from.
- **Music video performers mouthing the song:** the plan asked for lip sync worked out from the song so a music
  video's Sims mouth the words. Not done: Part 5 leaves sound-driven lip sync for singers as it is (its correlation
  with a singer's mouth was about 0), and Copy face already moves each performer's mouth from the video. Lip sync
  from a Sim's own sound is now worked out before it plays (the same every time); the owner decides whether
  performers should also mouth the song, with Copy face off.
- **Each Sim's own dance skill from the save:** the setting is for the whole dance; the save's hidden dance skill
  token isn't read by the tracker yet.

## Waiting on the owner or a later turn (3D plan B)

- **Hair made to the photo (D3, `PHOTO_HAIR_SHAPE`, off): tried, not adopted.** The owner's blind round (12 Dec 2026,
  58 answers) came out 27 to 28 with 3 can't tell: no difference, and the owner said the pairs all looked the same.
  It stays off. The owner also found some of the closest hairstyles picked for a photo "not that accurate", so a
  better hairstyle pick (not bending the shape) is the thing to work on if hair is looked at again.
- **Fit or fat body kept in the game:** a saved Sim's AGED fitness and the fat body are new fields written into the
  game, so each needs its in-game test on the Legacy copy first (the game's turn was taken by other chats on 11 Dec),
  and a fit-and-fat Sim can't be made in normal play.
- **Skin tone from the game's colours for darker skin, body shape from full-length photos, custom skins from test
  skins:** approved downloads, not reached in plan B's first pass. The owner asked (12 Dec 2026) for custom skins and darker
  skin tones to come next, after 7.84. Each needs its labelled set (darker-skinned
  portraits with known tones, full-length photos labelled thin, average, heavy and fit, one or two test skins from
  Mod The Sims), saved in its own folder with hashes and licence.
- **Earrings, eyeshadow and blush from the photo:** eyeshadow and blush readings didn't separate made-up faces from
  bare ones (0.70); earrings need 40 or more labelled photos to judge (0.70c has under 40).
- **Look-alike scores on GameFaces:** left on the old face model (reason in STAGE_LEDGER, "3D plan B"); moving it
  re-ranks every pair and nothing measures whether the new order is better.

## What's new lines ready (3D plan Part 7: the 3D screens; approved by the owner 12 Dec)

- "Faces and Babies have their own places in the side bar, under Studio, with Scene beside them. Each opens
  straight to its own part."
- "Faces keeps its choices beside the face. Pose in Scene takes them to Scene, and Their children opens Babies once
  you've picked a second Sim."
- "Babies shows the chances as soon as you choose a couple, and makes their children in 3D when you press Show their
  children in 3D. After that, each couple you choose gets theirs by itself, which you can turn off under More."
- "The bigger view shows a bar while the whole body loads. Face the front is now Starting view."
- "The old Photo studio is gone: Scene does everything it did, and more." (it was only seen with Studio off)
- "Scene's top bar fits on one row and its panel is always there; in a small window the panel sits under the
  picture." (Studio)
- "Add… is one box for Sims, households, photo Sims, pets and furniture." (Studio)
- "Setting lists your neighbourhood's lots, and a lot is used as soon as you pick it. Where it stands and which way
  it faces can be changed afterwards." (Studio)
- "Moves plays a dance or move on every Sim you've selected, in step." (Studio)
- "Copy from a video brings dances, moves and music videos together in one box." (Studio)
- "A Sim from a photo shows its steps, and stays open after saving so you can put them in the game next." (Studio)
- "A camera pose sits or stands the Sim as it was taken, on a free seat in the scene when it needs one." (Studio)
- "A baby's crib can be added in any of the game's crib styles from On furniture." (Studio)

## What's new lines ready (Part 8: small fixes)

For the release that includes Part 8's small fixes; the owner decides when. Take each off when it's released.
- "Error messages now say what couldn't be done and why, and stay until you close them. Most have a Try again
  button where the problem shows."
- "Back up now tells you when the backup is done, or why it couldn't be made."
- "Esc closes the open menu first, and the keyboard stays where it was after a change in Rotation, the Timeline and
  challenges."
- "Back says where it goes: a Sim's name, a household or Versions & backups."
- "Today's and Rotation's plans count a repeated want once ('Gain a point of Skill ×2'), and 'Earn $' now reads
  'Earn money'."
- "TS2 Extender and the Live link are found in one place, the Live panel, and the tracker no longer points to
  Custom content for them."
- "The words match everywhere: Set aside for custom content, Switch to for versions, old saves you kept, Family Bin."
- "The phone view explains the rotation numbers, words its errors plainly and clears the list while another
  neighbourhood loads."

## What's new lines ready (Part 8: batch 1)

For the release that includes Part 8's first batch; the owner decides when. Take each off when it's released.
- "Health check is now the Save check, and Custom content is the Downloads check. Find anything still finds the old
  names."
- "Sims' missing custom content moved to the Downloads check. A Sim's page links to it from ⋯."
- "The Downloads check says 'Empty the set-aside folder' and 'Copies of your mod list' instead of 'backups'."
- "Right-click a Sim in the table, or press Shift+F10, for a short menu: their page, Looks, Heir, a note or their
  household."
- "When a search finds only Sims who aren't listed, such as townies, the table offers Show them."
- "Long hints are shorter, with More about this for the rest."
- "Menu and column headings are no longer in capitals."
- "A Sim's History has a plain link for history from old saves you kept, instead of a ⋯ menu."
- "Rotation's 'In a spreadsheet' now opens Import…, with the household order and round already ticked."
- "Find a partner keeps the list higher up: the attraction and turn-on lines moved into its ? button."
- "Settings covers the table on screens narrower than about 1600 pixels, so its pages have room."
- "In a narrow window the main page points to the phone view, once. Its × hides it for good."
- "Error messages keep the reason's own words and say 'Couldn't' and 'Try again' once."
- "Change founder keeps your founder until you choose a new one, and Undo goes back to the old one."
- "Wants with an amount of money show it: 'Earn §5,000' rather than 'Earn'."

## What's new lines ready (Part 8: batch 2)

For the release that includes Part 8's second batch; the owner decides when. Take each off when it's released.
- "Fewer emoji: buttons, headings and messages use words or small icons. Looks, heir, challenge, goal and warning
  marks stay."
- "Notes typed in the game now start 'From the game:'."
- "TS2 Extender and the Live link are installed, updated and undone in Live only. The Save check, the Downloads check
  and Settings link there."
- "The Album shows each day's pictures in one row, so the photos start higher."
- "Pointing at a neighbourhood in the switcher shows a shorter card: its areas, backups and other versions, with a
  button for Versions & backups."
- "Back up now shows how far it has got, and the bar says your game isn't changed."
- "If TS2 Extender is installed on a copy it doesn't work with, or a change to it was interrupted, the Save check and the
  Downloads check say so too, and Live shows a badge."
- "The Downloads check's top bar is tidier: sections are under Go to, and Look inside every file is under ⋯."
- "Show them is for that search only: clearing the search puts Show back as it was."
- "An opened More about this in Live stays open while Live updates."
- "A Sim rated from Similar faces gets Rate pretty in their row menu, not Clear."
- "A running check of the Sims' custom content keeps its progress when the Downloads check redraws, and follows a
  switch to another neighbourhood."

## What's new lines ready (Part 9: audit fixes)

For the release that includes the Part 9 audit fixes; the owner decides when. Take each off when it's released.
- "Editing a challenge no longer forgets a goal a save has just met, so the Timeline doesn't show it twice."
- "A damaged relationship in a save no longer shows in the Timeline as best friends (or love) ending and starting again."
- "A game event from the Live link goes to the Sim living there now, not one who left with the same number."
- "The Save check after each save is quicker: it reads again only the neighbourhoods that changed."
- "Switching neighbourhood with the map open closes the map, so it can't open the other neighbourhood's households."
- "While you play with the Live link on, a Sim's page keeps your place, its ⋯ menu and a box you're typing in."
- "The phone view no longer shows the neighbourhood you just left for a moment after switching."
- "A restore cut short by a power cut can no longer lose a neighbourhood: the tracker finishes it before any other change, and if it finds two, it keeps the one that was replaced as a stored version."
- "Clear out older kept backups goes on past a file the Recycle Bin won't take, instead of stopping."
- "An update that Windows won't let install says so plainly, and a later problem in that session is no longer taken for an update restart."
- "Undo of a TS2 Extender install keeps folders you already had, such as an empty Downloads folder."
- "If the game is started while Windows asks for permission, TS2 Extender isn't installed or undone, and nothing changes."
- "An Undo of TS2 Extender cut short by a power cut no longer leaves 'interrupted' showing for good."
- "Being offline when getting TS2 Extender ready, or a file held by antivirus, is now said plainly."
- "An Ultimate Collection in a folder with 'Legacy' in its name gets TS2 Extender's Ultimate download."
- "Undo of custom content finishes even when the Recycle Bin won't take the change set's folder: it's kept, and the message says where."
- "Undo, Everything works and Load order say plainly why they stopped (no space, the Recycle Bin, the game opened) instead of 'bad request'."
- "Putting custom content back into Downloads (updates, the Mod archive, a copy of your mod list) always leaves the 1 GB the game needs to save, checked before the first file."
- "An update keeps the old file in place until the new one is copied and checked."
- "An update you picked for a file from a site other than Mod The Sims changes only that item's files."
- "If the tracker can't find where The Sims 2 is installed, the Downloads check says so instead of calling the game's own meshes missing."
- "What is it? on a damaged custom content file says it couldn't read it, without using lots of memory."
- "Studio doesn't put a recolour or a photo Sim into the game while a file in Downloads can't be opened (for example, one that's online-only in OneDrive), as it couldn't rule out a clash with it. The message names the file."
- "After an Undo, Studio lets you put the same recolour into the game again."
- "Studio's Undo and music videos say plainly why they stopped (not enough space, a video no longer kept) instead of 'bad request'."
- "A video from a link now stops after five minutes in all, even when a website is slow to start sending it."
- "Opening Scene in another neighbourhood no longer loses your last scene: it says which neighbourhood it's in, with Open it."
- "Scene draws a Sim as they are in the latest save, after they grow up or change in the game."
- "A scene with many partner dances or pair interactions no longer fails to save."
- "A music video's first frames show a lot's ground paint, and a speech bubble no longer points the wrong way when a Sim's head is behind the camera."
- "In Whole body and Scene, a Sim's neck no longer shows a tear after the tracker has been left idle for a while."
- "A Sim's page shows their aspiration level at the last save, in the same words as Live, and so does the household page."
- "Permanent platinum shows beside the Lifetime Want once it has come true, and Views has a Permanent platinum list."
- "A Sim's page shows how many Sim days old they are, and an Age in days column can be ticked under Columns."
- "Wants such as 'Buy at least 10045' read 'Buy something pricey': the number isn't known to be money. Money wants keep it ('Earn §5,000')."
- "The tracker's daily data copy is written to the disk before it's named, so a power cut can't leave a half-made copy."

## Waiting on a later turn (3D plan C: lots)

- **Doors with two leaves, and the grandfather clock:** the game's door clips key only the right-hand leaf, so
  French, sliding and closet doors keep still (their own clips, such as o-slidingdooropen, weren't tried). The
  clock's pendulum is weighted to a joint by number and nothing found names which node that is (1.05).
- **Things the game moves only while used, and textures that turn or grow:** sprinklers, stereos playing, TVs
  showing a channel and fireplaces burning need the game's state for each, which a lot's records don't say plainly;
  a material's TfAnimRot and TfAnimScale (the game's stdmatuvanimation set) aren't drawn.
- **Things standing in another thing's slot (candles on a table, a vase on a shelf):** their records say where they
  stand on the thing they're in, not on the lot, so they're drawn at the lot's corner (found 11 Dec; drawn so before plan C).
  Each needs its container's slot (its record's slot and parent fields, not read yet).
- **Lamps lighting the room:** at Sunset and Night a lot's lamps take the game's lit pictures (1.05), but the page's
  lights are the scene's own three or four, so a lamp doesn't brighten what's round it.
- **Recolouring a lot's things, and the lot's own catalogue in Add furniture:** a thing's recolours are its MMATs
  (per mesh part); a menu for a thing taken into the scene is the natural place. Not started.
- **Two Sims in one hot tub, and the sunken tub:** the second Sim's place in the game's hot tub pair clips isn't
  decoded; the sunken tub's seats are at floor level, under a lot floor that isn't cut for it.
- **Lots' hidden things:** a busy lot draws its things up to a triangle budget (LOT_TRIS) and leaves the rest out
  (360 of 750 on 113 Wright Way); which to leave out is first come, not nearest the scene.

## Waiting on downloads

Each of these needs every fix it covers downloaded once, to read its fingerprint. Downloads need the owner's OK,
file by file (say what the file is, where it comes from and roughly how big it is).

- **I-CC9: fixes made for the other edition.** Warn when a fix made for the other edition (Ultimate or Legacy) is
  in Downloads, using the masterlist's per-edition fixes and the known-mods list (`knownmods.py`).
- **I-GF2: spot the recommended fixes.** Recognise each fix in `gamemods.RECOMMENDED` by its contents, including
  the wrong version for the game. Sim Shadow Fix and Abduction Reaction Fix are Downloads packages, so they would go
  in `knownmods.py`. Object Limit Fix is an `.asi` file in TSBin whose name isn't published. Body Shop Installer
  probably leaves a Body Shop folder (CSBin) in the Legacy Collection; check on a copy that has it.

- **Gameplay mods by name:** recognise Story Progression (LazyDuchess; from her Discord), Visit Other Sims (Chris
  Hatch) and Visible Hood FX (Spockthewok) in `knownmods.py`, by their contents. (Apartments and Shopping on the Same
  Lot is known since 7.31; Fix Subhood Selection is UI files only, which the check doesn't read.) None of them changes what the tracker reads, so this only adds
  their names and notes to the custom content check.

- **Import more spreadsheet kinds** (from the 7.56 audit): SimPE's exported Sims file and Pleasant Sims' Extended
  sheet. Needs a sample of each to test with; worth it only if the owner uses either.
- **Part 5 of the 3D plan (closing pass):**
  - "Relaxing in bed is back for children and toddlers, at their size, in Scene and Whole body." (Studio 1.06)
  - "An animation that plays once ends on its true last pose, the one the game holds, rather than a frame early."
    (Studio 1.06)
  - "A hand held against the Sim's other hand lands on it, and a hand a sofa pose holds on the thigh keeps its
    place there." (Studio 1.06)
  - "The bigger view carries on an animation when it's drawn again, rather than starting it over." (tracker)
  - "An elder past the end of their age bar shows “no Sim days left”, and Live calls an aspiration meter at −99 or
    lower Failure." (tracker)

## Photo studio: in the Studio plan

These came from the 3D faces work after 7.79 and are in the Studio plan (kept outside the repo); each is taken off
here when it's built. Already built in Studio's Scene (hidden from releases until Studio is ready): seated knitting,
furniture styles, the dining set, rooms with soft shadows, using furniture, Sims lying on one side in bed, and posing
pets.

- **Built in Studio's Scene since:** the playful cuddle in bed ("Play in bed", 0.38, laid over relaxing in bed);
  children and toddlers together (0.36-0.37, each skeleton's own scale); babies, and carrying them (0.96); Sims with pets (0.37: praise, scold,
  play and more); pet faces in those interactions (0.82); knitting needles, a bowl and spoon in the hands of Sims
  using furniture (0.91); hands placed on furniture where the game holds them (0.93); a posed pet's own expressions (0.94); holding pets (0.97); picking pets up and putting them down (0.98). They come to the classic Photo studio with stage 2.- **Part 5 review, left for the Part 7 decision:** the Studio-off Photo studio snaps both Sims to their stance when
  another interaction is chosen while one plays, and a fade cancelled within 233 ms (Stop then Swap roles) leaves
  them half-blended. No player sees it since 7.83; fixed if the owner keeps it in Part 7, gone if it's retired.
- **Part 5 review, small:** Play again in the bigger view restarts a running face animation from its start. Studio's
  "Stand them up to dance" message stays up after the Sim is stood up (errors stay until closed). Standing a seated
  Sim up inside the chair is in Studio's Known issues.

## Waiting on game research

- **Open for Business takings and pets' learned commands in Live** (7.56 audit): which person data or simulator
  globals hold them while playing isn't known yet; read the game's ObjectScripts.package first, then check in game.
- **An index type other than 1 or 2** (G8 follow-up, side finding): the decompile suggests the game reads such
  entries from no memory at all and crashes, but Ghidra's view of that spot is unreliable. The check says "may
  crash"; a debugger check in the game would settle it.
- **Elder lifespans before the tracker** (Part 6): `db.grew_before` skips elders because the first reading's row
  keeps only the countdown, not each elder's own bar (10-19 days plus an aspiration bonus). Keeping `age_bar` in the
  stats rows would let it count an elder's grow-up back too. Predicting an adult's elder length needs the game's
  "OBJD field 14" (the research takes it as the Sim ID's low word; Husbandtest's 26 fits 19 + 7 for gold, but the
  premade townie elders don't follow it), so it waits for an adult-to-elder check in the Legacy game.
- **An elder's death of old age, read back from a Legacy save** (Part 6, item 3): the move, a birth (twins), a
  grow-up and three deaths were read back on 11 Dec, but the deaths were of hunger (the household was left at full
  speed); Dora Ottomas would have died of old age two Sim days later. An old-age death and an adult becoming an elder
  are best done with the owner at the PC, feeding the family.
- **A household moving house isn't in the Timeline** (Part 6, item 3): moving the Ottomas household out of the
  Family Bin onto lot 107 logged only its money (§35,642 → §5,353, the lot's §30,289 price, exactly right). The
  tracker reads the new lot, but logs a move only when a Sim changes household. A household "moved to <lot>" row
  (and "moved to the Family Bin") would need a new kind of change in `db.ingest` and `diff_snapshots`, and a check of
  Rotation's "played" rule, which counts a household that moved.
- **A single neighbourhood's first read has no percentage of its own** (Part 6, item 9): 0.1-2.8 s each on this
  PC's warm disk, longer on a slow disk (the 7.59 friend). A per-file share from `sims2data.load_neighborhood` would
  need the shared save reader changed, so it waits for a proof that Studio's output stays the same.

## Chosen by the owner (12 Dec 2026, Part 9; built, not released yet)

From the Part 6 research (notes G1-G6) and Part 8. Proof: `tools/expected/part9-owner-choices.txt`.
- **The aspiration meter from the save** (person data 160): "Aspiration level: Gold (at the last save)" on the Sim's
  page and an "Aspiration: ..." line per Sim on the household page, in Live's own words and thresholds (`aspWord`).
- **Permanent platinum** (person data 84, value 0x2, not 0x4 as first written: the game's flag 2 counts from 1, and
  0x4 is part of a vampire's 0xC; see the README): "Permanent platinum" beside the Lifetime Want, and a Permanent
  platinum view and filter. No Sim in the Legacy copies has it yet: an in-game check (fulfil a lifetime want in the
  Legacy copy, save, and look for 0x2) would confirm it.
- **Age in Sim days** (person data 92 with the countdown and the bar): "52 Sim days old" on the Sim's page and an Age
  in days column, off at first. Left out where person data 92 isn't the game's own sum for the stage (many premade
  Sims) or the countdown is out of range.
- **Amounts and categories in want names** (moved from "Waiting on game research"): "Buy $category at least $$int"
  holds a value such as 10045 that isn't known to be money, so the owner chose to leave such numbers out ("Buy");
  real money wants keep "§N" ("Earn §5,000").

## What's new lines ready (game stability check, approved by the owner 12 Dec)

For the release that includes the game stability check; the owner decides when. Take each off when it's released.
- "Game stability, at the top of the Downloads check and in the side bar: the memory limit, pink soup and graphics
  memory for your copy of the game, each saying how sure it is."
- "After a crash, the tracker explains it from the game's own crash report: where it happened, how much memory was
  in use, and which files arrived in Downloads the day before, with Set aside and Undo."
- "Today shows a card after a crash, and the Save check says when the last crash was in that neighbourhood."

## Game stability check: later, each only with the owner's yes

The design is in `docs/STABILITY_PROPOSAL.md` (mock-ups in `docs/stability-proposal/`); the research with every
source is `stability-research.md` in the plan chat's shared notes folder.
- Object error logs (`ObjectError_<lot>_t<n>.txt`; layout to check on the Legacy copy first).
- The Legacy Collection's crashpad dumps (where they go wasn't found).
- Fixing graphics memory or the 4 GB flag for the player (writes game files, so CLAUDE.md "Safety" applies).
- Memory in use while playing, read from Windows.

## Parked by the owner

- **I-GF4: corruption fixes and the lot cleaner** (left out on 3 December 2026). If wanted later: install a file the
  owner downloaded, checked against its fingerprint, into Downloads, with Undo. Most of these fixes are on
  moreawesomethanyou.com, which was down when checked.
- **X4: checks on GitHub** (left for now on 3 December 2026). Run the source checks and tests on GitHub on every
  push, and GitHub's CodeQL security scan for the Python code and the page. Releases would still be made on the
  owner's PC.
- **Studio: the player's video on TVs in the game** (set aside on 10 December 2026, after the first in-game test). The
  plan was option A of `studio/research/TV.md`: a small AVI in one of the channel folders the game made in the user
  folder (`Movies\Broadcast\TvMusic` and so on), recorded and undone like songs. What the test found on the Legacy
  copy: two 10-second test clips at 128 x 128 and 15 frames a second, one uncompressed and one Microsoft Video 1
  (16-bit), both with 22,050 Hz PCM sound. Both played in Windows' own AVI reader. In game, a TV switched to
  SimStation Dance showed a plain grey screen. Only the first clip by name (the uncompressed one) can have been tried,
  so Microsoft Video 1 is still untested in game. The game imports AVIFIL32 and MSVFW32, so it reads AVIs through
  Windows' video codecs, and an uncompressed clip has none. Next steps if it's picked up: try the Video 1 clip alone,
  then a few seconds of the game's own video capture (VP6) in the same folder, to tell a format problem from a folder
  the game doesn't read. The in-game channel menu lists SimStation Sports, Sims Broadcasting Network (SBN),
  KidsTube, SimStation Dance and The Yummy Channel; the workout channel is only reached through Work Out. The
  prototype writer and checker are not in the repo.

## Not doing

Checked against 7.21 on 3 December 2026.

| Idea | Why not |
|---|---|
| I-DB3: index plays by time | Only used once per console note; a full scan takes a few milliseconds |
| I-SR3: drop unpacked resources after reading | The health check reuses that data straight after; at most two packages are held |
| I-SR1: one strict reader for record loops | Already covered: every record loop has its own bounds checks |
| I-SV1: keep the compressed page | 11 ms, and only when a window opens |
| I-SV2: swap the page cache in one step | Already done |
| I-SV3: cache the neighbourhood list's reads | The slow part is already cached; the rest is a few folder listings |
| I-SV6: tidy the old-copies work folder | Already done |
| I-SV7: one claim helper for background jobs | Every job is already claimed safely under a lock, and the rules differ |
| I-EX2: check the admin helper's checksum | A check by the same writable code protects nothing; Windows' permission prompt is the real gate |
| I-GH2: warn about an unpatched disc copy | Needs an unchecked table of patch versions, where a wrong entry would warn falsely |
| I-FE2: the 2,000-entry limit | Needs 2,000 separate clicks; not reachable in practice |
| I-PG2: neighbourhood name in Undo | Undo already names the neighbourhood when it matters (after a switch) |
| Studio: rave moves fixed by the seed with several dancers (1.06 review) | Who's near is read where the others are at that moment, as the game reads it, so it depends on when each clip arrives. Nothing replays a dance from its seed (each dance gets a new one), and fixing it would mean holding the quicker dancers back or reading where the others were a move ago |
