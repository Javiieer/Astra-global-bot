-- Bounded food regeneration experiment in the pinned 8.60 lab, no combat.
qaJobs={{name="Rook Campaign Scout",run=function()
  local route={}
  for y=32220,32215,-1 do route[#route+1]=point(32097,y,7) end
  local i,phase,nextAction=1,"out",0
  local before,xp,food,quantity,baseline,previous,deadline,reason
  local function threat()
    local here=qaPlayer:getPosition()
    for _,c in ipairs(g_map.getSpectators(here,false)) do
      local p=c:getPosition()
      if c:isMonster() and p.z==here.z and
         math.max(math.abs(p.x-here.x),math.abs(p.y-here.y))<=5 then return true end
    end
    return false
  end
  step("Confirmar checkpoint del scout y margen para recuperacion",function()
    assert(at(route[1]) and qaPlayer:getHealth()>=100,"wrong recovery checkpoint")
    assert(qaPlayer:getLevel()==2 and qaPlayer:getExperience()>=150,"wrong scout progress")
    assert(qaPlayer:hasCondition(PlayerStates.Pz),"temple protection not confirmed")
    before,xp=qaPlayer:getHealth(),qaPlayer:getExperience()
    qaLog("REGEN_HP_START "..before)
  end,function() return true end,1,false)
  openBag()
  step("Comprobar comida del scout",function()
    if before>=120 then return end
    for _,id in ipairs({3578,3582,3600,3585}) do
      local count,item=itemCount(id)
      if count>0 and item then food,quantity=id,count; break end
    end
    if food then qaLog("REGEN_FOOD_FOUND "..food.." x"..quantity)
    else qaLog("REGEN_FOOD_FOUND none; test existing nourishment only") end
  end,function() return true end,1,false)
  step("Medir regeneracion real y regresar al templo",function()
    if before>=120 then phase="return"; reason="already_healthy" end
  end,function()
    local now,hp=g_clock.millis(),qaPlayer:getHealth()
    if now<nextAction then return false end
    assert(qaPlayer:getExperience()==xp,"unexpected XP change during recovery")
    local index
    for k,p in ipairs(route) do if at(p) then index=k; break end end
    assert(index,"unexpected position during recovery")
    i=index
    if phase~="return" and (hp<before or threat()) then
      phase,reason="return","danger"
    end
    if phase=="out" and i==#route then
      if qaPlayer:hasCondition(PlayerStates.Pz) then phase,reason="return","unexpected_protection"
      else
        baseline,previous=hp,hp
        deadline=now+(food and 145000 or 25000)
        if food then
          local _,item=itemCount(food)
          assert(item,"food no longer visible")
          g_game.use(item)
        end
        phase,nextAction="observe",now+750
        return false
      end
    end
    if phase=="observe" then
      if qaPlayer:hasCondition(PlayerStates.Pz) then phase,reason="return","unexpected_protection"
      else
        local count=food and itemCount(food) or 0
        if hp<previous then phase,reason="return","health_loss"
        elseif (not food or count<quantity) and hp>previous then
          qaLog("REGEN_HP_TICK "..previous.." -> "..hp)
          previous=hp
        end
        if phase=="observe" and hp>=120 and hp>baseline and (not food or count==quantity-1) then
          phase,reason="return","verified"
        elseif phase=="observe" and now>=deadline then phase,reason="return","target_not_reached" end
      end
    end
    if phase=="return" and i==1 then
      qaLog("REGEN_RETURN "..reason.." HP "..hp.." position="..coords(route[1]))
      assert(reason=="verified" or reason=="already_healthy","recovery incomplete: "..reason)
      return true
    end
    if phase=="out" or phase=="return" then
      local dest=route[i+(phase=="out" and 1 or -1)]
      local tile=g_map.getTile(dest)
      if tile and tile:isWalkable() then qaPlayer:autoWalk(dest) end
      nextAction=now+500
    end
    return false
  end,800,false)
end}}
