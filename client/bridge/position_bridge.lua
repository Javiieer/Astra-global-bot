-- ============================================================================
-- client/bridge/position_bridge.lua
-- FASE 2A.1 — Telemetría del jugador, solo lectura.
--
-- Puente Lua de AstraClient (cliente 8.60). Envía la posición (x, y, z, floor)
-- del personaje al backend Python por loopback (mismo origen, sin CORS abierto).
-- Separado del modo SIMULADO del bot Python: los datos LIVE nunca se mezclan
-- con los de SIMULADO.
--
-- Referencia de solo lectura (NO modificar):
--   runtime-local/astra-clean/modules/game_minimap/minimap.lua
--     → g_game.isOnline(), g_game.getLocalPlayer(), player:getPosition()
--     → connect(g_game, { onGameStart, onGameEnd })
--     → connect(LocalPlayer, { onPositionChange })
--   runtime-local/astra-clean/modules/corelib/http.lua
--     → HTTP.postJSON(url, data, callback) usando g_http.post
-- ============================================================================

local PositionBridge = {}
PositionBridge.__index = PositionBridge

-- ---------------------------------------------------------------------------
-- Configuración: puerto leído de ports.json (fuente única, sin duplicar)
-- ---------------------------------------------------------------------------

local REPO_ROOT = "../../.." -- desde client/bridge/ hasta la raíz del repo
local PORTS_PATH = REPO_ROOT .. "/ports.json"

local function load_ports()
    local ok, contents = pcall(function()
        return g_resources.readFileContents(PORTS_PATH)
    end)
    if not ok or type(contents) ~= "string" then
        return nil
    end
    local status, data = pcall(function() return json.decode(contents) end)
    if not status or type(data) ~= "table" then
        return nil
    end
    return data
end

local ports = load_ports()
local BOT_API_PORT = ports and ports.services and ports.services.bot_api or 8091
local BOT_API_HOST = "127.0.0.1"
local BOT_API_PATH = "/api/bot/position"

-- ---------------------------------------------------------------------------
-- Estado de telemetría LIVE
-- ---------------------------------------------------------------------------

local telemetry = {
    x = nil,
    y = nil,
    z = nil,
    floor = nil,
    updated_at = 0,
    stale = true, -- empieza como Sin datos hasta el primer pulso válido
}

-- ---------------------------------------------------------------------------
-- Funciones de puente (APIs verificadas de AstraClient 8.60)
-- ---------------------------------------------------------------------------

--- Obtiene la posición actual del personaje usando APIs verificadas de AstraClient.
-- Reference: minimap.lua usa g_game.getLocalPlayer() y player:getPosition()
-- @return table {x, y, z, floor} o nil si no disponible
local function get_astra_position()
    if type(g_game) ~= "table" or type(g_game.getLocalPlayer) ~= "function" then
        return nil
    end
    local player = g_game.getLocalPlayer()
    if not player then
        return nil
    end
    if type(player.getPosition) ~= "function" then
        return nil
    end
    local pos = player:getPosition()
    if not pos or type(pos.x) ~= "number" or type(pos.y) ~= "number" or type(pos.z) ~= "number" then
        return nil
    end
    return { x = pos.x, y = pos.y, z = pos.z, floor = pos.z } -- z es el piso
end

--- Detecta si el cliente está conectado al servidor.
-- Reference: minimap.lua usa g_game.isOnline()
-- @return boolean
local function is_astra_connected()
    if type(g_game) ~= "table" or type(g_game.isOnline) ~= "function" then
        return false
    end
    return g_game.isOnline() == true
end

-- ---------------------------------------------------------------------------
-- Envío de telemetría al backend por loopback (HTTP.postJSON)
-- ---------------------------------------------------------------------------

--- Envía la posición al backend vía HTTP POST a /api/bot/position.
-- Usa HTTP.postJSON verificado en corelib/http.lua (usa g_http.post).
-- @param pos table {x, y, z, floor}
local function send_position_to_backend(pos)
    local url = string.format("http://%s:%d%s", BOT_API_HOST, BOT_API_PORT, BOT_API_PATH)
    local ok, err = pcall(function()
        HTTP.postJSON(url, pos, function(data, err)
            -- callback terminal: liberar referencia
            if err then
                telemetry.stale = true
            end
        end)
    end)
    if not ok then
        telemetry.stale = true
        return false, tostring(err)
    end
    return true, nil
end

-- ---------------------------------------------------------------------------
-- API pública del puente
-- ---------------------------------------------------------------------------

--- Registra un pulso de posición: valida, actualiza estado y envía al backend.
-- Se llama desde onPositionChange o desde un timer periódico.
function PositionBridge.pulse(pos)
    if not pos or type(pos.x) ~= "number" or type(pos.y) ~= "number" or type(pos.z) ~= "number" then
        telemetry.stale = true
        return false, "posición inválida"
    end

    local changed = telemetry.x ~= pos.x or telemetry.y ~= pos.y or telemetry.z ~= pos.z
        or telemetry.floor ~= pos.floor

    telemetry.x = pos.x
    telemetry.y = pos.y
    telemetry.z = pos.z
    telemetry.floor = pos.floor or pos.z
    telemetry.updated_at = os.time()
    telemetry.stale = false

    if changed then
        local ok, err = send_position_to_backend(telemetry)
        if not ok then
            telemetry.stale = true
            return false, err
        end
    end
    return true, nil
end

--- Devuelve la última telemetría conocida con su estado (Sin datos / Activa / Desactualizada).
function PositionBridge.get_telemetry()
    local result = {
        x = telemetry.x,
        y = telemetry.y,
        z = telemetry.z,
        floor = telemetry.floor,
        stale = telemetry.stale,
        updated_at = telemetry.updated_at,
    }
    -- Caducidad por pulso periódico: si pasaron más de 10s sin pulso, marcar desactualizada
    if telemetry.updated_at and telemetry.updated_at > 0 then
        local elapsed = os.time() - telemetry.updated_at
        if elapsed > 10 then
            result.stale = true
        end
    end
    return result
end

--- Marca la telemetría como desactualizada (al desconectar el cliente / onGameEnd).
function PositionBridge.mark_stale()
    telemetry.stale = true
end

--- Limpia la telemetría (Sin datos).
function PositionBridge.clear()
    telemetry.x = nil
    telemetry.y = nil
    telemetry.z = nil
    telemetry.floor = nil
    telemetry.updated_at = 0
    telemetry.stale = true
end

-- ---------------------------------------------------------------------------
-- Integración con eventos de AstraClient
-- ---------------------------------------------------------------------------

--- Conecta los eventos del cliente para enviar telemetría automática.
-- Reference: minimap.lua conecta g_game y LocalPlayer en init()
function PositionBridge.connect_events()
    if type(connect) ~= "function" then
        return false, "connect no disponible"
    end

    local ok1, err1 = pcall(function()
        connect(g_game, {
            onGameStart = function()
                -- Cliente conectado: limpiar estado previo y esperar primera posición
                PositionBridge.clear()
            end,
            onGameEnd = function()
                -- Desconexión: marcar última posición como desactualizada
                PositionBridge.mark_stale()
            end,
        })
    end)

    local ok2, err2 = pcall(function()
        connect(LocalPlayer, {
            onPositionChange = function(newPosition, lastPosition)
                local pos = get_astra_position()
                if pos then
                    PositionBridge.pulse(pos)
                end
            end,
        })
    end)

    return ok1 and ok2, (not ok1 and err1 or "") .. (not ok2 and err2 or "")
end

--- Desconecta los eventos (al terminar el módulo).
function PositionBridge.disconnect_events()
    if type(disconnect) ~= "function" then
        return
    end
    pcall(function()
        disconnect(g_game, {
            onGameStart = function() end,
            onGameEnd = function() end,
        })
    end)
    pcall(function()
        disconnect(LocalPlayer, {
            onPositionChange = function() end,
        })
    end)
end

return PositionBridge
