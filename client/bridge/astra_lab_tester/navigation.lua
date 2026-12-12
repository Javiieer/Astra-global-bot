-- Recompute from the observed tile. Unknown terrain never becomes a wall in memory.
local function fieldKey(p) return p.x+65536*(p.y+65536*p.z) end
local function fieldPos(k)
  return point(k%65536,math.floor(k/65536)%65536,math.floor(k/4294967296))
end
local fieldDirs={{1,East},{65536,South},{-1,West},{-65536,North}}
local function fieldPath(start,goal,radius,avoid,sameFloor)
  local first=fieldKey(start)
  local queue,seen,index={first},{[first]=true},1
  while index<=#queue and index<=12000 do
    local k=queue[index]
    index=index+1
    local p=fieldPos(k)
    if p.z==goal.z and math.max(math.abs(p.x-goal.x),math.abs(p.y-goal.y))<=radius
        and (radius==0 or k~=fieldKey(goal)) then
      local path={}
      while k~=first do
        path[#path+1]=seen[k]
        k=seen[k].from
      end
      return path
    end
    for _,dir in ipairs(fieldDirs) do
      local via=k+dir[1]
      local cell=labGround[via]
      if cell and not avoid[via] and (not sameFloor or cell==1) then
        local dest=cell>1 and cell or via
        if not seen[dest] and not avoid[dest] and (radius==0 or dest~=fieldKey(goal)) then
          seen[dest]={from=k,via=via,dest=dest,dir=dir[2]}
          queue[#queue+1]=dest
        end
      end
    end
  end
end

local function fieldTravel(label,target,npc,radius,clearRats)
  local path,goal,avoid,tries,replans,waiting,opened=nil,nil,{},0,0,0,{}
  local combatTicks=0
  local doorPhases={}
  local function log(mode,here,via)
    local objects,creatures={},{}
    local observed=via and g_map.getTile(fieldPos(via))
    if observed then
      for _,v in ipairs(observed:getItems()) do objects[#objects+1]=v:getId() end
      for _,v in ipairs(observed:getCreatures()) do creatures[#creatures+1]=v:getName() end
    end
    emit("NAV",{case=qaIndex,character=qaPlayer:getName(),label=label,mode=mode,
      objects=objects,creatures=creatures,visible=observed~=nil,walkable=observed and observed:isWalkable(),
      npcPosition=npc and goal and coords(fieldPos(goal)),
      position=coords(here),target=coords(target),via=via and coords(fieldPos(via)),replans=replans})
  end
  local check
  check=step(label,function() end,function(attempt)
    local here=qaPlayer:getPosition()
    local atKey=fieldKey(here)
    if qaPlayer:isWalking() then return false end
    local actual,visible=target,false
    if npc then
      for _,c in ipairs(g_map.getSpectators(here,false)) do
        if c:getName()==npc and c:isNpc() then actual=c:getPosition(); visible=true; break end
      end
    end
    if path and #path>0 and path[#path].dest==atKey then
      path[#path]=nil
      tries=0
    end
    if goal~=fieldKey(actual) or (path and #path>0 and path[#path].from~=atKey) then
      path=nil
      goal=fieldKey(actual)
      tries=0
    end
    if not path then
      path=fieldPath(here,actual,radius or (npc and 1 or 0),avoid,false)
      if not path then
        -- A wandering merchant may be reachable for dialogue through an open door.
        -- Require the actual NPC reply and trade window in the following steps.
        if visible and here.z==actual.z and math.max(math.abs(here.x-actual.x),math.abs(here.y-actual.y))<=3 then
          local tile=g_map.getTile(actual)
          local door=false
          for _,dir in ipairs(fieldDirs) do
            local k=atKey+dir[1]
            if avoid[k] and labGround[k] and labGround[k]<0 then
              local entry=g_map.getTile(fieldPos(k))
              if entry and entry:isWalkable() then door=true end
            end
          end
          if tile and (door or tile:canShoot(3)) then
            log("talk_in_range",here)
            return true
          end
        end
        if waiting==0 then log("no_known_route",here) end
        waiting=waiting+1
        if waiting>(npc and 300 or 12) then error("no verified passage to "..label.." from "..coords(here)) end
        if waiting%5==0 and replans<=2 then avoid={} end
        return false
      end
      waiting=0
    end
    local edge=path[#path]
    if not edge then
      if npc and not visible then return false end
      log("arrived",here)
      check.routeDiagnostics={mode="field",replans=replans}
      return true
    end
    local via=fieldPos(edge.via)
    local tile=g_map.getTile(via)
    local cell=labGround[edge.via]
    -- Only the Rookgaard field assignments allow clearing an adjacent rat.
    if clearRats and tile and not tile:isWalkable() then
      for _,c in ipairs(tile:getCreatures()) do
        if c:isMonster() and c:getName():lower()=="rat" and fieldKey(c:getPosition())==edge.via then
          combatTicks=combatTicks+1
          assert(combatTicks<=360,"rat encounter budget exhausted at "..coords(here))
          assert(qaPlayer:getHealth()>=95,"unsafe to engage rat at "..coords(here))
          if not g_game.isAttacking() and combatTicks%5==1 then
            log("clear_rat",here,edge.via)
            g_game.setChaseMode(0)
            g_game.attack(c)
          end
          tries=0
          return false
        end
      end
    end
    if tries>=5 then
      -- Mateuz registers both members of each door family in doors.lua.
      -- If movement into a visible door is rejected, exercise that server
      -- action and confirm the sprite transition before retrying the route.
      if tile and labDoorToggle then
        local doorId
        for _,item in ipairs(tile:getItems()) do
          if labDoorToggle[item:getId()] then doorId=item:getId(); break end
        end
        if doorId then
          local state=doorPhases[edge.via]
          if not state then
            doorPhases[edge.via]={phase="first",expected=labDoorToggle[doorId],
              reopen=labDoorOpen[doorId] == true}
            emit("DOOR",{case=qaIndex,character=qaPlayer:getName(),position=coords(via),
              item=doorId,action="use_door_action",expected=labDoorToggle[doorId]})
            g_game.use(mapItem(via,doorId))
            tries=0
            return false
          elseif state.phase=="first" and doorId==state.expected and state.reopen then
            state.phase="second"
            state.expected=labDoorToggle[doorId]
            emit("DOOR",{case=qaIndex,character=qaPlayer:getName(),position=coords(via),
              item=doorId,action="reopen_door",expected=labDoorToggle[doorId]})
            g_game.use(mapItem(via,doorId))
            tries=0
            return false
          elseif state.phase=="first" and doorId==state.expected then
            state.phase="confirmed"
            emit("DOOR",{case=qaIndex,character=qaPlayer:getName(),position=coords(via),
              item=doorId,status="OPEN_ACTION_CONFIRMED"})
            tries=0
            return false
          elseif state.phase=="second" and doorId==state.expected then
            state.phase="confirmed"
            emit("DOOR",{case=qaIndex,character=qaPlayer:getName(),position=coords(via),
              item=doorId,status="OPEN_ACTION_CONFIRMED"})
            tries=0
            return false
          elseif state.phase=="first" or state.phase=="second" then
            tries=4
            return false
          end
        end
      end
      replans=replans+1
      log(tile and "no_progress" or "not_visible",here,edge.via)
      assert(replans<=18,"detour budget exhausted at "..coords(here))
      avoid[edge.via]=true
      path=nil
      tries=0
      return false
    end
    tries=tries+1
    if not tile then return false end
    if cell<0 and mapItem(via,-cell) then
      if not opened[edge.via] then
        opened[edge.via]=true
        log("open_door",here,edge.via)
        g_game.use(mapItem(via,-cell))
      end
      return false
    end
    if cell<=1 and not tile:isWalkable() then return false end
    if tries%2==1 then g_game.walk(edge.dir,false) end
    return false
  end,1600,false)
  check.target=target
end
