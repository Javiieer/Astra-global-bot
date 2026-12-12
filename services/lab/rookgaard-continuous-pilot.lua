-- Continuous mode stays connected. Only observed motions are credited.
qaJobs={{name="Rook Campaign Scout",run=function()
  local ground={}
  local goals={}
  for _,p in ipairs(continuousGround) do local q=point(unpack(p)); ground[coords(q)]=q end
  for _,p in ipairs(continuousGoals) do goals[#goals+1]=point(unpack(p)) end
  local exits={{0,-1,North},{1,0,East},{0,1,South},{-1,0,West},{1,-1,NorthEast},{1,1,SouthEast},{-1,1,SouthWest},{-1,-1,NorthWest}}
  local edgeWait,visited,goalWait={},{},{}
  local target,pending,cursor,goalAt=goals[1],nil,1,0
  local nextOrder,nextPulse,lastIdle,lastReplan=0,0,0,0
  local count=0
  local combat,combatRetry=nil,0
  local allowedBlockers={rat=true}
  local function report(kind,info)
    info.event=kind
    info.position=coords(qaPlayer:getPosition())
    info.hp=qaPlayer:getHealth()
    info.xp=qaPlayer:getExperience()
    emit("SCOUT",info)
  end
  local probeNext=0
  local function inspectNorthPassage(here,now)
    if here.y~=32186 or here.x<32095 or here.x>32099 or now<probeNext then return end
    probeNext=now+12000
    local q=point(here.x-1,here.y,7)
    local tile=g_map.getTile(q)
    if not tile then report("TILE_PROBE",{to=coords(q),reason="tile_not_loaded"}); return end
    local ids,occupants={},{}
    for _,i in ipairs(tile:getItems()) do ids[#ids+1]=i:getId() end
    for _,c in ipairs(tile:getCreatures()) do
      occupants[#occupants+1]=c:isMonster() and c:getName() or (c:isNpc() and "NPC" or "player")
    end
    report("TILE_PROBE",{to=coords(q),walkable=tile:isWalkable(),terrain_walkable=tile:isWalkable(true),
       items=table.concat(ids,","),occupants=table.concat(occupants,",")})
  end
  local function watchThreat(here)
    local nearby={}
    for _,c in ipairs(g_map.getSpectators(here,false)) do
      local p=c:getPosition()
      if c:isMonster() and p.z==7 and
        math.max(math.abs(p.x-here.x),math.abs(p.y-here.y))<=3 then
          local n=c:getName():lower()
          if n~="chicken" and n~="rabbit" and n~="deer" and n~="sheep" and n~="pig" and n~="cat" then nearby[#nearby+1]=c end
      end
    end
    return nearby
  end
  local function confirmedBlocker(tile,nearby)
    if not tile or not tile:isWalkable(true) or #nearby~=1 or qaPlayer:hasCondition(PlayerStates.Pz) then return nil end
    local occupants=tile:getCreatures()
    if #occupants~=1 then return nil end
    local c=occupants[1]
    if c:getId()~=nearby[1]:getId() or not c:isMonster() or not allowedBlockers[c:getName():lower()] then return nil end
    return c
  end
  local function plan(here,goal,now,nearby)
    local queue,seen,first={here},{[coords(here)]=true},{}
    local i=1
    while i<=#queue do
      local p=queue[i]; i=i+1
      local k=coords(p)
      if k==coords(goal) then return first[k] end
      for _,d in ipairs(exits) do
        local q=point(p.x+d[1],p.y+d[2],7)
        local qk=coords(q)
        local diagonal=d[1]~=0 and d[2]~=0
        if ground[qk] and not seen[qk] and (edgeWait[k..">"..qk] or 0)<=now and
            (not diagonal or (ground[coords(point(p.x+d[1],p.y,7))] and ground[coords(point(p.x,p.y+d[2],7))])) then
          local tile=i==2 and g_map.getTile(q) or nil
          local blocker=i==2 and nearby and not diagonal and tile and not tile:isWalkable() and confirmedBlocker(tile,nearby) or nil
          if i~=2 or (tile and tile:isWalkable()) or blocker then
            queue[#queue+1]=q
            seen[qk]=true
            first[qk]=first[k] or {p=q,dir=d[3],blocker=blocker}
          end
        end
      end
    end
  end
  step("Exploracion continua de superficie",function()
    assert(ground[coords(qaPlayer:getPosition())] and qaPlayer:getLevel()==2 and qaPlayer:getExperience()>=175,"unknown scout checkpoint, no moves")
  end,function() return true end,1,false)
  openBag()
  step("Construir y corregir rutas sin cerrar Astra",function()
    report("START",{berries=itemCount(3588),goal=coords(target)})
  end,function()
    local here,now=qaPlayer:getPosition(),g_clock.millis()
    local h=coords(here)
    assert(here.z==7 and ground[h],"unexpected off-map position; no movement")
    inspectNorthPassage(here,now)
    if now>=nextPulse then
      nextPulse=now+30000
      report("HEARTBEAT",{steps=count,goal=target and coords(target) or "no_goal"})
    end
    if pending then
      if h==pending.to then
        count=count+1
        report("EDGE_OBSERVED",{from=pending.from,to=h,count=count})
        pending=nil
        nextOrder=now+130
      elseif h~=pending.from then
        report("UNEXPECTED_POSITION",{from=pending.from,expected=pending.to})
        pending=nil
      elseif now>=pending.untilAt then
        edgeWait[pending.from..">"..pending.to]=now+45000
        report("EDGE_BLOCKED",{from=pending.from,to=pending.to,reason="no_position_confirmation",retry_s=45})
        pending=nil
      else return false end
    end
    local hp=qaPlayer:getHealth()
    local nearby=watchThreat(here)
    if combat then
      local tile=g_map.getTile(combat.tile)
      local occupant=confirmedBlocker(tile,nearby)
      local reason
      if hp<=135 or hp<combat.initial-7 or #nearby>1 then reason="retreat"
      elseif h~=combat.from then reason="unexpected_movement"
      elseif tile and tile:isWalkable() then reason="tile_walkable"
      elseif now>=combat.untilAt then reason="timeout"
      elseif not occupant or occupant:getId()~=combat.id then reason="target_changed" end
      if not reason then return false end
      g_game.cancelAttack()
      report(reason=="tile_walkable" and "BLOCKER_CLEARED" or "BLOCKER_ABORTED",
          {to=coords(combat.tile),reason=reason,target="rat",xp_delta=qaPlayer:getExperience()-combat.xp})
      combat=nil
      if reason~="tile_walkable" then target=goals[1] end
    end
    if hp<100 then error("critical HP; preserve scout") end
    local threat=nearby[1] and nearby[1]:getName():lower()
    if threat or qaPlayer:getHealth()<130 then
      if now-lastIdle>=15000 then report("HOLD",{reason=threat or "low_health",goal="return_to_temple"}); lastIdle=now end
      target=goals[1]
    end
    if target and at(target) then
      local k=coords(target)
      if not visited[k] then
        visited[k]=true
        report("MILESTONE",{tile=k,arrival=k=="32097,32220,7" and "temple_return" or "surface_exploration",berries=itemCount(3588)})
      end
      target=nil
    end
    if not target and not threat and qaPlayer:getHealth()>=130 then
      for _=1,#goals do
        cursor=cursor%#goals+1
        local g=goals[cursor]
        if not visited[coords(g)] and (goalWait[coords(g)] or 0)<=now then target=g; goalAt=now; break end
      end
    end
    if now<nextOrder then return false end
    nextOrder=now+400
    if not target then return false end
    if goalAt==0 then goalAt=now end
    local move=plan(here,target,now)
    -- Prefer a walkable detour. Never pursue a creature or pick a new target mid-fight.
    if not move and now>=combatRetry and hp>=145 and #nearby==1 then
      local gate=plan(here,target,now,nearby)
      if gate and gate.blocker then
        local c=gate.blocker
        combat={id=c:getId(),tile=gate.p,from=h,initial=hp,xp=qaPlayer:getExperience(),untilAt=now+18000}
        combatRetry=now+90000
        g_game.setChaseMode(0)
        g_game.attack(c)
        report("BLOCKER_COMBAT",{to=coords(gate.p),target=c:getName(),max_seconds=18})
        return false
      end
    end
    if move then
      pending={from=h,to=coords(move.p),untilAt=now+2200}
      g_game.walk(move.dir,false)
    elseif now-goalAt>=9000 and target~=goals[1] then
      goalWait[coords(target)]=now+45000
      report("REPLAN",{reason="no_usable_next_step",goal=coords(target)})
      target=nil
    elseif now-lastReplan>=15000 then
      report("REPLAN",{reason="no_usable_next_step",goal=coords(target)})
      lastReplan=now
      -- Try another safe waypoint, then restore temple as an unvisited goal.
      if not threat and qaPlayer:getHealth()>=130 then target=nil end
    end
    return false
  end,1000000000,false)
end}}
