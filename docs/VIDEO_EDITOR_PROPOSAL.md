# A video editor in Studio: survey and proposal

Your request: "Can we give the ability to make videos easily (like Final Cut etc) where you put animations and
anything else together in a smooth custom video?"

**Built**, as Studio's Videos. This is the design as it was agreed, kept for its reasons; what's true now is in
[studio/README.md](../studio/README.md).

- Surveyed on branch `video-editor`, cut from main at 38d5eef (12 Dec 2026).
- The pictures are mock-ups. They're static pages drawn in the app's own colours and controls, at 1280 by 800, with
  Studio screenshots as the clips. They're in [`video-editor-mockups/pictures/`](video-editor-mockups/pictures/),
  and the pages they come from are next to them.

Contents: [1. What Studio has now](#1-what-studio-has-now) · [2. The idea](#2-the-idea-in-short) ·
[3. Mock-ups](#3-mock-ups) · [4. Common jobs and clicks](#4-common-jobs-and-how-many-clicks) ·
[5. Reused and new](#5-whats-reused-and-whats-new) · [6. Left out](#6-left-out-of-the-first-version) ·
[7. Things to know](#7-things-to-know) · [8. For you to decide](#8-for-you-to-decide) ·
[9. How it would be built](#9-how-it-would-be-built)

## 1. What Studio has now

Studio can already make several kinds of moving picture, but each one ends up as a separate file. You can't put two
of them together without another program.

| What | Where | How it's saved now | Limits that matter here |
|---|---|---|---|
| Scene's timeline: poses that play smoothly, camera points, copied moves | Scene, Timeline | Save picture, A video: recorded **as it plays on screen** | Up to 60 seconds. A slow PC can drop frames, because it records in real time. |
| One loop of a dance, move or interaction | Scene, Moves | Save picture, A video, "What's playing, one loop" | The game's dances **aren't kept** in a saved scene. Each press of Dance mixes new moves. |
| Moves copied from a video | Scene, Copy from a video | Kept in the scene. Recorded as above. | None for this. |
| Music videos | Scene, Copy from a video, A whole song | An MP4 drawn **frame by frame**, with the song's own sound | The whole song only. No cross-fades between shots (Known issues). |
| Pictures | Save picture, A picture; Keep with the Sim | PNG or JPG in Downloads. Kept pictures show on Sims' pages. | — |
| Story page | Save picture, Add to a story page | Several shots and captions as **one picture** | A still picture only. |
| Captions, speech bubbles, camera effects | Scene tab | Drawn over pictures, videos and music videos | Up to 10 per scene. |
| Music and sounds | Scene tab, Music; each Sim's Sound | The game's music, your own file, or the microphone | One music track per scene. |

The best building block is the music video maker's way of making an MP4. It draws each frame in turn, so no frame
is ever dropped however slow the PC is. It writes the file in pieces as it goes, so it can carry on after a stop.
The editor would use the same way for everything.

Two more things the editor can build on:

- **The game's dances can be made to repeat exactly.** Studio picks each dance move with a "seed" number. With the
  same seed, the dance always picks the same moves. So a clip can keep its seed, and the dance you saw is the dance
  in the video.
- **The 233 ms fade.** Inside a clip, Sims change from one move to the next over 233 ms, as the game does. Between
  clips, the editor adds picture joins: cuts, cross-fades and fades through black.

## 2. The idea in short

- **The video editor** is its own screen in Studio's window, beside Scene. A video has one row of pictures, with
  rows for titles, music and sounds under it, much like iMovie.
- **Clips go into the picture row** one after another, with no gaps. To change the order, drag a clip. To shorten
  it, drag either end. Split cuts a clip in two at the red line.
- **Kinds of clip:**
  - a moment from Scene;
  - any saved scene;
  - a music video, or part of one;
  - a picture;
  - a title card.
- **Getting clips from Scene is one button.** In Save picture, A video, there's a new **Add to my video** button
  next to Save video. It takes what you'd have recorded: the timeline, or what's playing. It keeps a copy of the
  scene as it is then, and the dance's seed. Changing the scene later doesn't change the clip, unless you choose
  Change it in Scene from the clip.
- **Joins:** the small square between two clips says how they join: cut, cross-fade, through black, through white,
  or slide, and how long it takes. New joins are a half-second cross-fade, so a video is smooth without any extra
  work.
- **Camera moves:**
  - For a Scene clip: keep the scene's own camera (including its camera points), or choose Slowly closer, Slowly
    further, Round them, Pan left or Pan right.
  - For a picture or a music video: the same list, done by moving across the picture.
- **Fades:** the video fades in from black and out to black unless you say otherwise. Titles and music fade in and
  out too.
- **Sound:**
  - Your own music or the game's music goes on the Music row and runs under everything.
  - Short sounds go on the Sounds row.
  - Each Scene clip brings its own sound (voices and its music), with a volume for that clip.
- **Make the video** draws the whole thing frame by frame into one MP4 file (720p or 1080p), then Save to your
  Downloads folder, as the music video maker does.
- **Smooth playback while you edit.** Each Scene clip is drawn to a working video in the background as soon as it's
  added. The clip shows "Getting it ready" until it's done. After that it plays smoothly in the editor, with the joins
  and titles, so what you watch is what you'll get. Make the video then only puts the pieces together, and redraws
  just the clips that changed.

## 3. Mock-ups

### Mock-up 1: the editor, one clip selected

![The editor](video-editor-mockups/pictures/v1-editor.png)

- **Top bar:**
  - Scene goes back to Scene.
  - The video's name, with its length and whether it's saved.
  - Undo and Redo.
  - Add… opens one box for adding anything (mock-up 2).
  - Make the video.
  - File: New video, Open a video, Rename, Delete with Undo.
  - Help, which starts the tour.
  - Close.
- **The picture** shows the moment under the red line, with its title. Under it: back to the start, Play (Space),
  the time, and Full screen.
- **The panel** shows whatever's selected. For a Scene clip:
  - Part used: drag the white ends, or type the times.
  - What they do: the scene's timeline, or a dance or move from the Moves list.
  - Camera.
  - Into this clip: how it joins the one before.
  - The scene's own sound.
  - Change it in Scene and Remove.
- **The timeline:**
  - Split, Duplicate, Remove, the colour key and Zoom.
  - Below them: Titles, Picture, Music and Sounds.
  - One Scene clip ("Hug") is still getting ready, at 40%.
  - The picture has "Slowly closer" on it.

### Mock-up 2: Add…, one box for everything

![Add to the video](video-editor-mockups/pictures/v2-add.png)

- **Down the left:**
  - From Scene: what you collected with Add to my video.
  - Saved scenes.
  - Music videos.
  - Pictures: kept pictures, plus one from this PC.
  - A title.
  - Music and sound: the game's music, your own file, or the microphone, as Scene's sound picker has them.
- **Choosing clips:** click several to choose them in order, then Add. They go in at the red line.

### Mock-up 3: Scene's Save picture, with Add to my video

![Add to my video in Scene](video-editor-mockups/pictures/v3-scene-add.png)

- **A video** in Save picture gets **Add to my video**, with a short list:
  - the video you had open last;
  - your other videos;
  - A new video.
- **Afterwards:** a message at the bottom says "Added to The Baldwins' week", with Open it.
- **Unchanged:** Save video still saves straight to Downloads.

### Mock-up 4: choosing how two clips join

![A join](video-editor-mockups/pictures/v4-join.png)

- **Changing a join:** click the square between two clips. Choose Cut, Cross-fade, Through black, Through white or
  Slide, and Quick, Half a second or One second. "Use for every join" changes them all at once.
- **The whole video's settings:** with nothing selected, the panel shows them:
  - how it starts and ends (fades);
  - the join new clips get;
  - its shape: Wide (16:9), or Square for phones.

### Mock-up 5: making the video

![Make the video](video-editor-mockups/pictures/v5-make.png)

- **Before it starts:** choose the size and the file's name.
- **While it runs:** two bars show the work. First, any clips not ready yet; then, putting it all together. Each has
  a real percentage and the time left.
- **You can keep editing.** A clip changed meanwhile is drawn again.
- **Stopping:** Stop keeps what's done, and pressing Make the video again carries on.
- **Afterwards:** "Save to your Downloads folder" and "Make it again", as music videos have now.
- **The time shown is made up for the mock-up.** Real speeds get measured in the first build step.

### Mock-up 6: a title selected

![A title](video-editor-mockups/pictures/v6-title.png)

- **Words:** the words and an optional second line.
- **Style:**
  - Bottom left, like a name on TV;
  - Big in the middle;
  - Top;
  - Credits rolling up, for an ending.
- **Look:** Lettering (Plain, Bold, Old film) and Colour.
- **Comes and goes:** fades in and out, or just appears.
- **On the timeline:** drag a title along its row, and drag its ends to make it longer.
- **Title cards:** a title on its own coloured card is a clip in the picture row (the black "The Baldwins" card).

## 4. Common jobs, and how many clicks

Counted from the mock-ups. Typing a title and choosing a file in Windows' own box aren't counted as clicks.

| Job | Clicks |
|---|---|
| Put what's playing in Scene into your video (Save picture, A video, Add to my video, the video) | 4 (3 when Save picture remembers A video) |
| Open the editor from Scene's message | 1 |
| Add two saved scenes or collected clips (Add…, kind, click two, Add 2) | 5 |
| Change the order | 1 drag |
| Shorten a clip | 1 drag, or select it and type |
| Change a join (the square, Cross-fade) | 2 |
| Make every join the same (the square, a kind, Use for every join) | 3 |
| Add a title card (Add…, A title, type, Add) | 3 |
| Put a title over a clip (red line there, Add…, A title, Over the picture, type, Add) | 4 |
| Add your own song under everything (Add…, Music and sound, Your own file, choose it) | 3 |
| A camera move on a picture (select, Camera, Slowly closer) | 3 |
| Split a clip (click the time, Split) | 2 |
| Undo anything | 1 (Ctrl+Z) |
| Make the video and save it (Make the video, Make, Save to your Downloads folder) | 3 |

**First video, start to finish.** Three moments from Scene, a title card and a song, then saved: about 20 clicks.
Today this can't be done in the tracker at all.

## 5. What's reused, and what's new

**Reused from the music video maker:**

- drawing each frame in turn, so nothing is dropped;
- the MP4 writer and its sound (copied as it is, or turned into AAC when needed);
- writing in pieces and carrying on after a stop;
- the progress bar and time left;
- Save to your Downloads folder.

The MP4 writer moves into a file of its own, shared by both. Music videos come out exactly as they do now; a test
proves it on fixed data.

**Reused from Scene:**

- the 3D drawing, lights, setting and lots;
- timeline poses and copied moves;
- camera points, eased as now;
- the game's dances and moves, played by their seed;
- the 233 ms fade between moves inside a clip;
- camera effects, captions and bubbles, drawn into each frame as now;
- Sims' sounds and the scene's music;
- the sound picker, for the game's music and your own;
- Undo and Redo, done the same way;
- the Story page's way of collecting shots, which Add to my video copies.

**New:**

- the editor screen;
- Add to my video, which keeps a copy of the scene and the dance's seed;
- drawing a scene's sound without playing it, so a clip's voices can go into the file;
- working videos for each clip, made in the background;
- joins, titles, camera moves on pictures, and fades;
- one sound mix of the music, sounds and each clip's own sound;
- reading a music video's frames to use part of one;
- tracker routes for videos, in `<data>\studio\edits`, one folder per video. Each video's plan is plain JSON that the
  tracker checks on the way in and out, as scenes are.

## 6. Left out of the first version

These were left out to keep the first version simple and finished. Any of them can come later.

- Picture in picture, split screen, or two pictures at once. There's one picture row.
- Slow motion and speeding up.
- Matching cuts to the music's beat. (The music video maker already finds the beat, so this is a natural next step.)
- Volume that rises and falls inside a clip, and music that drops under voices by itself. Each clip and sound has
  one volume, plus fades.
- Your own video files from the PC, such as phone clips. Only Studio's own music videos go in at first.
- Making a new copied move from inside the editor. That stays in Scene, which then has Add to my video.
- A phone view of the editor.
- Videos on TVs in the game. That's still set aside in PARKED.

## 7. Things to know

- **Getting clips ready takes time.** Each Scene clip is drawn frame by frame, as music videos are. This doesn't
  slow you down, because it happens in the background while you edit. Real speeds get measured in the first build
  step, before anything is promised in the app.
- **Space on the disk.** The working videos take about 75 MB a minute at 1080p. They show in Studio's storage list
  with a Clear button, and are made again when needed.
- **Each clip keeps its own copy of the scene.** That way, a video doesn't change when you change the scene. To
  change a clip, use Change it in Scene, which opens that copy.
- **A video can be up to 10 minutes** at first, to keep files and making times sensible.
- **It needs Edge or Chrome,** which can make MP4 files. The tracker already opens in Edge. Another browser gets a
  plain message.
- **Music video Known issues stay as they are.** A music video's own clips are used as they were made.

## 8. For you to decide

1. **Where the editor opens.** My suggestion: as its own part of Studio, "Videos", in Studio's menu beside Faces,
   Babies and Scene, plus Add to my video in Scene. Or it could open only from Scene.
2. **How clips join by default.** My suggestion: a half-second cross-fade, so videos are smooth from the start. Or a
   plain cut, as most editors start with.
3. **Your own video files** (phone or camera MP4s) in the first version, or later. My suggestion: later. It's not
   hard, but it adds another kind of file to check.
4. **Anything you'd move** from section 6 into the first version, or the other way.

## 9. How it would be built

In steps, each one checked before the next. Every step gets Studio's page checks
(`studio/tests/page_checks_studio.js`), route and checker tests (`tests/test_studio.py`), the README and Known issues,
and What's new lines in `docs/PARKED.md`.

1. **The shared MP4 writer and the video store.** The writer moves out of the music video maker, with a test that
   its bytes are unchanged. The routes and the plan checker are added, with hostile-request tests. The drawing
   speed is measured on this PC.
2. **Add to my video** in Scene, and working videos for Scene clips (pictures and sound).
3. **The editor screen:** picture, timeline, Add…, dragging, trimming, Split, Undo, playback.
4. **Joins, titles, camera moves, fades,** and the sound mix.
5. **Make the video:** the final MP4, carrying on after a stop, Save to Downloads.
6. **The tour, Help and What's new.** Then a full build on a branch brought up to date with main. It's pushed only
   with your OK.
