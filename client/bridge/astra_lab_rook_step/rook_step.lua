-- Opt-in one-tile pilot, not a general gameplay or remote control endpoint.
local host = "http://127.0.0.1:8112"
local stopped, consumed, busy, timer, checkTimer = true, false, false, nil, nil

local function pos()
  if stopped or not g_game.isOnline() or g_game.getClientVersion() ~= 860 or not G
      or (G.host ~= "127.0.0.1:7171:860" and G.host ~= "127.0.0.1:7171") then return nil end
  local p = g_game.getLocalPlayer()
  if not p or p:getName() ~= "TestQA" or g_game.isDead() then return nil end
  return p:getPosition(), p
end
local function same(p, y)
  return p and p.x == 32097 and p.y == y and p.z == 7
end
local function respond(id, status, p)
  HTTP.postJSON(host .. "/result", {token=ASTRA_ROOK_PILOT_TOKEN, id=id, status=status,
    pos=p and {p.x,p.y,p.z} or {}}, function() end)
end
local function issue(data)
  if stopped or consumed or type(data) ~= "table" or data.action ~= "walk_north"
      or type(data.id) ~= "string" or not same(pos(), 32220) then return end
  consumed = true
  local tile = g_map.getTile({x=32097,y=32219,z=7})
  if not tile or not tile:isWalkable() then return respond(data.id, "tile_blocked", pos()) end
  if g_game.walk(North, true) ~= true then return respond(data.id, "walk_rejected", pos()) end
  checkTimer = scheduleEvent(function()
    local p, player = pos()
    local confirmed = same(p, 32219) and player and not player:isPreWalking()
    if not stopped then respond(data.id, confirmed and "moved" or "not_confirmed", p) end
  end, 1100)
end
local function tick()
  if stopped or consumed or os.time() >= ASTRA_ROOK_PILOT_EXPIRES then return end
  if not busy and same(pos(), 32220) then
    busy = true
    local ok = pcall(HTTP.postJSON, host .. "/poll", {
      token=ASTRA_ROOK_PILOT_TOKEN, pos={32097,32220,7}
    }, function(data, err)
      busy = false
      if not err and os.time() < ASTRA_ROOK_PILOT_EXPIRES then issue(data) end
    end)
    if not ok then busy = false end
  end
  timer = scheduleEvent(tick, 1500)
end
function init()
  if type(ASTRA_ROOK_PILOT_TOKEN) ~= "string" or #ASTRA_ROOK_PILOT_TOKEN ~= 64
      or type(ASTRA_ROOK_PILOT_EXPIRES) ~= "number" then return end
  stopped = false
  timer = scheduleEvent(tick, 1000)
end
function terminate()
  stopped = true
  if timer then removeEvent(timer) end
  if checkTimer then removeEvent(checkTimer) end
end
