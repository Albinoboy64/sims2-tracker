# Interface changes of 21 Dec 2026: status

**All 52 items are built** (the owner chose "all as recommended"), in eleven commits on `main` whose messages
start "Interface changes" (plus item 16's "Goals stay with the Sim" and a Lot maker move-only commit). They were
built in a cloud session on the branch `claude/friendly-meitner-hkdxi4` and fast-forwarded into `main` on
21 Dec 2026.

**Not released yet.** `VERSION` in `server.py` is still 8.36. The What's new lines wait in `docs/PARKED.md`
("What's new, ready for the next release"). The release has to run on the owner's Windows PC:

1. `git pull` on `main`.
2. Check nothing else is running tests on the PC.
3. `py tools\release.py --bump` (raises VERSION to 8.37, moves the waiting What's new lines into `WHATS_NEW`,
   builds, runs every test, scans, pushes and publishes, then the after-release check).

Checked in the cloud copy (Linux): the page checks, Studio's screen checks, test_studio, test_words, test_docs and
test_pagefiles. The only failures were ones already there before this work: two page checks (part 2 "Review of
65f6975…", part 3 "8.35 review C16…"), two Studio server tests (`test_photo_sims_wearing_a_downloads_file`,
`test_whether_the_game_is_in_front`) and some Studio screen checks that need the real game's 3D files. The full
Windows build hasn't run on them yet, and the 3D views' new keys (item 52) want trying by hand.

How to tell this work is in a clone: `git log --oneline --grep "Interface changes, batch J"` finds the last batch,
and `docs/PARKED.md` says "Done: all 52."
