-- TS2Tracker.lua: the Sims 2 Tracker's bridge for TS2 Extender (bridge version 1).
-- Put here by the Sims 2 Tracker; turn it off in the tracker (Custom content, Game mods) to take it away.
-- It only reads: it never changes a Sim, a lot or anything else in the game. It only writes files in its own
-- folder, Documents\EA Games\<game>\TS2Tracker:
--   live.json      where the game is now (neighbourhood view or a lot), rewritten when that changes and every minute
--   session.jsonl  one line each time a neighbourhood or a lot is loaded
--   notes.jsonl    one line for each "trackernote <text>" typed in the cheat console (Ctrl+Shift+C)
-- Written for the Lua the game has (5.0 style: string.* functions, no # operator).
if TS2Extender == nil then return end

local BRIDGE = 1
local dir = GetUserDirectory() .. "/TS2Tracker"
pcall(EnsureDirectory, dir)

local up, beat, where, ext = 0, 0, "start", ""
local okv, v = pcall(GetTS2ExtenderVersion)
if okv and v then ext = tostring(v) end

local function now()
  local ok, t = pcall(function() return os.time() end)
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
  if n == nil then return "null" end
  return string.format("%.3f", n)
end

local function append(name, line)
  local path = dir .. "/" .. name
  local ok, old = pcall(ReadFile, path)
  if not ok or type(old) ~= "string" then old = "" end
  local n = string.len(old)
  if n > 200000 then
    local cut = string.find(old, "\n", n - 150000, true)
    if cut then old = string.sub(old, cut + 1) else old = "" end
  end
  pcall(WriteFile, path, old .. line .. "\n")
end

local function live()
  pcall(WriteFile, dir .. "/live.json", '{"v":1,"bridge":' .. BRIDGE .. ',"t":' .. num(now()) .. ',"up":' .. num(up)
    .. ',"ext":' .. esc(ext) .. ',"where":' .. esc(where) .. ',"hood":null,"lot":null}')
end

local function event(name)
  where = name
  append("session.jsonl", '{"t":' .. num(now()) .. ',"up":' .. num(up) .. ',"event":' .. esc(name .. "_loaded") .. '}')
  live()
end

if Delegates ~= nil then
  pcall(AddGameCallback, Delegates.OnNeighborhoodLoaded, function() event("hood") end, 0)
  pcall(AddGameCallback, Delegates.OnLotLoaded, function() event("lot") end, 0)
  pcall(AddGameCallback, Delegates.OnFrameUpdate, function(delta)
    if type(delta) == "number" and delta > 0 and delta < 60 then up = up + delta; beat = beat + delta end
    if beat >= 60 then beat = 0; live() end
  end, 0)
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

append("session.jsonl", '{"t":' .. num(now()) .. ',"up":0,"event":"game_started","ext":' .. esc(ext) .. '}')
live()
