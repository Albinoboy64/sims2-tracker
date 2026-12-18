-- TS2Tracker.lua: the Sims 2 Tracker's bridge for TS2 Extender (bridge version 23).
-- Put here by the Sims 2 Tracker; turn it off in the tracker (Custom content, Game mods) to take it away.
-- It only reads: it never changes a Sim, a lot or anything else in the game. It only writes files in its own
-- folder, Documents\EA Games\<game>\TS2Tracker:
--   live.json      where the game is now, and while a lot is loaded, the game clock and the mood, needs and a few
--                  values of the Sims on that lot, such as job performance and the age countdown (rewritten every
--                  few seconds there, every minute elsewhere; skills and relationships come from the save)
--   session.jsonl  one line each time a neighbourhood or a lot is loaded, and a "lot_ready" line once the Sims
--                  on a lot are found (which household, which lot)
--   events.jsonl   things challenges count: a Sim Shrink arriving on the lot, and a Sim's aspiration changing
--                  (from one real aspiration to another, teen or older) while the lot is loaded
--   notes.jsonl    one line for each "trackernote <text>" typed in the cheat console (Ctrl+Shift+C)
-- It reads one file the tracker writes there, want.txt (how often to read, and the household being played).
-- Written for the Lua the game has (5.0 style: string.* functions, no # operator, and no math or table library).
-- The game is only asked anything on a lot, 5 seconds after it loaded: asking earlier closed the game in a test.
-- And only about Sims and objects while the game runs in live mode: leaving a lot (the game paused, mode 3) closed
-- the game in a test, so then it only reads the clock until play goes on.
-- Every call to the game is inside pcall, and every list is capped (40 Sims, 64 values, 200 pairs).
-- Looking over the lot for Sims is spread over many frames, about 1 ms of each at most (bridge 4, 1 ms since 16):
-- done in one go, a big lot meant up to 16,000 questions to the game in a single frame every 30 seconds.
-- On a lot with more than 40 Sims (a whole neighbourhood on one lot), the household being played is kept first (bridge 5).
-- Reading those Sims is spread over frames the same way (bridge 7): in one go, a full lot meant up to 8,400
-- questions to the game in one frame every few seconds.
-- An object the game didn't answer for as a Sim was never asked again that visit, so Sims asked while the lot was
-- still settling could stay missing for hours (Smiths, Strangetown, 5 Dec 2026). While a Sim of the household being
-- played isn't found, the next passes ask every object again (bridge 8).
-- Sims busy with something (asleep, at the computer) aren't on any tile, so a pass couldn't find them until they
-- finished. Each pass now starts with the game's own list of the people on the lot, GlobalObjManager:getPersonIds(),
-- which the game's scripts call all the time (restaurants, businesses, finding the nearest Sim); the tiles are still
-- looked at for everything else, and if the list isn't there or fails, only the tiles are used (bridge 9).
-- While the game is paused (or in build mode, or leaving the lot) nothing is asked, so live.json went quiet and after
-- 30 seconds the tracker took the lot as left. Now the last reading is written again every 5 seconds then, with the
-- clock's paused and mode values as the game gives them, and no other game call (bridge 10).
-- Bridge 11 (audit): not while leaving the lot (mode 3), and a person on the game's list is asked again even if an
-- earlier answer failed while the lot was settling.
-- Bridge 12: which Sim the player has selected (simulator global 3, "Selected Person ID": an object id, Tank's in the
-- game's probe on 2 Dec 2026), and what each Sim is busy with: person data 80 ("ci: Current Interaction Object ID")
-- with that object's name, and 166 ("Interaction Autonomous": the Sim chose it themselves). Only reads.
-- Bridge 13: the household's money (simulator globals 13 and 14, "Budget Mod 10000" and "Budget Div 10000": 7,225 for
-- the Grunts in the probe, as their save says), and with Seasons the season and weather on this lot, from the game's
-- WeatherInfo read functions (getSeason, getPrecipitationType, getPrecipitationIntensity), sent by the
-- game's own names (its Seasons, PrecipitationType and PrecipitationIntensity tables).
-- Bridge 14 (audit after 7.51): while paused or building, the held reading also takes the selected Sim and the money
-- just read (globals, like paused and mode), so picking another Sim or buying something shows straight away; and
-- the temperature isn't asked any more (nothing used it).
-- Bridge 15: quicker, with the same per-frame limits. The Sims are read every 2 seconds (was 5) and the lot looked
-- over every 10 (was 30): in game a whole pass over the Grunts' lot took about 1 ms, spread over frames. The bridge
-- already slowed itself down when a frame's share took long; now it also speeds back up, a second at a time, once
-- its share is small again. Also read: the household's utility bills (globals 38, 39), the lot's value and its
-- objects' value (46-49, in thousands and the rest), free will (30) and whether Sims age (42).
-- Bridge 16: much less per reading, for smoother play (owner, 5 Dec 2026: a slight stutter with bridge 15, which spent
-- about 3 ms of a frame on each reading). Only what changes while you play is read live: needs and mood (9 of the 16
-- motives), and per Sim 9 values (neighbour id, aspiration, age, job performance, age bar, aspiration meter, NPC type,
-- what they're doing, free will) instead of 57; skills, personality, interests and the rest, and all relationships,
-- come from the save as before, so no relationship is asked at all (up to 1,560 pairs a reading on a busy lot). A
-- frame's share is 1 ms (was 2). The settings, bills, lot value and weather are read every 30 seconds. live.json is
-- written only when something in it changed (or every 10 seconds, so the tracker knows the game is still there), and
-- the time the write took counts towards slowing down. live.json says why the game's own list of people failed.
-- Bridge 17 (safety and custom content review): an event (a Shrink arriving, an aspiration changing) is written in a
-- frame of its own once the pass or reading is over, not in the middle of one, and the logs are kept to 100 KB (was
-- 200). On a lot packed with objects: the lot is looked over every 30 seconds once the whole household has been found
-- (every 10 while someone is missing), readings slow down when the game itself is struggling (a frame over 100 ms),
-- and the list of objects that aren't Sims is started again past 5,000, so it stays small.
-- Bridge 18 (audit before 7.56): the weather is asked the way the game's own scripts ask it (WeatherInfo.new(lot),
-- then that object's getSeason and the rest; it never came through before). Once the game shows it's leaving a lot
-- (mode 3), nothing about Sims or objects is asked until the next lot or neighbourhood loads, or play has gone on for
-- 5 seconds; paused and mode are read every frame for that. Readings slow down to every 15 seconds at most (was 32),
-- and the tracker waits a minute for live.json from Live link 18 (30 s before), so it never takes a busy lot as left. An event noted just before leaving a lot is written, not lost. want.txt's household list is used only while
-- that household is the one being played. The frame's work is inside pcall too.
-- Bridge 19 (Part 6 of the 3D plan, December 2026): the age countdown, person data 91, is read live too. 156 is the
-- stage's full length, which never counts down, so Live's ages and "days since the save" needed 91.
-- Bridge 21 (17 Dec 2026, research r64): every 30 seconds, an Open for Business lot's takings (BusinessInfo.new(lot):
-- getTotals(), getRank() and getCurrentPnLData()'s income, expenses and hours, after nBusiness.LotHasBusiness(lot)), and
-- each Sim's learned pet commands (NeighborDataTable.new(nid), table 3 "Learned Behaviors", only if hasTable(3)). Only
-- these reads: no set, add, remove, spend, refund or new-table call, and never GenericNeighborDataTable (it makes a
-- missing table, which would change the save). Only when want.txt says "extra 1", which the tracker writes once
-- these reads have been checked in the game.
-- Bridge 22 (18 Dec 2026, research r73): quitting the game from a lot closed it with a crash dump (Sims2EP9.exe
-- +0x56798E, 24 times since 10 Dec): the game's GetSimulatorGlobal doesn't check that the simulator is still there,
-- and paused and mode were asked every frame, so a frame during the shutdown asked after it had gone. Quits from the
-- neighbourhood view, asked once a minute, never crashed. Now, while the game is paused or not in live mode, paused
-- and mode are asked once a second rather than every frame; and once it shows it's leaving the lot (mode 3), nothing
-- at all is asked for 30 seconds of frames, until the next lot or neighbourhood loads (which starts again at once).
-- Bridge 23 (18 Dec 2026, research r75: every game function that reads the simulation has the same unchecked step, so
-- no call can ask whether the game is still running): after a frame longer than a second (the save before a quit),
-- nothing is asked for 2 seconds; after leaving, the check for play going on is every 2 seconds rather than every
-- second; and while held, at most once a second, last.txt keeps the time, frame length, paused, mode and leaving. At
-- the next start, or the next lot or neighbourhood, it goes into session.jsonl as "last_held", so a crash on quitting
-- shows what the game was doing in its last second.
if TS2Extender == nil then return end

local BRIDGE = 23
local dir = GetUserDirectory() .. "/TS2Tracker"
pcall(EnsureDirectory, dir)
local each = string.gmatch or string.gfind

local up, beat, where, ext = 0, 0, "start", ""
local okv, v = pcall(GetTS2ExtenderVersion)
if okv and v then ext = tostring(v) end

-- What is read (the game's own numbering: its PersonData, MotiveIndex and SimulatorGlobal label tables).
-- Person data: personality 2 3 5 6 7, skills 9 10 11 12 15 17 18, neighbour id 31, aspiration 46, age 58,
-- job performance 63, fatness 82, age countdown 91 and stage length 156, aspiration meter 160 162, reward points 161,
-- interests 124-141, NPC type 155, influence 178, hobby enthusiasm 204-213, lifetime aspiration 216 217,
-- reputation 228, current interaction object 80, chosen by the Sim themselves 166 (bridge 12).
-- Since bridge 16 only these are read live (the rest comes from the save): neighbour id 31, aspiration 46, age 58,
-- job performance 63, age bar 156, aspiration meter 160, NPC type 155, current interaction object 80, free will 166;
-- and since bridge 19 the age countdown 91.
local PERSON = {31, 46, 58, 63, 156, 160, 155, 80, 166, 91}
local NPERSON = 10
local MOTIVES = {3, 5, 6, 7, 8, 9, 13, 14, 15}   -- mood and the eight needs (the game's MotiveIndex)
local NMOTIVES = 9
-- Clock and place: hour 0, day 1, selected Sim 3 (bridge 12), minute 5, money 13 and 14 (bridge 13), free will 30,
-- utility bills 38 and 39, ageing 42, lot value 46 and 47, objects' value 48 and 49 (bridge 15), month 7, year 8, family 9, house 10, speed 16, paused 17,
-- mode 19, days running 28, day of week 34, neighbourhood 40.
local GLOBALS = {0, 1, 3, 5, 7, 8, 9, 10, 13, 14, 16, 17, 19, 28, 34, 40}
local NGLOBALS = 16
local SLOW = {30, 38, 39, 42, 46, 47, 48, 49}    -- read every 30 seconds (bridge 16)
local NSLOW = 8
local NID = 31
local ASP, AGE, NPC_TYPE, SHRINK, ACT = 46, 58, 155, 32, 80   -- the Sim Shrink's NPC type (game test, 2026-12-02)
-- real aspirations (not none, not Grow Up 64) and the ages that count (teen 16, adult 19, elder 51, young adult 64)
local REAL_ASP = {[1] = true, [2] = true, [4] = true, [8] = true, [16] = true, [32] = true, [128] = true, [256] = true}
local GROWN = {[16] = true, [19] = true, [51] = true, [64] = true}

local every, since_lot, next_live, next_scan, next_want = 3, nil, 0, 0, 0   -- (every: seconds between readings)
local sims, nsims, notsim = {}, 0, {}     -- object id -> neighbour id (Sims on this lot); objects that aren't Sims
local nnotsim, pend_ev = 0, ""            -- how many objects are in notsim (capped at 5,000); events waiting to be written
local people0, npeople0 = {}, 0           -- people with no neighbour id on this lot (a Shrink can be one): asked again each scan
local pairs_want, npairs_want = {}, 0     -- {a, b} neighbour ids from want.txt
local keep_want = {}                      -- neighbour ids of the household being played (want.txt), kept on a full lot
local want_family = nil                   -- that household's number (want.txt, bridge 18)
local want_extra = false                  -- bridge 21's business and pet reads, asked for by want.txt ("extra 1")
local hold, next_hold = nil, 0           -- the last live.json's parts {before the clock, clock, after}, kept while paused
local listed = nil                        -- people the game listed at the last pass start; false: its list failed this visit
local listed_err = nil                    -- why it failed (bridge 16), for live.json
-- bridge 16: the slow part of the clock and the weather, read every 30 s; what was last written and when; the last
-- write's time in ms
local slow_g, slow_w, next_slow, last_payload, next_write, write_ms = "", "", 0, "", 0, 0
local again, wait, missing, missed = 0, 0, "", {}   -- times this visit every object was asked again, and passes
                                          -- until the next time; household neighbour ids not found (for live.json);
                                          -- object id -> live jobs in a row a household Sim didn't answer
-- for this lot visit: last aspiration per neighbour id, when each Shrink was last seen, the lot_ready line
local asp_seen, npc_seen, ready_name = {}, {}, nil
-- what the scans saw this visit, written in live.json (to find out in the game why a visitor wasn't noted)
local scans, scan_seen, scan_err, visitors, nvisitors = 0, 0, nil, {}, 0
-- a scan in progress (bridge 4): tiles looked at and objects seen in this pass, its time so far, its slices
local scanning, pass_tiles, pass_seen, pass_ms, pass_max, pass_slices = false, 0, 0, 0, 0, 0
local last_pass = nil                     -- the last finished pass, for live.json: {ms, max, slices, tiles, seen}
local fmax, fpass, sliced = 0, 0, false   -- the longest frame since the last live.json, and in this pass (s); a
                                          -- slice ran last frame (its time shows in this frame's length)
local TILE_BUDGET, MS_BUDGET = 256, 1     -- at most per frame: tiles asked about, milliseconds (1 ms since bridge 16)

local function now()
  local ok, t = pcall(function() return os.time() end)
  if ok and type(t) == "number" then return t end
  return nil
end

local function clock()
  local ok, t = pcall(function() return os.clock() end)
  if ok and type(t) == "number" then return t end
  return nil
end

local function esc(s)
  s = string.gsub(tostring(s), "\\", "\\\\")
  s = string.gsub(s, '"', '\\"')
  s = string.gsub(s, "%c", function(c) return string.format("\\u%04x", string.byte(c)) end)
  return '"' .. s .. '"'
end

local function num(n)
  if type(n) ~= "number" or n ~= n or n == 1/0 or n == -1/0 then return "null" end
  return string.format("%.3f", n)
end

local function int(n)
  if type(n) ~= "number" or n ~= n or n == 1/0 or n == -1/0 then return "null" end
  return string.format("%.10g", n)
end

local function append(name, line)
  local path = dir .. "/" .. name
  local ok, old = pcall(ReadFile, path)
  if not ok or type(old) ~= "string" then old = "" end
  local n = string.len(old)
  if n > 100000 then   -- (100 KB since bridge 17: rewriting it is a frame's work)
    local cut = string.find(old, "\n", n - 75000, true)
    if cut then old = string.sub(old, cut + 1) else old = "" end
  end
  pcall(WriteFile, path, old .. line .. "\n")
end

-- one read from the game: the first thing it gives back, or nil if it failed (defined below)
local ask
ask = function(f, a, b, c)
  if type(f) ~= "function" then return nil end
  local ok, r = pcall(f, a, b, c)
  if ok then return r end
  return nil
end

local function family_lot()
  local f = ask(GetSimulatorGlobal, 9)
  local l = ask(GetSimulatorGlobal, 10)
  if type(f) ~= "number" then f = nil end
  if type(l) ~= "number" then l = nil end
  return f, l
end

-- an event line, written later in a frame of its own (bridge 17: rewriting events.jsonl mid-slice was a stutter)
local function event_line(kind, rest)
  local f, l = family_lot()
  if string.len(pend_ev) > 20000 then return end   -- (a flood waits for the next write rather than growing)
  if pend_ev ~= "" then pend_ev = pend_ev .. "\n" end
  pend_ev = pend_ev .. '{"t":' .. num(now()) .. ',"up":' .. num(up) .. ',"event":' .. esc(kind)
    .. ',"family":' .. int(f) .. ',"lot":' .. int(l) .. rest .. '}'
end

local function short_name(id)
  return string.sub(tostring(ask(GetObjectName, id) or ""), 1, 80)
end

-- a household Sim's name on this lot (it carries the neighbourhood's folder code, e.g. "N001_User00000 - Mortimer")
local function near_name()
  if ready_name then return ready_name end
  for id, _ in pairs(sims) do
    local nm = short_name(id)
    if string.sub(nm, 1, 4) ~= "NPC " and string.find(nm, "_", 1, true) then return nm end
  end
  return ""
end

-- a Sim Shrink found on the lot: one event per arrival (one the game stops answering for and answers again within
-- 10 minutes is the same visit)
local function check_npc(id, nid)
  local t = ask(GetPersonData, id, NPC_TYPE)
  if type(t) == "number" and t ~= 0 and visitors[id] == nil and nvisitors < 20 then
    visitors[id] = t; nvisitors = nvisitors + 1
  end
  if t ~= SHRINK then return end
  local key = "o" .. id
  if type(nid) == "number" and nid > 0 then key = "n" .. nid end
  local last = npc_seen[key]
  npc_seen[key] = up
  if last ~= nil and up - last < 600 then return end
  event_line("npc", ',"type":' .. int(t) .. ',"nid":' .. int(nid) .. ',"name":' .. esc(short_name(id))
    .. ',"near":' .. esc(near_name()))
end

local function world(name)
  if type(nWorld) ~= "table" then return nil end
  return nWorld[name]
end

-- want.txt, written by the tracker: "pairs 1 15 15 1" (neighbour ids, two by two), "every 5" (seconds).
local function read_want()
  local ok, text = pcall(ReadFile, dir .. "/want.txt")
  pairs_want, npairs_want, keep_want, want_family, want_extra = {}, 0, {}, nil, false
  if not ok or type(text) ~= "string" or string.len(text) > 20000 then return end
  for line in each(text, "[^\n]+") do
    local key = string.sub(line, 1, 5)
    local nums, n = {}, 0
    for w in each(line, "%d+") do
      n = n + 1
      if n > 400 then break end
      nums[n] = tonumber(w)
    end
    if key == "every" and nums[1] then
      every = nums[1]
      if every < 2 then every = 2 end
      if every > 15 then every = 15 end   -- (bridge 18: a reading, a pass and the writes all fit the tracker's minute)
    elseif key == "pairs" then
      local i = 1
      while i + 1 <= n and npairs_want < 200 do
        npairs_want = npairs_want + 1
        pairs_want[npairs_want] = {nums[i], nums[i + 1]}
        i = i + 2
      end
    elseif string.sub(line, 1, 4) == "keep" then
      for i = 1, n do
        if i <= 40 and nums[i] then keep_want[nums[i]] = true end
      end
    elseif string.sub(line, 1, 6) == "family" then
      want_family = nums[1]
    elseif key == "extra" then
      want_extra = nums[1] == 1   -- (bridge 21: off until its reads are checked in the game)
    end
  end
  -- (bridge 18) the list is for one household: kept only while it's the one being played (the tracker may not have
  -- written want.txt since another household's lot was loaded)
  if want_family ~= nil and ask(GetSimulatorGlobal, 9) ~= want_family then keep_want = {} end
end

-- Finds the Sims on the lot: every object on every tile, kept when the game gives it a neighbour id.
-- Sims busy with something aren't always on a tile, so the ones found stay known until the game stops
-- answering for them. A big lot has more objects than one pass looks at (2,000), so each pass goes on from the
-- tile where the last one stopped (game test 2: the Sim Shrink stood past the first 2,000). A pass is done a slice
-- at a time, one slice a frame: at most TILE_BUDGET tiles and about MS_BUDGET milliseconds each (bridge 4).
local scan_x, scan_y = 0, 0

local function look_at(id)
  pass_seen = pass_seen + 1
  scan_seen = scan_seen + 1
  if type(id) ~= "number" or sims[id] ~= nil or notsim[id] then return end
  local nid = ask(GetPersonData, id, NID)
  if type(nid) == "number" and nid > 0 then
    if nsims >= 40 and keep_want[nid] then   -- a full lot: make room for the household being played
      for other, onid in pairs(sims) do
        if not keep_want[onid] then sims[other] = nil; nsims = nsims - 1; break end
      end
    end
    if nsims < 40 then sims[id] = nid; nsims = nsims + 1; check_npc(id, nid) end
  else
    -- a person without a neighbour id (0) is still looked at; anything that didn't answer isn't asked again
    if type(nid) == "number" then
      check_npc(id, nid)
      if not people0[id] and npeople0 < 20 then people0[id] = true; npeople0 = npeople0 + 1 end
    end
    if not notsim[id] then
      if nnotsim >= 5000 then notsim, nnotsim = {}, 0 end   -- (bridge 17: a lot packed with objects stays small)
      nnotsim = nnotsim + 1
    end
    notsim[id] = true
  end
end

-- A pass is over. If a Sim of the household being played wasn't found, the objects that didn't answer as Sims are
-- asked again in the next pass: one may have been a Sim asked while the lot was still settling (bridge 8). The first 10 passes of a
-- visit do this each time, then every 10th (about every 5 minutes), so a Sim away at work doesn't cost a full ask of
-- every object every 30 seconds for hours.
local function end_pass()
  local have, miss, n = {}, "", 0
  for _, nid in pairs(sims) do have[nid] = true end
  for nid in pairs(keep_want) do
    if not have[nid] and n < 40 then
      n = n + 1
      if miss ~= "" then miss = miss .. "," end
      miss = miss .. int(nid)
    end
  end
  missing = miss
  if n == 0 then   -- the whole household found: the next pass in 30 s, not 10 (bridge 17: cheaper on a crowded lot)
    next_scan = since_lot + 30
    return
  end
  if wait > 0 then wait = wait - 1; return end
  notsim, nnotsim = {}, 0
  again = again + 1
  if again >= 10 then wait = 9 end
end

-- The game's own list of the people on the lot, at the start of each pass (bridge 9): it has the Sims busy with
-- something, who aren't on a tile. Not asked again this visit once it fails or isn't a list.
local function look_listed()
  if listed == false then return end
  listed = false
  local m = GlobalObjManager
  if type(m) ~= "table" and type(m) ~= "userdata" then listed_err = "no GlobalObjManager (" .. type(m) .. ")"; return end
  local f = m.getPersonIds
  if type(f) ~= "function" then listed_err = "no getPersonIds (" .. type(f) .. ")"; return end
  local ok, ids = pcall(f, m)               -- (as the game's scripts call it: GlobalObjManager:getPersonIds())
  if not ok or type(ids) ~= "table" then
    listed_err = string.sub(ok and ("gave a " .. type(ids)) or tostring(ids), 1, 120)
    return
  end
  listed_err = nil
  local n = 0
  for _, id in pairs(ids) do
    n = n + 1
    if n > 200 then break end
    if type(id) == "number" and notsim[id] then   -- the game says it's a person: ask even if it once didn't answer
      notsim[id] = nil; nnotsim = nnotsim - 1
    end
    look_at(id)
  end
  listed = n
end

-- one slice of a pass; true when the pass is over (the whole lot looked at, 2,000 objects seen, or no lot)
local function scan_slice(t0)
  -- a person with no neighbour id may not be a Shrink yet when first seen (still arriving): look again each pass
  if pass_slices == 1 then
    for id in pairs(people0) do check_npc(id, 0) end
    local ok = pcall(look_listed)
    if not ok then listed = false end
  end
  local tiles = world("GetObjectsOnTile")
  local X = ask(world("GetNumTilesX")) or 0
  local Y = ask(world("GetNumTilesY")) or 0
  if type(X) ~= "number" or type(Y) ~= "number" or X < 1 or Y < 1 then return true end
  if X > 128 then X = 128 end
  if Y > 128 then Y = 128 end
  if scan_x >= X then scan_x = 0 end
  if scan_y >= Y then scan_y = 0 end
  local n, k = 0, 0   -- tiles this slice; tiles since the clock was last read (Lua 5.0 has no % operator)
  while pass_tiles < X * Y do
    local list = ask(tiles, scan_x, scan_y)
    if type(list) == "table" then
      for _, id in pairs(list) do look_at(id) end
    end
    n = n + 1
    pass_tiles = pass_tiles + 1
    scan_y = scan_y + 1
    if scan_y >= Y then
      scan_y = 0
      scan_x = scan_x + 1
      if scan_x >= X then scan_x = 0 end
    end
    if pass_seen > 2000 or pass_tiles >= X * Y then return true end   -- (past 2,000: the rest of the lot next time)
    if n >= TILE_BUDGET then return false end
    k = k + 1
    if t0 and k >= 16 then
      k = 0
      local t = clock()
      if t and (t - t0) * 1000 >= MS_BUDGET then return false end
    end
  end
  return true
end

-- the person data as JSON, and the aspiration and age read on the way
local function person_json(get, who)
  local out, asp, age, act = "", nil, nil, nil
  for i = 1, NPERSON do
    local r = ask(get, who, PERSON[i])
    if type(r) == "number" then
      if out ~= "" then out = out .. "," end
      out = out .. '"' .. PERSON[i] .. '":' .. int(r)
      if PERSON[i] == ASP then asp = r elseif PERSON[i] == AGE then age = r elseif PERSON[i] == ACT then act = r end
    end
  end
  return "{" .. out .. "}", asp, age, act
end

-- an aspiration change seen between two reads in this lot visit (Re-Nu-You); growing up isn't one
local function check_asp(nid, name, asp, age)
  if type(asp) ~= "number" then return end
  local old = asp_seen[nid]
  asp_seen[nid] = asp
  if old == nil or old == asp or not REAL_ASP[old] or not REAL_ASP[asp] or not GROWN[age] then return end
  event_line("aspiration", ',"nid":' .. int(nid) .. ',"name":' .. esc(name) .. ',"old":' .. int(old)
    .. ',"new":' .. int(asp) .. ',"age":' .. int(age))
end

local function motives_json(id)
  local out = ""
  for k = 1, NMOTIVES do
    local i = MOTIVES[k]
    local r = ask(GetPersonMotive, id, i)
    if type(r) == "number" then
      if out ~= "" then out = out .. "," end
      out = out .. '"' .. i .. '":' .. int(r)
    end
  end
  return "{" .. out .. "}"
end

local function base()
  return '{"v":1,"bridge":' .. BRIDGE .. ',"t":' .. num(now()) .. ',"up":' .. num(up)
    .. ',"ext":' .. esc(ext) .. ',"where":' .. esc(where) .. ',"hood":null,"lot":null'
end

-- where the game is (no game calls): at start, in the neighbourhood view, and every minute there
local function live()
  pcall(WriteFile, dir .. "/live.json", base() .. "}")
end

-- the last finished pass, for live.json: its time in all and its longest slice (ms), and the longest frame in it
local function pass_json()
  local p = last_pass
  if p == nil then return "" end
  return ',"pass":{"ms":' .. num(p[1]) .. ',"max":' .. num(p[2]) .. ',"slices":' .. int(p[3]) .. ',"tiles":' .. int(p[4])
    .. ',"seen":' .. int(p[5]) .. ',"frame_max":' .. num(fpass * 1000) .. '}'
end

-- what the passes over the lot saw, for live.json (its own function: live_lot was past Lua 5.0's 32 upvalues, so the
-- game refused the whole script in 7.30 and 7.31)
local function scan_json()
  local vis = ""
  for id, t in pairs(visitors) do
    if vis ~= "" then vis = vis .. "," end
    vis = vis .. '"' .. int(id) .. '":' .. int(t)
  end
  return '{"n":' .. int(scans) .. ',"x":' .. int(scan_x) .. ',"seen":' .. int(scan_seen) .. ',"err":'
    .. (scan_err and esc(scan_err) or "null") .. ',"visitors":{' .. vis .. '},"again":' .. int(again) .. ',"listed":' .. (listed == false and "false" or int(listed)) .. ',"listed_err":' .. (listed_err and esc(listed_err) or "null") .. ',"missing":[' .. missing .. ']' .. pass_json() .. '}'
end

-- On a lot: the clock and the Sims there, read as one job spread over frames (bridge 7). In one go, a full lot asked
-- the game up to 8,400 questions in a single frame every few seconds. Now each frame asks about CALL_BUDGET questions
-- and stops after about MS_BUDGET ms; a small lot is still done in one frame. live.json is written once the whole
-- job is done. Since bridge 16 a Sim is about 20 questions and no relationships are read (they come from the save).
local CALL_BUDGET = 300   -- questions a frame
local job = nil   -- {ids, count, at, list, nids, n, ms, max, slices, left}

local function job_start()
  local ids, k = {}, 0
  for id, _ in pairs(sims) do k = k + 1; ids[k] = id end
  job = {ids = ids, count = k, at = 1, list = "", nids = {}, n = 0, ms = 0, max = 0, slices = 0, left = 0}
end

-- one Sim of the job: checked still here, then read (about 20 questions)
local function job_sim(J, id)
  local nid = sims[id]
  if nid == nil then return end              -- dropped meanwhile (a full lot made room for the played household)
  local now_nid = ask(GetPersonData, id, NID)
  J.left = J.left - 1
  if type(now_nid) ~= "number" or now_nid ~= nid then
    -- a household Sim that didn't answer stays known for 6 jobs in a row (busy, or the lot settling), so it needn't
    -- be found on a tile again: Sims busy with something aren't always on one (bridge 8; 6 since bridge 15's quicker
    -- jobs, so still about 12 seconds or more)
    local m = missed[id] or 0
    if now_nid == nil and keep_want[nid] and m < 6 then missed[id] = m + 1; return end
    missed[id] = nil
    sims[id] = nil; nsims = nsims - 1        -- gone from the lot (or the id now belongs to something else)
    return
  end
  missed[id] = nil
  J.n = J.n + 1
  J.nids[J.n] = nid
  if npc_seen["n" .. nid] ~= nil then npc_seen["n" .. nid] = up end
  local name = short_name(id)
  local pj, asp, age, act = person_json(GetPersonData, id)
  check_asp(nid, name, asp, age)
  -- what the Sim is busy with (bridge 12): the object of their current interaction, by name (another Sim's name
  -- when they're with someone)
  local doing = ""
  if type(act) == "number" and act > 0 and act ~= id then
    local an = short_name(act)
    if an ~= "" then doing = ',"act":{"obj":' .. int(act) .. ',"name":' .. esc(an) .. '}' end
  end
  if J.list ~= "" then J.list = J.list .. "," end
  J.list = J.list .. '{"obj":' .. int(id) .. ',"nid":' .. int(nid) .. ',"name":' .. esc(name)
    .. ',"p":' .. pj .. doing .. ',"m":' .. motives_json(id) .. '}'
  J.left = J.left - 20
end

-- out of this frame's questions or time?
local function job_full(J, t0)
  if J.left <= 0 then return true end
  local t = clock()
  return t0 ~= nil and t ~= nil and (t - t0) * 1000 >= MS_BUDGET
end

-- this frame's part of the job; true once everything is read
local function job_step(J, t0)
  J.left = CALL_BUDGET
  while J.at <= J.count do                   -- the Sims
    if job_full(J, t0) then return false end
    J.at = J.at + 1
    job_sim(J, J.ids[J.at - 1])
  end
  return true   -- (relationships aren't read live since bridge 16: they come from the save)
end

-- Seasons' weather on this lot (bridge 13). Since bridge 18 asked the way the game's own scripts ask it (read from
-- ObjectScripts.package): the lot checked with Neighborhood.new():isValidLot(lot), then w = WeatherInfo.new(lot) and
-- w:getSeason(), w:getPrecipitationType(), w:getPrecipitationIntensity(). Each answer is named from the game's own
-- table of names. Nothing without Seasons. Since bridge 20 also w:getAccumulationLevel() (snow on the ground: 0 none,
-- 1 light, 2 heavy; the game's own "Weather - Accumulation Level - Get" script asks it so) and w:getSkyClarity()
-- (0 clear, 1 cloudy), as numbers, for Studio's Scene (end-of-work research E4).
local function field(t, k)   -- t[k], or nil if t can't be indexed
  local ok, v = pcall(function() return t[k] end)
  if ok then return v end
  return nil
end

local function enum_name(t, v)
  if type(t) ~= "table" or v == nil then return nil end
  for k, x in pairs(t) do
    if x == v and type(k) == "string" then return k end
  end
  return nil
end

local function weather_json(lot)
  if WeatherInfo == nil or type(lot) ~= "number" or lot <= 0 then return "" end
  local nh = ask(field(Neighborhood, "new"))
  if nh == nil or not ask(field(nh, "isValidLot"), nh, lot) then return "" end
  local w = ask(field(WeatherInfo, "new"), lot)
  if w == nil then return "" end
  local names = {getSeason = Seasons, getPrecipitationType = PrecipitationType,
                 getPrecipitationIntensity = PrecipitationIntensity}
  local keys = {"getSeason", "getPrecipitationType", "getPrecipitationIntensity", "getAccumulationLevel", "getSkyClarity"}
  local short = {"season", "precip", "intensity", "ground", "sky"}
  local out = ""
  for i = 1, 5 do
    local f = field(w, keys[i])
    if type(f) == "function" then
      local r = ask(f, w)
      local nm = enum_name(names[keys[i]], r)
      if nm then
        if out ~= "" then out = out .. "," end
        out = out .. '"' .. short[i] .. '":' .. esc(string.sub(nm, 1, 30))
      elseif type(r) == "number" then
        if out ~= "" then out = out .. "," end
        out = out .. '"' .. short[i] .. '":' .. int(r)
      end
    end
  end
  if out == "" then return "" end
  return ',"weather":{' .. out .. '}'
end

-- an Open for Business lot's takings (bridge 21, r64): all periods' [profit, income, expenses, hours open], the rank,
-- and the period now running's [income, expenses, hours]
local function nums(r, most)   -- r[1..most], all numbers, as JSON numbers joined by commas, or nil
  local out = ""
  for i = 1, most do
    if type(r[i]) ~= "number" then return nil end
    if out ~= "" then out = out .. "," end
    out = out .. int(r[i])
  end
  return out
end

local function call4(f, a)   -- the first four answers of f(a), inside pcall; {} if it fails
  if type(f) ~= "function" then return {} end
  local ok, w, x, y, z = pcall(f, a)
  if not ok then return {} end
  return {w, x, y, z}
end

local function business_json(lot)
  if type(lot) ~= "number" or lot <= 0 or BusinessInfo == nil then return "" end
  if not ask(field(nBusiness, "LotHasBusiness"), lot) then return "" end
  local b = ask(field(BusinessInfo, "new"), lot)   -- (only wraps the lot's own record; raises if there's none)
  if b == nil then return "" end
  local t = nums(call4(field(b, "getTotals"), b), 4)
  if t == nil then return "" end
  local out = '"t":[' .. t .. ']'
  local rank = ask(field(b, "getRank"), b)
  if type(rank) == "number" then out = out .. ',"rank":' .. int(rank) end
  local p = ask(field(b, "getCurrentPnLData"), b)
  if p ~= nil then
    local now = nums({ask(field(p, "getTotalIncome"), p), ask(field(p, "getTotalExpenses"), p), ask(field(p, "getHoursInPeriod"), p)}, 3)
    if now then out = out .. ',"now":[' .. now .. ']' end
  end
  return ',"biz":{' .. out .. '}'
end

-- the learned pet commands of the Sims read this time (bridge 21, r64): {nid: {command GUID: level}}, the eight
-- commands only (Come Here, Play Dead, Roll Over, Shake, Speak, Stand Up, Stay, Use Toilet); a Sim without the table
-- (anyone but a pet) gives nothing. In hex: D13821E5 51359064 B1A6F168 F12C5FAC 31343E41 71A6F11E B1466F75 71AF087E
local COMMANDS = {[3510116837] = true, [1362464868] = true, [2980508008] = true, [4046217132] = true,
                  [825507393] = true, [1906766110] = true, [2974183285] = true, [1907296382] = true}
local function pets_json(J)
  if NeighborDataTable == nil or J == nil then return "" end
  local mk, out = field(NeighborDataTable, "new"), ""
  local most = J.n
  if most > 40 then most = 40 end
  for i = 1, most do
    local nid = J.nids[i]
    local t = ask(mk, nid)
    if t ~= nil and ask(field(t, "hasTable"), t, 3) then
      local keys, one = ask(field(t, "getTableKeys"), t, 3), ""
      if type(keys) == "table" then
        for _, k in pairs(keys) do
          local g = k
          if type(g) == "number" and g < 0 then g = g + 4294967296 end
          if type(g) == "number" and COMMANDS[g] then
            local v = ask(field(t, "getTableValue"), t, 3, k)
            if type(v) == "number" then
              if one ~= "" then one = one .. "," end
              one = one .. '"' .. int(g) .. '":' .. int(v)   -- (the GUID in decimal: %x can't take it in Lua 5.0)
            end
          end
        end
      end
      if one ~= "" then
        if out ~= "" then out = out .. "," end
        out = out .. '"' .. int(nid) .. '":{' .. one .. '}'
      end
    end
  end
  if out == "" then return "" end
  return ',"pets":{' .. out .. '}'
end

-- the settings, bills, lot value and weather: every 30 seconds (bridge 16), kept for the readings between; since
-- bridge 21 also a business's takings and pets' commands
local function slow_part(J)
  if since_lot < next_slow then return end
  next_slow = since_lot + 30
  local g = ""
  for i = 1, NSLOW do
    local r = ask(GetSimulatorGlobal, SLOW[i])
    if type(r) == "number" then
      if g ~= "" then g = g .. "," end
      g = g .. '"' .. SLOW[i] .. '":' .. int(r)
    end
  end
  local house = ask(GetSimulatorGlobal, 10)
  slow_g, slow_w = g, weather_json(house)
  if want_extra then slow_w = slow_w .. business_json(house) .. pets_json(J) end
end

-- live.json, only when what it says changed, or every 10 seconds so the tracker knows the game is still on the lot
-- (bridge 16); the time the write took is kept, and counts towards slowing down
local function write_live(payload)
  if payload == last_payload and since_lot < next_write then return end
  last_payload, next_write = payload, since_lot + 10
  local t0 = clock()
  pcall(WriteFile, dir .. "/live.json", base() .. hold[1] .. ',"clock":{' .. hold[2] .. '}' .. hold[3])
  local t1 = clock()
  if t0 and t1 then write_ms = (t1 - t0) * 1000 end
end

-- the job is done: the clock now, the lot_ready line the first time, and live.json
local function job_write(J)
  local g = ""
  for i = 1, NGLOBALS do
    local r = ask(GetSimulatorGlobal, GLOBALS[i])
    if type(r) == "number" then
      if g ~= "" then g = g .. "," end
      g = g .. '"' .. GLOBALS[i] .. '":' .. int(r)
    end
  end
  if ready_name == nil and J.n > 0 then
    local nm = near_name()
    if nm ~= "" then
      ready_name = nm
      local f, l = family_lot()
      append("session.jsonl", '{"t":' .. num(now()) .. ',"up":' .. num(up) .. ',"event":"lot_ready","family":'
        .. int(f) .. ',"lot":' .. int(l) .. ',"name":' .. esc(nm) .. '}')
    end
  end
  slow_part(J)
  if slow_g ~= "" then g = g .. (g ~= "" and "," or "") .. slow_g end
  -- a slow game (even a frame's share took long, or writing the file did): ask less often, so play stays smooth
  if (J.max > 2 * MS_BUDGET or write_ms > 8 or (fmax > 0.1 and fmax < 0.9)) and every < 15 then
    every = every + 3   -- (15 s at most since bridge 18: was 32, past the 30 s after which the tracker took the lot as left)
    if every > 15 then every = 15 end
    -- (fmax: the game's longest frame since the last reading. Over 100 ms the game itself is struggling, bridge 17; a
    -- single frame of a second or more is it loading or saving something, not a busy lot)
  elseif J.max < MS_BUDGET / 2 and write_ms < 4 and every > 2 then every = every - 1 end   -- quick again once cheap
  hold = {',"scan":' .. scan_json() .. ',"every":' .. int(every) .. ',"ms":' .. num(J.ms)
    .. ',"job":{"slices":' .. int(J.slices) .. ',"max":' .. num(J.max) .. ',"write_ms":' .. num(write_ms) .. '}'
    .. ',"frame_max":' .. num(fmax * 1000), g, slow_w .. ',"sims":[' .. J.list .. '],"rels":[]}'}
  write_live(g .. slow_w .. J.list)
  fmax = 0
end

-- Paused or building: the last reading again every 5 seconds, so the tracker keeps showing the lot (bridge 10). The
-- paused and mode values are the ones just read; nothing else is asked of the game. Not while leaving the lot (mode 3)
-- or when the game gave no answer: then live.json goes quiet as before, and the tracker stops showing the lot.
local function live_hold(paused, mode)
  if hold == nil or since_lot < next_hold or mode == 3 or (paused == nil and mode == nil) then return end
  next_hold = since_lot + 5
  local g = hold[2]
  if type(paused) == "number" then g = string.gsub(g, '"17":%-?%d+', '"17":' .. int(paused)) end
  if type(mode) == "number" then g = string.gsub(g, '"19":%-?%d+', '"19":' .. int(mode)) end
  local keys = {3, 13, 14}   -- the selected Sim and the money (bridge 14): global reads, as paused and mode are
  for i = 1, 3 do
    local r = ask(GetSimulatorGlobal, keys[i])
    if type(r) == "number" then g = string.gsub(g, '"' .. keys[i] .. '":%-?%d+', '"' .. keys[i] .. '":' .. int(r)) end
  end
  pcall(WriteFile, dir .. "/live.json", base() .. hold[1] .. ',"clock":{' .. g .. '}' .. hold[3])
end

-- one frame of the job (started if there's none); true once live.json is written
local function live_lot()
  if job == nil then job_start() end
  local J = job
  J.slices = J.slices + 1
  local t0 = clock()
  local done = job_step(J, t0)
  local t1 = clock()
  if t0 and t1 then
    local ms = (t1 - t0) * 1000
    J.ms = J.ms + ms
    if ms > J.max then J.max = ms end
  end
  if done or J.slices >= 200 then            -- (200 frames: a job that never ends is written as far as it got)
    job = nil
    job_write(J)
    return true
  end
  return false
end

-- Paused, building or leaving the lot: true, and this frame asks nothing about Sims or objects. Once the game has
-- shown it's leaving the lot (mode 3), that holds until the next lot or neighbourhood loads, or until play has gone
-- on for 5 seconds (bridge 18: the moment between leaving a lot and the next load once closed the game, and the
-- paused and mode values may read 0 then). The last reading is written again meanwhile (live_hold), not while leaving.
local leaving, calm_at = false, nil
-- (bridge 22) H.left: when leaving (mode 3) was seen; H.ask: when paused and mode may next be asked while held
-- (bridge 23) H.quiet: seconds of nothing after a long frame; H.delta: this frame's length, for the trace
local H = {left = nil, ask = 0, held = false, quiet = 0, delta = 0}
local LEAVE_QUIET = 30
-- (bridge 23) the trace: written while held (no game call), turned into a session.jsonl line at the next load
local function put_last(text) pcall(WriteFile, dir .. "/last.txt", text) end
local function trace(paused, mode)
  put_last('{"t":' .. num(now()) .. ',"up":' .. num(up) .. ',"delta":' .. num(H.delta)
    .. ',"paused":' .. int(paused) .. ',"mode":' .. int(mode) .. ',"leaving":' .. (leaving and "true" or "false")
    .. ',"stall":' .. (H.quiet > 0 and "true" or "false") .. '}')
end
local function trace_out()   -- (last.txt as a "last_held" line, then emptied)
  local ok, old = pcall(ReadFile, dir .. "/last.txt")
  if not ok or type(old) ~= "string" or string.sub(old, 1, 1) ~= "{" or string.len(old) > 400 then return end
  append("session.jsonl", '{"event":"last_held",' .. string.sub(old, 2))
  put_last("")
end
local function wait_on()   -- held without asking: the next reading or pass waits until 2 seconds after play resumes
  next_live = since_lot + 2
  if next_scan < next_live then next_scan = next_live end
  return true
end
local function held()
  if leaving and H.left ~= nil and since_lot - H.left < LEAVE_QUIET then return wait_on() end
  if H.held and since_lot < H.ask then return wait_on() end
  local paused, mode = ask(GetSimulatorGlobal, 17), ask(GetSimulatorGlobal, 19)
  if mode == 3 then leaving, calm_at, H.left = true, nil, since_lot end
  if paused == 0 and mode == 0 then
    if not leaving then
      if H.held then put_last("") end   -- (bridge 23: play went on, so no trace kept)
      H.held = false
      return false
    end
    if calm_at == nil then calm_at = since_lot end
    if since_lot - calm_at >= 5 then   -- (bridge 23, sitting: play went on after a cancelled leave, so no trace kept)
      put_last("")
      leaving, calm_at, H.left, H.held = false, nil, nil, false
      return false
    end
  else
    calm_at = nil
  end
  H.held, H.ask = true, since_lot + (leaving and 2 or 1)   -- (bridge 23: every 2 s after leaving)
  trace(paused, mode)
  for k in pairs(npc_seen) do npc_seen[k] = up end   -- time paused doesn't end a Shrink's visit
  job = nil                                          -- (a live job half done starts again: its Sims may have gone)
  if not leaving then live_hold(paused, mode) end
  return wait_on()
end

-- a new neighbourhood or lot: the passes and the live job start again (its own function: event() was at 31 of
-- Lua 5.0's 32 upvalues)
local function forget_scans()
  scan_x, scan_y, job = 0, 0, nil
  scanning, last_pass, fmax, fpass, sliced = false, nil, 0, 0, false
  scans, scan_seen, scan_err, visitors, nvisitors = 0, 0, nil, {}, 0
  again, wait, missing, missed, listed = 0, 0, "", {}, nil
  hold, next_hold, listed_err = nil, 0, nil
  H.left, H.ask, H.held = nil, 0, false
  nnotsim, pend_ev = 0, ""
  slow_g, slow_w, next_slow, last_payload, next_write, write_ms = "", "", 0, "", 0, 0
end

-- events waiting to be written: in a frame of their own, between passes and readings (bridge 17); true if written
local function flush_events()
  if pend_ev == "" or scanning or job ~= nil then return false end
  local lines = pend_ev
  pend_ev = ""
  append("events.jsonl", lines)
  return true
end

local function event(name)
  where = name
  if pend_ev ~= "" then append("events.jsonl", pend_ev) end   -- (bridge 18: noted just before leaving, not lost)
  leaving, calm_at = false, nil
  trace_out()
  append("session.jsonl", '{"t":' .. num(now()) .. ',"up":' .. num(up) .. ',"event":' .. esc(name .. "_loaded") .. '}')
  sims, nsims, notsim, people0, npeople0 = {}, 0, {}, {}, 0
  asp_seen, npc_seen, ready_name = {}, {}, nil
  forget_scans()
  next_live, next_scan, next_want = 0, 0, 0
  if name == "lot" then since_lot = 0 else since_lot = nil end
  live()
end

local function frame(delta)
    -- (bridge 23, r75) a frame over a second (the game saving, as it does before a quit): nothing asked for 2 s
    if type(delta) == "number" then H.delta = delta end
    if type(delta) == "number" and delta > 1 then
      H.quiet = 2
      if since_lot ~= nil then trace(nil, nil) end
    end
    if type(delta) ~= "number" or delta <= 0 or delta >= 60 then return end
    up = up + delta
    if H.quiet > 0 then
      if delta <= 1 then H.quiet = H.quiet - delta end
      if since_lot ~= nil then
        since_lot = since_lot + delta
        next_live = since_lot + 2
        if next_scan < next_live then next_scan = next_live end
        return
      end
    end
    if since_lot == nil then
      beat = beat + delta
      if beat >= 60 then beat = 0; live() end
      return
    end
    since_lot = since_lot + delta
    if since_lot < 5 then return end
    if delta > fmax then fmax = delta end
    if sliced and delta > fpass then fpass = delta end
    sliced = false
    if flush_events() then return end   -- (an event's write is that frame's one job)
    -- one job per frame at most, so a frame never waits long
    -- paused, another mode, leaving the lot, or no answer: wait. Asked every frame in play (two simulator globals),
    -- so a short leaving-the-lot moment (mode 3) is never missed between readings (final review before 7.56); once
    -- a second while held, and not at all just after leaving (bridge 22)
    if held() then return end
    -- (after held since bridge 22: want.txt's household check asks the game too, so not while paused or leaving)
    if since_lot >= next_want then next_want = since_lot + 30; pcall(read_want); return end
    if not scanning and job == nil and since_lot >= next_scan then   -- a new pass: its first slice now
      scanning, scans = true, scans + 1
      pass_tiles, pass_seen, pass_ms, pass_max, pass_slices, fpass = 0, 0, 0, 0, 0, 0
    end
    if scanning then
      pass_slices = pass_slices + 1
      local t0 = clock()
      local ok, done = pcall(scan_slice, t0)
      local t1 = clock()
      if t0 and t1 then
        local ms = (t1 - t0) * 1000
        pass_ms = pass_ms + ms
        if ms > pass_max then pass_max = ms end
      end
      if not ok then scan_err = string.sub(tostring(done), 1, 200); done = true end
      sliced = true
      if done or pass_slices >= 400 then   -- (400 slices: a lot that never ends isn't looked at for ever)
        scanning, next_scan = false, since_lot + 10   -- (bridge 15: was 30; a pass costs about 1 ms in all)
        last_pass = {pass_ms, pass_max, pass_slices, pass_tiles, pass_seen}
        end_pass()
      end
      return
    end
    if job ~= nil or since_lot >= next_live then   -- the live job: this frame's part (started if it's due)
      local ok, done = pcall(live_lot)
      if not ok or done then job = nil; next_live = since_lot + every end
    end
end

if Delegates ~= nil then
  pcall(AddGameCallback, Delegates.OnNeighborhoodLoaded, function() event("hood") end, 0)
  pcall(AddGameCallback, Delegates.OnLotLoaded, function() event("lot") end, 0)
  pcall(AddGameCallback, Delegates.OnFrameUpdate, function(delta) pcall(frame, delta) end, 0)   -- (bridge 18: in pcall)
end

pcall(RegisterCheat, "trackernote", "Sims 2 Tracker: add a note to the tracker's journal. Usage: trackernote your note",
  function(a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13, a14, a15, a16)
    local words, text = {a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13, a14, a15, a16}, ""
    for i = 1, 16 do
      if words[i] ~= nil then text = text .. (text == "" and "" or " ") .. tostring(words[i]) end
    end
    if text ~= "" then
      append("notes.jsonl", '{"t":' .. num(now()) .. ',"up":' .. num(up) .. ',"where":' .. esc(where)
        .. ',"text":' .. esc(string.sub(text, 1, 500)) .. '}')
    end
  end)

trace_out()   -- (bridge 23: what the game was doing when the last session ended, if it was held)
append("session.jsonl", '{"t":' .. num(now()) .. ',"up":0,"event":"game_started","ext":' .. esc(ext) .. '}')
live()
