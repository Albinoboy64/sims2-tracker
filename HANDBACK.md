# Hand-back: a PDF maker for the family story book (brief 10)

Branch `handover/storybook-pdf`. Only new files: `storybook_pdf.py`, `tests/test_storybook_pdf.py` and this note.
Nothing in the app calls it yet.

## What's done

- `storybook_pdf.make(book, out_path) -> [(picture path, reason)]`: A4, a title sheet, each book page starting a new
  sheet with its heading, paragraphs and captioned pictures, page numbers, Times in WinAnsi. Written under a
  temporary name and renamed. The same input gives the same bytes. Plain Python, no new dependencies.
- JPEG goes in untouched (turned the right way up from the camera's note); PNG of every kind, including 16-bit,
  palette and interlaced, with transparency flattened onto white.
- 16 tests: structure (cross-reference offsets, object and page counts, stream lengths), text only, both picture
  kinds, long text over several sheets, accents, every PNG row filter, missing and damaged pictures, 900 randomly
  damaged pictures, a failed save, and a render with Windows' own PDF reader (skipped where there isn't one).

## Not checked in Edge

The brief asks for a sample to open cleanly in Edge. Headless Edge loads its PDF viewer and draws nothing, and I
didn't open a window on the owner's screen. A sample was rendered with Windows' PDF reader instead and looked right.
The sample is `Desktop\Claude\handover-briefs\returned\storybook-sample.pdf`: open it in Edge to confirm.

## What Phase 7 should know

- `book`: `title`, optional `subtitle`, `pages` of `heading`, `paragraphs` (strings; a newline is a line break) and
  `pictures` of `path` and `caption`. All parts are optional.
- Show the returned notes to the player, so a left-out picture isn't a surprise.
- Text outside the WinAnsi set (other alphabets, emoji) becomes "?". Sim names in those alphabets would need an
  embedded font: a bigger job.
- Pictures are stored whole, so many large ones make a large file. Shrink them before passing them in if size
  matters. A 1920 x 1080 PNG takes 0.03 s without transparency and about 1.6 s with it.
- Pictures over 40 million pixels or 60 MB are left out with a note. A caption is cut after 12 lines.
- A picture is never enlarged: at most one point per pixel, the page's width and 60 % of its height.
- The only default wording is "Family story" (when there's no title) and "A picture is missing here".

## What I'd change in existing files

Nothing for this brief.

## Downloads

None.
