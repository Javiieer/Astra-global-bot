local stopped, bound, run = false, false, nil
local function stop()
  stopped = true
  if g_game.isOnline() then
    g_game.cancelAttack()
    g_game.stop()
    local player = g_game.getLocalPlayer()
    if player and player.stopAutoWalk then player:stopAutoWalk() end
  end
end

local function beforeStep(player, step)
  if stopped then return 'operator_stop' end
  if g_game.getClientVersion() ~= 860 or g_game.getWorldName() ~= 'Alkurius Compat Test'
      or player:getName() ~= os.getenv('MATEUZ_ASTRA_TEST_CASE') then
    return 'unexpected_session'
  end
  if player:getHealth() < 100 then return 'health_floor' end
  if step and not step.origin then
    local pos = player:getPosition()
    step.origin = {x=pos.x,y=pos.y,z=pos.z}
  end
end

function init()
  run = os.getenv('MATEUZ_ASTRA_TEST_RUN')
  if os.getenv('MATEUZ_ASTRA_QA') ~= '1' or not run or #run ~= 32
      or not run:match('^%x+$') or g_game.isOnline() then return end
  local start = G.astraLabStart
  G.astraLabStart = nil
  if not start then return end
  g_keyboard.bindKeyDown('Ctrl+Shift+F12',stop)
  bound = true
  g_logger.info('ASTRA_LAB_TESTER '..run)
  start(beforeStep)
end

function terminate()
  stopped = true
  if bound then g_keyboard.unbindKeyDown('Ctrl+Shift+F12',stop) end
end
