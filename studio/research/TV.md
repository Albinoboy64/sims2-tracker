# The owner's own video on TVs in the game

Research note, 10 December 2026. Nothing was built and no project code was changed. The game was not started, and
nothing was written to the game's folders or saves. Studio's rule stands: nothing is built until the owner has heard
how it would work and agreed. The figures come from reading the installed Legacy Collection (Steam) and the Legacy
user folder read-only.

## The short version

- TV shows in The Sims 2 are not inside packages. They are ordinary video files in channel folders, listed in a
  small settings file called `Broadcast.ini`. The game's own shows are in EA's "MAD" video format with the file
  ending `.movie`, mostly 128 by 128 pixels at 15 frames a second.
- The game also reads channel folders in the player's own user folder, and it plays `.avi` files as well as
  `.movie`. On the Legacy copy the game has already made those folders, empty, one for each channel:
  `Documents\EA Games\The Sims 2 Legacy\Movies\Broadcast\TvMusic` and so on.
- So the cleanest way needs no package, no SimAntics code and no change to any game file: put the owner's video,
  as a small AVI, in one of those folders under a name of its own. The game then shows it on that channel among its
  own shows. Deleting the file undoes it. This works the same way as Studio's songs in the game's Music folders.
- A channel of the owner's own, with its own name in the TV menu, is possible but needs a new object with a piece of
  SimAntics code, a new object ID and an edit to `Broadcast.ini`. All three are against Studio's current rules.
- Replacing the game's own shows (a "default replacement") is what many mods do, and is ruled out for Studio.
- The format the game accepts in practice is the one open question. Community reports say AVIs play if Windows has
  the right video codec, and the Legacy Collection installs EA's usual one (On2 VP6) on first launch. One short
  in-game test would settle which format Studio should write.

Recommendation: option A below, starting with the test described there.

## 1. How the game plays TV

### The files

The game's TV shows live under each pack's `TSData\Res\Movies\Broadcast` folder (Program Files, read-only for
Studio). Counted on the Legacy install:

| Channel folder | Pack | Shows | Size |
| --- | --- | --- | --- |
| TvSBN (news, sitcom, talk show) | Base | 10 | 128 x 128 |
| TvMusic | Base | 5 | 128 x 128 |
| TvChildren | Base | 5 | 128 x 128 |
| TvFood | Base | 3 | 128 x 128 |
| TvWorkout | Base | 1 | 128 x 128 |
| Commercials (shared) | Base, Pets, Seasons | 6 + 2 + 4 | 128 x 128, Seasons 256 x 256 |
| Static | Base | 2 | 128 x 128 |
| TvSports | University | 5 | 128 x 128 |
| TV_Weather_Spring, _Summer, _Fall, _Winter | Seasons | 1 each | 256 x 256 |
| TV_FamilyFun and nine TVMovie_ folders (films) | Free Time | 1 each | 256 x 256 |

Every one is a `.movie` file in EA's MAD ("Madcow") video format: chunks named `MADk` (key frames), `MADm` and
`MADe` (in-between frames), with EA's audio in `SCHl`, `SCCl`, `SCDl` and `SCEl` chunks. The header gives 66
milliseconds a frame, which is 15 frames a second. Shows run from 10 seconds to almost 4 minutes and are 0.4 to
2.7 MB. The intro and logo films are larger (512 x 384, one at 720 x 544). The MAD layout matches the description
on the MultimediaWiki ([Electronic Arts MAD][mad]). Free tools such as FFmpeg can read MAD but, as far as this
research found, nothing public can write it, so Studio could not make `.movie` files.

### The channel list

`EP9\TSData\Res\UserData\Config\Broadcast.ini` lists 23 broadcasts. Each has a section such as:

```
[tvstation_music]
Folder=Broadcast/TvMusic
CommercialInterval=60
CommercialFolder=Broadcast/Commercials
```

The other settings are `IsGames` with `File` (a single fixed film, used for static and the computer games) and
`DontRestart` (the Free Time films). Older packs have shorter copies of the same file. The game's program names
exactly these settings, and next to them the two file endings it looks for: `movie` and `avi`.

The game copied this file to `Documents\EA Games\The Sims 2 Legacy\Config\Broadcast.ini` on the first launch
(2 December), and the copy is identical to the EP9 one. At the same moment it made one empty folder per channel
under `Documents\EA Games\The Sims 2 Legacy\Movies\Broadcast`, spelt exactly as in the file (even the odd
`TV_Weather_winter`), and 13 under `Movies\Games` for the computer games. It would only make those folders if it
looks in them.

### The channel objects

What a Sim can watch comes from hidden channel objects in the objects packages, for example "Television - Channel -
Music". Each is a small object with:

- a text list "Material Names" holding its broadcast name (`tvstation_music`), which must match `Broadcast.ini`;
- a text list for its line in the TV menu ("Change To.../SimStation Dance");
- a tuning constant ("Tuning - Channel");
- a link to the shared TV channel routines ("TelevisionChannelGlobals");
- one to five small SimAntics routines of its own (the Workout channel has only "Function - Init").

The televisions find these objects and offer them in "Change To...". That is why a new channel needs a new object.

### The player's folder

Community guides from 2005 to 2024 all put custom clips in the user folder's `Movies\Broadcast\<channel>` folder,
never in Program Files ([Mod The Sims tutorial][mts66769], [Discovery Channel][mts553116],
[7 TV channels][mts662429]). Three reports show how the game treats clips there:

- clips put in an existing channel's folder are played on that channel: a player whose clips showed a white screen
  saw it "in the channels I put the videos on" and nowhere else, and the clips played once a codec was installed
  ([Mod The Sims t=682690][mts682690], February 2024);
- a clip in the user folder with the same name as one of the game's replaces it ([Enhanced TV clips][mtsenhanced],
  2022), and a clip in a one-film channel (TVMovie_) takes the film's place ([t=682690][mts682690]);
- the first clip by name plays first each time a channel is chosen in a session, so clip names decide the order
  ([TV Clip Randomiser][mtsrandom], 2023, updated 2025).

### The video format in practice

Custom channels have used AVI files at 128 x 128 and 15 frames a second ([Discovery Channel][mts553116],
[Mod The Sims tutorial][mts66769]). Trouble reported over the years: a flashing blue screen when a channel does not
match `Broadcast.ini`, a white screen with sound only when the right codec is missing, audio drifting out of step
in clips much over 15 MB, and freezes or crashes with unconverted clips ([tutorial, page 8][mts66769p8],
[t=682690][mts682690], [Enhanced TV clips][mtsenhanced]).

What the Legacy install has: the Steam install script runs `install\VP6\vp6install.exe` on first launch, which
registers On2's VP6 codec (versions VP60 and VP61) for 32-bit programs. It is present on the owner's PC
(`vp6vfw.dll` 6.0.6.4). Windows itself adds Cinepak, Microsoft Video 1 and the uncompressed YUV formats. The game
uses VP6 to record its own videos (`Config\VideoCapture.ini`, "PreferredCodec=VP61", 15 frames a second at
128 x 128 for small films). The program reads video files with Windows' basic file functions rather than Windows'
video player, which suggests it reads the AVI itself and asks the installed codec to unpack the pictures. That is a
reading of the program's import list, not a test.

## 2. What Studio must not do

- **No default replacement.** Replacing or overriding a Maxis show, whether in Program Files or by putting a file
  with the same name in the user folder, is a default replacement. Several popular mods work that way
  ([Enhanced TV clips][mtsenhanced]). Studio must never use one of the game's clip names and should never write into
  the one-film TVMovie_ folders, where any clip takes the film's place.
- **No Program Files.** Some guides ask players to edit the `Broadcast.ini` in the game folder and say both copies
  must match ([tutorial, page 8][mts66769p8]). Studio never writes there, and Steam's "verify files" would put it
  back anyway.
- **No codec packs.** Guides often end with "install K-Lite" or a codec from a third-party site. Studio should only
  write a format that the Legacy install and Windows already play.
- **Rights.** Only the owner's own footage or video they have the right to use, music included. Many channel mods
  are clips copied from YouTube or Sims 3 and are not something Studio should help make. While the clip stays on the
  owner's PC this is a private matter; sharing a channel with others is distributing the video. EA's policy covers
  fan videos made with its games, not other people's films ([EA's content policy][eapolicy]).
- **A fragile reader.** The game's video reader is old and mods report crashes. Studio should write one narrow,
  tested format and check every file before and after writing, as it does for packages and songs.

## 3. Options

### Option A: the owner's clip on one of the game's channels (recommended)

What it is: Studio turns the owner's video (or one of Studio's music videos) into a small AVI and, on the owner's
click with the game closed, puts it in an existing channel folder in the user folder, for example `TvMusic` for a
music video. The game shows it on that channel among its own shows, with the usual adverts between.

Good:
- no package, no SimAntics code, no new object, no settings file changed, nothing in Program Files;
- removable at any time: Undo moves the one file out;
- the same pattern as songs (`gamemusic.py`, `MadeFolder.save_song`), which the owner already approved for music;
- works on every TV, including other people's custom TVs, because it uses the game's own channels.

Less good:
- it is a show on an existing channel, not a channel of its own: the owner picks "SimStation Dance" and waits for
  it, or relies on the clip's name putting it first;
- the picture is small (128 x 128 on most channels, 256 x 256 on the Seasons and Free Time ones), at 15 frames a
  second;
- the format is not yet proved on Legacy (see the test).

What it needs:
1. **One in-game test, on the Legacy test copy, before anything is built.** In order, stopping at the first that
   works: (a) a short film the game itself records with its video capture, copied into `Movies\Broadcast\TvMusic`
   under a new name; (b) the same picture as an uncompressed AVI, which Studio could write with nothing extra;
   (c) Cinepak or Microsoft Video 1, which Windows plays and which are much smaller. For each: does the picture show,
   is the sound in step, does switching channels and saving behave. The clip is removed afterwards.
2. **A new kind of made file.** "TV clip", recorded and undone through `MadeFolder` like songs, only into channel
   folders the game made, never with a game clip's name, never into TVMovie_ or Static folders.
3. **A checker for it** (a new file kind, not a package resource): a strict AVI reader in the spirit of
   `gamemusic.check_song`. It would allow only the format the test proved, one video stream and at most one plain
   (PCM) sound stream, the exact picture size, 15 frames a second, a size limit (about 15 MB, from the reports of
   drift), checked in memory and again from the disk.
4. **An encoder Studio can run.** Studio runs as a 64-bit program and cannot use the 32-bit VP6 codec directly. If
   test (a) is the only one that works, Studio needs a small 32-bit helper or the owner records the film in the game.
   Uncompressed AVI needs nothing new. Cinepak would need either FFmpeg (a download, which needs the owner's yes) or
   a small encoder written for Studio. Microsoft Video 1 is simple enough to write in Studio itself.
5. **Agreement to add it to the safety rules in `CLAUDE.md`,** next to songs.

### Option B: a channel of the owner's own

What it is: a new channel object, made like the Maxis ones, with its own name in "Change To...", its own
`tvstation_` name, an entry in the user folder's `Broadcast.ini` and its own clip folder. This is how every custom
channel on Mod The Sims works: a copy of a Maxis channel with a new object ID and new names
([Mod The Sims tutorial][mts66769], [tutorial, page 8][mts66769p8], [Discovery Channel][mts553116]).

Good:
- a real channel with the owner's name for it, showing only the owner's videos;
- the object itself is small: the Workout channel is an object record, a function table, one text list, one tuning
  constant, the link to the shared TV routines and one routine.

Less good:
- it breaks three current rules at once: it needs a SimAntics routine (at least "Function - Init", copied from
  Maxis), its own object ID (the tracker never adds one), and an edit to `Broadcast.ini`, a game settings file;
- the guides disagree about which `Broadcast.ini` the game reads, and several say the game-folder copy must match.
  If Legacy reads the Program Files copy, this option is not possible within Studio's rules at all;
- more ways to go wrong: a clash of object IDs with other channel mods, an ini entry lost when a pack is added.

What it needs: the owner relaxing the three rules for this one kind of item; a test of whether a channel object
works with no routine of its own (if it does, the code rule could stay); a test of which `Broadcast.ini` Legacy
reads; new resource kinds in the checker (object record, function table, tuning constant, link to the shared
routines); a way to choose object IDs that cannot clash; and the format work from option A.

### Option C: TVs in Studio only

What it is: Studio shows the owner's video on the TV in Studio's own rooms, photos and music videos. The game is not
involved.

Good: no risk to the game at all, any size and frame rate, and Studio already plays video in its pages.

Less good: Sims in the actual game never see it.

What it needs: a TV screen in Studio's furniture that can show a video, which is Studio work only. It could come
first, and option A later.

### Ruled out

- Replacing Maxis shows (default replacements), in either folder.
- Writing `.movie` (MAD) files: no public tool can make them.
- Anything in Program Files, and asking the owner to install codec packs.

## Test, 10 December 2026: set aside

The owner chose option A, and one in-game test was run on the Legacy copy. Two test clips went into
`Movies\Broadcast\TvMusic`: one uncompressed, one Microsoft Video 1, both 128 x 128 at 15 frames a second with PCM
sound, and both played in Windows' own AVI reader. On a TV switched to SimStation Dance the screen stayed plain grey.
Clips play in name order, so only the uncompressed one can have been tried. The owner then set the TV idea aside. The
clips were removed and nothing was saved on the lot. What would come next is in `docs/PARKED.md`.

## 4. Open questions

1. Which format the Legacy game plays from the user folder: its own capture film, uncompressed, Cinepak or
   Microsoft Video 1 (the test in option A).
2. Does a clip in a multi-show folder join the rotation or crowd out the Maxis shows? The reports suggest it joins.
3. Is the sound in an AVI played, and at what sample rates? The game's capture settings point to plain PCM.
4. For option B only: which `Broadcast.ini` Legacy reads, and whether a channel object needs its own routine.

## How this was measured

Read-only: listing the `Movies` folders of every pack, walking the chunks of all 160 `.movie` files for picture
size, frame rate and length, reading every `Broadcast.ini` and the video game `.ini` files, comparing the user
folder's copy, listing the user folder's `Movies` folders and their dates, finding the channel objects in each
pack's objects package and listing their resources, reading the codec list in the registry and the Steam install
script, and reading the text and import list of `Sims2EP9.exe` (its code is encrypted by the Steam wrapper, so it
was not taken apart). Nothing was written outside the session's scratch folder and this note.

## Sources

- [Mod The Sims: Tutorial - Custom Television Channel][mts66769], Eric, June 2005, and [page 8][mts66769p8]
  (Sophie-David and others on `Broadcast.ini` copies and blue screens).
- [Mod The Sims: Gain logic with the Discovery Channel][mts553116], Bubblebeam: clip folder, 128 x 128 at 15 fps.
- [Mod The Sims: 7 TV channels][mts662429], the_sim_of_manu, December 2021: AVI clips, user folder, ini.
- [Mod The Sims: Custom Movies (tv)][mts682690], February 2024: clips in existing channel folders, white screen,
  VP6.
- [Mod The Sims t=653644][mts653644]: VP6 as the codec the Sims games install.
- [Mod The Sims: The Sims 2 TV Clip Randomiser][mtsrandom], Blueybre, 2023 to 2025: clip order by name.
- [Mod The Sims: Enhanced TV clips][mtsenhanced], guirnaldas, 2022: a default replacement through same-named files.
- [MultimediaWiki: Electronic Arts MAD][mad]: the `.movie` video format.
- [EA's content policy][eapolicy].

[mts66769]: https://db.modthesims.info/showthread.php?t=66769
[mts66769p8]: https://modthesims.info/showthread.php?t=66769&page=8
[mts553116]: https://modthesims.info/download.php?t=553116
[mts662429]: https://modthesims.info/d/662429/7-tv-channels-increase-hobbies-and-skills.html
[mts682690]: https://db.modthesims.info/showthread.php?t=682690
[mts653644]: https://modthesims.info/showthread.php?t=653644
[mtsrandom]: https://db.modthesims.info/d/674392/the-sims-2-tv-clip-randomiser.html
[mtsenhanced]: https://modthesims.info/download.php?p=5872635
[mad]: https://wiki.multimedia.cx/index.php/Electronic_Arts_MAD
[eapolicy]: https://help.ea.com/en/articles/security-and-rules/ea-content-policy/
