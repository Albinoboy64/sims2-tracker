# What's switched off or not built

As of 25 December 2026, after 8.73 (a trial version: everyone else is on 8.52). Numbers missing from the list are done. Checked against the switches in the code as well as the notes. The full
background to each item is in [PARKED.md](PARKED.md) and the Known issues in the [README](../README.md).

Items are numbered so you can say "do 14". **Needs** says what's in the way: *you* (a decision or something only you
can do), *a game test* (on the Legacy test copy), *research* (nobody knows yet how the game does it), or *work* (it
could be started now).

## 1. Built, but switched off

| No. | What | Why it's off | Needs |
|---|---|---|---|
| 1 | **Sending a report from the app** (Report a problem, Send this crash) | The details can be copied and pasted into an issue on GitHub. The report button stays hidden until the small online service that receives reports is set up | You: set up the service |
| 2 | **Finding skin marks in a photo** | Found 16% of real marks, with a lot of false ones. Adding marks by hand works | A better finder; none found yet |
| 3 | **Face shape beyond the sliders** for photo Sims | Didn't make faces closer to the photo when measured | A better method, then a game test |
| 4 | **Hairstyles bent to the photo** in Scene | In your blind test nobody could tell the difference. Make for the game's Hairstyles is separate, and on | Nothing: best left off |
| 5 | **Skin tones judged by the light in the photo** (two ways tried) | No better, or less steady, when measured | Labelled test photos |
| 6 | **Weak extra photos counting for less** | Never measured. They only get a note on their card | Test photos |
| 7 | **A shop's perks and reward points** from the save | Never compared with the game's own panel, and no save on this PC has a business with any | A save with a business that has earned perks |

## 2. Not built: Lot maker

| No. | What | Needs |
|---|---|---|
| 14 | **Room scans from Android phones.** iPhone scans work, upstairs too. For other phones, use From a floor plan | A scan file to test with |

## 3. Not built: Make for the game

| No. | What | Needs |
|---|---|---|
| 18 | **More furniture from sizes:** shelves, counters, beds and wardrobes. Tables, desks, chairs, sofas and bookcases are done | Work and game tests |
| 24 | **Poses and dances the game itself can play** | You: it needs game code, which your safety rules forbid |

## 4. Not built: photo Sims

| No. | What | Needs |
|---|---|---|
| 25 | **Hair in a custom colour from Downloads on photo Sims.** Built and switched off; they go in as the game's nearest. Hair colours made in Studio are done | Hair in a custom colour to test with, then a game test |
| 26 | **A fit or fat body kept in the game.** Built and tried on 22 December: the game ignores it in a saved Sim, and Create-a-Sim's own buttons set it | Nothing known to try next. Lowest priority (25 December) |
| 27 | **Glasses and jewellery from Downloads.** The game's own go in, since 8.73; jewellery with everyday clothes only | Custom content to test with |
| 28 | **Earrings, eyeshadow and blush read from the photo** | Labelled test photos |
| 29 | **Body shape suggested from a full-length photo** | Test photos |
| 30 | **A better hairstyle match**, mainly for buns, braids and short men's styles | A new method |
| 31 | **Any neighbourhood Sim put in the Sim Bin**, not only photo Sims | You: a rule change, then work |

## 5. Not built: Scene, dances and videos

| No. | What | Needs |
|---|---|---|
| 39 | **Sunken hot tubs.** Two Sims in a raised one, and every baby hold, are done | Research. Lowest priority (25 December) |
| 40 | **Sprinklers that spray on a lot.** Lamps, TVs, computers and fires are done | Research: they're particle effects. Lowest priority (25 December) |
| 41 | **Your own video on the game's TVs.** The first test showed a grey screen. A short video in a painting works, and is done | Research. Lowest priority (25 December) |
| 42 | **Quick sits under 1.2 seconds, and dancers crossing over**, when copying a video | Test clips and work |

## 6. Not built: the tracker

| No. | What | Needs |
|---|---|---|
| 45 | **Explaining the game's object error logs.** Only the first lines are shown | A real log |
| 46 | **Setting graphics memory or the 4 GB fix for you** | You chose plain instructions instead |
| 47 | **Installing corruption fixes and the lot cleaner** | You: left out on 3 December |
| 48 | **Naming Story Progression and Visit Other Sims** in the Downloads check | The mods' files, from their authors |
| 49 | **Importing SimPE's Sims file and Pleasant Sims' extended sheet** | A sample file of each |

## 7. Safety and upkeep, waiting for your decision

| No. | What | Why it matters |
|---|---|---|
| 50 | **Signed updates.** Built and switched off until there's a signing key | If someone took over the GitHub account, they could send out a bad update. You said still later (23 December). It then needs a USB stick or other safe place for the key's spare copy |
| 52 | **A private key between the window and the tracker** | Would stop other programs on the PC using the tracker |
| 53 | **Only accepting TS2 Extender versions that have been checked** | Today it takes the author's latest |
| 54 | **Newer MediaPipe and mp4box** (1.5.0 and 2.6.0) | Could change how photo Sims and dances come out, so they need a before-and-after check. You said yes to trying them (25 December); they're a download, so you'll be asked first |
| 58 | **Players' own Python.** An update never renews it, so an old copy keeps old security fixes | A way is worked out (PARKED.md); it changes how updates are put in place |
| 55 | **Automatic checks on GitHub** each time code is sent there | Left for now on 3 December |

## 8. Works, but never fully seen in the game

Each is on. They only need watching once, next time you play or test.

- A made hairstyle and a made skin tone through a real birthday (changing a Sim's age with the cheat works), and a baby born with a made tone.
- Age lines on an elder, and made hats other than the crown.
- A Sims2Pack of something you've made, installed with the Clean Installer.

There are also about 30 small faults that can't harm a save, listed in PARKED.md under Small tidy-ups.

## Where I'd start

**Signed updates (50)**, before many people use the tracker: when you're ready. You said still later.
