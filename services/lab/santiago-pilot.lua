-- Opt-in first Santiago milestone using the original QA runtime.
qaJobs = {{
  name = labScoutName or (labFreshCampaign and "Rook Campaign Scout" or "Rook Tutorial Scout"),
  run = function()
    if not labFreshAfterChest and not labVerifyChest and not labResumeWeapon and not labResumeCellar and not labResumeHunt and not labRecoverDiary and not labRestartDiaryGreeting then step("verify fresh tutorial scout", function()
      assert(qaPlayer:getLevel()==1 and qaPlayer:getExperience()==0, "not a fresh scout")
      for slot=1,10 do
        local item = qaPlayer:getInventoryItem(slot)
        assert(not item or (slot == 3 and (item:getId() == 2854 or item:getId() == 1987)), "unexpected starter equipment")
      end
    end, function() return true end) end
    -- Every observation is requested once and belongs to the current run and step.
    local previous, lastRead
    local function observe(label, index, expected, claimedExpected, coatExpected)
      assert(#runId == 32 and runId:match("^%x+$"), "invalid QA run ID")
      local token = runId .. "_" .. index
      local prefix = "ASTRA_SANTIAGO_V1 " .. token .. " "
      local first
      step(label, function()
        first = nil
      end, function()
        if not first then
          local now = g_clock.millis()
          if lastRead and now - lastRead < 2800 then return false end
          first = #qaMessages + 1
          lastRead = now
          g_game.talk("!qajournal " .. token)
        end
        for i = first, #qaMessages do
          local line = qaMessages[i]
          if line:sub(1, #prefix) == prefix then
            local journal, claimed, coat = line:sub(#prefix + 1):match("^(%d+) ([01]) (%d+)$")
            local claimFlag = claimedExpected and "1" or "0"
            assert(journal and claimed == claimFlag and tonumber(coat) == (coatExpected or (claimedExpected and 1 or 0)), "unexpected chest or coat state")
            local observed = tonumber(journal)
            if observed ~= expected and (index == 2 or index == 4) then
              qaLog("QUEST_REJECTED " .. token .. " journal=" .. observed .. " previous=" .. tostring(previous))
            end
            assert(observed == expected, "expected journal " .. expected .. "; got " .. observed)
            qaLog("QUEST_CHECKPOINT " .. token .. " journal=" .. observed .. " previous=" .. tostring(previous))
            previous = observed
            return true
          end
        end
        return false
      end, 55, false)
    end
    local function sayOnce(label, word, expected)
      step(label, function()
        npcWords = ""
        if word == "hi" then g_game.talk(word) else g_game.talkPrivate(11, npcName, word) end
      end, function() return npcWords:find(expected, 1, true) ~= nil end, 34, false)
    end
    if labVerifyChest then
      observe("Confirmar cofre, abrigo y diario 3 al volver a entrar", 6, 3, true)
      return
    end
    if not labResumeOne and not labResumeWeapon and not labResumeCellar and not labResumeHunt and not labRecoverDiary and not labRestartDiaryGreeting and not labFreshCampaign then observe("Verificar diario inicial 0", 1, 0) end
    if labResumeHunt then
      observe("Confirmar diario 4 en la cueva", 1, 4, true)
      local function getContainer(id)
        for _, c in pairs(g_game.getContainers()) do
          if c:getContainerItem():getId() == id then return c end
        end
      end
      local bagId
      step("Verificar cueva, arma y mochila",function()
        assert(at(point(unpack(labHuntFrom))), "wrong saved cave position")
        local club=qaPlayer:getInventoryItem(6)
        assert(club and club:getId()==3270, "club not equipped")
        local bag=assert(qaPlayer:getInventoryItem(3), "starter backpack absent")
        bagId=bag:getId()
        assert(bagId==2854 or bagId==1987, "unexpected backpack")
        g_game.open(bag)
      end,function() return getContainer(bagId) ~= nil end,35,false)
      step("Abrir bolsa de Santiago para registrar patas",function()
        local count,bag=itemCount(2853)
        assert(count==1 and bag, "cannot find unique Santiago bag")
        g_game.open(bag)
      end,function() return getContainer(2853) ~= nil end,35,false)
      local nextAction, seen, searchIndex, countLogged = 0, {}, 1, -1
      local search = {point(32035,32288,9),point(32035,32289,9),point(32035,32290,9),point(32035,32291,9),point(32035,32292,9),point(32035,32293,9),point(32035,32294,9),point(32034,32292,9),point(32036,32295,9),point(32038,32295,9)}
      local function allowed(p)
        return p.z==9 and p.x>=32029 and p.x<=32042 and p.y>=32283 and p.y<=32298
      end
      local function distance(a,b) return math.max(math.abs(a.x-b.x),math.abs(a.y-b.y)) end
      local function walkTo(here,dest)
        local path=allowed(dest) and g_map.findPath(here,dest,20,0)
        if path and #path>0 and #path<=16 then qaPlayer:autoWalk(dest); return true end
        return false
      end
      local function approach(here,dest)
        local best, shortest
        for _,offset in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
          local p=point(dest.x+offset[1],dest.y+offset[2],dest.z)
          local tile=allowed(p) and g_map.getTile(p)
          if tile and tile:isWalkable() then
            local path=g_map.findPath(here,p,20,0)
            if path and #path>0 and #path<=12 and (not shortest or #path<shortest) then
              best,shortest=p,#path
            end
          end
        end
        return best,shortest
      end
      local lootAtLeast, pendingLoot = false, nil
      step("Conseguir al menos tres patas por combate y botin normal",function()
        assert(itemCount(7882)==labHuntExpectedLegs,"legs do not match the previous verified checkpoint")
        local here=qaPlayer:getPosition()
        table.sort(search,function(a,b)
          local ad,bd=distance(a,here),distance(b,here)
          if ad==bd then return coords(a)<coords(b) end
          return ad<bd
        end)
        g_game.cancelAttack()
        g_game.setChaseMode(0)
      end,function()
        local here=qaPlayer:getPosition()
        if not allowed(here) or qaPlayer:getHealth()<100 then
          g_game.cancelAttack()
          g_game.setChaseMode(0)
          error("hunt stopped outside the cave bounds or below safe health")
        end
        -- The count from the bag excludes items still in open corpses.
        local bag=assert(getContainer(2853), "Santiago bag closed")
        local n=0
        for _,i in ipairs(bag:getItems()) do
          if i:getId()==7882 then n=n+i:getCount() end
        end
        if n~=countLogged then qaLog("CAVE_LEGS_IN_BAG "..n); countLogged=n end
        if n>=3 then
          g_game.cancelAttack()
          g_game.setChaseMode(0)
          lootAtLeast=true
          return true
        end
        local now=g_clock.millis()
        if now<nextAction then return false end
        nextAction=now+850
        local corpse=getContainer(7763)
        if corpse then
          for _, item in ipairs(corpse:getItems()) do
            if item:getId()==7882 then
              if pendingLoot then
                if n>pendingLoot then pendingLoot=nil
                else return false end
              end
              pendingLoot=n
              g_game.move(item,bag:getSlotPosition(0),math.min(item:getCount(),3-n))
              return false
            end
          end
          pendingLoot=nil
          g_game.close(corpse)
          return false
        end
        local target, nearest, corpseApproach
        for x=here.x-5,here.x+5 do
          for y=here.y-5,here.y+5 do
            local pos=point(x,y,9)
            local d=distance(here,pos)
            local c=allowed(pos) and not seen[coords(pos)] and mapItem(pos,7763)
            if c and (not nearest or d<nearest) then
              local adjacent=d>1 and approach(here,pos)
              if d<=1 or adjacent then target,nearest,corpseApproach=c,d,adjacent end
            end
          end
        end
        if target then
          local pos=target:getPosition()
          if nearest<=1 then
            seen[coords(pos)]=true
            g_game.open(target)
          elseif not qaPlayer:isWalking() then walkTo(here,corpseApproach) end
          return false
        end
        local attacking=g_game.getAttackingCreature()
        if attacking and attacking:getHealthPercent()>0 then
          for _,c in ipairs(g_map.getSpectators(here,false)) do
            if c:getId()==attacking:getId() and allowed(c:getPosition()) then return false end
          end
          g_game.cancelAttack()
        end
        local monster, range, monsterApproach
        for _, c in ipairs(g_map.getSpectators(here,false)) do
          local pos=c:getPosition()
          local d=distance(here,pos)
          if allowed(pos) and c:isMonster() and c:getName():lower()=="cockroach"
              and c:getHealthPercent()>0 and (not range or d<range) then
            local adjacent=d>1 and approach(here,pos)
            if d<=1 or adjacent then monster,range,monsterApproach=c,d,adjacent end
          end
        end
        if monster then
          if range<=1 then
            qaLog("CAVE_ATTACK cockroach at "..coords(monster:getPosition()))
            g_game.attack(monster)
          elseif not qaPlayer:isWalking() then
            walkTo(here,monsterApproach)
          end
        elseif not qaPlayer:isWalking() then
          local goal=search[searchIndex]
          if goal and at(goal) then
            qaLog("CAVE_EXPLORE arrived "..coords(goal))
            searchIndex=searchIndex+1
          elseif goal and distance(here,goal)==1 and here.x==goal.x and goal.y==here.y+1 then
            local tile=g_map.getTile(goal)
            if tile and tile:isWalkable() and qaPlayer:canWalk(South,false) then
              g_game.walk(South,false)
            elseif not walkTo(here,goal) then
              qaLog("CAVE_EXPLORE blocked "..coords(goal))
              searchIndex=searchIndex+1
            end
          elseif goal and not walkTo(here,goal) then
            qaLog("CAVE_EXPLORE no path "..coords(goal))
            searchIndex=searchIndex+1
          end
        end
        return false
      end,480,false)
      observe("Confirmar que recoger patas deja diario 4 hasta la entrega", 2, 4, true)
      step("Confirmar patas en bolsa y registrar checkpoint",function()
        assert(lootAtLeast and countLogged>=3 and allowed(qaPlayer:getPosition()),"loot or position not confirmed")
      end,function() return true end,1,false)
      return
    end
    local mainChecks = {}
    local replans = 0
    local function buildWalk(edge, index)
      local source = point(unpack(edge[1]))
      local entry = point(unpack(edge[2]))
      local target = point(unpack(edge[3]))
      local check
      local blocked, issuedAt
      local dx, dy = entry.x-source.x, entry.y-source.y
      local direction = (dx == 1 and East) or (dx == -1 and West)
        or (dy == 1 and South) or North
      local kind = index and "lab walk " or "detour walk "
      check = step(kind .. coords(source) .. " -> " .. coords(target), function()
        assert(at(source) and not qaPlayer:isPreWalking(), "unexpected starting tile")
      end, function(attempt)
        if issuedAt and at(target) and not qaPlayer:isPreWalking() then return true end
        if not at(source) or qaPlayer:isPreWalking() then return false end
        if not issuedAt and not blocked then
          if qaPlayer:isWalking() or not qaPlayer:canWalk(direction, false) then return false end
          local tile = g_map.getTile(entry)
          if not tile or not tile:isWalkable() then blocked = "entry not walkable" end
          if not blocked then
            for _, creature in ipairs(tile:getCreatures()) do
              if creature ~= qaPlayer then blocked = "tile occupied; no combat"; break end
            end
          end
          if not blocked then
            issuedAt = attempt
            if not g_game.walk(direction, false) then blocked = "client did not dispatch walk" end
          end
        end
        if not blocked and (not issuedAt or attempt - issuedAt < 16) then return false end
        if qaPlayer:isWalking() or qaPlayer:isPreWalking() then return false end
        local alternative = index and labDetours[index]
        assert(alternative and replans < 3, blocked or "no confirmation and no bounded detour")
        local pos
        for i, candidate in ipairs(qaSteps) do if candidate == check then pos = i; break end end
        assert(pos, "missing primary step")
        for n = index + 1, alternative.rejoin do
          assert(qaSteps[pos + n - index] == mainChecks[n], "invalid plan rejoin")
        end
        for n = index + 1, alternative.rejoin do table.remove(qaSteps, pos + 1) end
        for i, alternateEdge in ipairs(alternative.route) do
          local nextCheck = buildWalk(alternateEdge)
          table.remove(qaSteps)
          table.insert(qaSteps, pos + i, nextCheck)
        end
        replans = replans + 1
        check.label = "REPLAN at " .. coords(source) .. " avoiding " .. coords(entry)
        qaLog(check.label .. " reason=" .. (blocked or "walk not confirmed"))
        return true
      end, 40, false)
      return check
    end
    if labResumeCellar then
      observe("Confirmar diario 4 y abrigo antes de entrar al sotano", 1, 4, true)
      step("Confirmar el arma del encargo al volver a entrar",function()
        local club = qaPlayer:getInventoryItem(6)
        assert(club and club:getId() == 3270, "club absent from the confirmed equipment slot")
        assert(at(point(32033,32273,6)), "wrong checkpoint")
      end,function() return true end,1,false)
    end
    if labFreshCampaign and labFreshAfterChest then
      for index,edge in ipairs(labRoute) do mainChecks[index]=buildWalk(edge,index) end
      walk(point(32031,32270,6))
      step("Confirmar checkpoint guardado y abrir bolsa del cofre", function()
        assert(at(point(32031,32270,6)),"wrong post-chest checkpoint")
        local count,bag=itemCount(2853)
        assert(count==1 and bag,"wrong reward bag count")
        g_game.open(bag)
      end,function() return itemCount(3562)==1 end, 35, false)
      for _,edge in ipairs(labAfterFirstChest) do buildWalk(edge) end
      local function equipFresh(id,slot,label)
        step(label,function()
          local count,item=itemCount(id)
          local equipped=qaPlayer:getInventoryItem(slot)
          if equipped and equipped:getId()==id then return end
          assert(count==1 and item and not equipped,"equipment not as expected")
          g_game.move(item,point(65535,slot,0),1)
        end,function()
          local item=qaPlayer:getInventoryItem(slot)
          return item and item:getId()==id
        end,35,false)
      end
      equipFresh(3562,4,"Equipar el unico abrigo del cofre")
      npcName="Santiago"
      local greetingState
      step("Santiago identifica el progreso guardado",function()
        npcWords=""
        g_game.talk("hi")
      end,function()
        if npcWords:find("found my chest",1,true) then greetingState="chest"; return true end
        if npcWords:find("could you help me",1,true) then greetingState="new"; return true end
        if npcWords:find("simply go to my house",1,true) then greetingState="house"; return true end
        return false
      end,34,false)
      if greetingState=="new" then
        sayOnce("Santiago inicia el encargo al reanudar", "yes", "go to my house")
        sayOnce("Santiago confirma el encargo al reanudar", "yes", "quest log")
        for _,edge in ipairs(labFirstChest) do buildWalk(edge) end
        step("Comprobar el cofre de Santiago al reanudar",function()
          qaMessages={}
          g_game.use(assert(mapItem(point(32032,32276,5),7757),"missing Santiago chest"))
        end,function() return hasMessage("you have found bag") or hasMessage("chest is empty") end,35,false)
        for _,edge in ipairs(labFirstReturn) do buildWalk(edge) end
        step("Santiago reconoce el cofre al volver",function()
          npcWords=""
          g_game.talk("hi")
        end,function() return npcWords:find("found my chest",1,true)~=nil end,34,false)
      elseif greetingState=="house" then
        for _,edge in ipairs(labFirstChest) do buildWalk(edge) end
        step("Comprobar el cofre pendiente de Santiago",function()
          qaMessages={}
          g_game.use(assert(mapItem(point(32032,32276,5),7757),"missing Santiago chest"))
        end,function() return hasMessage("you have found bag") or hasMessage("chest is empty") end,35,false)
        for _,edge in ipairs(labFirstReturn) do buildWalk(edge) end
        step("Santiago reconoce el cofre al volver",function()
          npcWords=""
          g_game.talk("hi")
        end,function() return npcWords:find("found my chest",1,true)~=nil end,34,false)
      else
        qaLog("SANTIAGO_PROGRESS chest greeting already available")
      end
      sayOnce("Santiago confirma el abrigo equipado", "yes", "suits you perfectly")
      sayOnce("Santiago entrega el arma", "action", "sturdy weapon")
      equipFresh(3270,6,"Verificar arma de Santiago equipada")
      local done
      step("Mantener Astra visible junto a Santiago",function() done=g_clock.millis() end,
        function() return g_clock.millis()-done>=25000 end, 400, false)
      return
    end
    if labFreshCampaign then
      step("Confirmar inicio limpio en la playa", function()
      local start=labFreshSantiagoStart and point(32030,32274,6) or (labFreshAtCheckpoint and point(32032,32273,6) or point(31976,32277,7))
        assert(at(start) and itemCount(3562)==0,"wrong clean start")
      end,function() return true end, 1, false)
      if labFreshSantiagoStart then
        for index,edge in ipairs(labRoute) do mainChecks[index]=buildWalk(edge,index) end
      else
        for _,edge in ipairs(labBeach) do buildWalk(edge) end
      end
      npcName="Santiago"
      sayOnce("Santiago ofrece el encargo", "hi", "could you")
      sayOnce("Santiago explica el encargo", "yes", "go to my house")
      sayOnce("Santiago confirma el encargo", "yes", "quest log")
      for _,edge in ipairs(labFirstChest) do buildWalk(edge) end
      step("Reclamar una sola vez el primer cofre", function()
        assert(at(point(32032,32277,5)) and itemCount(3562)==0 and itemCount(2853)==0,"wrong clean chest state")
        qaMessages={}
        g_game.use(assert(mapItem(point(32032,32276,5),7757),"missing tutorial chest"))
      end,function() return hasMessage("you have found") and itemCount(2853)==1 end, 35, false)
      step("Confirmar exactamente un abrigo dentro de la bolsa", function()
        local count,bag=itemCount(2853)
        assert(count==1 and bag,"wrong reward bag count")
        g_game.open(bag)
      end,function() return itemCount(3562)==1 end, 35, false)
      for _,edge in ipairs(labFirstReturn) do buildWalk(edge) end
      sayOnce("Santiago reconoce la recompensa", "hi", "found my chest")
      local done
      step("Mantener visible el resultado",function() done=g_clock.millis() end,
        function() return g_clock.millis()-done>=25000 end, 400, false)
      return
    end
    if labRecoverDiary then
      observe("Confirmar diario 0 antes de volver con Santiago", 1, 0, false, 1)
      for _,edge in ipairs(labRecoveryRoute) do
        if edge.ladder then
          local source, destination=point(unpack(edge[1])),point(unpack(edge[3]))
          step("Subir por escalera "..coords(source).." -> "..coords(destination),function()
            assert(at(source) and qaPlayer:getHealth()>=100,"not ready to use ladder")
            g_game.use(assert(mapItem(source,1948),"verified ladder not present"))
          end,function() return at(destination) and not qaPlayer:isPreWalking() end,35,false)
        else
          buildWalk(edge)
        end
      end
    end
    for index, edge in ipairs(labRoute) do mainChecks[index] = buildWalk(edge, index) end
    if labResumeCellar then
      step("Confirmar llegada a la cueva de cucarachas",function()
        assert(at(point(32035,32285,9)),"not at the bottom of the trapdoor")
      end,function() return true end,1,false)
      observe("Confirmar que entrar no cambia el diario del encargo", 2, 4, true)
      return
    end
    step("verify Santiago en el piso 6", function()
      npcName = "Santiago"
    end, function()
      local here = qaPlayer:getPosition()
      for _, creature in ipairs(g_map.getSpectators(here, false)) do
        local p = creature:getPosition()
        if creature:isNpc() and creature:getName() == npcName and p.z == here.z
            and math.max(math.abs(p.x-here.x), math.abs(p.y-here.y)) <= 3 then
          return true
        end
      end
      return false
    end, 12, false)
    if labRecoverDiary then
      observe("Confirmar llegada a Santiago sin alterar el diario", 2, 0, false, 1)
      return
    end
    if labRestartDiaryGreeting then
      step("Verificar punto junto a Santiago", function()
        assert(at(point(32033,32273,6)), "wrong Santiago checkpoint")
      end, function() return true end, 1, false)
      if labObserveScout then
        local function watch(label, ms)
          local began
          step(label, function() began=g_clock.millis() end, function()
            return g_clock.millis()-began >= ms
          end, 1200, false)
        end
        observe("Verificar encargo aceptado sin tocar el cofre", 1, 2, false, 1)
        watch("Ventana para observar al scout antes de que camine", 18000)
        if labScoutZirella then
          for _,edge in ipairs(labZirellaOut) do buildWalk(edge) end
          step("Encontrar a Zirella en su spawn del piso 7", function()
            assert(at(point(32058,32270,7)), "wrong Zirella checkpoint")
          end, function()
            for _,creature in ipairs(g_map.getSpectators(qaPlayer:getPosition(),false)) do
              if creature:isNpc() and creature:getName()=="Zirella" and at(point(32058,32270,7)) then
                local pos=creature:getPosition()
                if pos.z==7 and math.max(math.abs(pos.x-32059),math.abs(pos.y-32270))<=2 then return true end
              end
            end
            return false
          end,35,false)
          watch("Scout visible junto a Zirella", 35000)
          for _,edge in ipairs(labZirellaBack) do buildWalk(edge) end
          step("Verificar que el scout regreso al punto de Santiago", function()
            assert(at(point(32033,32273,6)), "wrong return checkpoint")
          end, function() return true end, 1, false)
          observe("Confirmar diario y cofre sin cambios al regresar", 2, 2, false, 1)
          watch("Scout visible al concluir la prueba", 25000)
          return
        end
        local tiles={{32033,32273,6},{32034,32273,6},{32034,32274,6},
          {32034,32275,6},{32034,32276,6},{32034,32277,6},{32032,32277,5}}
        for i=1,#tiles-1 do
          local enter=i==#tiles-1 and {32033,32277,6} or tiles[i+1]
          buildWalk({tiles[i],enter,tiles[i+1]})
          watch("Pausa breve para ver el recorrido", 1000)
        end
        observe("Confirmar llegada al cofre sin abrirlo ni cambiar el diario", 2, 2, false, 1)
        watch("Scout visible junto al cofre", 60000)
        for i=#tiles,2,-1 do
          local enter=i==#tiles and {32033,32277,5} or tiles[i-1]
          buildWalk({tiles[i],enter,tiles[i-1]})
          watch("Pausa breve para ver el regreso", 1000)
        end
        observe("Confirmar regreso a Santiago sin alterar el encargo", 3, 2, false, 1)
        watch("Scout visible al finalizar el recorrido", 60000)
        return
      end
      if labAcceptRecoveredCommission then
        observe("Confirmar diario 1 al reconectar y abrigo conservado", 1, 1, false, 1)
        sayOnce("Santiago reconoce al scout al reconectar", "hi", "you again")
        sayOnce("Santiago indica donde ir", "yes", "go to my house")
        observe("Confirmar que las instrucciones mantienen el diario en 1", 2, 1, false, 1)
        sayOnce("Santiago confirma el encargo", "yes", "quest log")
        observe("Confirmar diario 1 -> 2 al aceptar", 3, 2, false, 1)
        return
      end
      observe("Verificar diario 0 y abrigo antes de saludar", 1, 0, false, 1)
      sayOnce("Santiago responde al saludo", "hi", "could you")
      observe("Confirmar diario 0 -> 1 al saludar", 2, 1, false, 1)
      return
    end
    if labResumeWeapon then
      observe("Confirmar diario 3, cofre y abrigo antes de continuar", 1, 3, true)
      local function equipped(slot,id)
        local item = qaPlayer:getInventoryItem(slot)
        return item and item:getId() == id
      end
      local function equipOnce(label,id,slot)
        step(label, function()
          if equipped(slot,id) then return end
          assert(not qaPlayer:getInventoryItem(slot), "equipment slot is occupied")
          local count, item = itemCount(id)
          assert(count == 1 and item, "expected exactly one item " .. id)
          g_game.move(item,point(65535,slot,0),1)
        end, function() return equipped(slot,id) end, 35, false)
      end
      local function openBag(label, getBag, id)
        step(label, function()
          local bag = assert(getBag(), "bag missing")
          assert(bag:getId() == id, "unexpected bag")
          g_game.open(bag)
        end, function()
          for _, container in pairs(g_game.getContainers()) do
            if container:getContainerItem():getId() == id then return true end
          end
          return false
        end, 35, false)
      end
      local backpackId
      step("Identificar mochila del personaje", function()
        local bag = assert(qaPlayer:getInventoryItem(3), "starter backpack absent")
        backpackId = bag:getId()
        assert(backpackId == 2854 or backpackId == 1987, "unexpected starter backpack")
      end, function() return true end, 1, false)
      local function openStarter()
        local bag = assert(qaPlayer:getInventoryItem(3))
        g_game.open(bag)
      end
      step("Abrir mochila para ver el abrigo", openStarter, function()
        for _, c in pairs(g_game.getContainers()) do
          if c:getContainerItem():getId() == backpackId then return true end
        end
        return false
      end, 35, false)
      openBag("Abrir la bolsa de Santiago", function()
        local count, bag = itemCount(2853)
        assert(count == 1, "expected exactly one Santiago bag")
        return bag
      end, 2853)
      equipOnce("Confirmar el abrigo equipado en armadura",3562,4)
      sayOnce("Reanudar el dialogo de Santiago","hi","found my chest")
      sayOnce("Santiago verifica el abrigo equipado","yes","suits you perfectly")
      observe("Confirmar que mostrar el abrigo mantiene el diario en 3", 2, 3, true)
      step("Verificar que aun no lleva el arma del encargo",function()
        assert(itemCount(3270) == 0, "club already present before reward")
      end,function() return true end,1,false)
      sayOnce("Aceptar el arma de Santiago","action","sturdy weapon")
      observe("Confirmar que el diario paso de 3 a 4", 3, 4, true)
      equipOnce("Confirmar el arma 3270 equipada en la mano",3270,6)
      return
    end
    if labResumeOne then
      observe("Confirmar diario 1 al volver a entrar", 2, 1)
      sayOnce("Santiago reconoce al jugador", "hi", "you again")
    else
      sayOnce("Santiago greets", "hi", "could you")
      observe("Verificar segmento 1: diario 0 -> 1 antes del encargo", 2, 1)
    end
    sayOnce("Santiago gives coat instructions", "yes", "go to my house")
    observe("Verificar que las instrucciones aun no cierran el encargo", 3, 1)
    sayOnce("Santiago confirms instructions", "yes", "quest log")
    observe("Verificar segmento 2: diario 1 -> 2 antes del cofre", 4, 2)
    if labCheckChest then
      local toChest = {
        {{32033,32273,6},{32034,32273,6},{32034,32273,6}},
        {{32034,32273,6},{32034,32274,6},{32034,32274,6}},
        {{32034,32274,6},{32034,32275,6},{32034,32275,6}},
        {{32034,32275,6},{32034,32276,6},{32034,32276,6}},
        {{32034,32276,6},{32034,32277,6},{32034,32277,6}},
        {{32034,32277,6},{32033,32277,6},{32032,32277,5}},
      }
      local back = {
        {{32032,32277,5},{32033,32277,5},{32034,32277,6}},
        {{32034,32277,6},{32034,32276,6},{32034,32276,6}},
        {{32034,32276,6},{32034,32275,6},{32034,32275,6}},
        {{32034,32275,6},{32034,32274,6},{32034,32274,6}},
        {{32034,32274,6},{32033,32274,6},{32033,32274,6}},
        {{32033,32274,6},{32033,32273,6},{32033,32273,6}},
      }
      for _, edge in ipairs(toChest) do buildWalk(edge) end
      step("Usar una sola vez el cofre de Santiago en piso 5", function()
        assert(at(point(32032,32277,5)), "not adjacent to Santiago chest")
        local tile = g_map.getTile(point(32032,32276,5))
        assert(tile, "chest tile not available")
        local target
        for _, item in ipairs(tile:getItems()) do
          if item:getId() == 7757 then
            assert(not target, "ambiguous chest tile")
            target = item
          end
        end
        assert(target, "expected Santiago chest not observed")
        g_game.use(target)
      end, function() return true end, 1, false)
      observe("Verificar segmento 3: reclamo registrado, un abrigo, diario aun en 2", 5, 2, true)
      for _, edge in ipairs(back) do buildWalk(edge) end
      sayOnce("Santiago reconoce el cofre al regresar", "hi", "found my chest")
      observe("Verificar segmento 4: Santiago reconoce el regreso y diario 2 -> 3", 6, 3, true)
    end
  end
}}

