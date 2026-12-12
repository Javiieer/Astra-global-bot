-- Field QA: record a real trade window and a dialogue, no purchases or combat.
qaJobs={{name="Rook Campaign Scout",run=function()
  local temple=point(32097,32220,7)
  local before,xp,npc,speech,offers,money,tradeOpen,untilAt
  local events={
    onTalk=function(name,_,_,msg)
      if name==npc then speech=msg:lower(); qaLog("MARKET_SAY "..npc.." "..msg) end
    end,
    onOpenNpcTrade=function(items)
      if npc=="Obi" then
        tradeOpen=true
        for _,item in pairs(items) do
          if item[4]>0 then offers[item[1]:getId()]=item[4] end
        end
      end
    end,
    onPlayerGoods=function(value) if tradeOpen then money=tonumber(value) end end
  }
  local missing={}
  local function waitBrief(action,works,label)
    step(label,function() untilAt=g_clock.millis()+5000; action() end,function()
      if works() then return true end
      if g_clock.millis()>=untilAt then missing[#missing+1]=label; return true end
      return false
    end,26,false)
  end
  local function march(label,route)
    local i,tries=1,0
    step(label,function() end,function()
      local dest=route[i]
      if not dest then return true end
      assert(qaPlayer:getHealth()>=125 and qaPlayer:getExperience()==xp,"surface hazard")
      local goal=point(unpack(dest))
      if at(goal) then i,tries=i+1,0; return false end
      local p=qaPlayer:getPosition()
      assert(p.z==7 and goal.z==7 and math.abs(goal.x-p.x)+math.abs(goal.y-p.y)==1,"not the next surface tile")
      tries=tries+1
      assert(tries<25,"surface tile blocked: "..coords(goal))
      local tile=g_map.getTile(goal)
      if tries%2==1 and tile and tile:isWalkable() and not qaPlayer:isWalking() then
        local dx,dy=goal.x-p.x,goal.y-p.y
        g_game.walk(dy<0 and 0 or (dx>0 and 1 or (dy>0 and 2 or 3)),false)
      end
      return false
    end,#route*26,false)
  end
  if marketSupplyReturn then
    step("Confirmar posicion del scout tras cosechar",function()
      assert(at(point(32099,32186,7)),"unexpected checkpoint; no movement")
      before,xp=qaPlayer:getHealth(),qaPlayer:getExperience()
      assert(before>=140 and xp==175,"unexpected condition; no movement")
    end,function() return true end,1,false)
    openBag()
    step("Confirmar que los frutos persistieron al volver a entrar",function()
      assert(itemCount(3588)>=3,"missing gathered berries")
    end,function() return true end,1,false)
    if marketRecheckBottleneck then
      step("Comprobar si la casilla bloqueada ya se libero",function() end,function()
        local tile=g_map.getTile(point(32098,32186,7))
        if not tile or not tile:isWalkable() then return false end
        qaLog("SUPPLY_BOTTLENECK_CLEAR 32098,32186,7")
        return true
      end,70,false)
    end
    march("Volver al templo por superficie",marketRoutes.marketBack)
    step("Confirmar los suministros en el templo",function()
      assert(at(temple) and qaPlayer:hasCondition(PlayerStates.Pz) and qaPlayer:getExperience()==xp,"return not proven")
      qaLog("SUPPLY_DETOUR_RETURN HP "..qaPlayer:getHealth().." XP "..xp.." BERRIES "..itemCount(3588))
    end,function() return true end,1,false)
    return
  end
  step("Salir del templo recuperado",function()
    assert(at(temple) and qaPlayer:hasCondition(PlayerStates.Pz),"not at the protected temple")
    before,xp=qaPlayer:getHealth(),qaPlayer:getExperience()
    assert(before>=140 and xp>=175,"need the recovered scout")
    connect(g_game,events)
    qaLog("MARKET_START HP "..before.." XP "..xp)
  end,function() return true end,1,false)
  if marketBerryBush then
    local bush=point(unpack(marketBerryBush))
    local original,bag
    openBag()
    march("Llegar al arbusto en superficie",marketRoutes.berryPatch)
    waitBrief(function()
      original=itemCount(3588)
      local backpack=qaPlayer:getInventoryItem(3)
      for _,c in pairs(g_game.getContainers()) do
        if backpack and c:getContainerItem():getId()==backpack:getId() then bag=c; break end
      end
      if bag and bag:getItemsCount()<bag:getCapacity() and not mapItem(bush,3588) then
        local plant=mapItem(bush,3699)
        if plant then
          qaLog("SUPPLY_USE_BUSH "..coords(bush))
          g_game.use(plant)
        end
      end
    end,function()
      return bag and mapItem(bush,3700) and mapItem(bush,3588)
    end,"Confirmar cosecha normal de arandanos")
    waitBrief(function()
      local item=mapItem(bush,3588)
      if #missing==0 and bag and item and item:getCount()==3 then
        g_game.move(item,bag:getSlotPosition(bag:getItemsCount()),3)
      end
    end,function()
      local count=itemCount(3588)
      if count~=original+3 then return false end
      qaLog("SUPPLY_BLUEBERRIES "..original.." -> "..count)
      return true
    end,"Confirmar tres frutos en la mochila")
    march("Volver al templo con los suministros",marketRoutes.marketBack)
    step("Verificar suministros y regreso sin combate",function()
      disconnect(g_game,events)
      assert(at(temple) and qaPlayer:hasCondition(PlayerStates.Pz) and qaPlayer:getExperience()==xp,"supply round trip not verified")
      qaLog("SUPPLY_RETURN HP "..qaPlayer:getHealth().." XP "..xp)
      assert(#missing==0,"returned safely; missing: "..table.concat(missing,", "))
    end,function() return true end,1,false)
    return
  end
  if marketAcademyOnly then
    march("Ir a la academia por superficie",marketRoutes.academy)
    waitBrief(function()
      npc,speech="Seymour",nil
      local here=qaPlayer:getPosition()
      for _,c in ipairs(g_map.getSpectators(here,false)) do
        if c:isNpc() and c:getName()==npc then qaLog("ACADEMY_SEEN "..coords(c:getPosition())) end
      end
      g_game.talk("hi")
    end,function()
      return speech~=nil
    end,"Confirmar saludo de Seymour")
    waitBrief(function() speech=nil; g_game.talkPrivate(11,"Seymour","student") end,function()
      return speech and speech:find("ready to learn",1,true)
    end,"Aceptar la invitacion de estudiante")
    waitBrief(function() speech=nil; g_game.talkPrivate(11,"Seymour","mission") end,function()
      if not speech then return false end
      local actual=speech:find("dead rat",1,true) and speech:find("two shiny coins",1,true)
      if actual then qaLog("ACADEMY_OFFER RAT_CORPSES_2_GP") end
      return not not actual
    end,"Confirmar objetivo ofrecido al scout nivel 2")
    step("Despedirse de Seymour",function() g_game.talkPrivate(11,"Seymour","bye") end,function() return true end,2,false)
    march("Regresar desde la academia al templo",marketRoutes.marketBack)
    step("Registrar encargo descubierto, no completado",function()
      disconnect(g_game,events)
      assert(at(temple) and qaPlayer:hasCondition(PlayerStates.Pz) and qaPlayer:getExperience()==xp,"academy round trip not verified")
      qaLog("ACADEMY_RETURN HP "..qaPlayer:getHealth().." XP "..xp)
      assert(#missing==0,"returned safely; missing: "..table.concat(missing,", "))
    end,function() return true end,1,false)
    return
  end
  march("Recorrer superficie hasta Obi",marketRoutes.marketObi)
  waitBrief(function() npc,speech="Obi",nil; g_game.talk("hi") end,function()
    return speech and speech:find("please come in",1,true)
  end,"Confirmar saludo de Obi")
  waitBrief(function() tradeOpen,offers,money=false,{},nil; g_game.talkPrivate(11,"Obi","trade") end,function()
    if not tradeOpen or money==nil or not offers[3267] or not offers[3294] then return false end
    qaLog("MARKET_OBI GOLD "..money.." DAGGER "..offers[3267].." SHORT_SWORD "..offers[3294])
    return true
  end,"Leer precios y oro de la ventana real")
  step("Cerrar comercio sin comprar",function()
    if tradeOpen then g_game.closeNpcTrade() end
    g_game.talkPrivate(11,"Obi","bye")
  end,function() return true end,3,false)
  march("Recorrer superficie de Obi a Tom",marketRoutes.marketTom)
  waitBrief(function() npc,speech="Tom",nil; g_game.talk("hi") end,function()
    return speech~=nil
  end,"Confirmar saludo de Tom")
  waitBrief(function() speech=nil; g_game.talkPrivate(11,"Tom","corpse") end,function()
    return speech and speech:find("fresh",1,true) and speech:find("rabbits",1,true)
  end,"Descubrir que Tom compra cuerpos frescos")
  step("Despedirse de Tom",function() g_game.talkPrivate(11,"Tom","bye") end,function() return true end,2,false)
  march("Volver al templo sin bajar de piso",marketRoutes.marketBack)
  step("Verificar la vuelta y el resultado comercial",function()
    disconnect(g_game,events)
    assert(at(temple) and qaPlayer:hasCondition(PlayerStates.Pz) and qaPlayer:getExperience()==xp,"round trip not verified")
    qaLog("MARKET_RETURN HP "..qaPlayer:getHealth().." XP "..xp)
    assert(#missing==0,"returned safely; missing: "..table.concat(missing,", "))
  end,function() return true end,1,false)
end}}
