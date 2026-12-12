-- Read-only telemetry. This module is for the local 8.60 lab only.
local timer
local busySince
local ticket = 0
local endpoint
local expected = { ["127.0.0.1:7171:860"] = true, ["127.0.0.1:7171"] = true }

local function onReply(_, err, current)
    if current ~= ticket then return end
    busySince = nil
end

local function pulse()
    if not endpoint or not g_game.isOnline() or g_game.getClientVersion() ~= 860
        or not G or not expected[G.host] then return end
    local player = g_game.getLocalPlayer()
    if not player or player:getName() ~= "TestQA" then return end
    local p = player:getPosition()
    if not p or type(p.x) ~= "number" or type(p.y) ~= "number" or type(p.z) ~= "number" then return end
    local creatures = {}
    local ok, spectators = pcall(g_map.getSpectators, p, false)
    if ok and type(spectators) == "table" then
        for _, creature in ipairs(spectators) do
            if creature and creature:isCreature() and not creature:isLocalPlayer() then
                local cp = creature:getPosition()
                if cp and cp.z == p.z and #creatures < 64 then
                    creatures[#creatures + 1] = {
                        id=creature:getId(), name=creature:getName(),
                        x=cp.x, y=cp.y, z=cp.z,
                        is_npc=creature:isNpc(), is_player=creature:isPlayer(),
                        is_monster=creature:isMonster(), health_percent=creature:getHealthPercent(),
                    }
                end
            end
        end
    end
    local stats = {
        health=player:getHealth(), max_health=player:getMaxHealth(),
        mana=player:getMana(), max_mana=player:getMaxMana(),
        soul=player:getSoul(), level=player:getLevel(),
        free_capacity=player:getFreeCapacity(),
    }
    local now = os.time()
    if busySince and now - busySince < 5 then return end
    ticket = ticket + 1
    local current = ticket
    busySince = now
    local ok = pcall(HTTP.postJSON, endpoint, {
        x=p.x, y=p.y, z=p.z, floor=p.z,
        character=player:getName(), client_version=g_game.getClientVersion(),
        world_host=G.host, player_stats=stats, creatures=creatures,
    }, function(data, err)
        onReply(data, err, current)
    end)
    if not ok then busySince = nil end
end

local function tick()
    local ok, err = pcall(pulse)
    if not ok then
        g_logger.warning("[astra_lab_position] pulse failed: " .. tostring(err))
    end
    timer = scheduleEvent(tick, 2000)
end

function init()
    local port = ASTRA_LAB_BOT_API_PORT
    if type(port) ~= "number" or port < 1 or port > 65535 or port ~= math.floor(port) then
        g_logger.warning("[astra_lab_position] missing or invalid lab bot API port")
        return
    end
    endpoint = "http://127.0.0.1:" .. port .. "/api/bot/position"
    timer = scheduleEvent(tick, 1000)
end

function terminate()
    if timer then removeEvent(timer) end
    timer, endpoint, busySince = nil, nil, nil
    ticket = ticket + 1
end
