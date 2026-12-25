# Make for the game: one place in Studio to make custom content

Your request: "A new project ... is the editor, where we can design literally any single asset for the game. This
will cover all bases for designing whatever the user desires, and links in to everything we've worked on. All the
outputs will be stable and perfect."

**Built, from 7.85 on**, as Studio's Make for the game. This is the design as it was agreed, kept for its reasons; what's
true now is in [studio/README.md](../studio/README.md).

- Surveyed on branch `asset-editor`, cut from main at 38d5eef (12 Dec 2026).
- The pictures are mock-ups: static pages in the app's own colours and controls, at 1280 by 800, with real Studio
  pictures in the 3D view (the hair and sofa colours in them were changed by hand for the mock-up). They're in
  [`content-maker-mockups/pictures/`](content-maker-mockups/pictures/), with the pages they come from beside them.
  They share their look with the video editor's mock-ups, so the two screens match.

Contents: [1. In short](#1-in-short) · [2. What Studio has to build on](#2-what-studio-has-to-build-on) ·
[3. The idea](#3-the-idea) · [4. Mock-ups](#4-mock-ups) · [5. Common jobs](#5-common-jobs-and-how-many-clicks) ·
[6. Every kind, honestly](#6-every-kind-honestly) · [7. How good it can be](#7-how-good-it-can-be) ·
[8. Safety rules you'd be asked about](#8-safety-rules-youd-be-asked-about) · [9. Stages](#9-stages) ·
[10. Things it won't do](#10-things-it-wont-do) · [11. For you to decide](#11-for-you-to-decide) ·
[12. How each kind is built and tested](#12-how-each-kind-is-built-and-tested)

## 1. In short

- **One screen, "Make for the game"**, beside Scene and the video editor. You pick what to make, start from
  something, change it in 3D, check it, then press Put in the game. Undo takes it out again at any time.
- **"Stable and perfect" is kept by the rules Studio already has**: one writer, one folder, the game closed, every
  file checked twice to its last byte, never replacing or clashing with anything, nothing that changes how the game
  behaves, and a test in the game (on the Legacy test copy) for every new kind before you can save one.
- **Most of what players make fits those rules**: colours and patterns for hair, clothes and furniture, make-up,
  eyes, skin tones, glasses, floors, wallpapers, roofs, fences, and new shapes made from the game's own. Each needs
  its own test in the game first, and some need you to add a kind of file to the allowed list (section 8).
- **A few things can't be made without breaking a rule on purpose**: new furniture that does something, and poses
  or dances you can play in the game. Both need behaviour code, which the rules forbid. That's your call, explained
  in section 8. My advice is to leave them out.
- **A few things can't be made at all, or not well**: lots (they're made in the game), new face templates (the game
  can't add to its list), and brand-new hair or clothes shapes drawn from nothing (section 7).
- **The first stage** uses only what's already allowed: hair and clothes in your own colours, patterns and pictures;
  furniture colours (after their game test); and the photo Sims and songs you already have, all in one place.

## 2. What Studio has to build on

| What | Where today | What the maker uses it for |
|---|---|---|
| 3D drawing of Sims, every age and body, with the game's lights | Scene (`scene.js`, `s3view.js`) | The 3D view you edit in, turning round, ages, body shapes, poses |
| Furniture and whole lots in 3D, with their textures | Scene, Add furniture and Setting (`face3d.object_stage`) | Furniture colours, floors and walls seen in a room |
| Photo Sims, Create-a-Sim view, colour readers | Scene, A Sim from a photo (0.69b area colour reader) | Start from a photo; pick a colour from a photo |
| Hair and clothes colours, into the game with Undo | File, Recolour hair or clothes for the game (`recolour.py`, 0.77) | Moves into the maker and grows: patterns, pictures, painting |
| The one package writer, its record and Undo | `dbpf_write.py`, `MadeFolder.save` | Every kind is saved through it, nothing else |
| The strict checker | `cc_check.py` | Every kind gets its own strict rules here |
| The damage check for other people's files | `cc_deep.py` | Checks a download you start from isn't damaged |
| The game's and Downloads' indexes | `World.from_install` | No clash, no replacement; lists what you can start from |
| Saved Sims for the Sim Bin | `savedsim.py` (0.73b) | "A Sim for the Sim Bin" |
| Songs on the radio | `gamemusic.py` (0.76) | "Song on the radio" |
| What the tracker put in the game | File menu (0.80) | Becomes the maker's "You've made" list |

From the research notes (`TS2Anthropometry\notes\cc_formats.md`, `makeup_accessories.md`) and a read of SimPE's own
source code, Body Shop's file layouts and the Mod The Sims wiki:

- **Make-up, eyebrows, facial hair and eye colours** are "texture overlays": a picture laid on the face, with a
  small catalogue record. 182 of the game's are measured, all 512 by 512.
- **Glasses and jewellery** are "mesh overlays": a small shape on the head with its own picture.
- **Skin tones** are a skin record plus one Create-a-Sim part for each age and sex, each with its pictures.
- **Floors and wallpapers** are a catalogue record (price, sort, name) naming a material and its picture. No
  behaviour, but each carries its own ID number. **Roofs** are the same with five pictures. **Fences** add a shape
  for the rail and the post. **Terrain paints** are a record and a picture.
- **Furniture colours** are one small record (it names the furniture's ID) with a material and picture. No
  behaviour.
- **New furniture** is a copy of a game object: its object record, its own new ID and its behaviour code.
- **Poses and dances**: the game only plays an animation that some object's behaviour code names. Nothing plays a
  new animation by itself. (The "Pose Player" often mentioned online is a Sims 3 object.)
- **Lots** are made in the game and shared as the game packs them. No tool makes them without the game.

## 3. The idea

- **Where it opens:** Studio's side bar gets "Make for the game", and Scene's File menu gets it too. A Sim's Looks
  tab gets "Make a new colour of this…", which opens the maker on that hairstyle or outfit.
- **Four steps, always the same,** shown at the top of each box: **Start from → Change it → Check → Put in the game.**
- **Start from:**
  - the game's own item (searchable, with each pack named);
  - something in your Downloads (read only; the damage check runs on it first, and you're told the item needs that
    download to stay);
  - a Sim in Scene (their hair, outfit, glasses or furniture they're on);
  - a photo (a colour, a pattern or a picture, or later a skin tone).
- **Change it,** on the left: colour, the style of colour (even, streaks, ombré, tips), a pattern, your own picture
  placed on the item, painting by hand, shine. Shape comes in a later stage.
- **The 3D view** in the middle: turn round, every age the item covers, body shapes (fit, fat, pregnant), standing,
  walking or sitting, Studio's light or the game's light, and side by side with the game's own colour.
- **On the right**, two tabs:
  - **In the game:** its name in Create-a-Sim or Buy mode, which colour group it sits with, which ages and outfits
    it covers;
  - **Checks:** what the checker found so far, in plain words, with a ⚠ where something needs a look.
- **Put in the game** shows what will happen, asks you to close the game, saves one file, checks it again from the
  disk and records it. Nothing reaches the game before that press.
- **"You've made"** lists every made thing, in the game or not, with Undo (it's kept, so you can put it back).
- **Kinds not tested in the game yet** can be made and kept, but Put in the game stays off for them, with a line
  saying why. Kinds that would need a rule change don't appear unless you change the rule.
- **Saving your work:** each thing you're making is saved as you go, like a scene, so you can come back to it.

## 4. Mock-ups

1. [Choosing what to make](content-maker-mockups/pictures/c1-start.png): every kind with its label (Ready, After its
   game test, Later stage, Needs your say), and what you've made on the right.
2. [Start from](content-maker-mockups/pictures/c2-start-from.png): hair, searched for "bob", from the game's own.
3. [A hair colour](content-maker-mockups/pictures/c3-hair.png): the colour tools, every age, and the checks.
4. [Clothes with your own picture](content-maker-mockups/pictures/c4-clothes.png): a picture placed on a dress,
   body shapes and poses, and a ⚠ check that gives a reason and a way on.
5. [A furniture colour](content-maker-mockups/pictures/c5-furniture.png): parts of the sofa, fabric from a photo,
   and the line saying furniture colours wait for their game test.
6. [Put in the game](content-maker-mockups/pictures/c6-put-in-game.png): every age, the checks, and what happens.

## 5. Common jobs and how many clicks

| Job | Clicks, roughly |
|---|---|
| A hairstyle in a new colour, every age | Make for the game, Hair colour, pick the style, Start from this, pick a colour, Put in the game, Put in the game: **7** |
| The outfit a Sim is wearing, in the colour of a photo | Looks tab, Make a new colour of this, Pick a colour from a photo, choose the photo, Put in the game twice: **6** |
| A T-shirt with your own picture on it | Clothes colour, pick the shirt, Start from this, Your own picture, choose it, drag it, Put in the game twice: **8** |
| A sofa in a new fabric | Furniture colour, pick the sofa, Start from this, From a photo, choose it, Put in the game twice: **7** |
| Take something back out | You've made, Undo, confirm: **3** |

## 6. Every kind, honestly

What the labels mean:
- **Ready**: allowed by today's rules and already tested in the game.
- **Game test**: allowed by today's rules, but this kind has never been put in the game by the tracker, so it's
  tested on the Legacy copy before you can save one.
- **New kind + game test**: no behaviour at all, but its file kind isn't on today's allowed list. You'd add it
  (section 8, question A), then it gets its game test.
- **Rule change**: needs something today's rules forbid on purpose. Your call (section 8).
- **No**: can't be done, or not well enough to call stable.

### For Sims

| Kind | What you can make | Status | Game test (how) |
|---|---|---|---|
| Hair colour | Any hairstyle, game or Downloads, in a new colour, streaks, ombré, tips or painted, every age at once | Ready (0.77) | Done 10 Dec. New styles of colour need no new test: only the picture changes. |
| Clothes colour, pattern, picture | Tops, bottoms, full outfits, in new colours, patterns, your own picture or painted | Ready (0.77) | Done 10 Dec. |
| Shoes | Shoes are part of the bottoms or outfit in The Sims 2, so they're coloured with it (its own colour for the shoe area) | Ready, as part of clothes | Covered by clothes. Swapping shoes between outfits would mean a new shape (Stage 4). |
| Hats | Hats are part of hairstyles in The Sims 2, so a hat colour is a hair colour of a hat style | Ready | Hat styles have their own hidden copies; one in-game look at a hat colour first. |
| Make-up: lipstick, eyeshadow, eyeliner, blush, face paint | New ones, painted on the 3D face or from a photo | New kind + game test | Make one of each sort, find it in Create-a-Sim's make-up, put it on a Sim, save, reload, check the Sim still has it; Undo and reload. |
| Eyebrows and facial hair (painted on, not shaped) | New ones in the game's layout | New kind + game test | As make-up, plus a man and a teen. |
| Eye colour | New eye colours, from a photo or picked | New kind + game test, plus question C | As make-up, plus: two Sims with it have a baby (it's passed on), and what a Sim shows after Undo. |
| Skin tone | A whole skin for every age and sex, from a colour or photos; better darker skins | New kind + game test, plus question C | Every age in Create-a-Sim, a baby born to it, a pregnant and a fit body, and what a Sim shows after Undo. Planned with the 3D plan chat, so only one of us builds it. |
| Glasses and jewellery colours | The game's glasses and earrings in new colours | New kind + game test | Find it in Create-a-Sim's accessories, every outfit it should show in, save and reload. |
| New glasses or jewellery shape | Reshape the game's, or bring one in from Blender | New kind + game test (Stage 4) | As above, from every side, on every age it covers. |
| New hair or clothes shape | Reshape the game's (longer, shorter, tighter, looser), or bring one in from Blender | New kind + game test (Stage 4) | Each age and body (fit, fat, pregnant), walking, sitting, swimming if it's swimwear; check no gaps at the neck, wrists and ankles. |
| A Sim for the Sim Bin | Photo Sims, as today | Ready (0.73b) | Done 10 Dec. |
| Any Sim for the Sim Bin | A Sim from your neighbourhood or Scene | Question D | Same gates as photo Sims (g1-g6), run again for a game Sim. |
| Face template | — | No | The game's face template list can only be replaced, never added to (gate b, 9 Dec). A Sim for the Sim Bin does the same job. |
| Pet coats | Cat and dog coats | Later, after research | Not studied yet. |

### For homes

| Kind | What you can make | Status | Game test (how) |
|---|---|---|---|
| Furniture colour | Any piece of furniture in a new colour, fabric or painted | Game test | Its record is on today's allowed list, never tried in the game. Buy it in Buy mode, place it, save, reload; Undo and reload the lot to see what the game does with the gone colour. |
| Floor, wallpaper | From a colour, pattern or photo, tiled the game's way | New kind + game test, plus question B | Find it in Build mode, lay it, save, reload; Undo and reload; a second one at the same time. |
| Terrain paint | Ground paints | New kind + game test, plus question B | As floors. |
| Roof | New looks for the game's roof shapes | New kind + game test, plus question B | As floors, with every roof shape. |
| Fence | New looks, and later new posts and rails | New kind + game test, plus question B | As floors, plus Sims walking past and through gates. |
| New furniture that does something | A new shape that works like one of the game's pieces | Rule change (question E) | Would need every use of the piece tried in the game. |

### Movement and sound

| Kind | What you can make | Status | Game test (how) |
|---|---|---|---|
| Song on the radio | Your own MP3 or WAV | Ready (0.76) | Done. |
| Pose or dance playable in the game | Studio's poses and dances | Rule change (question F) | Would need a pose box object with behaviour code. Without it, poses and dances stay in Studio's pictures and videos. |
| Replacing the game's own dances or animations | — | No | That's a default replacement, which the rules forbid. |

## 7. How good it can be

"Perfect" here means: the game loads it, shows it as you saw it in Studio, it never breaks a save, and it comes out
cleanly with Undo. Where that bar can be met, and where it can't:

- **Colours, patterns and painting on the game's own items: perfect.** The shape, strands, folds and shading stay
  the game's; only the picture changes, and Studio shows it with the game's own drawing.
- **Your own picture on clothes: very good.** It follows the cloth, but clothes have seams (the side of the body,
  the shoulders), and a picture across a seam is cut there, as it would be in Body Shop. The checks say when it
  happens.
- **Make-up, eyebrows, painted facial hair, eye colours: perfect,** in the game's own face layout.
- **Skin tones: good, depending on what you start from.** From a colour, it's as good as the game's own. From
  photos, the lighting in the photo matters; Studio's colour reader helps, but a perfect match needs a good photo.
  Darker skin tones get the most from this.
- **New shapes made from the game's own: good for modest changes** (longer, shorter, looser, tighter), because the
  bones, weights and body shapes come from the game's item and are carried along. Big changes (a ponytail on a
  short style) aren't realistic in a reshaping tool.
- **New shapes from nothing, inside Studio: not offered.** Drawing a new hairstyle strand by strand is the work of a
  3D program and many hours; it can't be made reliably good inside the tracker.
- **Shapes brought in from Blender: as good as the person who made them.** Studio would give them the game's
  bones and weights from the nearest game item, check them strictly (holes, size, weights, every age) and show the
  problems plainly; it can't make a poor shape good.
- **A hairstyle from a photo:** Studio already finds the closest game hairstyle (0.48). Making a new hair shape from
  a photo isn't realistic. The closest style, reshaped a little and coloured from the photo, is.
- **File sizes:** today a 1,024 outfit picture saves at 5.6 MB. The game's compressed picture formats would make
  that about a quarter; worth adding early, with its own check.

## 8. Safety rules you'd be asked about

None of these changes anything until you say so. Each is explained the way it would affect your game.

**A. Adding kinds of file that carry no behaviour.** Today's allowed list is the files that hair, clothes,
furniture colours and animations need. Make-up and eyes, skin tones, glasses, floors, walls, roofs and fences each
need one more kind of catalogue record, and new shapes need two more pieces of a shape (`CRES` and `GMND`, already
read strictly for face templates). These are all pictures, shapes and catalogue details, the same sort of thing as
what's allowed now. Each would get its own strict reader, its fuzz tests and its game test before you could save
one. *Risk: low.* You'd be asked once per kind, as each stage starts.

**B. ID numbers for build items.** Floors, wallpapers, roofs, fences and terrain paints each carry an ID number, as
furniture does, and a lot remembers them by it. The rules today say the tracker never adds an object ID. These
aren't objects and have no behaviour, but they are new IDs. The tracker would make each from a fixed recipe and
check it against every ID in the game and your Downloads before saving. *Risk: low.* Someone else's download with
the same ID could hide one of the two in Build mode, which the check rules out for what's installed now but not for
something you download later (the Downloads check would then warn). Undo with a lot using it: the game's own
behaviour is checked in the game test before you're asked.

**C. Things passed on to children.** Eye colours and skin tones are genes: babies inherit them. If you later Undo
one, Sims who have it keep a colour the game can't find any more. The tracker reads your saves, so Undo would first
list every Sim who has it and ask. What the game shows for those Sims is found in the game test before you're
asked. Option: make them for Create-a-Sim only, not passed on, if you'd rather.
*Answered for eye colours (12 Dec 2026):* yes, with Undo naming the Sims first. The game test found that a Sim
whose made eye colour is taken out shows brown eyes, with no error. "Create-a-Sim only" turned out not to be
possible: the game always keeps a Sim's eye colour in their genes. Skin tones will be asked on their own.

**D. A Sim for the Sim Bin from any Sim, not only photo Sims.** The same route and checks as photo Sims (tested 10
Dec); only the rule's wording changes. *Risk: low.*

**E. New furniture that does something.** A new piece of furniture needs the game's object record, its own new
object ID, and a copy of the behaviour code it runs (what Sims can do with it). That's exactly what "no behaviour"
forbids. *Risks:* two items with the same ID can hide one, or crash Buy mode when its section opens; a copy whose
details are wrong can upset a lot it's placed on; and removing it later takes it off every lot. Tools have done
this for twenty years and it mostly works, but "stable and perfect" can't be promised without trying every use of
every piece in the game. *My advice: leave it out.* Furniture colours do most of what players want here.

**F. Poses and dances in the game.** The game only plays an animation that an object's behaviour code names, so
this needs a "pose box": a small object with code, put in the game by the tracker. That breaks the same rule as E,
on a smaller scale. *Risks* as E, smaller. *My advice: leave it out for now*; Studio's poses and dances already make
pictures and videos, and the video editor builds on that.

## 9. Stages

Each stage ends with its own release once you've tried it. One kind at a time inside a stage, each with its checks,
tests and game test before the next.

1. **The maker, with what's already allowed.** The Make for the game screen, Start from (the game, Downloads, a Sim
   in Scene, a photo), the 3D view, Checks, Put in the game and You've made. Hair and clothes colours move in and
   grow: streaks, ombré, tips, patterns, your own picture on clothes, painting by hand, a colour from a photo, hat
   colours. Furniture colours after their game test. Photo Sims and songs listed in the same place. The smaller
   picture format. *No rule changes.*
2. **Faces:** make-up, eyebrows, painted facial hair, eye colours. *Needs A, and C for eyes.*
3. **Skin tones,** from a colour or photos. *Needs A and C; agreed with the 3D plan chat first.*
4. **Homes:** floors, wallpapers, terrain paints, roofs, then fences. *Needs A and B.*
5. **Shapes:** glasses and jewellery colours, then reshaping the game's glasses, hair and clothes, then shapes from
   Blender. *Needs A.* The biggest stage; each piece is checked in the game on every age and body.
6. **Only if you change the rule:** new furniture (E) and a pose box (F).

## 10. Things it won't do

- Change any of the game's own items, loading screens or Create-a-Sim backgrounds (all of those are replacements).
- Make lots outside the game. Lots are built in the game; Studio can already show them.
- Add face templates (the game's list can't be added to); a Sim for the Sim Bin does that job.
- Make careers, hacks or anything else that's behaviour code.
- Neighbourhood terrains are a separate kind of file in their own folder, not a package; left for later, if wanted.

## 11. For you to decide

1. Is the plan right: one Make for the game screen, the four steps, the stages in that order?
2. Stage 1 as described, with no rule changes: yes, or anything to move in or out?
3. The name: "Make for the game", or something you'd rather call it?
4. Questions A to F in section 8: no need to answer now. Each is asked again, with its game test results, when its
   stage starts. If you already know your answer to E and F (my advice is no), say so and they leave the plan.

## 12. How each kind is built and tested

Every kind, before you can save one:

- **Its maker** in Python next to `recolour.py`, making the file from the game's own item. The same input always
  gives the same bytes.
- **Its strict rules in `cc_check.py`**, reading every byte, as for today's kinds. They're never loosened to let
  something through.
- **Tests**, including new cases in the fuzz suite in `tests\test_ccwriter.py`: hundreds of broken versions of the
  kind, each refused with a plain reason and no crash.
- **The game's own items read cleanly** by the new strict reader (as was done for 39,122 of them), and the deep
  check still finds nothing in the game (`tools\deep_survey.py`).
- **Its game test** on the Legacy copy, as listed in section 6: the Legacy user folder backed up first, the game
  started, driven and closed by Studio's builder, never the Ultimate Collection and never your own saves, taking
  turns with the other chats. Pictures of each step go in the notes.
- **Page checks** for the new screen, the README's "Mods the tracker makes" for the new rules, and a What's new line
  in `docs/PARKED.md` until it ships.
- **The full build** before anything is pushed, with main merged in first.

Working alongside the other chats: the video editor and this maker share one look (the same style sheet for their
mock-ups, the same top bar with Scene on the left and the main action in green). Skin tones are agreed with the 3D
plan chat before either of us builds them.
