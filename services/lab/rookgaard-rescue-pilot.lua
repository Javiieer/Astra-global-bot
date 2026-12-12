-- One-way evacuation of the cave checkpoint. No attacks or NPC actions.
qaJobs={{name="Rook Campaign Scout",run=function()
  local start=point(32114,32207,8)
  local temple=point(32097,32220,7)
  local i,lastOrder,edgeStarted=1,0,0
  local before,xp
  step("Confirmar al scout antes de la retirada",function()
    assert(at(start),"unexpected logged-in checkpoint; no movement")
    assert(qaPlayer:getLevel()==2 and qaPlayer:getExperience()>=175,"unexpected scout")
    before,xp=qaPlayer:getHealth(),qaPlayer:getExperience()
    assert(before>=90,"insufficient HP to initiate this cave exit")
    qaLog("RESCUE_START HP "..before.." XP "..xp)
    g_game.cancelAttack()
  end,function() return true end,1,false)
  step("Salir de la cueva y volver al templo sin cazar",function()
    edgeStarted=g_clock.millis()
  end,function()
    local now=g_clock.millis()
    local e=rescueRoute[i]
    if not e then
      assert(at(temple) and qaPlayer:hasCondition(PlayerStates.Pz),"temple protection not confirmed")
      assert(qaPlayer:getExperience()==xp,"unexpected combat XP")
      qaLog("RESCUE_TEMPLE "..coords(temple).." HP "..qaPlayer:getHealth().." XP "..xp)
      return true
    end
    assert(qaPlayer:getHealth()>=75,"emergency retreat health floor")
    assert(qaPlayer:getExperience()==xp,"unexpected combat XP")
    local enter,goal=point(unpack(e[2])),point(unpack(e[3]))
    if at(goal) then
      qaLog("RESCUE_STEP "..i.." "..coords(goal).." HP "..qaPlayer:getHealth())
      i,edgeStarted=i+1,now
      return false
    end
    assert(now-edgeStarted<5000,"retreat tile blocked at "..coords(enter))
    if now-lastOrder<350 or (qaPlayer.isWalking and qaPlayer:isWalking()) then return false end
    local here=qaPlayer:getPosition()
    local dx,dy=enter.x-here.x,enter.y-here.y
    assert(here.z==enter.z and math.abs(dx)+math.abs(dy)==1,"off the verified evacuation route")
    local tile=g_map.getTile(enter)
    if tile and tile:isWalkable() then
      g_game.walk(dy<0 and 0 or (dx>0 and 1 or (dy>0 and 2 or 3)),false)
    end
    lastOrder=now
    return false
  end,500,false)
end}}
