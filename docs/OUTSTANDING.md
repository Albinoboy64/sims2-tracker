# What's switched off or not built

As of version 8.43, 22 December 2026. Checked against the switches in the code as well as the notes. The full
background to each item is in [PARKED.md](PARKED.md) and the Known issues in the [README](../README.md).

Items are numbered so you can say "do 14". **Needs** says what's in the way: *you* (a decision or something only you
can do), *a game test* (on the Legacy test copy), *research* (nobody knows yet how the game does it), or *work* (it
could be started now).

## 1. Built, but switched off

| No. | What | Why it's off | Needs |
|---|---|---|---|
| 1 | **Sending a report from the app** (Report a problem, Send this crash) | The report can be written and copied, but Send stays off until the small online service that receives reports is set up | You: set up the service |
| 2 | **Finding skin marks in a photo** | Found 16% of real marks, with a lot of false ones. Adding marks by hand works | A better finder; none found yet |
| 3 | **Face shape beyond the sliders** for photo Sims | Didn't make faces closer to the photo when measured | A better method, then a game test |
| 4 | **Hairstyles bent to the photo** in Scene | In your blind test nobody could tell the difference. Make for the game's Hairstyles is separate, and on | Nothing: best left off |
| 5 | **Skin tones judged by the light in the photo** (two ways tried) | No better, or less steady, when measured | Labelled test photos |
| 6 | **Weak extra photos counting for less** | Never measured. They only get a note on their card | Test photos |
| 7 | **A shop's perks and reward points** from the save | Never compared with the game's own panel | A game test |

## 2. Not built: Lot maker

| No. | What | Needs |
|---|---|---|
| 8 | **Stairs.** You add them in the game's Build mode for now | Work, then a game test |
| 9 | **Foundations** | Work, then a game test |
| 10 | **More than one storey above the ground floor** | Work, then a game test |
| 11 | **Shed, half-hipped and mansard roofs.** Gable and hipped are there | Work, then a game test |
| 12 | **The lot's true value.** Until its first save in the game, a made lot is priced from the empty lot it started as | Work, then a game test |
| 13 | **Things listed by their Buy mode names and groups**, not the names the game's own lots give them | Work |
| 14 | **Room scans from other phones, and upstairs in a scan.** Only Apple RoomPlan ground floors are read | Work, and scans to test with |
| 15 | **Your made walls, floors, tables and decor packed into a lot's Sims2Pack** | Work |

## 3. Not built: Make for the game

| No. | What | Needs |
|---|---|---|
| 16 | **New clothes and hair shapes** (longer, shorter, looser), or shapes from Blender. Only hairstyles made to a photo exist | Work and many game tests: the biggest item here |
| 17 | **New glasses and jewellery shapes.** New colours are there | Work and a game test |
| 18 | **More furniture from sizes:** shelves, counters, beds, wardrobes, sofas | Work and game tests |
| 19 | **Roof coverings, fences and terrain paints** | Work and game tests |
| 20 | **Pet coats** | Research |
| 21 | **Carry on later** for half-finished tables, decor and hairstyles | Work |
| 22 | **Put it back after Undo** for hairstyles, tables, decor, photo Sims, songs and lots | Work |
| 23 | **Pictures on every card** and **Hold to compare** for every kind. Pictures are only for hair and clothes; comparing also covers furniture | Work |
| 24 | **Poses and dances the game itself can play** | You: it needs game code, which your safety rules forbid |

## 4. Not built: photo Sims

| No. | What | Needs |
|---|---|---|
| 25 | **Custom eye and hair colours, make-up and Downloads skin tones kept in the game.** They go in as the game's nearest | Work and a game test |
| 26 | **A fit or fat body kept in the game** | Work and a game test |
| 27 | **Glasses and jewellery from Downloads** | Custom content to test with |
| 28 | **Earrings, eyeshadow and blush read from the photo** | Labelled test photos |
| 29 | **Body shape suggested from a full-length photo** | Test photos |
| 30 | **A better hairstyle match**, mainly for buns, braids and short men's styles | A new method |
| 31 | **Any neighbourhood Sim put in the Sim Bin**, not only photo Sims | You: a rule change, then work |

## 5. Not built: Scene, dances and videos

| No. | What | Needs |
|---|---|---|
| 32 | **Your own video on TVs in the game.** The first test showed a grey screen; you set it aside | Research and a game test |
| 33 | **Slow motion and speeding up**, and cutting to the beat, in the video editor | Work |
| 34 | **Two pictures at once** (split screen, picture in picture) | Work |
| 35 | **Moving several clips together.** They can only be removed together | Work |
| 36 | **Volume that changes within a clip** | Work |
| 37 | **HEVC, VP9 and AV1 videos** that your PC can't play. Save them as H.264 first | Work: a large extra part |
| 38 | **Children's own dances** | Work |
| 39 | **Two Sims in one hot tub, sunken tubs, seated baby holds, the baby toss and tummy bite** | Research |
| 40 | **Lamps that light the room**, and sprinklers, TVs and fires that move on a lot | Work and research |
| 41 | **Recolouring things already on a lot**, and double doors that open | Work |
| 42 | **Quick sits under 1.2 seconds, and dancers crossing over**, when copying a video | Test clips and work |
| 43 | **Performers mouthing the song** in music videos when Copy face is off | You: whether you want it |

## 6. Not built: the tracker

| No. | What | Needs |
|---|---|---|
| 44 | **Moving house in the Timeline.** The new lot and money show, but not the move | Work |
| 45 | **Explaining the game's object error logs.** Only the first lines are shown | A real log |
| 46 | **Setting graphics memory or the 4 GB fix for you** | You chose plain instructions instead |
| 47 | **Installing corruption fixes and the lot cleaner** | You: left out on 3 December |
| 48 | **Naming Story Progression and Visit Other Sims** in the Downloads check | The mods' files, from their authors |
| 49 | **Importing SimPE's Sims file and Pleasant Sims' extended sheet** | A sample file of each |

## 7. Safety and upkeep, waiting for your decision

| No. | What | Why it matters |
|---|---|---|
| 50 | **Signed updates** | If someone took over the GitHub account, they could send out a bad update. Recommended before many people use the tracker |
| 51 | **Phone view only on your home network** | Café, hotel and campus Wi-Fi are allowed today. Recommended. Until then, turn it off when you're out |
| 52 | **A private key between the window and the tracker** | Would stop other programs on the PC using the tracker |
| 53 | **Only accepting TS2 Extender versions that have been checked** | Today it takes the author's latest |
| 54 | **Newer MediaPipe and mp4box** (1.5.0 and 2.6.0) | Could change how photo Sims and dances come out, so they need a before-and-after check |
| 55 | **Automatic checks on GitHub** each time code is sent there | Left for now on 3 December |

## 8. Works, but never fully seen in the game

Each is on. They only need watching once, next time you play or test.

- A made hairstyle and a made skin tone through a real birthday, and a baby born with a made tone.
- Age lines on an elder, and a made hat in every colour and from far away.
- A business's takings in Live after real sales.
- A Sims2Pack of something you've made, installed with the Clean Installer.
- A household out visiting another lot in Live, and Live while the game is paused.

There are also about 30 small faults that can't harm a save, listed in PARKED.md under Small tidy-ups.

## Where I'd start

1. **Stairs (8):** without them you can't reach an upstairs until you've been into Build mode.
2. **Phone view on your home network only (51):** a small job that closes a real gap.
3. **Moving house in the Timeline (44):** small, and it fills a hole in every family's history.
4. **Custom colours and make-up kept on photo Sims (25):** what you see in Studio would be what you get.
