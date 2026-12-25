# Part 7: the 3D screens, surveyed and a proposed layout

Steps 1 to 3 of Part 7 of the 3D plan: what's on the 3D screens today, how long the common jobs take, and a proposed
layout shown as mock-ups. **Built, 12 Dec 2026**, as the owner decided the day before. It's kept for its reasons; what's true
now is in [studio/README.md](../studio/README.md).

- Surveyed on `plan-7-screens`, cut from main at 710051f (11 Dec 2026), Studio 1.04.
- The main journeys were run on a scratch copy of the saves (Studio switched on, port 8833) in a 1024 by 768 window.
- The before pictures are that window, scaled to 800 by 600 by the browser pane. The after pictures are static HTML
  mock-ups in [`part7-mockups/`](part7-mockups/), drawn with the app's own colours, fonts and controls, and
  screenshotted at the sizes shown.

Contents: [1. Which screens a player sees](#1-which-screens-a-player-actually-sees) ·
[2. Inventory](#2-inventory-every-control) · [3. Journeys](#3-journeys-clicks-today-and-after) ·
[4. The proposal](#4-the-proposal) · [5. Mock-ups](#5-mock-ups-before-and-after) ·
[6. Problems found](#6-problems-found-on-the-way) · [7. For the owner to decide](#7-for-the-owner-to-decide) ·
[8. Not checked](#8-what-i-couldnt-check)

## 1. Which screens a player actually sees

Since 7.83 every released copy has Studio switched on (`studio/switched-on.txt`, written by the release build), so
players only ever see Studio's screens. `shell.js` changes the tracker's own 3D screens from the outside:

| Tracker's own screen (Studio off) | What a player sees (Studio on) |
|---|---|
| Side bar: **3D faces** (F) and **Baby planner** (B) | Both hidden. One **Studio** button (D) with a "…" menu of its parts. F and B still work but nothing shows them. |
| **3D faces** panel with Side by side / Their children chips | **Faces** panel: the chips are removed. Part tabs Faces · Babies · Scene are added, plus Open in Scene and Their children. |
| **Baby planner**, with a "Show 3D faces" teaser that jumps to 3D faces | **Babies**: the same planner with the 3D children strip inside it, part tabs, and Open in Scene. |
| **Photo studio** (a lightbox from 3D faces) | **Gone.** Its only button is removed, so it can't be reached. Scene does everything it did. |
| **Bigger view** (lightbox: Whole body, Body pose, Animation, Face) | The same, from Faces and from the Babies strip. |
| Sim's page: **See in 3D** | See in 3D (opens Faces), plus **Pose in Studio** (opens Scene). |
| — | **Scene**: a full-window editor in its own browser window (or in the page if a window can't open). |

So the Studio-off layout, and the Photo studio in particular, is kept and tested but never seen by players.

## 2. Inventory: every control

How often it's likely needed: **often**, **sometimes** or **rare** (my judgement from what the screen is for). Tooltips
are given word for word; "none" means no tooltip. Line numbers are in the files named in each heading. Fold names are
in italics.

### 2.1 Side bar and entry points (index.html, shell.js)

| Control | Where | What it does | Tooltip | How often |
|---|---|---|---|---|
| Studio (D) | Side bar, after Relationships | Opens the part used last: Faces, Babies or Scene (Scene in a new window) | Faces, babies and posing Sims for pictures (D) | often |
| … (Studio's parts) | Beside Studio | Menu: Faces / Babies / Scene, each with a line of help | Studio's parts | sometimes |
| 3D faces (F), Baby planner (B) | Side bar | Hidden with Studio on; the keys still open them | Any Sim or pet in 3D, and a couple's possible children / What two Sims' children could look like | (hidden) |
| See in 3D | Sim's page actions | Faces with this Sim | {first}'s face in 3D, as the game saved it | often |
| Pose in Studio | Sim's page and household page | Scene with this Sim or household | Pose {first} in Scene / Pose the household together in Scene | sometimes |
| Baby planner › | Sim's page, relationships | Babies with the pair | none | sometimes |
| Their babies in 3D | Relationships, couple rows | Babies with the pair, 3D started | Their possible babies in 3D, in Studio | rare |
| Studio pictures: picture, Open the scene, Remove (Undo in the message) | Sim's page | Kept Scene pictures | Open the scene this picture came from / none | rare |

### 2.2 Faces (index.html `renderFacesPanel` 7074, shell.js 195)

| Control | Where | What it does | Tooltip | How often |
|---|---|---|---|---|
| Faces · Babies · Scene | Actions row | Switch part, taking the Sims shown | the parts' help lines | sometimes |
| Neighbourhood list | Actions row (2+ neighbourhoods) | Another neighbourhood's Sims | Show another neighbourhood's Sims | rare |
| Open in Scene | Actions row, primary | Scene with these Sims (same as the Scene tab) | Pose them in Scene / Pose them together in Scene | sometimes |
| Their children | Actions row (two Sims) | Babies with the pair (same as the Babies tab) | {A} and {B}'s likely children | sometimes |
| Sim | Top left | First Sim or pet; the face loads by itself | none | often |
| Beside them (optional) | Top right | A second Sim | none | often |
| Whole household | Under the pickers | Everyone in the household | Everyone living in {first}'s household | sometimes |
| *Clothes*: outfit list (6 kinds), Other outfits | Card | Outfit kind; another outfit | none / Other outfits of the same kind, or their own saved one | sometimes |
| *Face*: Expression (19), Head pose (5) | Card | Portrait expression and head pose | none | sometimes |
| *Open*: ⤢ Bigger view; ⤢ on each face; double-click a face | Card | Bigger view | See a face big, head to toe, posed and animated / Bigger view | often |
| Drag a face | Picture | Turns every face | — | often |
| Photo studio | Card | Studio off only (removed with Studio on) | Pose them for a picture | — |

### 2.3 Babies (index.html `renderBabyPanel` 6866, `f3dHtml` 6939; shell.js 222)

| Control | Where | What it does | Tooltip | How often |
|---|---|---|---|---|
| Faces · Babies · Scene, neighbourhood list | Actions row | As in Faces | as in Faces | sometimes |
| Open in Scene | Actions row | Parents and this possible child in Scene | Pose them with this possible child in Scene | sometimes |
| "For parents from two neighbourhoods…" + Open Scene | Top hint (2+ neighbourhoods) | Opens an empty Scene | none | rare |
| One parent / The other parent (with "My photo Sims") | Top | The pair | none | often |
| Couple chips (6) + "+ N more couples" | Under the pickers | Picks a household couple | none | often |
| Jump to: 3D faces · Colours · Who they take after · Face parts · Hidden genes · Personality · Good to know | Under the parents | Scrolls | none | sometimes |
| Alien pregnancy: who's carrying? | Status | Two men only | none | rare |
| First-Born fix note: Install TS2 Extender for me…, What TS2 Extender fixes, Check again, I've fixed this another way, What's this? | Banner | Extender and First-Born | none | rare |
| First-Born mode (twice: banner `#fbMode` and Studio's `#studioFb`) | Banner and under the strip | Children as a copy of the eldest | none | rare |
| Show 3D faces | *See their children in 3D* (below the fold) | Starts making the faces | none | often |
| *Child*: Girl or boy, Hairstyle, Outfit kind, Other outfits, **Another child**, Show possible twins | Strip | The child | none / Other outfits of the same kind for the child at every age / Another possible child of the same parents (a hairstyle you chose stays) | often |
| *View*: Expression, Head pose, Real sizes, Create-a-Sim view, ⤢ Bigger view, Save picture | Strip | How the faces show | Show every age at its real size, as in the game / Faces as Create-a-Sim's camera and lights show them / See a face big, and turn and zoom it / Save all these faces as one picture in your Downloads folder | sometimes |
| *Choose who a face part comes from*: one list per part | Strip | Pins a face part to a parent | none | rare |
| Folds: Who they might take after, Face parts, Hidden colours…, A personality like theirs, ℹ️ Good to know, How these chances work; Roll one within the range; life-stage pictures | Below | The genetics detail | mostly none | sometimes |
| Photo-Sim parent card: Open in Scene | Card | Their child in Scene | none | rare |

### 2.4 Bigger view (index.html `f3dBig` 8893)

| Control | Where | What it does | Tooltip | How often |
|---|---|---|---|---|
| *Who*: chips per face (parents, Toddler … Elder, Twin) | Right | The face shown: this is "Through the ages" | none | often |
| ‹ Previous / Next › | Who | Step through faces | The face before (←) / The next face (→) | sometimes |
| *View*: Head and shoulders / Whole body | Right | How much shows | Show the whole Sim, head to toe | often |
| ＋ / －, Face the front, Turn slowly | View | Zoom, reset, auto-turn | Zoom in (+) / Zoom out (−) / none / Turn the face slowly from side to side, as in Create-a-Sim | sometimes |
| *Pose and animate*: Body pose (21; pets 3), Animation (20; pets 15), Play again, Face (26 face animations) | Right, Whole body only (Face always) | Pose, loop an animation, face animation | When an animation is on: Choose None under Animation to pick a pose / Play the animation again from the start | sometimes |
| Save picture | Bottom right | This face as a PNG | Save this face as a picture in your Downloads folder | sometimes |
| ×, Esc, backdrop | Top right | Close | none | often |
| Picture: drag, wheel, arrows, + and − | Left | Turn, tilt, zoom, move along the body | — | often |

### 2.5 Photo studio (index.html `f3dStudio` 7415; Studio off only)

Posing chips; *Pose*: Body pose, Expression, On furniture, Hands (7), handle sets (Head, hands and feet / Whole body /
Fingers) and 12 kinds of round handle; *Together*: With, Interaction, Play / Play again, Stop, Swap roles, Couple pose;
*Scene*: Background (8), Furniture (14 pieces) with Turn, Move and ✕ per piece; *Place and view*: Turn, Move, ＋/－,
Reset view, Front / Side / Top / Close-up; Undo, Reset pose, Save picture. Every one of these has a counterpart in
Scene. Not reachable by players (section 1).

### 2.6 Scene: top bar, menus and left list (studio/web/scene.js `top` 8898, `left` 8927)

| Control | Where | What it does | Tooltip | How often |
|---|---|---|---|---|
| Faces · Babies · Scene | Far left | Back to the tracker's window at that part | none | sometimes |
| Scene title (+ "changed") | Left | The scene's name | — | — |
| Select · Pose · Look | Tools | Select and move / pose with handles / look round | Click to select; drag to move it round the floor (V) / Drag the round handles to pose the selected Sim (P) / Drag to look round the scene (L) | often |
| Undo, Redo | | | Undo the last change (Ctrl+Z) / Redo what was undone (Ctrl+Y) | often |
| View ▾: Front, Side, Top, Close-up, Create-a-Sim, Game portrait, Fit everyone in, Starting view, Follow the selected Sim, *Quality*: Auto, High, Balanced, Light | Menu | Camera and quality | one each, e.g. Look at the selected Sim from the front | sometimes |
| Photo | Make | Photo dialog | Save this picture: size, format and more | often |
| Animate | Make | Shows the timeline bar | Poses on a timeline, played back smoothly | sometimes |
| Record one loop | Make (while something loops) | One loop as a video | Save one run of what's playing as a video | rare |
| File ▾: Save scene, Open or start a scene, Make a music video…, Put a song in the game…, Recolour hair or clothes for the game…, Add from Mod The Sims…, What the tracker put in the game… | Menu | Four of the seven are about the game, not the scene file | one each | sometimes / rare |
| In the scene, Selected | Right (narrow windows) | Open the left list or the right panel as sheets | Show the list of Sims and furniture / Show the settings for what's selected | often at 1024 px |
| Help | | Keys and what's new (titled "Keys") | Every key Scene understands, and what's new (?) | rare |
| Close | | Closes Scene | Close Scene (Esc) | often |
| *Sims*: name rows (click, Shift+click), Hide/Hidden, Lock/Locked | Left | Select, hide, lock | Hide {first} / Lock {name}: a locked one can't be moved or posed | sometimes |
| Add a Sim, Add a household | Left | Dialogs | none | often |
| *Furniture*: rows with Hide and Lock; Add furniture… (14 pieces, a dining set, 2 sectional sofas, From your Downloads) | Left | Add a piece | none | often |

### 2.7 Scene: right panel (scene.js `right` 9154)

**Nothing selected** (heading "Scene", folds, no tabs): *Background*: Background (8, photo booth, Your own picture…,
A lot's picture…), A room with the game's floors and walls…, A lot from this neighbourhood… · *The lot* (with a lot):
Walls (Up / Cut away / Down), Stand on, Show up to, Add who lives here, Put back (n) · *Lighting*: Lighting (6),
Shadows on the floor · *Music*: Choose music…, Starts at, Volume, Hear it, Change…, Remove · *Camera effects*: Look
(5), Bloom, Vignette, Film grain, Letterbox · *Captions and bubbles*: Add a caption / speech bubble / thought bubble,
text, Pointing at, Remove · *Framing*: Frame (5), Rule-of-thirds grid. A clicked lot thing: Make it a scene piece,
Take it away. All rare or sometimes, except Background and the lot (sometimes).

**One Sim** (tabs Pose · Face · Looks · Animate):

| Tab | Controls | Tooltips | How often |
|---|---|---|---|
| Pose | Body pose, Hands (7), Holding, In their (hand), On furniture (only when a piece fits), Turn; joint box (sliders, Reset joint, Same on the other side, Rings); *Quick poses* (Arms 7, Legs 3, Head 6 chips); *Saved poses* (list, Save this pose…, Saved poses…); *More* (handle sets, Mirror as you pose, Let joints bend further than a body can, Reset pose, Copy left side to right, Copy right side to left) | Put this joint back as the body pose has it (R) and a few others; most none | Body pose, Turn often; rest sometimes or rare |
| Face | Expression (19), Look at, *Face sliders* (7), Back to the expression | none | Expression often |
| Looks | Drawn as (dead Sims), Life stage, Outfit, Try on…, Other outfits, Their own, Through the ages; a possible child: Another child, Keep, and add another; a photo Sim: Change their face and colours… | Any installed outfit or hairstyle, custom content too / Another outfit of the same kind / {first} at every life stage, side by side | sometimes |
| Animate | *Poses, dances and moves*: Poses · Dances · Moves chips, Find…, list (8 rows), Hold this moment, Stop, Put it on the timeline · *Sound*: Choose a sound…, Starts at, Lip sync, Hear it, Change…, Remove · *Movement from a video*: Copy movement from a video… (then Another video…, Smooth and fix…, Remove, Starts at) | Keep the pose they're in now, to change by hand / Its poses as timeline poses, from the playhead on / Smooth it, hold still, the floor and planted feet | Dances sometimes; rest rare |
| (all) | Remove from scene | Take it out of the scene (Delete) | sometimes |

**Two Sims**: *Together*: Interaction, Play / Play again, Stop, Swap roles, Couple pose, Their child · *Group*:
In a row, Two rows, Half circle, Family portrait (layout); Family portrait, Wedding, Team photo, Party (group poses);
Everyone looks at the camera · Copy {A}'s pose to the others · Remove from scene. **Three or more**: Group and Copy pose
only (no Together, so no Their child). **Furniture**: Style, Turn, Who's on it (a button per Sim), Remove from scene.

**Timeline bar** (when Animate is on): Play/Stop, the moment slider, Loop, Pose here / Change this pose, Camera point
here, Record a video, *More*: Length, Breathing and blinking, Remove this pose, Remove this camera point, Remove the
copied camera.

### 2.8 Scene: dialogs (scene.js)

| Dialog | Opened from | Controls | How often |
|---|---|---|---|
| Add a Sim | Left list or the empty-scene card | Neighbourhood, Sim (households, townies, ghosts, My photo Sims, pets), A Sim from a photo…, Add | often |
| Add a household | Left list | Neighbourhood, A legacy line-up, a couple with their children, a household: Add each | sometimes |
| A room | Background fold | Floor, Walls, No room, Use this room | rare |
| A lot | Background fold | Lot, Where the scene is (3), Turn the lot (4), Things on the lot, No lot, Use this lot | sometimes |
| A lot's picture | Background list | Use per lot | rare |
| Save scene / Open a scene | File menu, Ctrl+S, empty card | Name, Save as a new scene, Save; Open, ✕ (delete, with Undo), New empty scene | sometimes |
| Photo | Top bar | Size (4), Height in pixels, Format, Keep it with {names} too, Story page (n)…, Add to a story page, Save picture | often |
| Story page | Photo dialog | Title, a caption per shot, Up, Remove, Save story page | rare |
| A sound / Music for the scene | Animate tab or Music fold | Their voice / The game's / Your own tabs; Voice, Mood, Talk for, Play, Use, lines with Play and Use, Earlier/Later, Sounds, Any one, Add a sound file…, Record with the microphone | rare |
| Try on | Looks tab | Tops / Bottoms / Full outfits / Hair, Find, Only custom content, Wear per row, Their own | sometimes |
| A Sim from a photo | Add a Sim | Choose a photo…, Sex, Age, the photo (click another face), Keep the photo…, Name, Skin, Eyes, Hair colour, Brows, Facial hair, make-up (4), Glasses and jewellery (3), Sims-style face, Hairstyle + Find the closest to the photo, Clothes + Find the closest, Body, How closely to follow the photo, Find a closer likeness, 7 face-part chips and their sliders, Save and add to the scene; when reopened: Remove from My photo Sims, *In the game*: Age in the game, Put in the game, Put them in / Cancel, Undo, Hair in the photo's colour…, Clothes in the photo's colour… | sometimes |
| Copy movement from a video or photo | Animate tab, *Movement from a video* | Choose a video or photo…, link + Get it, part start and end, Set start here (I), Set end here (O), Add a cut here (C), cut chips, Speed, Find the people, Pick who to follow…, Keep going in the background, Use the capture helper, The camera stays still; then a list per person, Keep feet on the floor, Hands and fingers too, Their face too, Copy the lighting too, Move like a Sims 2 animation, Copy the camera's moves too, When they turn, Starts at, With movement they already have, Swap … from here, Use | rare |
| Smooth and fix | Animate tab | 6 tick boxes, Smoothing, Fix it | rare |
| Make a music video | File menu | Choose the song's video…, Carry on / Open / Remove per kept video; cast: click a dancer, Played by, Add to the cast, Remove, Find them in every shot, Stop; questions: 1, 2, 3…, Not in this shot, Leave the rest out; options: Copy their hands, Copy their faces, Move like a Sims 2 animation, Keep feet on the floor, Copy the camera, Size, Change the cast, Make the video, Stop; Draw it again, Save to your Downloads folder | rare |
| Put a song in the game | File menu | Choose a song…, Station, Put in the game, Undo | rare |
| Recolour hair or clothes | File menu, photo dialog | Hairstyle or clothes, Colour, Put in the game, Undo | rare |
| Add from Mod The Sims | File menu | Page address, Read the page, files, Get it ready, Install, Cancel | rare |
| What the tracker put in the game | File menu | Undo per item | rare |
| Save this pose / Saved poses | Pose tab | Name, Save pose; ✕ per pose (delete only) | rare |

### 2.9 The same thing under different names

| Thing | Names in use today |
|---|---|
| The 3D faces part | 3D faces (tracker, tours, What's new, Help) · Faces (Studio) · See in 3D (Sim's page) |
| The baby part | Baby planner (tracker, Relationships link "Baby planner ›", "Back to the Baby planner" link seen in Studio) · Babies (Studio) · Their children · Their babies in 3D · See their children in 3D · Show 3D faces · Their child (Scene) |
| Posing Sims together | Photo studio (tracker) · Scene · Studio · Open in Scene · Open Scene · Pose in Studio · Open the scene |
| Saving a picture | Save picture (Faces, Babies strip, bigger view, Photo dialog) · Photo (Scene's button and dialog title) |
| Resetting the camera | Face the front (bigger view) · Reset view (Photo studio) · Starting view (Scene) |
| Facial expression | Expression (lists) · Face (bigger view's face animations, and the Faces card's group) · Sad/Sorrow, Angry/Anger, Scared/Fear, Shy smile/Embarrassed smile between the two lists |
| Body pose | Body pose · Pose (tool, tab, Photo studio group) · Poses (Animate tab chip, held camera poses) · Couple pose · Quick poses · Saved poses |
| "Whole body" | A view (bigger view) and a set of handles (Photo studio, Scene) |
| "Animate" | A top-bar button (the timeline) and a Sim tab (moves, sound, video) |
| Copying from a video | Copy movement from a video… · Copy movement from a video or photo (title) · Movement from a video (fold) · Make a music video… · dancers (File tooltip) / performers (dialog) |
| Putting things in the game | Put in the game (photo Sims, songs, recolours) · Install (Mod The Sims) |
| Family portrait | A layout chip and a group pose, which do different things |

## 3. Journeys: clicks today and after

Counting: every click, choice from a list, file chosen or link typed counts as 1; waiting doesn't. Start: the tracker
open on its main screen, Studio on (as released), a wide window. "Small window" is 1024 px wide, where Scene hides
both its side panels behind buttons. **Run** = walked on the scratch copy; **code** = counted from the code.

| # | Job | Today | After | How it was checked |
|---|---|---|---|---|
| 1 | Look at a Sim in 3D | **2** (Studio, Sim) when Faces was used last; 3 if Babies was; 3 and a window switch if Scene was. From a Sim's page: 1 (See in 3D) | **2** always (Faces, Sim). From a Sim's page: 1 | Run |
| 2 | Plan a baby, with the children in 3D | **4** (Studio, Babies, a couple, Show 3D faces), and a scroll to find the 3D | **2** (Babies, a couple); the 3D starts by itself at the top | Run |
| 3 | Pose two Sims for a picture | **9** (Studio, Sim, Beside them, Open in Scene, click one, Shift+click the other, Couple pose, Photo, Save picture); **10** in a small window | **7** (Faces, Sim, Beside them, Pose in Scene, Couple pose, Save picture, Save) at any size | Run to the Photo dialog (didn't save, to avoid a download) |
| 4 | Make a Sim from a photo and put it in the game | **10** (Studio, Scene, Add a Sim, A Sim from a photo…, Choose a photo, Save and add, Looks tab, Change their face and colours…, Put in the game, Put them in); 11 if the *Photo Sim* fold is shut | **7** (Scene, Add…, A Sim from a photo, Choose a photo, Save and add, Put in the game, Put them in) | Dialog opened; the rest from code |
| 5 | Copy a dance from a video onto a Sim (Sim already in Scene and selected) | **6** (Animate tab, *Movement from a video*, Copy movement from a video…, Choose a video, Find the people, Use); 7 from a link; +1 in a small window | **4** (Copy from a video, Choose a video, Find the people, Use); 5 from a link | Dialog opened; the rest from code |
| 6 | Make a music video (one dancer, no questions asked) | **11** (Studio, Sim, Open in Scene, File, Make a music video…, Choose the song's video, click the dancer, Add to the cast, Find them in every shot, Make the video, Save) | **10** (Faces, Sim, Pose in Scene, Copy from a video, Choose the song's video, click the dancer, Find them in every shot, Make the video, Save) | Dialog opened; the rest from code |
| 7 | Set a scene on a lot (Scene open, Sims selected) | **3** (clear the selection, A lot from this neighbourhood…, Use this lot); +1 for another lot, +1 in a small window | **2** (Scene tab, the lot from the Setting list) | Run (105 Bella Park Road) |
| 8 | Put a baby in a crib (Scene open) | **Not on main.** On `studio-work` (e31d05a, not merged): 5-6 (Add furniture: Crib, Add a Sim, the baby, Add, Pose tab, On furniture); +2 in a small window | **3** (Add…, the baby, On furniture: A crib) | Code (e31d05a); no crib on main to run |
| 9 | Make Sims dance as the game does (two Sims in Scene) | **8** (for each: select, Animate tab, Dances, a dance); about 6 once the tab is remembered. Each Sim dances on their own | **4** (select both, Moves tab, a dance); both dance in step | Run (the Dances list) |

No journey gets longer.

## 4. The proposal

### 4.1 One name for each thing, in both apps

| Today | Proposed, everywhere |
|---|---|
| 3D faces / Faces | **Faces** |
| Baby planner / Babies / Their babies in 3D / See their children in 3D | **Babies** (the part) and **Their children** (the link to it with a pair) |
| Photo studio / Scene / Studio (as a place) | **Scene**; **Studio** stays only as the side bar group's name |
| Open in Scene / Open Scene / Pose in Studio | **Pose in Scene** (the Sim's page, household page, Faces and Babies); **Open the scene** stays for a saved scene |
| Their child (Scene) | **Add their possible child** |
| Photo (Scene) | **Save picture**, as in Faces and Babies |
| Face the front / Reset view / Starting view | **Starting view** |
| Face (bigger view's list) | **Face animation**; **Expression** stays for the still faces, with one list of names |
| Whole body (handles) | **Body** (handles: Head, hands and feet · Body · Fingers · Every joint); **Whole body** stays for the view |
| Animate (top bar) | **Timeline** |
| Animate (Sim tab) | **Moves** (Dances · Other moves) |
| Poses chip (camera poses) | Moved into **Body pose**, under "Camera poses" |
| Copy movement from a video… / Make a music video… | One button, **Copy from a video**, with two choices inside |
| dancers / performers | **dancers** |
| Install (Mod The Sims) | **Put in the game** |
| Family portrait (layout chip) | **Rows by height** (Family portrait stays as the group pose) |
| Background / A room / A lot / A lot's picture | One list, **Setting**: A plain colour · A picture · Your own picture · A room · the neighbourhood's lots |

### 4.2 Getting there: Studio in the side bar

- The side bar gets a **Studio** group with three items: **Faces** (F), **Babies** (B), **Scene** (D). Each opens its own
  part every time.
- Gone: the "…" parts menu, the part tabs inside Faces, Babies and Scene, and "opens the part used last". Today the
  same click can open Faces in the drawer or Scene in a new window.
- Moving between parts with Sims goes through buttons that say what they do: **Pose in Scene** and **Their children**.
- Scene keeps its own window, with Close to leave it.

### 4.3 Faces ([mock-up 1](#mock-up-1-faces-and-studio-in-the-side-bar))

- On top: Sim, Beside them (optional) and Whole household.
- One actions row: **Pose in Scene** (primary), and **Their children**, which is off until a second Sim is chosen. Its
  tooltip says why.
- The card is the face, with its controls beside it:
  - Clothes, Expression and Head.
  - Bigger view and Save picture.
  - **More** for Create-a-Sim view and Real sizes.
- The neighbourhood list moves next to the heading, where the side bar's switch already is.
- A hint names what Bigger view has (whole body, poses, the game's animations), since today nothing on the Faces
  panel says so.

### 4.4 Babies ([mock-up 2](#mock-up-2-babies))

- The pair, then **Their children in 3D** straight under the couple chips. It starts by itself, as Faces does, with
  "Making the faces · n%" in each place until they're ready. There's no Show 3D faces button and no scrolling to find it.
- Child row: Girl or boy, Hairstyle, **Another child**.
- View row: Expression, Bigger view, Save picture.
- **More** holds the rarer controls:
  - Outfit and Other outfits
  - Show possible twins
  - Head pose
  - Real sizes
  - Create-a-Sim view
  - Choose who a face part comes from
- **Pose in Scene** sits on the 3D card, because it takes this child.
- The genetics jump chips and folds follow, as today.
- One First-Born mode tick box, not two.

### 4.5 Bigger view

Its layout stays. Its words follow section 4.1:
- **Starting view**.
- **Face animation**.
- Zoom buttons with words in their tooltips.

It shows "Loading the whole body…" over the picture with progress. In the run, the first Whole body took about
15 s with only a dimmed chip to show for it.

### 4.6 Scene ([mock-ups 3, 4, 7, 9](#5-mock-ups-before-and-after))

- **One row of top bar at 1024 px.** The order:
  - **In the scene (n) ▾**: the list of Sims and furniture, with one **Add…** for every kind of thing.
  - Select · Pose · Look.
  - Undo, Redo.
  - View ▾.
  - **Copy from a video**.
  - **Timeline**.
  - **Save picture** (primary). Its box makes a picture or a video, so it takes over Record one loop.
  - **File ▾**: Save scene, Save as a new scene, Open or start a scene.
  - **More ▾**:
    - For the game: Put a song in the game, Recolour hair or clothes, Add from Mod The Sims, What the tracker put in
      the game.
    - Quality.
    - Keys and help.
  - Close.
- **The right panel is always there.**
  - In windows narrower than about 900 px it docks under the picture instead of hiding (mock-up 9).
  - The "In the scene" and "Selected" sheet buttons go.
  - So does the first-steps strip covering the panel headings.
- **The panel's tabs follow what's selected, and Scene is always the first tab:**
  - **Scene**: Setting, Colour, Light, Frame, then Music, Captions and bubbles, Camera effects, and the lot's own
    controls when a lot is used. No need to clear the selection first.
  - **Together** (two Sims): Couple pose first, then Interaction, Play, Stop, Swap roles and Add their possible child;
    *Arrange them* and *Copy a pose between them* folded.
  - **Pose**, **Face**, **Looks**: as today.
  - **Moves**: Dances (shown first) and Other moves, a Find box and one list. Choosing one plays it on every Sim
    selected, in step.
- **Setting** is one list (mock-up 7). The neighbourhood's lots are in it, and choosing one uses it straight away.
  Where, turn and furniture can be changed afterwards under the lot's controls.
- **On furniture** also offers "Add one and put them on it" (mock-up 8). A baby gets "A crib", other Sims a sofa, bed
  or chair, so the seat is chosen from the one place the Sim is posed.
- When Sims arrive together from Faces or Babies, they arrive selected, with the Together tab open.

### 4.7 Copy from a video ([mock-up 5](#mock-up-5-copy-from-a-video))

- One button opens one box with two choices:
  - **A dance or a move**: a video, photo or link, onto the selected Sims.
  - **A whole song: a music video**.
- Below them, the music videos to carry on.
- Its steps are the same as today's two dialogs.
- Clicking a dancer adds them to the cast with the next free Sim, and their list can change it. That drops Add to the
  cast.
- Changing the cast or an option after movement has been copied asks first, since it throws away up to an hour's work.

### 4.8 A Sim from a photo ([mock-up 6](#mock-up-6-a-sim-from-a-photo))

- A row of steps across the top: Photo · Face · Hair and clothes · Save · In the game.
- The empty boxes say what will show in them. Today they are two black boxes.
- After **Save and add to the scene**, **Put in the game** is the next step in the same box. Today it only appears once
  the Sim is saved and the box is opened again from the Looks tab.

### 4.9 States, keyboard and focus

- **Loading**:
  - Bars that show a fixed made-up percentage (30%, 40%, 50% in Scene's busy bar) become a plain moving bar.
  - Steps that already know their progress show it as a bar, not as text (the photo dialog, Copy from a video).
- **Empty**:
  - Every empty list or box says what goes there and how to fill it: the photo boxes, "No furniture yet", the Setting
    list.
  - "An empty scene" names the Add… button, not "the buttons on the left".
- **Keyboard**:
  - Dialogs give focus back to the button that opened them, and move it to the new step's first control.
  - The music video's numbered buttons say who they are.
  - The Faces pictures can be focused and turned with the arrow keys, as the bigger view's can.
  - The Sound and Try on tabs move with the arrow keys.
- **Focus** stays the app's green ring (`:focus-visible`), shown in the mock-ups.

### 4.10 Words

- Fold headings without emoji: "Good to know", not "ℹ️ Good to know". No ✅ in the First-Born note.
- "Bigger view" without ⤢ on its button. The small ⤢ on each face keeps its tooltip.
- Tooltips of 12 words or fewer. Several are at 12 today and none over.
- "Smooth it, hold still, the floor and planted feet" becomes "Smooth it out, and keep feet on the floor".
- Tour and Help text that still says 3D faces, Baby planner or Photo studio follows section 4.1. Old What's new lines
  stay as written.

### 4.11 Everything still reachable

| Removed or moved | Where it is after |
|---|---|
| Studio button's last-part behaviour, the "…" menu, part tabs in Faces, Babies and Scene | Side bar: Faces, Babies, Scene |
| Open in Scene, Pose in Studio, Open Scene | Pose in Scene |
| Show 3D faces | Starts by itself |
| Second First-Born mode tick box | The one in the banner |
| Photo studio (Studio off only) | Scene (if the owner agrees to retire it: section 7) |
| Record one loop | Save picture > A video |
| Animate (top bar) | Timeline |
| Poses chip in the Animate tab | Body pose > Camera poses |
| Copy movement from a video…, Make a music video… | Copy from a video |
| Background, A room…, A lot…, A lot's picture… | Setting |
| File menu's game items, Quality, Help | More |
| In the scene / Selected sheet buttons | In the scene ▾ and the panel that's always shown |
| Add a Sim, Add a household, Add furniture…, A Sim from a photo… | Add… (in the scene list, and On furniture for seats) |

## 5. Mock-ups, before and after

Each mock-up is a plain HTML page in `part7-mockups/` using `mock.css` (the app's variables and controls). Pictures of
Sims in them are crops of the before screenshots. Lot names other than 105 Bella Park Road are placeholders.

### Mock-up 1: Faces, and Studio in the side bar
Before: Studio's part tabs and Open in Scene, groups labelled Clothes / Face / Open.
![Before: Faces](part7-mockups/shots/before-1-faces.jpg)
After: Faces, Babies and Scene in the side bar; one actions row; the face's controls beside it.
![After: Faces](part7-mockups/shots/after-m1-faces.png)

### Mock-up 2: Babies
Before: the pair, then the 3D below the fold behind Show 3D faces.
![Before: Babies](part7-mockups/shots/before-2-babies.jpg) ![Before: Babies 3D](part7-mockups/shots/before-3-babies-3d.jpg)
After: the 3D children straight under the pair, loading by themselves.
![After: Babies](part7-mockups/shots/after-m2-babies.png)

### The bigger view today
![Before: bigger view, whole body](part7-mockups/shots/before-4-bigger-view.jpg)

### Mock-up 3: Scene at 1024 px, two Sims
Before: at 1024 px both panels hide behind "In the scene" and "Selected", the top bar takes two rows, and the
first-steps strip covers the panel's heading.
![Before: Scene at 1024](part7-mockups/shots/before-5-scene-1024.jpg) ![Before: two Sims](part7-mockups/shots/before-6-scene-two-sims.jpg)
After: one row, the panel always shown, Couple pose first.
![After: Scene, Together](part7-mockups/shots/after-m3-scene-together.png)

### Mock-up 4: Moves, and the In the scene list
Before: the Animate tab and its Poses / Dances / Moves chips.
![Before: Animate tab](part7-mockups/shots/before-7-scene-animate-tab.jpg) ![Before: the list](part7-mockups/shots/before-11-scene-list.jpg)
After: Moves with Dances first, for everyone selected; one Add… in the list.
![After: Moves](part7-mockups/shots/after-m4-scene-moves.png)

### Mock-up 5: Copy from a video
Before: two separate ways in, one in the Animate tab and one in the File menu.
![Before: copy movement](part7-mockups/shots/before-13-copy-movement.jpg) ![Before: music video](part7-mockups/shots/before-14-music-video.jpg) ![Before: File menu](part7-mockups/shots/before-10-file-menu.jpg)
After:
![After: Copy from a video](part7-mockups/shots/after-m5-copy-video.png)

### Mock-up 6: A Sim from a photo
![Before: photo Sim](part7-mockups/shots/before-12-photo-sim.jpg)
![After: photo Sim](part7-mockups/shots/after-m6-photo-sim.png)

### Mock-up 7: Setting, with the lots in it
Before: nothing selected shows the scene's settings; a lot takes a separate box. With a lot in use the Background still
reads "Dark grey".
![Before: nothing selected](part7-mockups/shots/before-8-scene-nothing-selected.jpg) ![Before: a lot](part7-mockups/shots/before-9-scene-lot.jpg)
After:
![After: Setting](part7-mockups/shots/after-m7-scene-setting.png)

### Mock-up 8: a baby and a crib
![After: On furniture offers a crib](part7-mockups/shots/after-m8-crib.png)

### Mock-up 9: Scene in an 800 by 600 window
![After: small window](part7-mockups/shots/after-m9-scene-small.png)

## 6. Problems found on the way

These are bugs and slips, not layout. They're listed here so the build can fix them; none is fixed on this branch.

1. **The first-steps strip covers the panels' headings** at 1024 px: the left list's "Sims" heading and the right
   panel's Sim name. Seen.
2. **"Back to the Baby planner"** appears at the top of Studio's Faces panel. It's the drawer's own back link, using the
   old name. Seen.
3. **Photo box:** "Height in pixels" shows 1440 while 1080p is chosen. The box is greyed out, but the number is wrong.
   Seen.
4. **Background reads "Dark grey" while a lot is in use.** Seen.
5. **Two First-Born mode tick boxes in Babies** (`#fbMode` and `#studioFb`). Code.
6. **Put a song in the game's upload bar stays at 2%.** It passes a 0-1 fraction to `progHtml`, which expects 0-100
   (scene.js 4396). Code.
7. **Fixed, made-up percentages in Scene's busy bar.** Code:
   - Reading the floors and walls: 30%.
   - Reading the lot: 40%.
   - Making the picture: 40%.
   - Keeping the picture: 50%.
   - Making the story page: 50%.
   - Getting the sounds ready: 20%.
8. **Photo studio keys reach the side bar** (Studio off only): S, A, D, E and F probably open Stats, Album, Birthdays,
   Challenges and 3D faces behind it. Its key handler doesn't stop the event (index.html around 8121 and 13963). Read
   from code, not tried.
9. **Music video work is lost without asking.** "Change the cast", a cast row's Remove, or changing an option drops
   copied movement that can take most of an hour. Code.
10. **Saved poses box can only delete.** Choosing a saved pose is in the panel's list. Code.
11. **Dialogs return focus to the picture**, not to the button that opened them. Code.

## 7. For the owner to decide

1. **Retire the Studio-off 3D screens?** These are 3D faces with its Their children mode, the Baby planner's teaser and
   the Photo studio. No player has seen them since 7.83, Scene does all the Photo studio did, and keeping both doubles
   the work on every change. If yes, the tracker keeps only the parts Studio uses (the faces, the strip and the bigger
   view).
2. **Names:** Faces and Babies (Studio's) everywhere, instead of 3D faces and Baby planner (the side bar names chosen
   in 7.6x).
3. **Dances on several Sims at once, in step** (Moves tab). This is new behaviour, not only layout.
4. **A lot chosen from the Setting list is used straight away**, with its position and turn changed afterwards.

## 8. What I couldn't check

- I didn't run a whole photo Sim, a copy from a video or a music video, because I used no photo or video files.
  Those journeys were counted from the code, with their dialogs opened.
- **The crib** isn't on main (it's e31d05a on `studio-work`), so its journey is from the code.
- **I didn't save a picture,** so no file was downloaded from the scratch copy.
- **Scene in its own window:** the browser pane blocked the new window, so Scene opened in the page instead, which is
  the app's own fallback. The count is the same either way.
- **Studio-off screens** (3D faces modes, Photo studio) were surveyed from code only, not opened.
- **Light and high-contrast themes** and the phone view weren't looked at. The mock-ups are dark theme only.
- The mock-ups are static. Timings, animation and keyboard paths in the new layout get checked when it's built.
