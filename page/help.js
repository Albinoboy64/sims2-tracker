/* ---------- help ---------- */
/* The single-key shortcuts, from KEYS, with each tool's own name from its toolbar label. */
function helpKeysHtml() {
  const label = id => toolName(id) || ({helpBtn: "Help", settingsBtn: "Settings"})[id] || id;
  return `When you're not typing in a box: <b>/</b> search · ` + Object.entries(KEYS).map(([k, id]) => `<b>${esc(k.toUpperCase())}</b> ${esc(label(id))}`).join(" · ")
    + ` · <b>Esc</b> closes a panel. With Ctrl, anywhere: <b>Ctrl+K</b> Find anything · <b>Ctrl+B</b> back up this neighbourhood · <b>Ctrl+Z</b> Undo, while its message shows`
    + `${window.Studio?.openShared ? " · <b>Ctrl+O</b> open a shared Studio file" : ""} · <b>Ctrl+,</b> Settings. <b>Alt+↑</b> and <b>Alt+↓</b> move a part of Today, a household in Rotation or a column. <b>Esc</b> in a box puts back what it had.${keyMode() === "off" ? " (Single-key shortcuts are off in Settings → Look & comfort.)" : keyMode() === "alt" ? " Hold <b>Alt</b> with each one (Settings → Look & comfort)." : ""}`;
}
/* (Phase 7 item 8) Third-party work in the tracker, for Help's credits page: [what, made by, used for, licence], our
   own HTML. Each was checked against its terms on 18 Dec 2026 (docs/HISTORY.md, "Release readiness"); a test wants
   every vendored library named here. KEEP UP TO DATE when something is added, upgraded or fetched. */
const CREDITS = [
  ["Python 3.15, with the parts that come with it (OpenSSL, SQLite, zlib and others)", "Python Software Foundation", "Running the tracker", "PSF Licence; the others' own terms, in <i>runtime\\LICENSE.txt</i>"],
  ["Fluent System Icons", "Microsoft", "The icons", "MIT (notice below)"],
  ["MediaPipe Tasks Vision 1.5.0, with its pose, face, hand and selfie models", "Google", "Finding people, faces, hands and hair in photos and videos (Studio)", "Apache 2.0"],
  ["ONNX Runtime Web 1.31.1", "Microsoft", "Running the picture models in the page (Studio)", "MIT"],
  ["SFace face recogniser", "OpenCV Zoo", "Comparing a Sim's face with the photo they're made from (Studio)", "Apache 2.0"],
  ["OSNet", "Kaiyang Zhou (Torchreid); weights from LibreYOLO and Qualcomm AI Hub", "Telling dancers apart in a music video, and the skin tone and hair colour of a Sim made from a photo (Studio)", "MIT"],
  ["PP-OCRv4 text finder", "PaddlePaddle authors (PaddleOCR), converted by RapidOCR", "Finding the writing in a picture to turn into Simlish (Studio)", "Apache 2.0"],
  ["mp4box.js 2.6.0", "GPAC, Télécom Paris", "Reading MP4 videos (Studio)", "BSD 3-clause"],
  ["Speex 1.2.1", "Xiph.Org Foundation and others", "Playing the game's voices (Studio)", "BSD"],
  ["SigLIP 2 picture model, fetched once on Get the model", "Google", "Matching hairstyles, and Find online's pictures, to a photo (Studio)", "Apache 2.0; other materials CC BY 4.0"],
  ["TripoSR, with the DINO picture reader, fetched once on its button", "Stability AI and Tripo AI; DINO by Meta", "Decor from a photo (Studio)", "MIT; DINO Apache 2.0"],
  ["The hair maker, fetched once on its button: TripoSG, with the DINOv2 picture reader, the YuNet face finder, Python and its libraries", "VAST AI Research; Meta; Shiqi Yu and others (OpenCV Zoo); the Python Software Foundation; each library's authors", "Hair from a photo (Studio)", "MIT; DINOv2 Apache 2.0; each licence is in the download"],
  ["TS2 Extender, downloaded from its author's GitHub when you install it", "Its author", "The Live link and the game fixes it brings", "No stated licence, so never bundled or shared by the tracker"],
  ["OpenStreetMap data, through the Overpass API", "© OpenStreetMap contributors", "Building outlines in the Lot maker", "ODbL"],
  ["FairFace", "Kimmo Kärkkäinen and Jungseock Joo (2021)", "Its photos fitted the guess of sex, skin tone and hair colour, and how facial hair, glasses and earrings are seen (Studio)", "CC BY 4.0"],
  ["Open Images V7", "Google, and the photos' own photographers", "Its photos taught the photo window to see earrings (Studio); none are included", "Labels CC BY 4.0, photos CC BY 2.0"],
  ["Wikimedia Commons", "The photos' own photographers", "Photos of glasses and pale beards set how the photo window sees them (Studio); none are included", "Free licences"],
  ["3D Facial Norms", "Seth Weinberg and others (2016)", "Its published averages by age shape a made Sim's child and teen faces (Studio)", "Published figures; no data included"],
  ["Items found online", "Their creators on Mod The Sims, LeeFish, the Internet Archive and Around the Sims 2", "Find online lists them, each linked to its own page", "Each creator's own terms"],
];
/* ---------- help: the player's guide (Phase 7) ----------
   Plain "how do I..." pages, in the side bar's groups. A group: {id, name, pages}; a page: {id, t: the question, b: its
   answer (our own HTML; a function when it reads the page as it is now)}. The first paragraph answers the question;
   the rest folds behind More about this (foldMore). Studio's shell.js adds its own pages to the Studio group
   (Studio.help), and shows the same pages in its own guide. A test checks every group and page is here and searchable.
   KEEP UP TO DATE: a new part gets a page here (or in Studio.help), in the same words as its buttons. */
const HELP = [
  {id: "hgWrong", name: "Something's wrong", pages: [
    {id: "crash", t: "Why did my game crash?", b: `
      <p>Open <b>Game stability</b>: it shows straight away, with <b>The last crash</b> at the top. It says when the game stopped, how much memory it was using, and why, read from the game's own logs, with how sure it is. It names a file that arrived in Downloads just before, if there was one.</p>
      <p>It also lists the files that arrived the day before (with <b>Set aside</b>, and <b>Find which one…</b>, which sets half aside at a time until a few games find the file), the tracker's own changes then, and offers <b>Open the Save check</b>, a check of the lot the game was on and <b>Restore the backup from before the crash</b>. <b>Other crashes in the last 30 days</b> is folded below it.</p>
      <p>Game stability also shows the game's memory limit, pink soup and graphics memory for your copy of the game; <b>Check Downloads</b> goes on to the full Downloads check. If you play with cheats on, it also explains the object errors the game wrote down, and names a file in Downloads that may be behind one. When the game starts with new files in Downloads, a message says so; if it then crashes, Game stability can find which file. <b>Report this crash</b> shows a report of it with names hidden, ready to copy for whoever is helping you.</p>`},
    {id: "missingcc", t: "How do I find a Sim's missing custom content?", b: `
      <p>Near the end of the Downloads check, <b>Sims' missing custom content</b> lists Sims in this neighbourhood whose hair, clothes or accessories aren't in Downloads. A Sim's page links to it from its <b>⋯</b> menu.</p>`},
    {id: "restore", t: "How do I restore a backup?", b: `
      <p>In <b>Versions &amp; backups</b>, open the neighbourhood and choose the <span class="chip">Backups</span> tab, with the newest at the top. Press <b>Restore…</b> beside the backup you want, with the game closed. The tracker backs up what's there first.</p>
      <p>Not sure which one? <b>Check</b> beside a backup shows whether any Sims, households or family links in it are missing from your neighbourhood now. A backup's <b>⋯</b> has <b>New version from this…</b>, which keeps it as a separate version and leaves the one you're playing alone, and Delete.</p>`},
    {id: "changes", t: "How do I undo something the tracker did to my game?", b: `
      <p>Open <b>Tracker's changes</b>: everything the tracker changed in this game's folders, newest first, with a way to undo each (<b>Undo</b>, or for a version, <b>Open Versions &amp; backups</b>). Close the game before undoing anything.</p>
      <p>It lists files set aside or updated in the Downloads check, TS2 Extender and the Live link, restores and switches in Versions &amp; backups, and everything Studio put in the game. Undone lines stay for 30 days.</p>`},
    {id: "error", t: "What do I do about an error message?", b: `
      <p>An error says what couldn't be done and why, and stays until you close it. Most go away if you do the same thing again in a moment (some have a <b>Try again</b> button): the game may have been saving, or a file was busy.</p>
      <p>If it keeps happening, <b>Copy details</b> on the message copies what someone helping you needs. Nothing in your game is changed by an error: the tracker stops before writing anything it couldn't check.</p>`}]},
  {id: "hg0", name: "Getting started", pages: [
    {id: "start", t: "How do I get started?", b: `
      <p>Open the tracker and keep its window open while you play. Each time you <b>save in The Sims 2</b>, this page updates within a few seconds, and anything that changed glows yellow for a moment.</p>
      <p>The tracker finds your game and its saves by itself. On a new copy, the welcome tour ends on <b>Today</b>, where <b>Start here</b> lists the first steps: save in the game, open a Sim's page, see who's next, back up, try Studio and, if you like, set up Live. Each is ticked once you've done it. The tools you'll use less often wait under <b>More tools</b> at the bottom of the side bar, and show themselves when they have something to tell you; <b>Settings → Look &amp; comfort → Keep every tool showing</b> shows them all.</p>`},
    {id: "games", t: "How do I switch to another neighbourhood or game?", b: `
      <p>Click the neighbourhood's picture at the top of the side bar and pick another one, or another Sims 2 game folder.</p>
      <p>The tracker finds The Sims 2 on your PC by itself, including the Ultimate Collection, the Legacy Collection (Steam or EA app), older versions, backups and copies on other drives. Custom neighbourhoods and copies are picked up too. If two have the same name, their folder name (like N004) is shown as well. A greyed-out one isn't in your game folder right now, but the tracker still remembers it.</p>
      <p>Saves somewhere unusual? Choose <b>Add a game folder…</b> at the bottom of that list and pick the folder that has a <i>Neighborhoods</i> folder inside. <b>Settings → Game folders &amp; packs</b> lists every game folder the tracker knows.</p>`},
    {id: "files", t: "Does the tracker change my game?", b: () => `
      <p>Only when you press a button that says so, and each one asks first. Reading your saves, the Save check and the Downloads check never change anything.</p>
      <ul><li><b>Restore…</b>, <b>Switch to…</b> and <b>Fresh Maxis start</b> in Versions &amp; backups change a neighbourhood folder (what was there is backed up or stored first).</li>
        <li><b>Set aside</b>, <b>Update</b>, <b>Make smaller</b> and <b>Put back</b> in the Downloads check change files in your Downloads folder (nothing is deleted, and Undo puts them back).</li>
        <li><b>Install</b>, <b>Update</b> or <b>Undo</b> for TS2 Extender, and turning the <b>Live link</b> on or off, change files next to the game's program (backed up first).</li>${window.Studio ? `
        <li>In Studio, <b>Put in the game</b> saves what you made into your Downloads folder, the lot bin, the Sim Bin or the game's music folders, and <b>Add</b> or <b>Keep</b> in Find online puts a download in Downloads.</li>` : ""}</ul>
      <p>These only work while The Sims 2 is closed. <b>Tracker's changes</b>, under Look after, lists every one of them, newest first, with a way to undo each.</p>`},
    {id: "find", t: "How do I find a tool, Sim or setting?", b: `
      <p>Press <b>Ctrl+K</b> for <b>Find anything</b>: type part of a tool, tab, setting, Sim, household or lot and press Enter. It also finds tools by what they do, such as "backup" or "crash".</p>
      <p>The search box at the top (or press <b>/</b>) does both jobs: it lists tools, settings, households and lots under itself as you type, and Sims too when a page covers the table. With the table showing, the table lists the Sims that match. To find something in this guide, type in the box at the top of Help.</p>`},
    {id: "tours", t: "How do I take a tour?", b: `
      <p><b>Tours</b>, at the top of Help (or type "tours" in Find anything), has a short tour for each part of the tracker. Each one dims the window and points at one part at a time: use the arrow keys or the buttons, and Esc to stop. <button class="btn small" id="tourAgain" type="button">Choose a tour</button></p>
      <p>After an update, a window shows what's new since the version you last used, even if you skipped a few, and can show you the new parts. <b>What's new in the tracker</b>, at the top of Help, shows it again, and <b>Every version</b> there lists all the earlier ones.</p>`},
    {id: "past", t: "How do I add history from before the tracker?", b: `
      <p>You don't need to do anything for most of it: the first time the tracker reads a neighbourhood, it tells each Sim's life so far from the memories the game keeps, under <b>Before the tracker started</b> in their Timeline tab.</p>
      <p>Those memories (born to their parents, first kiss, best friends, weddings, babies, promotions, losses) come in the order they happened, but the game keeps no dates for them, and it leaves out the filler memories it gives generated townies. Ready-made families' backstories are marked as the game's own story.</p>
      <p>If you kept <b>old saves</b> of a neighbourhood (copied folders or zips), <b>Add history from old saves you kept</b> (under ⋯ on the Timeline, and in each Sim's or household's own) reads them as dated snapshots: the Timeline gets real dates, Stats gets earlier points and the map earlier steps.</p>
      <p>To bring in notes and your rotation from a tracking spreadsheet you kept, use <b>Import…</b> above the table.</p>`},
    {id: "bars", t: "What does a progress bar tell me?", b: `
      <p>Anything that takes more than a moment shows a bar saying what it's doing, with a percentage whenever the tracker can tell how far it has got, or a moving stripe when it can't.</p>
      <p>You'll see one when the tracker reads your neighbourhoods for the first time, for Faces and Babies, comparing faces, checking custom content, backups and downloading an update.</p>`}]},

  {id: "hg1", name: "Playing", pages: [
    {id: "today", t: "How do I see what's going on before I play?", b: `
      <p>Open <b>Today</b> (key Y): who you're playing now, who's up next in the rotation, birthdays in the next two days, what's changed since you last played, and anything worth a look, like a Save check problem or a backup that's due.</p>
      <p><b>Neighbourhood health</b> has one line for each check (the Save check, the Downloads check, game stability and the game's memory), each saying how it is now; click a line to open that check.</p>
      <p><b>Arrange</b> moves each part of Today up or down or hides it; Alt+↑ and Alt+↓ in a part move it any time. <b>Open on Today</b>, in Settings → Look &amp; comfort, starts each session there.</p>`},
    {id: "live", t: "How do I watch my Sims while I play?", b: `
      <p>Open <b>Live</b> (key L): every Sim on the lot you're playing, with their mood and needs, updated every few seconds. It needs TS2 Extender and the Live link (see <b>How do I set up the Live link?</b>).</p>
      <p>The dot beside Live in the side bar says where it stands: green when Sims are coming through, orange when it needs setting up (Live then shows the steps). <b>Playing now</b> in the top bar shows which household you're playing, on which lot, and the game's clock; click it to open Live.</p>`},
    {id: "livelink", t: "How do I set up the Live link?", b: `
      <p>Open <b>Live</b> and follow its steps: it installs TS2 Extender (a free mod) and then the Live link, each on your click, with the game closed. Live is the one place for both: the Save check, the Downloads check and Settings link there.</p>
      <p>The Live link is a small script for TS2 Extender that only reads the game. With it, the tracker shows where you're playing right now and, for the Sims on that lot, their needs and mood, with their skills and relationships from your last save, and it sees game events for Challenges. Typing <code>trackernote</code> and a note in the cheat console (Ctrl+Shift+C) adds it to that household's notes.</p>
      <p>TS2 Extender is downloaded only from its author's own page and checked before it's installed. Every file it replaces is backed up first, and <b>Undo</b> in Live puts the game back as it was. When a new tracker brings a newer Live link, <b>Update the Live link</b> appears in Live; restart the game once to load it.</p>`},
    {id: "rotation", t: "How do I know who to play next?", b: `
      <p>Open <b>Rotation</b> (key R). <b>Up next</b> is the next household that hasn't had its turn, and the rotation moves on by itself: a household counts as played when the game saves its lot.</p>
      <p>A <b>round</b> ends once every household has been played, and the next one starts with the next household you play. The main table lists households in rotation order, with each one's number in a circle beside its name; a ring round the number means that household's turn is done. Family Bin households are left out until they move in.</p>
      <p>Even on a neighbourhood the tracker has never seen you play, the game keeps when each lot was last saved, so whoever has waited longest comes first. Rotation says whether it looks like you've been playing in rotation already. <b>Old saves you kept</b>, or the game's own backups, add earlier turns, so the tracker can count rounds and suggest a round number.</p>`},
    {id: "order", t: "How do I change the play order?", b: `
      <p>In <b>Rotation</b>, drag households by the ⠿ grip, or use ▲ and ▼. <b>Use the automatic order</b> on Rotation's <span class="chip">Rounds and turns</span> tab goes back to the tracker's own numbering, which follows the order you played them last round.</p>
      <p>Each household's ⋯ menu in Rotation (and the <b>Rotation ⋯</b> button on its household page) has <b>Played, move on</b> (it counts as their turn this round, however long they had), <b>Skip this round</b> (it sits out this round only), <b>Move to the end</b> (it plays last) and <b>Leave out</b> (it's out of the rotation until you choose <b>Add back</b>; a round that ended without it stays finished). Each one can be undone straight away.</p>`},
    {id: "skipped", t: "What happens if I play a household out of turn?", b: `
      <p>The tracker notices, and flags the household that was up next <span class="tag warn">Passed over</span> in Rotation and the main table. You can keep them up next, move them to the end, skip them this round, or leave them out.</p>
      <p>Without this, a skipped household would hold up the round for good.</p>`},
    {id: "turns", t: "How do I keep households in step?", b: `
      <p>Choose how many Sim days each household plays per round on Rotation's <span class="chip">Rounds and turns</span> tab, and change it for any one household in its ⋯ menu. Each row shows how far into its turn a household is, and <b>Up next</b> stays on a household until its turn is done.</p>
      <p>Sims only age while their household is played, so the tracker counts the <b>Sim days</b> each household plays (from the age bars) and warns you when one gets ahead or behind, with how many days to play next time. <span class="chip">Days played</span> also shows the Sim days each household played before the tracker, from old saves you kept.</p>
      <p><b>Play sessions</b>, in the Timeline, lists every session: when, for how long in real time, and how many Sim days. The game doesn't record play time, so the tracker measures it while it's running.</p>`},
    {id: "round", t: "How do I set the round number?", b: `
      <p>On Rotation's <span class="chip">Rounds and turns</span> tab, type which round this is. Rounds are counted from the first household the tracker saw you play, so set it if you were further along.</p>
      <p><b>In the save</b> looks for “Round 12” or “Rotation 12” in the neighbourhood and household stories, photo albums and captions, and your notes. <b>In a spreadsheet</b> opens <b>Import…</b> with <b>Household order</b> and <b>Round</b> ticked, for your own rotation sheet as .xlsx or .csv. You see what was found and choose what to use. <b>Count from when the tracker started</b> goes back to the tracker's own count.</p>`},
    {id: "away", t: "What about households at university or on holiday?", b: `
      <p>Households living away from home (at a University, Downtown, a shopping district or another attached area) are labelled in the main table, for example <b>At university</b>. On Rotation's <span class="chip">Rounds and turns</span> tab, choose whether they stay in the rotation, take turns in a rotation of their own, or are left out while they're away.</p>
      <p><b>Who's listed ▾ → Where they live</b> lists one area at a time.</p>`},
    {id: "nextturn", t: "How do I remember where I left a household?", b: `
      <p>Open the household's page (click its name). On its <span class="chip">Members</span> tab, under its Sims, are <b>Their next turn</b>, <b>Last turn</b> (what happened the last time you played them) and <b>While you were away</b> (what happened to its Sims while you played other households).</p>
      <p>The buttons at the top open its rotation choices, the family tree, its challenge, the plan and the map. Notes you write on the household are kept there too.</p>`},
    {id: "timeline", t: "How do I see what changed?", b: `
      <p>Open the <b>Timeline</b> (key N): promotions, birthdays, new partners, deaths, new Sims and money, newest first, grouped by the save they came from (“Saved Today 14:02 · 6 changes”).</p>
      <p>What the tracker saw in the game through the Live link is grouped by the play session it happened in, and a couple's changes in one save make one line. The chips at the top show one kind of change, <b>Household</b> shows one household's, and <b>Find</b> looks for a Sim or a word. On a Sim's own Timeline your notes, goals and ratings are folded at the end. Album pictures appear on the day they were taken, each day's in one row you can scroll sideways. <b>⋯ → Add history from old saves you kept</b> fills in the time before the tracker.</p>`},
    {id: "challenges", t: "How do I run a challenge?", b: `
      <p>Open <b>Legacy &amp; challenges</b> (key E), pick a household and choose a ready-made challenge, or build your own from goals. Points count up as you save, and every point says where it came from.</p>
      <p>Each household can run one challenge. A goal the tracker can't see in the save can be ticked off by hand. With the <b>Live link</b> on, things the game shows but doesn't save (like a Sim Shrink visit or a Re-Nu-You) count too; without it, those goals say they need the Live link.</p>`},
    {id: "legacy", t: "How do I follow a legacy family?", b: `
      <p>Open <b>Legacy &amp; challenges → Legacy family</b> and choose the founder (the tracker asks first, and you can undo it), or start a Legacy Challenge, which sets it for you.</p>
      <p>It lists every generation, lets you mark each generation's heir, and shows the household's challenge score. <b>Role</b> and <b>Generation</b> then fill themselves in across the table. <b>Save picture</b> saves the whole family laid out by generation, with the spouses who married in. If two families have a challenge, <b>Follow</b> at the top changes which one this page is about: heirs, Role and Generation are for one family at a time.</p>`},
    {id: "birthdays", t: "How do I see who grows up next?", b: `
      <p>The <b>Birthdays</b> tab in Rotation lists who grows up next, and Today shows birthdays in the next two days. The <b>Grows up in</b> column in the table shows how many Sim days are left on each Sim's age bar.</p>
      <p>Sims only age while their household is being played.</p>`}]},

  {id: "hg2", name: "Family & love", pages: [
    {id: "tree", t: "How do I see a family tree?", b: `
      <p>Open <b>Family tree</b> (key T) for grandparents down to grandchildren. Click anyone for their details, or ⤢ to see their own tree.</p>
      <p><b>Legacy family</b> at the top goes to every generation of one founder's descendants, where heirs are marked. <b>Save picture</b> saves the tree you're looking at to Windows' Downloads folder.</p>`},
    {id: "rels", t: "How do I see who likes whom?", b: `
      <p>Open <b>Relationships</b> (key O): couples, crushes, love triangles, best friends, enemies and Sims who haven't made a friend yet.</p>
      <p>Each Sim's <span class="chip">Relationships</span> tab shows how they feel about everyone they know, and who they're best friends for life with. New crushes, best friends and enemies appear in the Timeline.</p>`},
    {id: "babies", t: "How do I see what two Sims' children could look like?", b: `
      <p>Open <b>Babies</b> (key B), pick any two Sims (townies too, or one of your couples) and press <b>Show their children in 3D</b>: one possible child at every age from toddler to elder, with the parents above.</p>
      <p>After that, each couple you choose gets theirs by itself. <b>Girl or boy</b>, <b>Hairstyle</b> and <b>Another child</b> change the child; <b>Bigger view</b> shows one face big, head to toe, and <b>Save picture</b> keeps them all as one picture. <b>More</b> has the outfit, <b>Show possible twins</b>, head poses, <b>Real sizes</b>, <b>Create-a-Sim view</b>, which parent each face part comes from, and a tick box to stop making them for each couple.</p>
      <p><b>Who they might take after</b> shows, for each likely look, the relatives who share it: the couple's own children first, then parents, brothers and sisters, grandparents, aunts and uncles. The game shapes each baby's face from both parents itself, so this is a family resemblance rather than a photo of the baby.</p>`},
    {id: "genes", t: "How sure are the baby chances?", b: `
      <p>Exact. The chances for hair and eye colour and skin use the game's own rules, read from its program and checked against a real birth, applied to the genes in your save. What no one can know in advance is which of them the game's dice will land on.</p>
      <p>Below the faces you'll also find the hidden colours the children could carry, whether the two can try for a baby by the game's rules, children they already have together, how they get on, and how much room their household has (8 Sims at most).</p>
      <p>The <b>First-Born fix</b> note says whether a mod that fixes First-Born Syndrome (TS2 Extender or Sims2RPC) is in your game's program folder; without one, <b>First-Born mode</b> shows the likely copy of the couple's first child. A reminder can also suggest rolling the pacifier in Create-a-Sim (Settings → Look &amp; comfort).</p>`},
    {id: "partner", t: "How do I find a partner for a single Sim?", b: `
      <p>Open <b>Find a partner</b> (key P), a tab in Relationships, and choose any single Sim, from your households or a townie (or use the button on a Sim's page). Every single Sim of the right age is listed, close family left out and the best matches first. Sort by <b>already likes them</b> to see the Sims they get on with first.</p>
      <p>Coloured tags show where each Sim lives: one of your households, the Family Bin or a townie. The list counts topics both Sims like talking about, ✓ marks the turn-on matches the tracker can see (natural hair colour, no job, a skill of 5 or more), and Sims who wouldn't be attracted to each other go further down. It also estimates what their children's hair and eyes could be. The <b>?</b> beside the choices says who the Sim is attracted to and their turn-ons and turn-off.</p>
      <p><b>Chemistry in your game</b> is the game's own chemistry figure from your save, the lightning bolts in its Relationships panel (<b>✗ Negative chemistry</b> is the crossed-out bolt). For everyone else, the ✓ and ✗ lines show the game's attraction rules: zodiac signs, aspirations and personalities. The game also counts outfits, make-up and scent, which aren't in the save, so treat them as a guide.</p>`},
    {id: "storybook", t: "How do I make a story book of a family?", b: `
      <p>Open the household's page and press <b>Story book</b>. It makes the family's story as a PDF to print: a page for each Sim with portraits, family, milestones and memories, their Studio pictures and the album.</p>
      <p>It's made on your PC and saved to Windows' Downloads folder; nothing leaves the PC.</p>`}]},

  {id: "hgStudio", name: "Studio", pages: [
    {id: "faces", t: "How do I see a Sim in 3D?", b: `
      <p>Open <b>Faces</b> (key F), or press <b>See in 3D</b> under ⋯ on a Sim's page: any Sim, baby to elder, as the game saved them, with their own hairstyle and outfit when the game kept them. Pets are in the list too, with their own coats. With a house chosen on the <b>Map</b>, or a Sim's or household's page open, Faces starts with them, and so do Scene, Babies, Family tree, Relationships, Find a partner, the Timeline and the Album.</p>
      <p>Choose a second Sim under <b>Beside them</b>, or <b>Whole household</b> for everyone in the Sim's household. Beside the faces are <b>Clothes</b>, <b>Expression</b> and <b>Head</b>, <b>Save picture</b>, and under <b>More</b>, <b>Create-a-Sim view</b> and <b>Real sizes</b>. Drag a face, or use the arrow keys on it, to turn them all.</p>
      <p>To see them close up, head to toe or moving, press <b>Pose in Scene</b>, or double-click a face. In Scene, drag to turn, scroll to zoom, <b>Home</b> for the starting view and <b>F</b> to fit, and pets pose and move too. With two Sims, <b>Their children</b> opens Babies with them.</p>`}]},

  {id: "hg3", name: "Neighbourhood", pages: [
    {id: "map", t: "How do I see the neighbourhood map?", b: `
      <p>Open <b>Map</b> (key M): the neighbourhood drawn from your save, with its land, water, roads, bridges, trees and every lot, the way the game's camera sees it. Drag or use the arrow keys to move around, scroll or use <b>+</b> and <b>−</b> to zoom, and <b>Home</b> or <b>F</b> shows the whole map again.</p>
      <p>Areas attached to it (University, Downtown, shopping districts, holiday destinations, the secret society, the magic realm) have their own tabs. Click a lot for the game's own picture of it, who lives there, and its whole history: every household that lived there and what happened while they did.</p>`},
    {id: "past-map", t: "How do I see who lived where in the past?", b: `
      <p>Use the <b>time slider</b> at the bottom of the Map. It goes back through each save that moved someone in or out (and your backups, for earlier ones), showing who lived where then; <b>▶ Play</b> runs through it like a film.</p>
      <p>Earlier lot pictures come from your backups.</p>`},
    {id: "lotlist", t: "How do I see every lot?", b: `
      <p>Press <b>Lots</b> at the top of the Map: every lot, who lives there now and who lived there before, community lots and apartments.</p>`},
    {id: "lotcheck", t: "How do I check one lot?", b: () => window.Studio?.lots ? `
      <p>On the Map, click the lot. <b>Check this lot</b> looks for missing custom content, rooms Sims can't reach, and crashes there. <b>Lot history</b> shows what was added and taken away across your backups, in 3D.</p>
      <p>Both only read your files. They're for lots in the main neighbourhood.</p>` : `
      <p>On the Map, click the lot to see who lives there and its whole history. Checking a lot for faults is part of Studio, which isn't in this copy of the tracker.</p>`},
    {id: "album", t: "Where are my in-game snapshots?", b: `
      <p>In <b>Album</b> (key A): the snapshots from Storytelling mode and family albums, grouped by household. The tracker keeps its own copy of every photo.</p>
      <p>In any <span class="chip">Notes</span> tab, <b>Add photos</b> puts them in a note. They also appear in the Timeline and each household's own Timeline on the day they were taken.</p>`},
    {id: "stats", t: "How do I see how the neighbourhood has changed?", b: `
      <p>Open <b>Stats</b> (key S): household wealth, life events each week, the number of Sims, and records like the richest household and the most skilled Sim. It fills in more each time you save.</p>
      <p>Choose a <b>Household</b> at the top for only theirs. With a house chosen on the Map, or a household's page open, Stats starts on it.</p>
      <p><b>Population</b> counts everyone by life stage, how many singles there are to marry, and which elders are near the end of their age bar.</p>`},
    {id: "guides", t: "How do I look up a career?", b: `
      <p>Open <b>Careers &amp; Iconic Sims</b> (key G). <b>Careers</b> shows every career in your game, level by level: pay, hours, days a week, and the skills and family friends needed, with your Sims marked on their level.</p>
      <p>Adult careers come first, then teen and elder part-time jobs.</p>`},
    {id: "graves", t: "Where are the Sims who died?", b: `
      <p>Open <b>Graveyard</b>, under Family &amp; love: every Sim who has died, with their parents, partners, children and legacy generation, and how they died when their urn or gravestone says. <b>This legacy only</b> narrows it to your legacy family.</p>`},
    {id: "iconic", t: "Who are the Iconic Sims?", b: `
      <p>The <b>Iconic</b> tab in Careers &amp; Iconic Sims lists the fan favourites by town, from Bella Goth and the Pleasantview gang to Strangetown's oddballs and the townies fans love, each with a short bio and the fan memes about them. Any who live in this neighbourhood can be clicked, and their own page says so too.</p>
      <p><b>Stars of</b> your neighbourhood, at the top, works out its own celebrities from your save: most friends, richest households, Sims at the top of their career, the founders of the biggest families and the most Reward points.</p>`}]},

  {id: "hg4", name: "Look after", pages: [
    {id: "savecheck", t: "How do I check my save for damage?", b: `
      <p>Open <b>Save check</b> (key H). It looks for the usual signs of a damaged neighbourhood, like missing or duplicate Sims, broken family trees and missing folders, and says what to do about each. It only reads your files.</p>
      <p>It runs every time you save (or, if the game is open, when you close it). What it finds is sorted into <b>Problems</b>, which the number in the side bar counts, and <b>Worth knowing</b>, for things that are normal or came with EA's own neighbourhoods. If you already know about a problem, <b>I know, hide this</b> moves it to <b>Hidden by you</b> and off the count. A <b>?</b> means the check couldn't be read.</p>`},
    {id: "cccheck", t: "How do I check my custom content?", b: `
      <p>Open <b>Downloads check</b> (key C). It reads everything in your game's Downloads folder and lists what needs a look, with what to do about each. Checking only reads the files.</p>
      <p>It finds damaged files and files for another Sims game; .sims2pack files never installed and archives never unpacked; mods that change the same part of the game in different ways (only the one whose name comes last works); objects that share an ID; recolours whose mesh you don't have and materials whose texture is missing; exact copies; very large textures and very detailed meshes; and, for your information, which mods change the game itself. If you have more than one game, pick which one at the top.</p>
      <p>The first check takes a minute or two. After that the page opens on the last result and says when it was made; <b>Check again</b> is at the top, the tiles there filter the list, and <b>Go to</b> jumps to each part. Each file has <b>What is it?</b>, and <b>⋯</b> has Show in File Explorer, <b>Where's it from?</b> and, for files that clash, <b>Keep only this one</b>.</p>`},
    {id: "setaside", t: "How do I take out a file that's causing trouble?", b: `
      <p>In the Downloads check, press <b>Set aside</b> beside the file, with the game closed. It moves into the tracker's set-aside folder (nothing is deleted), and <b>Undo</b> puts it back.</p>
      <p>Files your Sims or lots use need a second yes. When you next close the game, the tracker asks whether everything worked; once it has, <b>Empty the set-aside folder</b>. <b>Tracker's changes</b> lists every file set aside, with <b>Everything works</b> and <b>Undo all</b>.</p>`},
    {id: "clash", t: "What do I do when two mods clash?", b: `
      <p>When two files change the same thing, the game uses the one whose name comes last. In the Downloads check, press <b>Load last</b> beside the one you want, with the game closed: the tracker puts <b>z_</b> in front of its name so the game reads it after the others.</p>
      <p>For several clashes at once, <b>Load order</b> at the top lets you pick the file you want from each, and renames as few as it can. <b>Undo</b> puts the old names back.</p>`},
    {id: "gamemods", t: "Where are the mods that don't go in Downloads?", b: `
      <p>Some mods go next to the game's program. In the Downloads check, <b>Game mods</b> lists the ones you have, and warns about one made for another edition of the game. <b>Go to</b> at the top takes you there.</p>
      <p><b>Recommended fixes</b>, in the same part, links to the fixes most players use for your copy of the game. The tracker doesn't install those itself; TS2 Extender and the Live link are looked after in <b>Live</b>.</p>`},
    {id: "ccupdate", t: "How do I update my custom content?", b: `
      <p>In the Downloads check, <b>Where's it from?</b> links a file to its page. <b>Check for updates</b> then reads the linked Mod The Sims pages, only when you press it, and <b>Update</b> checks an update before putting it in place, with Undo.</p>
      <p>Mods that can't be downloaded again are kept for good in the <b>Mod archive</b>, and <b>Saved mod lists</b> keep your list of mods (and the files, if you choose) until you delete them.</p>`},
    {id: "smaller", t: "How do I make big textures smaller?", b: `
      <p>In the Downloads check, a file with very large textures has <b>Make smaller</b>. It shows each texture's size before and after, then puts a smaller copy in place, with the game closed.</p>
      <p>The original moves to the tracker's set-aside folder, and <b>Undo</b> brings it back. Smaller textures leave the game more memory, which helps with crashes and pink soup.</p>`},
    {id: "backups", t: "How do I back up a neighbourhood?", b: `
      <p>You don't need to: after you play, once the game is closed, the tracker makes a full backup of every neighbourhood you saved. A new copy of the tracker backs up every neighbourhood straight away, the one you saved last first. Before trying something risky, press <b>Back up now</b> in <b>Versions &amp; backups</b> (key V), on the Save check, or Ctrl+B.</p>
      <p>It keeps the newest 3 of each and one a week for the month before, in its own folder (older ones go to the Recycle Bin); choose another number on the <span class="chip">Automatic backups</span> tab of Versions &amp; backups. Choose a <b>second copy</b> folder there (another drive, a USB stick or OneDrive) and each new backup is copied there too.</p>
      <p>If you keep only the newest backup, the tracker compares it with the one before first. If Sims or households have disappeared, it keeps the older backup too (marked <b>kept</b>) and tells you, so a save that went wrong can't push out your last good copy. Each week it also opens your newest backup in a folder of its own, to make sure Restore could use it; if one doesn't open, Versions &amp; backups says so and gets a dot in the side bar.</p>`},
    {id: "versions", t: "How do I keep another version of a neighbourhood?", b: `
      <p>In <b>Versions &amp; backups</b>, press <b>New version</b>: a whole, separate copy you can switch to and play, from your game as it is now or from any backup. <b>Switch to…</b> puts a version into the game; the one that was there is stored first, so nothing is lost.</p>
      <p>One version of each neighbourhood is in your game; the others wait in the tracker's <b>Neighborhood Versions</b> folder. Each keeps its own notes, history and backups, and you can name it, like “Legacy challenge”, by clicking its name. Point at a neighbourhood (or Tab to it) to see its areas, backups and other versions, or right-click it for quick actions.</p>
      <p><b>Fresh Maxis start</b> (for neighbourhoods that came with the game, like Pleasantview) stores the version you're playing, then copies a brand-new one into your game from the game's own files. <b>⋯ → Delete this version…</b> is only for versions that aren't in your game, after you type the version's name; it goes to the Recycle Bin with its backups. All of these work only while The Sims 2 is closed.</p>`},
    {id: "storage", t: "Where are my backups, and how much space do they take?", b: `
      <p>The <span class="chip">Storage</span> tab of <b>Versions &amp; backups</b> shows the folder each kind of file is kept in, with <b>Open</b> beside it, and how much space they take on the drive.</p>
      <p>Leave the files in those folders as they are. To make room, delete backups or versions you don't need in the tracker; they go to the Recycle Bin.</p>`},
    {id: "askhelp", t: "How do I get help with a problem?", b: `
      <p><b>Copy details for help</b>, at the top of Help, shows what someone helping you needs to know, ready to copy into a forum post or message: the tracker's version, Windows, the editions of the game it found, whether Studio is on, the last error and recent lines from its log. Names of people, Sims, neighbourhoods, files and folders are swapped for numbered stand-ins.</p>
      <p>You see it all first, and nothing is copied until you press <b>Copy</b>. Paste it into your message or, to tell the tracker's maker, into a new issue on the project's issues page (the window links to it; it needs a GitHub account). Error messages have <b>Copy details</b> too, and a recent crash in Game stability has <b>Report this crash</b>.</p>`}]},

  {id: "hg5", name: "The table and Sims' pages", pages: [
    {id: "simpage", t: "How do I see everything about one Sim?", b: `
      <p>Click a <b>Sim's name</b>. Their page has tabs: <span class="chip">Overview</span> <span class="chip">Relationships</span> <span class="chip">Notes</span> <span class="chip">Timeline</span> (with a Story view). Their goals are at the top of Overview, and the heart and thumb by their name rate their looks. <b>Pose in Scene</b>, <b>Family tree</b> and <b>Find a partner</b> are under it; ⋯ has their household, See in 3D, Mark as heir, Similar faces and Missing custom content.</p>
      <p>Overview shows, from the last save, their aspiration level (Platinum, Gold, OK, Low, Near failure or Failure), their age in Sim days, and <b>Permanent platinum</b> once their Lifetime Want has come true. It also has their skills, personality, wants and fears, career, turn-ons, talent badges, hobbies and hidden skills, and exactly what they still need for their <b>next promotion</b>. The age is left out where the save's numbers can't be trusted (many of the game's premade Sims), and pets and young adults at college have none.</p>
      <p>Click a Sim's <b>face</b> to see them at every life stage the tracker has a picture of. Click a <b>household name</b> for the whole household.</p>`},
    {id: "search", t: "How do I find Sims in the table?", b: `
      <p>Type in the search box at the top (or press <b>/</b>): it finds Sims by name, household, job, Lifetime Want, turn-on, talent badge, notes and more. Type "expecting" for who's having a baby.</p>
      <p>The words can be in any order, and accents and capitals don't matter. Put words in <b>"quotes"</b> to find them exactly like that. <b>Find anything</b> (Ctrl+K) finds jobs, Lifetime Wants and notes too, with the part that matched beside the name.</p>
      <p>If nobody listed matches but Sims who aren't listed do (townies, Sims who died or left the save, Family Bin households), it says how many, and <b>Show them</b> lists them.</p>`},
    {id: "views", t: "How do I choose who and what the table shows?", b: `
      <p><b>Who's listed ▾</b> chooses which Sims are listed (Family Bin households, townies, Sims who died, Sims who left the save) and whether faces show; <b>Columns ▾</b> has a tick for every column. <b>Views ▾</b> keeps a whole set-up: who's listed, the columns, the sort and the search.</p>
      <p>Views has ready-made ones (My households, Single townies, Heirs, In a challenge, Permanent platinum) and your own. <b>Back to the usual view</b> under Who's listed resets it, and <b>Use the suggested columns</b> under Columns gives a tidy set.</p>`},
    {id: "sort", t: "How do I sort or move columns?", b: `
      <p>Click a column's heading to sort the Sims in each household by it: again to reverse, a third time for rotation order. Drag a heading to move the column (or select it and use <b>Alt</b> + the arrow keys).</p>
      <p>Households stay in your rotation order. To sort everyone together instead, choose <b>All Sims in one list</b> in a heading's <b>⋯</b> or under <b>Who's listed ▾</b>: a Sim's household is then beside their name when it isn't their surname, with its number in your rotation and any household notes. Right-click a heading, or its <b>⋯</b>, to read what the column is, sort, move or hide it. <b>Columns ▾ → Put the columns back in the usual order</b> undoes moves. <b>Settings → Look &amp; comfort → Table rows</b> makes the rows compact, comfortable or roomy. A small dot marks something that changed in the last save: select it for that Sim's Timeline.</p>`},
    {id: "rowmenu", t: "Is there a quicker way to act on a Sim?", b: `
      <p>Right-click a Sim's row, or press <b>Shift+F10</b> or the menu key while it's selected, for a short menu: open their page, rate their looks, add a note, or open their household. In a legacy family it can also mark or unmark the heir. A household's row has a menu too: open it, add a note, show it in Rotation, or see its Stats.</p>
      <p>The arrow keys move through it, Enter picks, and Esc closes it.</p>`},
    {id: "keysrule", t: "What do Esc and Alt+↑ do?", b: `
      <p><b>Esc</b> in a box you're typing in puts back what it had and leaves the box; a second Esc closes the side panel. In Studio's windows Esc steps back (it closes a box, then lets go of what's selected). When there's nothing left to step back from, it asks you to press Esc again to close the window.</p>
      <p><b>Alt+↑</b> and <b>Alt+↓</b> move a part of Today, a household in Rotation, or a column (on its heading). Things you can undo say so with <b>Undo</b> on the message; things that can't be undone ask first.</p>`},
    {id: "looks", t: "How do I rate Sims pretty or ugly?", b: `
      <p>Click the heart (pretty) or the thumb (ugly) in the <b>Rate looks</b> column, or beside a Sim's name on their page. Click again to clear it. It's handy for going through townies to find ones you'd like to play with.</p>
      <p>On a Sim's page, <b>Similar faces</b> lists everyone whose face shape is like theirs, from the 3D faces in your save, so you can rate them all at once. Townies you rated pretty are listed first, ugly ones last, and <b>Who's listed ▾</b> can hide the ugly ones. Ratings stay in the tracker; the game never sees them.</p>`},
    {id: "notes", t: "How do I write notes on a Sim or household?", b: `
      <p>Click <b>＋ Add note</b> in the Notes column, or open the Sim's <span class="chip">Notes</span> tab: write stories, birthdays or plans for the next round, as many as you like. <b>Ctrl+Enter</b> adds the note.</p>
      <p>You can edit or delete notes any time. In a note, <b>Add photos</b> puts album pictures in it.</p>`},
    {id: "goals", t: "How do I give a Sim a goal?", b: `
      <p>Press <b>＋ Goal for …</b> on the goal card at the top of the Sim's Overview and pick one, like “Reach the top of the Science career” or “Family Funds of §100,000”, or write your own. The tracker ticks it off ✓ when it happens in your game. One you tick yourself has a <b>Done</b> box beside it.</p>
      <p>Goals stay with the Sim. If their household starts a challenge, it shows their goals too, and finishing the challenge keeps them. Goals are worth no points unless you give them some, so they never change a legacy score, and they stay in the tracker: the game and the Sim's Lifetime Want don't change.</p>`}]},

  {id: "hg6", name: "Settings and your data", pages: [
    {id: "comfort", t: "How do I make the tracker easier to read?", b: `
      <p>Open <b>Settings → Look &amp; comfort</b>: the colours (including dark and high contrast), text size, row height, easier reading and colour-blind safe colours. It also sets how long messages at the bottom stay, and whether single-key shortcuts are on, off, or need Alt held.</p>
      <p>Hold <span class="chip">Ctrl</span> and press <span class="chip">+</span> or <span class="chip">−</span> to make everything bigger or smaller (<span class="chip">Ctrl</span> + <span class="chip">0</span> resets it). If the window is too narrow for every column, scroll sideways, or hold <span class="chip">Shift</span> and use the mouse wheel; <b>⇤ First columns</b> brings you back.</p>`},
    {id: "keys", t: "Which keys can I use?", b: () => `
      <p>${helpKeysHtml()}</p>
      <p><b>Ctrl+K</b> opens Find anything. In a panel's tabs, the arrow keys move between them. <b>Shift+F10</b> (or the menu key) on a Sim's row opens its menu. Press <b>Tab</b> once on a new page for "Skip to the table".</p>`},
    {id: "reminders", t: "How do I turn reminders on or off?", b: `
      <p>In <b>Settings → Look &amp; comfort</b>, under Reminders. One, for example, comes up when the game opens and someone is expecting or a couple lives together: it suggests rolling the pacifier in Create-a-Sim so new babies don't copy an older sibling's looks.</p>`},
    {id: "updates", t: "How do I update the tracker?", b: `
      <p>You don't need to look: the tracker checks its GitHub page each time it starts and once a day while it runs. When there's a new version, a window shows what's new; press <b>Update now</b> and it updates itself, keeping all your notes and history.</p>
      <p>Something in a new version isn't right for you? <b>Settings → Updates → Go back to version…</b> opens the one you had before, with your notes and history as they are.</p>
      <p>Not now? <b>Update ready</b> stays at the top right until you update. You can also check in <b>Settings → Updates</b>. If it couldn't reach GitHub, it tries again every 10 minutes. If an update can't finish, the window stays open with <b>Try again</b> and <b>Download from GitHub</b>; your tracker stays as it was.</p>`},
    {id: "data", t: "Where is my data kept?", b: `
      <p>In the tracker's <b>data</b> folder, next to Sims 2 Tracker.exe, with your neighbourhood backups and versions. <b>Settings → Your data</b> shows exactly where, and opens it.</p>
      <p>A copy of the tracker's own data is made every day; choose how many are kept in Settings → Your data. If something goes wrong, the tracker's log (<b>tracker.log</b> in that folder) says what happened. To move the tracker to another PC, copy the whole Sims 2 Tracker folder: your data comes with it.</p>
      <p>If your <b>saves</b> move (another drive, a new Documents folder, a new PC), the tracker looks for them. When the save times match it carries on by itself and says so; when it can't be sure it asks <b>Have your saves moved?</b> Say yes and notes from both places are kept; where you gave an answer in both (a rating, an heir, a goal, who's left out), the new folder's is kept. Both can be undone for two weeks in <b>Settings → Game folders & packs</b>.</p>`},
    {id: "phone", t: "How do I see my neighbourhood on my phone?", b: `
      <p>Turn on <b>Settings → Phone view</b> and scan the code with your phone. It works on your home Wi-Fi, read-only, with a private link.</p>
      <p>In a very narrow window, the main page has one line pointing to it; its <b>×</b> hides that line for good.</p>`},
    {id: "excel", t: "How do I get my neighbourhood into Excel, or bring a spreadsheet in?", b: `
      <p><b>Export</b>, above the table, saves the neighbourhood as an Excel spreadsheet in the layout of the original tracking spreadsheet, notes included, or the rotation sheet in play order. <b>Import…</b> brings in notes and your rotation from a tracking spreadsheet (.xlsx or .csv).</p>
      <p>Import shows what it found and lets you choose what to use before anything changes.</p>`},
    {id: "shortcut", t: "How do I put the tracker on my desktop?", b: `
      <p>In <b>Settings</b>, one click adds Sims 2 Tracker to your desktop and Start menu.</p>`},
    {id: "credits", t: "Whose work does the tracker use?", b: () => `
      <p>The tracker is free under the MIT Licence. It also uses other people's work, each under its own terms, listed here; the licence files come with the tracker (<i>LICENSE</i> in its <i>app</i> folder, and more in <i>app\\studio\\vendor</i> and <i>runtime</i>).</p>
      <table class="credits"><thead><tr><th scope="col">What</th><th scope="col">Made by</th><th scope="col">Used for</th><th scope="col">Licence</th></tr></thead><tbody>
      ${CREDITS.map(([what, who, why, lic]) => `<tr><td>${what}</td><td>${who}</td><td>${why}</td><td>${lic}</td></tr>`).join("")}</tbody></table>
      <p>Fluent System Icons: Copyright (c) 2020 Microsoft Corporation. Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.</p>
      <p>The Sims is a trademark of Electronic Arts. This is a fan-made tool and isn't made or endorsed by EA.</p>`},
    {id: "close", t: "How do I close the tracker?", b: `
      <p>Close the tracker window: it stops by itself shortly after. <b>Settings → Close the tracker</b> does it too.</p>`}]},
];
/* (8.37, item 4) Each page's Open button: the side bar button it opens (its own label names it), or a Settings page, or [its name, null, the panel to open].
   Studio's pages open by their part. */
const HELP_OPEN = {games: "switchBtn", today: "todayBtn", live: "liveBtn", livelink: "liveBtn", rotation: "rotBtn", order: "rotBtn",
  skipped: "rotBtn", turns: "rotBtn", round: "rotBtn", away: "rotBtn", nextturn: "rotBtn", timeline: "recentBtn", challenges: "chalBtn",
  legacy: "chalBtn", birthdays: "bdayBtn", tree: "treeBtn", rels: "relBtn", babies: "babyBtn", genes: "babyBtn", partner: "partnerBtn",
  faces: "facesBtn", map: "mapBtn", "past-map": "mapBtn", lotlist: "lotsBtn", album: "picsBtn", stats: "statsBtn", guides: "guidesBtn", graves: "gravesBtn",
  iconic: "famousBtn", savecheck: "healthBtn", cccheck: "ccBtn", setaside: "ccBtn", clash: "ccBtn", gamemods: "ccBtn", storage: ["Storage", null, {kind: "versions", tab: "storage"}], lotcheck: "mapBtn", ccupdate: "ccBtn", smaller: "ccBtn", missingcc: "ccBtn",
  crash: "stabBtn", changes: "chgBtn", backups: "verBtn", restore: "verBtn", versions: "verBtn", askhelp: "helpDetBtn", error: "helpDetBtn",
  scene: "sceneBtn", "scene-pose": "sceneBtn", "scene-save": "sceneBtn", photo: "photosBtn", "photo-game": "photosBtn", maker: "makerBtn",
  "maker-game": "makerBtn", lots: "lotMakerBtn", "lots-bin": "lotMakerBtn", "lots-check": "lotMakerBtn", videos: "videosBtn",
  comfort: ["Settings", null], keys: ["Settings", null], reminders: ["Settings", "setRemind"], updates: ["Settings", "setUpd"],
  data: ["Settings", "setData"], phone: ["Settings", "setPhone"], shortcut: ["Settings", null], close: ["Settings", "setQuit"]};
function helpOpenHtml(p) {
  const o = HELP_OPEN[p.id];
  if (!o) return "";
  const name = Array.isArray(o) ? o[0] : toolName(o) || (o === "switchBtn" ? "Neighbourhoods" : "");
  return name && (Array.isArray(o) || toolThere(o)) ? `<div class="help-open"><button class="btn small" type="button" data-help-open="${esc(p.id)}">Open ${esc(name)}</button></div>` : "";
}
// (2390) "(key G)" as the single keys are set: with Alt, or not said at all while they're off
const helpKeysSaid = t => t.replace(/ \(key ([A-Z])\)/g, (all, k) => ({on: all, alt: ` (Alt+${k})`})[keyMode()] || "");
function helpPageHtml(p) {
  return `<section class="help-topic" data-page="${esc(p.id)}"><h3>${esc(p.t)}</h3>${helpOpenHtml(p)}${helpKeysSaid(typeof p.b === "function" ? p.b() : p.b)}</section>`;
}
document.addEventListener("click", e => {
  const b = e.target.closest?.("[data-help-open]"), o = b && HELP_OPEN[b.dataset.helpOpen];
  if (!o) return;
  $("#studioGuide")?.open && $("#studioGuide").close();
  if (Array.isArray(o)) return openPanel(o[2] ? {home: current, ...o[2]} : {kind: "settings", ...(o[1] ? {section: o[1]} : {})});
  if (panel?.kind === "help") closePanel(true);
  openTool(o);
});
/* The guide's groups as the page has them now: Studio's own pages join its group when Studio is on. */
function helpGroups() {
  return HELP.map(g => g.id === "hgStudio" && window.Studio?.help ? {...g, pages: [...g.pages, ...window.Studio.help]} : g);
}
function renderHelpPanel() {
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("question_circle")}</span><div class="d-title"><h2 id="dName">Help</h2><p>How to do each thing, in the same groups as the side bar</p></div>` + closeBtn;
  $("#dActions").innerHTML = `<button class="btn small" type="button" data-tours>${ic("lightbulb")} Tours</button><button class="btn small" type="button" data-tour-new>What's new in the tracker</button><button class="btn small" type="button" data-help-details="">Copy details for help</button>`; setTabs([]);
  const groups = helpGroups();
  $("#dBody").innerHTML = `<div class="help">
    <div class="search help-search">${ic("search")}<label class="sr" for="helpQ">Search help</label><input type="search" id="helpQ" placeholder="Search help…" autocomplete="off"></div>
    <nav class="help-toc" aria-label="Help topics">${groups.map(g => `<button class="chip-btn" type="button" data-help-jump="${g.id}">${esc(g.name)}</button>`).join("")}</nav>
    <p class="hint help-none" id="helpNone" hidden>No help matches that. <button class="btn link small" data-help-clear type="button">Clear search</button></p>
    ${groups.map(g => `<section class="help-sec" aria-labelledby="${g.id}"><h2 class="help-group" id="${g.id}">${esc(g.name)}</h2>${g.pages.map(helpPageHtml).join("")}</section>`).join("")}
  </div>`;
  foldMore($("#dBody"));   // (7.66) long pages: the first paragraph, the rest behind More about this
  if (panel.q) { $("#helpQ").value = panel.q; helpFilter(); }
  else if (panel.page) {   // (Phase 7) opened at one page, such as from a part's own Help link
    const p = $("#dBody").querySelector(`[data-page="${CSS.escape(panel.page)}"]`);
    if (p) { p.querySelectorAll("details.more").forEach(d => { d.open = true; }); requestAnimationFrame(() => p.scrollIntoView({block: "start"})); }
  }
}
/* Search help: only the pages with every word typed; groups with none fold away. Studio's guide uses it too. */
function helpFilterIn(root, q) {
  const words = String(q || "").toLowerCase().split(/\s+/).filter(Boolean);
  let any = false;
  for (const sec of root.querySelectorAll(".help-sec")) {
    let n = 0;
    for (const t of sec.querySelectorAll(".help-topic")) {
      const hit = words.every(w => t.textContent.toLowerCase().includes(w)); t.hidden = !hit; n += hit;
      t.querySelectorAll("details.more").forEach(d => { d.open = hit && words.length > 0; });   // (7.66) a match opens the folded text
    }
    sec.hidden = !n; any ||= n > 0;
  }
  const none = root.querySelector(".help-none");
  none.hidden = any;
  if (!any) none.scrollIntoView?.({block: "nearest"});   // (plan 263: scrolled down, a search with no match looked like a blank page)
  root.querySelector(".help-toc").hidden = words.length > 0;
  return words;
}
function helpFilter() { panel.q = helpFilterIn($("#dBody"), $("#helpQ")?.value).join(" "); }
$("#dBody").addEventListener("input", e => { if (e.target.id === "helpQ") helpFilter(); });
$("#dBody").addEventListener("click", e => { if (e.target.closest("[data-help-clear]")) { $("#helpQ").value = ""; helpFilter(); $("#helpQ").focus(); } });
$("#helpBtn").onclick = () => openPanel({kind: "help"});
document.addEventListener("click", e => {
  if (e.target.closest("#dActions [data-tours]")) tourMenu();
  else if (e.target.closest("#dActions [data-tour-new]")) newsOpen();
});
$("#dBody").addEventListener("click", e => { if (e.target.closest("#tourAgain")) { closePanel(); tourMenu(); } });
$("#dBody").addEventListener("click", e => {
  const j = e.target.closest("[data-help-jump]"), h = j && document.getElementById(j.dataset.helpJump);
  if (!h) return;
  h.scrollIntoView({behavior: smooth(), block: "start"});
  h.tabIndex = -1; h.focus({preventScroll: true});   // (8.35) the keyboard goes with it
});

