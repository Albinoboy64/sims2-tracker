-- TS2TrackerProbe.lua: a one-off, read-only test for the Sims 2 Tracker (plan B6.6 Step 0). Not part of the app.
-- It finds out which of the game's own Lua read functions answer when called from a TS2 Extender script.
-- It only reads: it never changes a Sim, a lot or anything else, and only writes its own files in
-- Documents\EA Games\<game>\TS2Tracker (probe.json, rewritten each run). tools\probe.py adds and takes it away.
-- Every call is inside pcall, so an error is written down instead of stopping anything. It uses only what the
-- game's Lua is known to have (base functions, string.*, os.time): no math or table library.
if TS2Extender == nil then return end

local dir = GetUserDirectory() .. "/TS2Tracker"
pcall(EnsureDirectory, dir)
local up, since_lot, runs, wanted, next_watch = 0, nil, {}, {}, 95
local each = string.gmatch or string.gfind

-- the Sims to read (their neighbour IDs), from probe_want.txt written by tools\probe.py: numbers, spaces between
local okw, wtext = pcall(ReadFile, dir .. "/probe_want.txt")
if okw and type(wtext) == "string" then
  local n = 0
  for w in each(wtext, "%d+") do
    n = n + 1
    if n <= 8 then wanted[n] = tonumber(w) end
  end
end

-- ---------- a small JSON writer ----------
local function esc(s)
  s = string.gsub(tostring(s), "\\", "\\\\")
  s = string.gsub(s, '"', '\\"')
  s = string.gsub(s, "%c", function(c) return string.format("\\u%04x", string.byte(c)) end)
  return '"' .. s .. '"'
end
local function json(v, depth)
  depth = depth or 0
  local t = type(v)
  if t == "nil" then return "null" end
  if t == "boolean" then if v then return "true" else return "false" end end
  if t == "number" then
    if v ~= v or v == 1/0 or v == -1/0 then return esc(tostring(v)) end
    return string.format("%.6g", v)
  end
  if t == "string" then return esc(string.sub(v, 1, 300)) end
  if t ~= "table" or depth > 10 then return esc("<" .. t .. ">") end
  local out, n = "", 0   -- no table.concat: the game's Lua may not have the table library
  for k, x in pairs(v) do
    n = n + 1
    if n > 3000 then break end
    if n > 1 then out = out .. "," end
    out = out .. esc(k) .. ":" .. json(x, depth + 1)
  end
  return "{" .. out .. "}"
end

-- ---------- finding a function by name ("GetPersonData", "nWorld.GetNumTilesX") ----------
local function find(name)
  local dot = string.find(name, ".", 1, true)
  if not dot then return _G[name] end
  local tbl = _G[string.sub(name, 1, dot - 1)]
  if type(tbl) ~= "table" then return nil end
  return tbl[string.sub(name, dot + 1)]
end

-- one call: {ok=true, r={results}} or {err="..."}
local function call(name, a, b, c, d)
  local f = find(name)
  if type(f) ~= "function" then return {missing = true} end
  local res = {pcall(f, a, b, c, d)}
  if res[1] then
    local out = {}
    for i = 2, 6 do if res[i] ~= nil then out[i - 1] = res[i] end end
    return {ok = true, r = out}
  end
  return {err = tostring(res[2])}
end

-- a series of calls, stopping after three errors in a row (a function that doesn't work here)
local function series(name, first, last, mk)
  local out, fails = {}, 0
  for i = first, last do
    local a, b, c, d = mk(i)
    local r = call(name, a, b, c, d)
    if r.missing then return {missing = true} end
    out[tostring(i)] = r
    if r.err then fails = fails + 1 else fails = 0 end
    if fails >= 3 then out.stopped = i; break end
  end
  return out
end

local function now()
  local ok, t = pcall(function() return os.time() end)
  if ok then return t end
  return nil
end
local function clock()
  local ok, t = pcall(function() return os.clock() end)
  if ok then return t end
  return nil
end

-- ---------- what the game's Lua offers (names and kinds only) ----------
local function globals()
  local out, n = {}, 0
  for k, v in pairs(_G) do
    n = n + 1
    if n > 3000 then break end
    if type(v) == "table" and type(k) == "string" and string.sub(k, 1, 1) == "n" then
      local keys, m = {}, 0
      for k2, v2 in pairs(v) do
        m = m + 1
        if m > 300 then break end
        keys[tostring(k2)] = type(v2)
      end
      out[tostring(k)] = keys
    else
      out[tostring(k)] = type(v)
    end
  end
  return out
end

-- Steps, least risky first. Each one is written to probe_step.txt just before it runs and cleared after, so if
-- the game closes during one, the next start finds it there and skips that step for good (probe_skip.txt).
local skip = {}
local oks, stext = pcall(ReadFile, dir .. "/probe_skip.txt")
if oks and type(stext) == "string" then for w in each(stext, "[%w_]+") do skip[w] = true end end
local okc, crashed = pcall(ReadFile, dir .. "/probe_step.txt")
if okc and type(crashed) == "string" and crashed ~= "" then
  skip[crashed] = true
  pcall(WriteFile, dir .. "/probe_skip.txt", (oks and type(stext) == "string" and stext or "") .. " " .. crashed)
  pcall(WriteFile, dir .. "/probe_step.txt", "")
end

local steps = {
  {"state", function(p) p.state = call("nGameState.GetCurrentState"); p.trip = call("nGameState.GetLotTripInfo") end},
  {"globals", function(p) p.globals = series("GetSimulatorGlobal", 0, 40, function(i) return i end) end},
  {"tiles", function(p) p.tiles = {x = call("nWorld.GetNumTilesX"), y = call("nWorld.GetNumTilesY")} end},
  {"person", function(p)
    p.person = {}
    for k = 1, 2 do
      local nid = wanted[k]
      if nid then p.person[tostring(nid)] = series("GetNeighborPersonData", 0, 240, function(i) return nid, i end) end
    end
  end},
  {"rels", function(p)
    p.rels = {}
    if wanted[1] and wanted[2] then
      p.rels.ab = series("GetNeighborRelationship", 0, 3, function(i) return wanted[1], wanted[2], i end)
    end
  end},
  {"labels", function(p)
    -- the game's own names for simulator globals, motives, person data and relationship flags (plain Lua tables)
    p.labels = {}
    local names = {"SimulatorGlobal", "MotiveIndex", "PersonData", "PersonDataFlags1", "RelFlags", "RelFamilial",
                   "NumSeasonDays", "SeasonQuadrants", "PrecipitationType", "PrecipitationIntensity", "NPCTypeToGUID",
                   "gTimeFreeze", "ObjData", "Neighbor", "Neighborhood", "NeighborhoodManager", "ObjectManager",
                   "CachedPerson", "CachedNeighbor", "Inventory", "Scope", "NeighborDataTable", "gNeighborDataTableID",
                   "BusinessInfo", "EmployeeData", "CustomerData", "ProfitAndLossData", "OutfitProperty", "gTokenFlags"}
    for i = 1, 29 do
      local t = _G[names[i]]
      if type(t) == "table" then
        local out, m = {}, 0
        for k, v in pairs(t) do
          m = m + 1
          if m > 400 then break end
          if type(v) == "number" or type(v) == "string" or type(v) == "boolean" then out[tostring(k)] = v
          else out[tostring(k)] = "<" .. type(v) .. ">" end
        end
        p.labels[names[i]] = out
      else
        p.labels[names[i]] = type(t)
      end
    end
    p.has = {}
    local fns = {"GetPersonData", "GetPersonMotive", "GetNeighborRelationship", "GetNeighborPersonData", "GetObjectName",
                 "GetObjectData", "GetNeighborData", "GetObjectsOfCategory", "GetNeighborhoodIDFromLot", "GetRunningObjectId",
                 "GetLastSavedFunds", "GetObjectAttribute", "GetObjectDefinitionField"}
    for i = 1, 13 do p.has[fns[i]] = type(find(fns[i])) end
  end},
  {"objects", function(p)
    -- every tile of the lot (the first version only tried six and found no Sims)
    p.objects, p.tile_errors = {}, 0
    local seen, nobj = {}, 0
    local xs = call("nWorld.GetNumTilesX"); local ys = call("nWorld.GetNumTilesY")
    local X = (xs.ok and tonumber(xs.r[1])) or 40
    local Y = (ys.ok and tonumber(ys.r[1])) or 40
    if X > 128 then X = 128 end
    if Y > 128 then Y = 128 end
    for x = 0, X - 1 do
      for y = 0, Y - 1 do
        local r = call("nWorld.GetObjectsOnTile", x, y)
        if r.ok and type(r.r[1]) == "table" then
          for _, id in pairs(r.r[1]) do
            if type(id) == "number" and not seen[id] and nobj < 400 then seen[id] = true; nobj = nobj + 1; p.objects[nobj] = id end
          end
        elseif not r.ok then
          p.tile_errors = p.tile_errors + 1
        end
      end
    end
    p.object_count = nobj
  end},
  {"sims", function(p)
    p.sims, p.not_sims = {}, {}
    for i = 1, 400 do
      local id = p.objects and p.objects[i]
      if id == nil then break end
      local first = call("GetPersonData", id, 0)
      if i <= 12 then p.not_sims[tostring(id)] = {first = first, name = call("GetObjectName", id)} end
      if first.ok then
        p.sims[tostring(id)] = {name = call("GetObjectName", id),
          person = series("GetPersonData", 0, 240, function(j) return id, j end)}
      end
    end
  end},
  {"motives", function(p)
    p.motives = {}
    for id, _ in pairs(p.sims or {}) do
      p.motives[id] = series("GetPersonMotive", 0, 15, function(j) return tonumber(id), j end)
    end
  end},
}

-- one probe: a step per frame, results saved after each step, so a crash keeps what came before
local current, step_i, save
local function begin(label)
  current = {label = label, t = now(), up = up, done = {}, skipped = {}}
  local okv, v = pcall(GetTS2ExtenderVersion)
  if okv then current.ext = v end
  step_i = 1
end
local function next_step()
  if current == nil then return end
  local st = steps[step_i]
  if st == nil then
    runs[current.label] = current; current = nil; save(); return
  end
  step_i = step_i + 1
  local name = st[1]
  if skip[name] then current.skipped[name] = true; return end
  pcall(WriteFile, dir .. "/probe_step.txt", name)
  local t0 = clock()
  local ok, err = pcall(st[2], current)
  if not ok then current["error_" .. name] = tostring(err) end
  local t1 = clock()
  if t0 and t1 then current["ms_" .. name] = (t1 - t0) * 1000 end
  current.done[name] = true
  pcall(WriteFile, dir .. "/probe_step.txt", "")
  runs[current.label] = current
  save()
end

save = function()
  local ok, text = pcall(json, {v = 2, runs = runs, skip = skip})
  if not ok then text = '{"v":2,"json_error":' .. esc(text) .. '}' end
  pcall(WriteFile, dir .. "/probe.json", text)
end

-- ---------- the watch (Challenges release 2) ----------
-- From 95 s after a lot loads, every 30 s for an hour: each Sim on the lot (NPC type, person data 155; aspiration
-- 46; age 58; name), and what every read function whose name says money, funds, budget or cash answers, with no
-- argument and with the household's family id. So a visiting Shrink and a cheat's money jump show up.
-- Only functions whose names start with "Get" are ever called.
local money_fns, nmoney, watch, nwatch = {}, 0, {}, 0
local function moneyish(k)
  local lk = string.lower(k)
  return string.sub(k, 1, 3) == "Get" and (string.find(lk, "fund", 1, true) or string.find(lk, "money", 1, true)
    or string.find(lk, "budget", 1, true) or string.find(lk, "cash", 1, true))
end
local function money_candidates()
  local n = 0
  for k, v in pairs(_G) do
    n = n + 1
    if n > 3000 or nmoney >= 40 then break end
    if type(k) == "string" and type(v) == "function" and moneyish(k) then
      nmoney = nmoney + 1; money_fns[nmoney] = k
    elseif type(k) == "string" and type(v) == "table" and string.sub(k, 1, 1) == "n" then
      local m = 0
      for k2, v2 in pairs(v) do
        m = m + 1
        if m > 300 or nmoney >= 40 then break end
        if type(k2) == "string" and type(v2) == "function" and moneyish(k2) then
          nmoney = nmoney + 1; money_fns[nmoney] = k .. "." .. k2
        end
      end
    end
  end
end
local function do_watch()
  if nwatch >= 150 then return end
  local w = {t = now(), up = up, sims = {}, money = {}}
  local fam = call("GetSimulatorGlobal", 9)
  local famid = fam.ok and fam.r[1] or nil
  local xs = call("nWorld.GetNumTilesX"); local ys = call("nWorld.GetNumTilesY")
  local X = (xs.ok and tonumber(xs.r[1])) or 40
  local Y = (ys.ok and tonumber(ys.r[1])) or 40
  if X > 128 then X = 128 end
  if Y > 128 then Y = 128 end
  local seen, nsim = {}, 0
  for x = 0, X - 1 do
    for y = 0, Y - 1 do
      local r = call("nWorld.GetObjectsOnTile", x, y)
      if r.ok and type(r.r[1]) == "table" then
        for _, id in pairs(r.r[1]) do
          if type(id) == "number" and not seen[id] and nsim < 60 then
            seen[id] = true
            if call("GetPersonData", id, 0).ok then
              nsim = nsim + 1
              w.sims[tostring(id)] = {name = call("GetObjectName", id), npc = call("GetPersonData", id, 155),
                                      asp = call("GetPersonData", id, 46), age = call("GetPersonData", id, 58)}
            end
          end
        end
      end
    end
  end
  for i = 1, nmoney do
    w.money[money_fns[i]] = {none = call(money_fns[i]), fam = call(money_fns[i], famid)}
  end
  nwatch = nwatch + 1
  watch[nwatch] = w
  runs.watch = watch
  save()
end

-- At start only names are listed (no game calls): the first version asked the game too early and it closed.
pcall(WriteFile, dir .. "/probe.json", '{"v":2,"started":true}')
local okg, g = pcall(globals)
if okg then runs.g = g else runs.g = tostring(g) end
runs.events = {}
pcall(money_candidates)
runs.money_fns = money_fns
save()

if Delegates ~= nil then
  pcall(AddGameCallback, Delegates.OnNeighborhoodLoaded, function()
    runs.events["hood " .. tostring(up)] = true; since_lot = nil; save() end, 0)
  pcall(AddGameCallback, Delegates.OnLotLoaded, function()
    runs.events["lot " .. tostring(up)] = true; since_lot = 0; next_watch = 95; save() end, 0)
  pcall(AddGameCallback, Delegates.OnFrameUpdate, function(delta)
    if type(delta) ~= "number" or delta <= 0 or delta > 60 then return end
    up = up + delta
    if current ~= nil then next_step(); return end
    if since_lot == nil then return end
    local before = since_lot
    since_lot = since_lot + delta
    if before < 5 and since_lot >= 5 then begin("lot5") end
    if before < 35 and since_lot >= 35 then begin("lot35") end
    if before < 65 and since_lot >= 65 then begin("lot65") end
    if since_lot >= 95 and since_lot < 3600 and since_lot >= next_watch then
      next_watch = since_lot + 30
      if not skip.watch then
        pcall(WriteFile, dir .. "/probe_step.txt", "watch")
        local ok, err = pcall(do_watch)
        if not ok then runs.watch_error = tostring(err) end
        pcall(WriteFile, dir .. "/probe_step.txt", "")
      end
    end
  end, 0)
end
