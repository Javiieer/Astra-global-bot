-- Capture only the game's map framebuffer. Never capture the OS desktop or login screen.
local file = '/astra_lab_scene_frame.png'
local captureTimer
local readTimer
local endpoint
local attempts
local mapSession = { ['127.0.0.1:7171'] = true, ['127.0.0.1:7171:860'] = true }

local function eligible()
    if not g_game.isOnline() or g_game.getClientVersion() ~= 860 or not G or not mapSession[G.host] then return false end
    local p = g_game.getLocalPlayer()
    return p and p:getName() == 'TestQA'
end

local function cleanup()
    if g_resources.fileExists(file) then g_resources.deleteFile(file) end
end

local function checkFrame()
    readTimer = nil
    if not endpoint or not eligible() then cleanup(); return end
    attempts = attempts - 1
    if g_resources.fileExists(file) then
        local ok, png = pcall(g_resources.readFileContents, file)
        if ok and type(png) == 'string' and #png >= 45 and #png <= 4194304
            and png:sub(1, 8) == string.char(137,80,78,71,13,10,26,10)
            and png:sub(-8) == string.char(73,69,78,68,174,66,96,130) then
            cleanup()
            g_http.post(endpoint, png, 3, { ['Content-Type'] = 'image/png' })
            return
        end
    end
    if attempts > 0 then
        readTimer = scheduleEvent(checkFrame, 150)
    else
        cleanup()
    end
end

local function tick()
    if endpoint and eligible() and not readTimer then
        cleanup()
        attempts = 6
        g_app.doMapScreenshot(file)
        readTimer = scheduleEvent(checkFrame, 150)
    end
    captureTimer = scheduleEvent(tick, 333)
end

function init()
    local port = ASTRA_LAB_SCENE_PORT
    if type(port) ~= 'number' or port ~= math.floor(port) or port < 1 or port > 65535
        or not g_app.doMapScreenshot or not g_http or not g_http.post then return end
    endpoint = 'http://127.0.0.1:' .. port .. '/api/astra/scene'
    captureTimer = scheduleEvent(tick, 1000)
end

function terminate()
    if captureTimer then removeEvent(captureTimer) end
    if readTimer then removeEvent(readTimer) end
    captureTimer, readTimer, endpoint = nil, nil, nil
    cleanup()
end

