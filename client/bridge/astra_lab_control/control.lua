-- Opt-in by presence of a command from the loopback LiveAdapter.
-- Only TestQA / local 8.60. Movement is limited to one adjacent same-floor tile.
local timer
local endpoint
local polling = false
local executing = false
local generation = 0
local expectedHosts = { ["127.0.0.1:7171"] = true, ["127.0.0.1:7171:860"] = true }

local function qaPlayer()
  if not g_game.isOnline() or g_game.getClientVersion() ~= 860 or not G
      or not expectedHosts[G.host] or g_game.isDead() then return nil end
  local player = g_game.getLocalPlayer()
  if not player or player:getName() ~= "TestQA" or player:isDead() then return nil end
  return player
end

local function postReceipt(command, result, position)
  if not command or type(command.action_id) ~= "string" then return end
  local p = position or command.origin
  local ok = pcall(HTTP.postJSON, endpoint .. "/live/result", {
    action_id = command.action_id, result = result,
    position = p and {x=p.x, y=p.y, z=p.z} or nil,
  }, function() executing = false end)
  if not ok then executing = false end
end

local directions = {
  ["0,-1"] = North, ["1,0"] = East, ["0,1"] = South, ["-1,0"] = West,
  ["1,-1"] = NorthEast, ["1,1"] = SouthEast,
  ["-1,1"] = SouthWest, ["-1,-1"] = NorthWest,
}

local function execute(command)
  local player = qaPlayer()
  if type(command) ~= "table" then executing = false; return end
  if not player then postReceipt(command, "rejected", command.origin); return end
  local current = player:getPosition()
  if command.type == "stop" then
    g_game.cancelWalkQueue()
    g_game.stop()
    scheduleEvent(function()
      local p = qaPlayer()
      postReceipt(command, "stopped", p and p:getPosition() or current)
      executing = false
    end, 150)
    return
  end

  local target = command.target
  if command.type ~= "move" or type(target) ~= "table"
      or type(target.x) ~= "number" or type(target.y) ~= "number" or target.z ~= current.z then
    postReceipt(command, "rejected", current)
    return
  end
  local origin = command.origin
  if type(origin) ~= "table" or current.x ~= origin.x
      or current.y ~= origin.y or current.z ~= origin.z then
    postReceipt(command, "rejected", current)
    return
  end
  local dx, dy = target.x - current.x, target.y - current.y
  if math.max(math.abs(dx), math.abs(dy)) ~= 1 then
    postReceipt(command, "rejected", current)
    return
  end
  local tile = g_map.getTile({x=target.x, y=target.y, z=target.z})
  if not tile or not tile:isWalkable() then
    postReceipt(command, "blocked", current)
    return
  end
  local direction = directions[dx .. "," .. dy]
  if not direction or g_game.walk(direction, true) ~= true then
    postReceipt(command, "rejected", current)
    return
  end
  local thisGeneration = generation
  scheduleEvent(function()
    if thisGeneration ~= generation then return end
    local p = qaPlayer()
    local actual = p and p:getPosition() or current
    local arrived = actual.x == target.x and actual.y == target.y
        and actual.z == target.z and p and not p:isPreWalking()
    postReceipt(command, arrived and "moved" or "not_confirmed", actual)
    executing = false
  end, 1400)
end

local function poll()
  if polling or executing or not endpoint or not qaPlayer() then return end
  polling = true
  local ok = pcall(HTTP.getJSON, endpoint .. "/live/next", function(data, err)
    polling = false
    if err or type(data) ~= "table" or data.status ~= "command" then return end
    executing = true
    execute(data.command)
  end)
  if not ok then polling = false end
end

function init()
  local port = ASTRA_LAB_BOT_API_PORT
  if type(port) ~= "number" or port < 1 or port > 65535 or port ~= math.floor(port) then
    g_logger.warning("[astra_lab_control] missing or invalid bot API port")
    return
  end
  endpoint = "http://127.0.0.1:" .. port .. "/api/bot"
  local function tick()
    poll()
    timer = scheduleEvent(tick, 350)
  end
  timer = scheduleEvent(tick, 1000)
end

function terminate()
  generation = generation + 1
  if timer then removeEvent(timer) end
  timer, endpoint, polling, executing = nil, nil, false, false
end
