/* ================= guided tours ================= */
/* A tour dims the window, lights up one part at a time and says what it's for. "basics" runs once on the
   first start; every tour can be run again from Tours (at the bottom of the side bar) or Help. Steps:
   {at: CSS selector to light up (none: a card in the middle), title, text (our own HTML), go: run first
   (open a panel or view)}. A step whose part isn't on screen is shown in the middle instead.
   KEEP UP TO DATE: a new feature gets a step in the right tour, and every release gets a WHATS_NEW entry
   (a test checks the current version has one). */
const firstSim = () => data?.sims.find(s => s.playable && !s.dead && !s.gone) || data?.sims[0];
const firstHousehold = () => (data?.families || []).find(f => f.household && f.members.length) || null;
const tourPanel = p => () => { if (data) openPanel(p); };
const TOURS = {
  basics: {icon: "home", title: "The basics", about: "Finding your way around: neighbourhoods, the table and the toolbar", steps: [
    {title: "Welcome to Sims 2 Tracker", text: "It reads your Sims 2 saves and shows every Sim, household, relationship and change. Reading never changes your game. This tour takes a minute: use the arrow keys or the buttons, and Esc to stop."},
    {at: "#switchBtn", title: "Neighbourhoods and games", text: "The neighbourhood you're looking at. Click it to switch to another neighbourhood, or to another Sims 2 game folder."},
    {at: "#status", title: "Always up to date", text: "Keep this window open while you play. Each time you <b>save in The Sims 2</b>, this page updates within a few seconds."},
    {at: "#grid", title: "The table", text: "Every Sim, grouped by household in your play order. Click a <b>Sim's name</b> for their page, or a <b>household's name</b> for the whole family."},
    {at: ".search", title: "Search", text: () => "Find Sims by name, job, Lifetime Want, turn-on or your notes. " + ({on: "Press <b>/</b> to jump here, or ", alt: "Press <b>Alt+/</b> to jump here, or "}[keyMode()] || "Press ") + "<b>Ctrl+K</b> to find any tool, setting, Sim or lot. If only Sims who aren't listed match, such as townies, <b>Show them</b> lists them."},
    {at: "#rail", title: "The side bar", text: "Everything the tracker does, in groups: <b>Playing</b>, <b>Family &amp; love</b>, <b>Neighbourhood</b> and <b>Look after</b>, and <b>Studio</b>, with its tools folded under it, when it's on. Tools you use less often wait under <b>More tools</b>, and show themselves when they have something to tell you. Single-key shortcuts can be turned on or off in <b>Settings</b>, under <b>Look &amp; comfort</b>."},
    {at: "#helpBtn", title: "Help and tours", text: "<b>Help</b> answers \"how do I…\" questions about every part, with a search box, and its <b>Tours</b> button has a short tour for each part of the tracker."}]},
  table: {icon: "table", title: "The table", about: "Views, sorting, columns, notes and rating looks", steps: [
    {at: "#grid tr.hh, #showMenu", title: "Households", text: () => oneList() ? "Your Sims are in one list now, each with their household's number in your rotation. To see them household by household, open <b>Who's listed ▾</b> and untick All Sims in one list."
      : "Each household starts with its name, its place in your rotation, when you last played it and its money. Right-click it for its own menu."},
    {at: "#grid thead", title: "Columns", text: "<b>Click a heading</b> to sort, <b>drag it</b> to move the column (or Alt + arrow keys), and right-click it or use its <b>⋯</b> to read what it is or hide it."},
    {at: "#grid .simlink", title: "A Sim's menu", text: "Right-click a Sim's row, or press <b>Shift+F10</b> on it, to open their page, rate their looks, add a note or open their household."},
    {at: '#grid th[data-col="looks"]', title: "Looks", text: "Your own rating: the heart for pretty, the thumb for ugly, one click (click again to clear). It stays in the tracker; the game never sees it."},
    {at: "#viewMenu", title: "Views", text: "Ready-made views (My households, Single townies, Heirs) and your own: who's listed, the columns, the sort and the search, in one click."},
    {at: "#showMenu", title: "Who's listed and Columns", text: "<b>Who's listed</b> chooses who's shown: Family Bin households, townies, Sims who died or left. <b>Columns</b> chooses what's shown, from skills to hidden abilities."},
    {at: "#importBtn", title: "Import", text: "Brings in notes and your play order from a tracking spreadsheet you already keep. It shows what it found first, and adds only what the saves don't have."}]},
  sim: {icon: "person", title: "A Sim's page", about: "Everything about one Sim: overview, relationships, notes and Timeline", steps: [
    {go: () => { const s = firstSim(); if (s) openPanel({kind: "sim", guid: s.guid, tab: "overview"}); }, at: "#dHead", title: "A Sim's page", text: "Click any Sim's name to open their page. Click their face to see them at every life stage."},
    {at: "#dActions", title: "Quick actions", text: "Pose them in Scene, see their family tree or find them a partner. <b>⋯</b> has the rest: their household, their face in 3D, <b>Mark as heir</b>, Similar faces and missing custom content. The heart and thumb by their name rate their looks."},
    {at: "#dTabs", title: "Tabs", text: "<b>Overview</b> (goals, work, love and their next promotion), <b>Relationships</b>, <b>Notes</b> and <b>Timeline</b>, which has a Story view of their life."},
    {at: "#dBody", title: "The overview", text: "Straight from your save: aspiration and wants, skills, personality, career, turn-ons, talent badges, hobbies, illness and more. It also shows their aspiration level and age in Sim days at the last save, and <b>Permanent platinum</b> once their Lifetime Want has come true."}]},
  playing: {icon: "arrow_repeat_all", title: "Rotation & Timeline", about: "Who to play next, what changed, challenges and live play", steps: [
    {go: tourPanel({kind: "today"}), at: "#dBody", title: "Today", text: "Your game at a glance: who's up next, how your game is doing, what's changed since you last played and birthdays coming up. <b>Arrange</b> moves or hides each part."},
    {at: "#rotBtn", title: "Rotation", text: "Which household to play next, and for how long. The tracker notices who you played and moves the rotation on by itself."},
    {go: tourPanel({kind: "rotation", tab: "now"}), at: "#dBody", title: "Your play order", text: "Drag households to set your own order, or leave some out. The household up next shows each Sim's wants and fears from their last save. <b>Birthdays</b> is a tab here too, and <b>Rounds and turns</b> has the round number, if you were further along before the tracker."},
    {at: "#recentBtn", title: "Timeline", text: "Everything that changed, newest first: births, deaths, promotions, new couples, moves and your album photos on the day they were taken. <b>Play sessions</b> lists when you played."},
    {at: "#chalBtn", title: "Legacy & challenges", text: "Run the Legacy Challenge or your own for a household, scored from your saves; every point says where it came from. With the <b>Live link</b> (set up in Live), Sim Shrink visits, reloads and Re-Nu-You changes count by themselves as you play. Choose the founder on its <b>Legacy family</b> tab, which follows every generation and heir."},
    {go: () => closePanel(), at: "#status", title: "Playing now", text: "With TS2 Extender and the Live link, this line shows which household you're playing, on which lot, and the game's clock. Click it for Live."},
    {at: "#liveBtn", title: "Live", text: "Every Sim on the lot you're playing, with mood and needs. TS2 Extender and the Live link are installed, updated and undone here, and a badge shows when they need you."}]},
  family: {icon: "people", title: "Family & love", about: "Family trees, relationships, Faces, Babies and finding partners", steps: [
    {at: "#treeBtn", title: "Family tree", text: "Anyone's family tree. Click a Sim for their page, or ⤢ for their own tree. <b>⋯</b> at the top has a list to choose from."},
    {at: "#relBtn", title: "Relationships", text: "Couples, crushes, best friends and enemies across the whole neighbourhood."},
    {at: "#facesBtn", title: "Faces", text: "Any Sim or pet in 3D, as the game saved them, baby to elder. Put a second Sim beside them, or their whole household. <b>Pose in Scene</b> shows them head to toe, posed or moving."},
    {go: tourBabies, at: "#babyF3d, #dBody", title: "Babies", text: "Pick any two Sims, or one of your couples, for the chances of hair, eyes and skin by the game's own rules. <b>Show their children in 3D</b> makes a possible child at every age, and <b>Another child</b> rolls again."},
    {go: tourBabies, at: "#babyF3d .f3d-more-btn, #babyF3d, #dBody", title: "More", text: "Under <b>More</b>: the outfit, possible twins, head poses, real sizes, <b>Create-a-Sim view</b>, which parent each face part comes from, and whether their children in 3D are made for each couple you choose."},
    {go: tourPanel({kind: "match"}), at: "#dTabs, #dBody", title: "Find a partner", text: "A tab in <b>Relationships</b>. For a single Sim: who's free, turn-on matches, and what their children could look like."},
    {at: "#gravesBtn", title: "Graveyard", text: "Every Sim who has died, with their parents, partners and children, and how they died where their urn or gravestone says."}]},
  household: {icon: "home", title: "A household's page", about: "One household: its Sims, album, notes and next turn", steps: [
    {go: () => { const f = firstHousehold(); if (f) openPanel({kind: "family", id: f.id, tab: "members"}); }, at: "#dHead", title: "A household's page", text: "Click a household's name in the table to open its page: who lives there, its money and where it lives."},
    {at: "#dActions", title: "Quick actions", text: "Its place in your rotation, their family tree, a challenge scored from your saves, <b>Their next turn</b>, their house on the Map, and a <b>Story book</b> to print."},
    {at: "#dTabs", title: "Tabs", text: "<b>Members</b>, <b>Album</b> for their snapshots, <b>Notes</b> for the household, and <b>Timeline</b> for everything that has happened to them."},
    {at: "#dBody", title: "Members", text: "Everyone who lives there, with pets, promotions within reach and babies on the way. Below, <b>Their next turn</b> has wants and plans, and <b>Last turn</b> what happened when you last played them."}]},
  hood: {icon: "map", title: "Your neighbourhood", about: "The map, lots, album, stats and careers", steps: [
    {at: "#mapBtn", title: "Map", text: "The neighbourhood drawn from your save. Click a lot for its picture and history; the slider at the bottom goes back through who lived where. <b>Lots</b> at the top lists every lot."},
    {at: "#picsBtn", title: "Album", text: "Your Storytelling snapshots and family albums in one place."},
    {at: "#statsBtn", title: "Stats", text: "Charts and records: money, population, life stages and life events over time."},
    {at: "#guidesBtn", title: "Careers & Iconic Sims", text: "Every career level by level, and the Iconic Sims with their stories."}]},
  safety: {icon: "shield_checkmark", title: "Save check & backups", about: "Checking your save, backups and versions of your neighbourhoods", steps: [
    {at: "#healthBtn", title: "Save check", text: "Looks for signs of damage in this neighbourhood's save, with what to do about each. The number counts problems only; things worth knowing don't count."},
    {at: "#lookHead", title: "How your game is doing", text: "The number beside <b>Look after</b> says how many of four checks are clear: the save, your Downloads, crashes and memory. A dot marks the tool to look at, and Today shows the last two weeks."},
    {at: "#chgBtn", title: "Tracker's changes", text: "Everything the tracker changed in your game's folders, newest first, with a way to undo each."},
    {at: "#verBtn", title: "Versions & backups", text: "Automatic backups after you play, extra versions of a neighbourhood you can switch to, and a fresh copy of the game's own neighbourhoods."},
    {go: tourPanel({kind: "versions"}), at: "#dTabs, #dBody", title: "Four tabs", text: "<b>Backups</b> and <b>Versions</b> for each neighbourhood, <b>Storage</b> for where everything is kept, and <b>Automatic backups</b>. Everything asks first and works with the game closed."}]},
  cc: {icon: "puzzle_piece", title: "Downloads check", about: "Checking, tidying and updating your custom content safely", steps: [
    {at: "#ccBtn", title: "Downloads check", text: "Checks everything in your Downloads folder: damaged files, mods that clash, missing meshes or textures, and duplicates."},
    {go: () => openCc(undefined, "ccStab"), at: "#ccStab, #ccview", title: "Game stability", text: "At the top: the memory limit, pink soup and graphics memory for your copy of the game, and why it last crashed, read from the game's own logs. Each line says how sure it is. Typing <b>stability</b> in the search box comes straight here."},
    {go: () => openCc(), at: "#ccview .cc-more, #ccview", title: "Look inside every file", need: () => ccLast?.deep_available !== false, /* (8.35) left out where it isn't offered */ text: "Where Studio is part of the tracker, <b>Look inside every file</b> (under <b>⋯</b> at the top) also reads every texture, mesh and animation for damage the game itself doesn't check. It's slower the first time; after that only new or changed files are read."},
    {go: () => openCc(), at: "#ccview", title: "Changes, only on your click", text: "<b>Set aside</b> moves a file out of Downloads (never deleted), with the game closed, and <b>Undo</b> puts everything back. Once everything works, <b>Empty the set-aside folder</b>. The page opens on the last check; <b>Check again</b> is at the top, and <b>Go to</b> jumps to each part of the page."},
    {go: () => openCc(undefined, "ccSims"), at: "#ccSims, #ccview", title: "Sims' missing custom content", text: "Lists Sims in this neighbourhood whose hair, clothes or accessories aren't in Downloads. A Sim's page links here from its <b>⋯</b> menu."},
    {at: "#ccview", title: "Game mods", text: "<b>Game mods</b> lists mods next to the game's program, and <b>Recommended fixes</b> links to the fixes that suit your copy of the game. TS2 Extender and the Live link are installed, updated and undone in <b>Live</b>."}]},
  extras: {icon: "settings", title: "Settings, phone & export", about: "Settings, the phone view, updates and Excel", steps: [
    {at: "#exportBtn", title: "Export", text: "Above the table: this neighbourhood as an Excel spreadsheet, or the rotation sheet in play order."},
    {go: tourPanel({kind: "settings"}), at: ".set-toc, #dBody", title: "Settings", text: "The list on the left switches between pages, and the search box at the top finds any setting: look and comfort, updates, reminders, the phone view, game folders, packs and your data."},
    {go: tourPanel({kind: "settings", section: "setPhone"}), at: "#phoneBox", title: "Phone view", text: "See your neighbourhood on your phone over your home Wi-Fi (read-only, with a private link)."},
    {go: tourPanel({kind: "settings", section: "setUpd"}), at: "#updBox", title: "Updates", text: "The tracker checks for a new version when it starts. Your notes and history are always kept."}]},
  // (8.37, item 6) Studio's own tour: offered on the Studio page until taken, and at the top of the Studio guide
  studio: {icon: "palette", title: "Studio", about: "What each Studio tool makes, and where to find it",
    need: () => !!window.Studio && !!document.querySelector("#studioHomeBtn"), steps: [
    {at: "#facesBtn", title: "Studio and Faces", text: "Studio makes things from your Sims: pictures, videos, made Sims and new things for the game. <b>Faces</b> shows your Sims' faces in 3D, and what two Sims' babies might look like."},
    {at: "#sceneBtn", title: "Scene", text: "Pose Sims together on a lot, add furniture and save a picture or a short video."},
    {at: "#videosBtn", title: "Videos", text: "Put clips, pictures, titles and music together into a video."},
    {at: "#photosBtn", title: "Sim maker", text: "Make a Sim from nothing, from a photo or from a Sim in your game, then share them with a friend or put them in the game."},
    {at: "#makerBtn", title: "Make for the game", text: "New colours of hair, clothes, make-up and furniture, and walls, floors and more. They go in the game only when you press <b>Put in the game</b>, each with Undo."},
    {at: "#lotMakerBtn", title: "Lot maker", text: "Make a lot, from an empty one to a house with rooms and a roof, and put it in the game's lot bin."},
    {go: tourPanel({kind: "studio"}), at: '#dActions [data-studio-guide]', title: "The Studio page and the guide", text: "<b>Studio</b> in the side bar opens this page, and shows its tools under it: each tool in a line, with Open. Every Studio tool has a <b>Guide</b> button that explains it in words; the same pages are in Help, under Studio."}]},
  // (Phase 7) a feature tour: offered after an update past its "version", in Tours only where "need" says it applies.
  // A step's own "need" drops it where it doesn't. Its words match the player's guide (Studio.help, "lots").
  lotmaker: {icon: "building", title: "The Lot maker", about: "Make lots for your game, and check the ones you have", version: "8.00",
    need: () => !!window.Studio?.lots, steps: [
    {at: "#lotMakerBtn", title: "The Lot maker", text: "In Studio's side bar: make a lot for your game, from an empty lot of any size the game has to a house with rooms and a roof."},
    {go: () => window.Studio.lots({}), at: "#studioLots .mk-kinds", title: "Ways to start", text: "Start from an empty lot, a floor plan picture, a real building from the map, or photos of a room. Each opens the builder, where you draw rooms, walls, floors and roofs on a plan."},
    {at: "#lmPlans", title: "Lots you're making", text: "What you build is kept as you go. Carry on with a lot later, share it with a friend who has the tracker, or delete it (with Undo)."},
    {at: "#lmMade", title: "In your lot bin", text: "Lots you've put in the game's lot bin, each with Undo. You place them from the bin in the neighbourhood view, with the game's own tool."},
    {at: "#lmHealth", title: "Check lots, and Lot history", text: "<b>Check them</b> looks at this neighbourhood's lots for missing custom content, rooms Sims can't reach, busy lots and crashes. <b>Lot history</b> shows a lot as it was in each of your backups."},
    {at: '#studioLots [data-studio-guide]', title: "The guide", text: "<b>Guide</b> explains each part of the Lot maker in words. The same pages are in Help, under Studio."},
    {go: () => window.StudioLots?.close(), at: "#mapBtn", title: "From the Map", text: "On the Map, a lot's panel has <b>Check this lot</b> and <b>Lot history</b>, to go straight to one lot."}]},
};
