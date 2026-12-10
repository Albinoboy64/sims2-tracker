# Giving Studio's Sims the game's own voices

Research note, 10 December 2026. Nothing was built and no project code was changed. The game was not started, and
nothing was written to the game's folders or saves. The figures below come from reading the installed Legacy
Collection read-only (Steam copy, Base plus EP1-EP9 and SP1-SP7), and from the owner's Legacy neighbourhood files,
also read-only.

## The short version

- The game's Simlish voices are about 103,000 short clips in 59 packages called `Voice1.package` to `Voice6.package`
  (plus `VoiceR1` and `VoiceR2` from Open for Business on), about 1.5 GB in all. A typical clip lasts 3.3 seconds,
  and together they make about 106 hours.
- Studio can already play them. `studio/sound.py` decodes the voice format (Speex, 32,000 samples a second, in a
  small Maxis wrapper) and was tested here on 150 random clips with no failures.
- What Studio lacks so far is the meaning of each clip. The clips carry no readable names, only number codes.
  This research found how to recover the names: the game names each voice line after the animation that triggers
  it, followed by a short code for the speaker, for example `vox_react_laugh_mild_giga_afa`. The number code is
  worked out from that name with the same two checksums Studio's custom content checker already uses.
- Using the event names found in the game's own animations, 94% of the voice "tracks" (28,172 of 30,022) and 94% of
  the clips (86,210 of 91,689) get a name, and with it an age, a sex, a voice and a situation.
- The speaker code is: `a`, `t` or `e` for adult, teen or elder, then `f` or `m`, then the voice: `a` or `b` (adults
  have two voices each, teens and elders one), or `g` for a ghost. Children are `ca` (one voice for both sexes),
  toddlers `p`, babies `b`, Servo the robot `sev`, and the Pets animals have their own codes.
- A Sim's own voice is in their Sim Description, at the field the game itself labels "Voice Type". It is a random
  16-bit number. Modders report that only its lowest bit matters: odd and even pick the two adult voices. Which of
  odd and even is voice `a` is the one thing still to confirm, and that needs one listen in the game.
- Mood is not stored as such, but the names say it: `laugh`, `cry`, `sigh`, `flirt`, `greet`, `angry`, `scream`,
  `shock` and so on. A simple word list sorts most clips into moods.

Recommendation: build a "voice index" that Studio makes once from the owner's own game files (about half a minute
the first time, then kept), and let a Studio Sim speak with clips picked by its age, sex, voice and the mood of the
moment. Details and cost are below.

## 1. Where the voices live

Each pack folder has its own sound packages under `TSData\Res\Sound`. The voice ones are:

| Pack | Voice packages |
| --- | --- |
| Base game | Voice1-Voice6 |
| University, Nightlife, Seasons, Bon Voyage, Free Time, Apartment Life (EP1, EP2, EP5-EP8) | Voice1-Voice6, or four of them |
| Open for Business (EP3), Pets (EP4) onwards | also VoiceR1 and VoiceR2 (Servo the robot) |
| Mansion and Garden (EP9) | Voice1, Voice2, Voice6 (a few dozen clips) |

The split between Voice1 and Voice6 is by situation, not by speaker: every package holds all the adult, teen and
elder voices in about equal numbers. The VoiceR packages hold Servo's lines only.

What is inside, counted across all 59 voice packages:

| Resource | Type code | Count | What it is |
| --- | --- | --- | --- |
| Sound clip | 0x2026960B | 103,072 | The audio itself: 103,024 in Speex ("SPX1"), 48 in Maxis XA |
| Track settings | 0x0B9EB87E | 33,205 | A small XML property list for one voice line |
| Hit list | 0x7B1ACFCD | 33,150 | The list of clips the game picks from for that line |
| Directory | 0xE86B1EEF | 59 | The package's list of compressed resources |

How they link up: the game asks for a voice line by name. The name gives a track (and a hit list with exactly the
same number codes). The hit list holds 1 to 18 clip codes, 3 on average, and the game plays one of them, which is
why a Sim does not say exactly the same thing every time. A hit list is a 4-byte version (0x38), a 4-byte count,
then 8 bytes per clip (its two instance numbers). The track settings are XML with hashed keys, for example the
sample rate (32000), a type word ("Track") and the track's own codes; none of the keys are needed for playback.

The clip format, as Studio's `sound.py` already reads it: "SPX1", a version byte, the decoded size in bytes, the
Speex mode (2, ultra-wideband, 32,000 samples a second), 640 samples a frame, then frames of one length byte and a
Speex packet. A sample header from Base Voice1: `SPX1 01 | 10 36 02 00 | 02 00 00 00 | 80 02`, so 144,912 bytes of
sound, 2.26 seconds. The 48 XA clips use EA's ADPCM, which `sound.py` also decodes.

Lengths (from the header of every clip): median 3.3 seconds, 90% under 7.4 seconds, about 106 hours in total.

## 2. How the clips are named

None of the resources holds a readable name, and there is no table in the game files that maps codes to voices.
The codes are checksums of the names, the same scheme the game uses for its 3D resources:

- first instance number = `0xFF000000` plus the CRC-24 (OpenPGP variant) of the lower-case name;
- second instance number = the CRC-32 (MPEG-2 variant) of the lower-case name.

This was checked on known names first: `splash` and `phone_ring` both match tracks in the base game on both
numbers. Studio already has both checksums (`ccscan.crc24` and `ccscan.crc32_mpeg2`).

Where the names come from: the game's animations. Every animation that makes a Sim speak carries an event with a
name such as `vox_soc_waveA` or `vox_react_shooA`. A scan of all animation resources (type 0xFB00791E) in the Base
`Sims3D` packages and every pack's `3D` packages found 5,665 distinct `vox_` event names. The final capital letter
is the animation's age (A adult, C child, P toddler, B baby, D large dog, L small dog, F cat and so on).

To find the voice line, the game adds a speaker code to the lower-case event name. Trying every short code against
the tracks found exactly these (counts are named tracks):

| Code | Speaker | Named tracks | Minutes of sound |
| --- | --- | --- | --- |
| `afa`, `afb` | adult woman, voice a or b | 2,919 / 2,915 | 656 / 640 |
| `ama`, `amb` | adult man, voice a or b | 2,925 / 2,922 | 648 / 619 |
| `tfa`, `tma` | teenage girl, teenage boy | 3,011 / 3,013 | 698 / 670 |
| `efa`, `ema` | elderly woman, elderly man | 2,918 / 2,926 | 636 / 628 |
| `ca` | child (one voice for both) | 1,629 | 356 |
| `p` | toddler | 226 | 53 |
| `b` | baby | 32 | 7 |
| `afg`, `amg`, `tfg`, `tmg`, `efg`, `emg`, `cg` | ghost versions (scares, hauntings, a few reactions) | about 50 each, 25 for children | about 12 each |
| `sev` | Servo the robot | 2,912 | 202 |
| `nda`, `nla`, `nka` | large dog, small dog, cat (Pets) | 162 / 154 / 117 | 33 / 32 / 20 |
| `ndg`, `nlg`, `nkg` | ghost large dog, small dog, cat | 27 / 27 / 17 | 5-7 |
| `sk` | skunk (uses the cat animations) | 5 | under 1 |

Examples, all in Base Voice3 or Voice5:

| Name | Codes | Clips |
| --- | --- | --- |
| `vox_react_laugh_mild_giga_afa` | FF9DA5DE 1869E182 | 6, each about 1.3 s |
| `vox_react_laugh_mild_giga_amb` | FF024E46 ED89DBDA | 4, about 1.1 s |
| `vox_soc_wavea_tfa` | FFEAE9B7 70FD39A6 | 8, 1.1 to 2.2 s |
| `vox_react_cry_sobc_ca` (child animation, so the age letter is c) | FF142C43 882FA86C | 4, about 1.9 s |

This agrees with what the community says about the cast: two voices for each adult sex, one each for teens, elders
and children (the child voice is shared), and a heavily altered voice for Servo ([The Sims Wiki: Voice][simswiki]).
The game itself has the matching code: its program contains the message "BuildVoiceSuffixFromObjectId failed" next
to the patterns `%c%c` and `%c%c%c`, which fits a two- or three-letter speaker code built from the Sim.

What is not named yet: about 1,850 voice tracks (6%) and about 5,500 clips. Their names are not in the animations
or the text lists searched. They are probably lines started by object scripts or the program itself; they can be
left out.

Young adults (University): there is no separate young adult code. The Sims Wiki says the teen voice actors also
voice young adults, but the game may equally use the adult codes for them. This needs checking (see open
questions).

## 3. Which voice a Sim has

The game's own list of person data labels (text list "Person Data Labels" in the objects package) names entry 0x58
"Voice Type". In a Sim Description (SDSC, 0xAACE2EFB) that is the 16-bit value at offset 0xBC, between the elder
life score and the job (Studio's `sims2data.py` already places entry N at 0x0C + 2 x N, and the neighbours here
check out: age at 0x80, gender at 0x8E, job at 0xBE).

In the owner's Legacy neighbourhoods (1,431 distinct Sims, read-only) the values are spread over the whole range 0
to 65,535, with odd and even close to half and half in every age group:

| Age and sex | Even | Odd |
| --- | --- | --- |
| Adult women | 184 | 181 |
| Adult men | 189 | 212 |
| Teens | 69 | 71 |
| Elders | 240 | 199 |
| Children | 28 | 30 |

A handful have 0. Sims made at the same time get nearby values, which suggests the game draws them from a random
seed at birth or creation.

What modders report: jonasn on Mod The Sims (August 2024) says the voice type is "essentially a random number picked
at his birth", that only one or two voices exist in each age group, and that flipping the lowest bit chooses
between the two ([Mod The Sims t=685992][mts685992]). A player who listened to phone calls listed eight adult
values; the two the player heard as the same actor (0xDCF8 and 0xE918) are both even, which fits the lowest-bit
rule ([PF's simblr][pforest]). The same player found that editing the value cannot change a voice's age or sex,
which also fits: age and sex come from the Sim, only the a/b choice comes from this number.

So, for a Sim from the owner's game: age and sex from the Sim Description as now, and voice `a` or `b` from the
lowest bit of the value at 0xBC. Which of odd and even is `a` is not known yet. The Sims Wiki says the voice is
"chosen automatically by the game upon the Sim's birth or creation" and players cannot pick it in Create-a-Sim
([The Sims Wiki: Voice][simswiki]), so there is no menu to compare against.

Pitch: some players hear voices differ in pitch between Sims ([Mod The Sims t=453132][mts453132]), and the program
has settings named `AdjustVoxSampleRate`, `ForceVoxSampleRate` and `SimSpeedPitchMultipliers`. Nothing found here
shows the game shifting pitch per Sim. If it does, the other 15 bits of Voice Type would be the obvious source. This
is an open question, not a finding. The program itself is protected (its code section is encrypted by the Steam
wrapper), so it was not taken apart.

## 4. Mood

The game does not tag clips with moods, but the event names are descriptive. Of the 5,534 event names that matched
a track, plain word matching sorts many of them:

| Mood or kind | Event names (approximate) | Words matched |
| --- | --- | --- |
| Chatting | 233, plus most of the 790 `soc_` (social) names | talk, chat |
| Flirting | 150 | flirt, kiss, romance |
| Greeting | 119 | greet, hello, wave |
| Angry | 97 | angry, mad, yell, argue, fight |
| Laughing | 53 | laugh, giggle |
| Happy | 49 | happy, cheer, woo, yay |
| Sad | 36 | sad, sigh |
| Crying | 34 | cry, sob, wail |
| Disgusted | 26 | gross, retch, disgust |
| Scared | 22 | scream, scare, fear |
| Surprised | 22 | shock, surprise, gasp |
| Tired | 13 | tired, yawn |

The word list needs a careful pass by hand (for example `mad` also matches unrelated words), and a short list of
favourites per mood would sound better than a blind keyword match. The biggest group, `soc_talk_*` and
`soc_listen_*`, is the general Simlish chatter that suits most scenes.

## 5. Recommended approach for Studio

1. **Voice index, made from the owner's own files.** Read the event names from the animations (about 24 seconds
   here with the files already in the disk cache), add each speaker code, hash, and look up the tracks and hit
   lists in the Sound packages (about 5 seconds). Keep the result with the package sizes and dates, as
   `sound_sets` already does, and redo it only when a pack changes. Nothing is copied out of the game: the index
   holds names and number codes, and the sound is decoded from the owner's install when it plays, as now.
2. **Pick by speaker.** For a Studio Sim made from a game Sim: age and sex from the Sim Description, voice a or b
   from the lowest bit of Voice Type (once confirmed). For a Sim made in Studio: let the owner pick "voice a" or
   "voice b" (adults only), with a short sample of each. Young adults follow whatever the check below finds.
   Ghosts, Servo and pets get their own codes where the scene calls for them.
3. **Pick by mood.** A mood menu (chatting, laughing, crying, angry, flirting, greeting, surprised, scared, sad,
   happy) backed by a hand-checked list of event names for each. For each line, pick one clip at random from its
   hit list, as the game does, and avoid repeating the last clip.
4. **Fit to the scene.** Clips are short, so a music video or scene line is a run of clips with small gaps.
   Lip movement can follow the decoded loudness, which Studio already has once a clip is decoded.

Cost, roughly: a new module of a few hundred lines (index, mood table, picking), a small change to the Sound panel
to show voices by speaker and mood instead of by package, tests against the counts in this note, and one hand pass
over the mood word list. No new download is needed (Speex is already in `studio/vendor`), nothing is written to the
game, and no custom content is made, so the custom content rules do not come into it.

Sharing: playing the clips inside Studio on the owner's own PC is the same as the game playing them. If music
videos with game voices are shared publicly, EA's content policy allows fan videos made with its games for personal
projects, including YouTube monetisation through the partner programme, but not selling them or putting them
behind a paywall, and asks for a line saying the video is not endorsed by EA ([EA's content policy][eapolicy]).

## Built (Studio 0.84, 10 Dec 2026)

Built as recommended above in `studio/voices.py` and the "Their voice" tab of a Sim's sound. Measured on the
Legacy copy: 59 voice sets, 29,085 lines and 90,202 clips, the index made in 22 s and read back in under 0.1 s
(3.7 MB). An adult has about 2,900 lines, a child 1,626, a toddler 222 and a baby 32. A run of 8 seconds is made
in about 0.02 s. Lines are listed by a plain form of their event name ("React, laugh, mild, gig").

## How the game picks (read from the game's own code, 10 Dec 2026)

The owner asked for the open questions to be settled from the decompile. The decompile (`TS2 Decomp.rep/Files/Code.c`)
shows the start and the age letter but not the whole thing:
- every voice event carries the Sim's person data 0x3A (age), 0x41 (sex) and 0x58 (Voice Type) to the sound system
  (FUN_006b9c10, Code.c ~548460, and FUN_006418b4 ~465940, which adds "_" and the speaker code to the event name);
- the age letter (FUN_006403d4, ~465137): `b` under 2, `p` at 2, `c` for children, `t` for teens, and for adults
  and elders `t` when person data 0xAF (at college, offset 0x16A) is set, else `a`, or `e` past age 50; `n` for any
  pet (person data 0xBA, species).

The function that builds the whole code, BuildVoiceSuffixFromObjectId (its strings `%c%c` and `%c%c%c` are in the
program but not in the decompile), was read from the running Legacy program instead: the game started on the
Legacy copy, about 300 bytes of its code read from memory (read only, nothing written), disassembled with Capstone,
and the game closed at its start screen. What it does:
- age 2 and under: one letter, `b` or `p`;
- otherwise three letters (two for children): the age letter above; then the sex letter, `m` or `f` from person
  data 0x41 (0 male, 1 female), or for pets by species 1 `d`, 2 `l`, 3 `k` (large dog, small dog, cat, as the
  tracker's species and pet skeletons name them); then the voice letter:
  - `g` if the Sim is a ghost (person data 0x44, lowest bit), checked first;
  - `a` for pets and for Sims at college;
  - otherwise `a` plus Voice Type modulo a number chosen by age from two tables in the program (age thresholds
    1, 2, 15, 18, 50 and above; divisors 1, 1, 1, 1, 2, 1). Only adults have 2, so only adults have two voices:
    **even Voice Type is voice A, odd is voice B**. Children, teens and elders always get `a`.

So both open questions are answered: odd is B (as Studio already guessed), and University students use the teen
voice (`tfa`, `tma`). Two corrections came with it: `nla` is the small dog and `nda` the large one (the note had
them the other way round), and ghosts get their own `g` voices, which Studio now picks for a Sim drawn as a ghost.

## 6. Open questions

1. **Odd or even for voice a.** Answered from the game's code (above): even is `a`, odd is `b`.
2. **Young adults.** Answered from the game's code: University students use the teen codes (`tfa`, `tma`).
3. **Pitch.** Does the game shift pitch per Sim, and if so from what? Only worth chasing if the owner hears a
   difference between two Sims with the same voice letter.
4. **The unnamed 6%.** Probably not worth chasing. If wanted, the remaining names may be in object scripts or the
   program and could be searched for later.
5. **Mood list.** The word list in section 4 is a first cut and needs the owner's ear.

## How this was measured

Throwaway scripts in the session's scratch folder, using `dbpf.Package` read-only: counting resource types in every
Sound package; dumping one track, hit list and clip header; checking the two checksums on known names; scanning
animations for `vox_` names; trying every one- to three-character code after a sample of 250 names to find the
speaker codes; then trying the found codes on all names. The Voice Type field was located through the game's own
"Person Data Labels" text list and read from the owner's neighbourhood packages. Nothing was written anywhere but
the scratch folder and this note.

## Sources

- [The Sims Wiki: Voice][simswiki], cast, two adult voices per sex, voice chosen at birth, Servo and ghosts.
- [Mod The Sims t=685992][mts685992], jonasn and kestrellyn (August 2024) on Voice Type and the lowest bit.
- [PF's simblr: changing a Sim's voice][pforest] (July 2024), sample Voice Type values heard on phone calls.
- [Mod The Sims t=453132][mts453132] (2011), Voice Type field in SimPE, players on pitch.
- [Mod The Sims wiki: XA][mtsxa], the XA sound format that `sound.py` follows.
- [Mod The Sims t=597994][mts597994] (2017), voice packages and decoding.
- [EA's content policy][eapolicy], fan videos and sharing.

[simswiki]: https://www.thesimswiki.com/wiki/Voice
[mts685992]: https://modthesims.info/showthread.php?t=685992
[pforest]: https://pforestsims.tumblr.com/post/755792307983400961/changing-sims-voice
[mts453132]: https://modthesims.info/t/453132
[mtsxa]: https://modthesims.info/wiki.php?title=XA
[mts597994]: https://modthesims.info/t/597994
[eapolicy]: https://help.ea.com/en/articles/security-and-rules/ea-content-policy/
