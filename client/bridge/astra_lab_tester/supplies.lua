-- Embedded in the pinned QA runtime. Each login gets its own cooldown and observations.
local function newSupplyTick(knight)
  local pending, readyAt, nextMeal = nil, 0, 0
  local missing = {}

  local function report(status, use, count, hp, mp)
    emit("SUPPLY", {case=qaIndex, character=qaPlayer:getName(), kind=use.kind,
      item=use.id, status=status, before=use.count, after=count,
      hp_before=use.hp, hp_after=hp, mana_before=use.mp, mana_after=mp,
      position=coords(qaPlayer:getPosition())})
  end

  -- Return true to defer the quest action without consuming a step attempt.
  return function(allowUse)
    local now=g_clock.millis()
    local hp,mp=qaPlayer:getHealth(),qaPlayer:getMana()
    local maxHp,maxMp=qaPlayer:getMaxHealth(),qaPlayer:getMaxMana()
    if pending then
      local use=pending
      local count=itemCount(use.id)
      local spent=count==use.count-1
      local improved=(use.kind=="hp" and hp>use.hp) or (use.kind=="mana" and mp>use.mp)
      if spent and (use.kind=="food" or improved) then
        report(improved and "RECOVERED" or "CONSUMED",use,count,hp,mp)
      elseif now-use.time<2200 then
        return true
      else
        report("UNVERIFIED",use,count,hp,mp)
        -- Damage may mask a heal. Never retry an ambiguous use in a loop.
        if not spent and use.kind~="food" then error("unconfirmed potion "..use.id) end
      end
      pending=nil
    end
    if not allowUse or maxHp<=0 then return false end

    local function use(kind,id)
      local count=itemCount(id)
      local request={kind=kind,id=id,count=count,hp=hp,mp=mp,time=now}
      if count==0 then
        if not missing[kind] then report("UNAVAILABLE",request,count,hp,mp) end
        missing[kind]=true
        return false
      end
      missing[kind]=nil
      pending=request
      readyAt=now+1650
      report("REQUESTED",request,count,hp,mp)
      if kind=="food" then
        nextMeal=now+144000
        g_game.useInventoryItem(id)
      else
        g_game.useInventoryItemWith(id,qaPlayer,0)
      end
      return true
    end

    -- Reserve tutorial loot for Carlos. Santiago enables his fish only during the lesson.
    local lesson=not knight and qaHealFood==3578 and qaHealItem==0
    if lesson and hp<qaHealBelow then
      return now>=readyAt and now>=nextMeal and use("food",3578)
    end
    local lowHp=hp<math.min(knight and 2650 or 130,maxHp)
    local lowMana=maxMp>0 and mp*100<maxMp*30
    if now<readyAt then return false end
    if lowHp then
      local id=knight and 7643 or 7876
      if itemCount(id)==0 and itemCount(266)>0 then id=266 end
      if use("hp",id) then return true end
      if knight and hp*2<maxHp then error("low HP without visible health potions") end
    elseif lowMana and use("mana",268) then
      return true
    end
    if not knight and not lesson and hp<maxHp and now>=nextMeal and itemCount(3600)>0 then
      return use("food",3600)
    end
    if knight and now>=nextMeal and (hp<maxHp or mp<maxMp) then
      if itemCount(3578)>0 then return use("food",3578) end
      if itemCount(3577)>0 then return use("food",3577) end
    end
    return false
  end
end
