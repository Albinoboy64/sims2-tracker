# What's switched off or not built

As of 1 January 2027, after 9.13, which everyone has. Numbers missing from the list are done, or taken out. Checked against the switches in the code as well as the notes. The full
background to each item is in [PARKED.md](PARKED.md) and the Known issues in the [README](../README.md); what was tried in the game is in [HISTORY.md](HISTORY.md).

Items are numbered so you can say "do 14". **Needs** says what's in the way: *you* (a decision or something only you
can do), *a game test* (on the Legacy test copy), *research* (nobody knows yet how the game does it), or *work* (it
could be started now).

## 1. Built, but switched off

| No. | What | Why it's off | Needs |
|---|---|---|---|
| 1 | **Sending a report from the app** (Report a problem, Send this crash) | The details can be copied and pasted into an issue on GitHub. The report button stays hidden until the small online service that receives reports is set up | You: set up the service |
| 2 | **Finding skin marks in a photo** | Found 16% of real marks, with a lot of false ones. Adding marks by hand works | A better finder; none found yet |
| 7 | **A shop's perks and reward points** from the save | Never compared with the game's own panel, and no save on this PC has a business with any | A save with a business that has earned perks |
| 59 | **Glasses in the photo's shape, in the game** | Tried on 31 December: the game draws its own frame. Studio shows the photo's shape, and the window says so | Nothing: you chose to leave it off for good |
| 62 | **A copied Sim's own face shape, and an outfit for each occasion, in the game** | Built on 2 January and not yet tried. Until then the copy goes in with the nearest the sliders make, and the game picks their other clothes; the window says so | A game test |
| 60 | **A solid beard in the photo's shape, in the game** | The same: the game draws its own beard. They go in with it painted on | Nothing: you chose to leave it off for good |

## 2. Not built: Lot maker

| No. | What | Needs |
|---|---|---|
| 14 | **Room scans from Android phones.** iPhone scans work, upstairs too. For other phones, use From a floor plan | A scan file to test with |
| 61 | **Some big houses.** A house of four storeys goes in the game; one on a foundation, or with more small rooms than have been tried, is refused, and the window says why | A game test: one of each |

## 3. Not built: Make for the game

| No. | What | Needs |
|---|---|---|
| 18 | **More furniture from sizes:** shelves and counters aren't built. Tables, desks, chairs, sofas, bookcases, wardrobes and chests of drawers are done; so are a single and a double bed (29 Dec 2026) | Work on the rest |
| 24 | **Poses and dances the game itself can play** | You: it needs game code, which your safety rules forbid |

## 4. Not built: photo Sims

| No. | What | Needs |
|---|---|---|
| 26 | **A fit or fat body kept in the game.** Built and tried on 22 December: the game ignores it in a saved Sim, and Create-a-Sim's own buttons set it | Nothing known to try next. Lowest priority (25 December) |
| 27 | **Glasses and jewellery from Downloads.** The game's own go in, and so do new colours of them you've made; jewellery with everyday clothes only | Custom content to test with |
| 29 | **Body shape suggested from a full-length photo** | Test photos |

## 5. Not built: Scene, dances and videos

| No. | What | Needs |
|---|---|---|
| 40 | **Sprinklers that spray on a lot.** Lamps, TVs, computers and fires are done | Research: they're particle effects. Lowest priority (25 December) |
| 42 | **Dancers crossing over in a music video.** Each keeps their own place instead. Copying a video follows them, though not always | Test clips and work |

## 6. Not built: the tracker

| No. | What | Needs |
|---|---|---|
| 46 | **Setting graphics memory or the 4 GB fix for you** | You chose plain instructions instead |
| 47 | **Installing corruption fixes and the lot cleaner** | You: left out on 3 December |
| 49 | **Importing SimPE's Sims file and Pleasant Sims' extended sheet** | A sample file of each |

## 7. Safety and upkeep, waiting for your decision

| No. | What | Why it matters |
|---|---|---|
| 50 | **Signed updates.** Built and switched off until there's a signing key | If someone took over the GitHub account, they could send out a bad update. You said still later (23 December). It then needs a USB stick or other safe place for the key's spare copy |
| 52 | **A private key between the window and the tracker** | Would stop other programs on the PC using the tracker |
| 53 | **Only accepting TS2 Extender versions that have been checked** | Today it takes the author's latest |
| 58 | **Players' own Python.** An update never renews it, so an old copy keeps old security fixes | A way is worked out (PARKED.md); it changes how updates are put in place |
| 55 | **Automatic checks on GitHub** each time code is sent there | Left for now on 3 December |

## 8. Works, but never fully seen in the game

Each is on. They only need watching once, next time you play or test.

- A Sims2Pack of something you've made, installed with the Clean Installer.
- A baby born in the game to a Sim in a skin tone you've made.
- A real birthday for a Sim in a hairstyle made to a photo (changing their age in Create-a-Sim works).

The smaller ones are in PARKED.md under Not seen in the game yet.

## Where I'd start

**Signed updates (50)**, before many people use the tracker: when you're ready. You said still later.
