-- Initial village circuit; real XP, not a simulation.
qaJobs={{name="Rook Campaign Scout",run=function()
  local temple=point(32097,32220,7)
  local spot=point(unpack(villageRatSpot))
  local spawn=point(unpack(villageRatSpawn))
  step("Confirmar scout guardado del otro lado del puente",function()
    local start=villageRatResume and spot or (villageFromTemple and temple or point(32075,32246,7))
    assert(at(start) and qaPlayer:getHealth()>=100,"wrong village checkpoint")
    if villageCaveRotation then assert(qaPlayer:getHealth()>=120,"cave rotation requires 120 HP at temple") end
    assert(qaPlayer:getLevel()==2 and qaPlayer:getExperience()>=150,"unexpected experience")
    assert(qaPlayer:getInventoryItem(6) and qaPlayer:getInventoryItem(6):getId()==3270,"club missing")
  end,function() return true end,1,false)
  if not villageRatResume then
  if not villageFromTemple then followRoute(villageTemple) end
  step("Confirmar templo y Cipfried",function()
    assert(at(temple),"temple position not confirmed")
  end,function()
    for _,c in ipairs(g_map.getSpectators(temple,false)) do
      local p=c:getPosition()
      if c:isNpc() and c:getName()=="Cipfried" and p.z==7 and math.max(math.abs(p.x-temple.x),math.abs(p.y-temple.y))<=4 then return true end
    end
    return false
  end,30,false)
  end
  if not villageRatResume then followRoute(villageRatOut) end
  local xp, target, gotXP
  step("Registrar XP antes de la caza",function() xp=qaPlayer:getExperience() end,function() return true end,1,false)
  local nextAttack, chaseMoves, huntStarted=0,0,nil
  local function sameArea(p)
    return p.z==spot.z and math.max(math.abs(p.x-spot.x),math.abs(p.y-spot.y))<=5
  end
  local function nextTo(a,b) return a.z==b.z and math.max(math.abs(a.x-b.x),math.abs(a.y-b.y))<=1 end
  local stopped,retreated=false,false
  -- Search and chase are bounded; return without granting credit on timeout.
  step("Buscar y cazar ratas cerca del punto de observacion",function()
    assert(at(spot),"wrong hunting tile")
    huntStarted=g_clock.millis()
    qaLog("VILLAGE_HUNT_START "..villageHuntSpecies.." "..coords(spot).." XP "..xp)
    g_game.setChaseMode(0)
  end,function()
    local here=qaPlayer:getPosition()
    assert(sameArea(here),"left bounded hunting area")
    if not gotXP and not retreated and qaPlayer:getHealth()<=112 then
      retreated=true
      qaLog("VILLAGE_RETREAT HP "..qaPlayer:getHealth().." position="..coords(here))
    end
    if not retreated and not gotXP and qaPlayer:getExperience()>xp then
      gotXP=true
      qaLog("VILLAGE_XP "..xp.." -> "..qaPlayer:getExperience())
    end
    if gotXP or retreated or g_clock.millis()-huntStarted>45000 then
      if not stopped then
        g_game.cancelAttack()
        stopped=true
        if not at(spot) then qaPlayer:autoWalk(spot) end
      end
      return at(spot)
    end
    local now=g_clock.millis()
    if now<nextAttack then return false end
    nextAttack=now+950
    if target then
      local p=target:getPosition()
      if not p or target:getHealthPercent()<=0 or not sameArea(p) then target=nil end
    end
    if not target then
      for _,c in ipairs(g_map.getSpectators(here,false)) do
        if c:isMonster() and c:getName():lower()==villageHuntSpecies and sameArea(c:getPosition()) then
          target=c
          qaLog("VILLAGE_RAT_SEEN "..coords(c:getPosition()))
          break
        end
      end
    end
    if not target then return false end
    local pos=target:getPosition()
    if nextTo(here,pos) then
      if g_game.getAttackingCreature()~=target then g_game.attack(target) end
    elseif chaseMoves<14 then
      for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
        local near=point(pos.x+d[1],pos.y+d[2],pos.z)
        local tile=g_map.getTile(near)
        local path=sameArea(near) and tile and tile:isWalkable() and g_map.findPath(here,near,7,0)
        if path and #path>0 and #path<=6 then
          -- Only the first normal movement is issued; re-check the area next tick.
          g_game.walk(path[1],false)
          chaseMoves=chaseMoves+1
          break
        end
      end
    end
    return false
  end,285,false)
  followRoute(villageRatBack)
  step("Confirmar regreso al templo con la XP ganada",function()
    assert(at(temple),"no verified round trip")
    assert(not retreated,"returned to temple after early health retreat; route not approved")
    assert(gotXP and qaPlayer:getExperience()>xp,"returned safely; no XP verified")
  end,function() return true end,1,false)
  local done
  step("Dejar Astra visible en el templo",function() done=g_clock.millis() end,
    function() return g_clock.millis()-done>=20000 end, 400,false)
end}}
