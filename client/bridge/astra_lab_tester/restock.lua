local function cash()
  return itemCount(3031)+100*itemCount(3035)+10000*itemCount(3043)
end

local function shoppingStop(name,location,reply,order,reserve)
  fieldTravel("walk to "..name,location,name)
  step("greet supplier "..name,function()
    npcName=name
    npcWords=""
    g_game.talk("hi")
  end,function() return npcWords:find(reply,1,true)~=nil end,35,false)
  local offers,events
  step("request supplies from "..name,function()
    events={onOpenNpcTrade=function(items)
      offers={}
      for _,row in pairs(items) do
        if row[4]>0 then offers[row[1]:getId()]={item=row[1],price=row[4]} end
      end
    end}
    connect(g_game,events)
    g_game.talkPrivate(11,npcName,"trade")
  end,function(attempt)
    if offers or attempt>=32 then
      disconnect(g_game,events)
      assert(offers,"shop unavailable: "..name)
      return true
    end
    return false
  end,35,false)
  local nextBuy=0
  for _,entry in ipairs(order) do
    local id,qty,ceiling=unpack(entry)
    local before,stock,cost,sent
    step("restock "..id.." at "..name,function()
      local offer=assert(offers[id],"missing offer "..id)
      assert(offer.price>0 and offer.price<=ceiling,"unexpected price "..id)
      before,stock,cost=cash(),itemCount(id),qty*offer.price
      assert(before-cost>=reserve,"quest funds reserved")
      assert(stock==0,"inventory changed before purchase")
    end,function(attempt)
      if not sent then
        if g_clock.millis()<nextBuy then return false end
        assert(cash()==before and itemCount(id)==stock,"inventory changed before payment")
        sent=true
        nextBuy=g_clock.millis()+750
        g_game.buyItem(offers[id].item,qty,false,false)
        return false
      end
      local ok=itemCount(id)==stock+qty and cash()==before-cost
      if ok or attempt>=32 then
        emit("RESTOCK",{case=qaIndex,character=qaPlayer:getName(),shop=name,item=id,
          before=stock,after=itemCount(id),cash_before=before,cash_after=cash(),
          cost=cost,status=ok and "CONFIRMED" or "UNVERIFIED"})
        assert(ok,"purchase unverified; do not repeat "..id)
      end
      return ok
    end,35,false)
  end
  step("leave "..name,function()
    g_game.closeNpcTrade()
    g_game.talkPrivate(11,npcName,"bye")
  end,function(n) return n>=2 end,6)
end

-- Insert only the trips required by the actual inventory, before the next dialogue.
local function restockCheckpoint(reserve,rook)
  local mark
  mark=step("check supplies before dialogue",function() end,function(attempt)
    if attempt<16 then return false end
    local bag=qaPlayer:getInventoryItem(3)
    local visible=false
    for _,c in pairs(g_game.getContainers()) do
      if bag and c:getContainerItem():getId()==bag:getId() then visible=true end
    end
    assert(visible,"cannot check stock without an open backpack")
    local need={}
    if rook then
      if itemCount(7876)+itemCount(266)==0 then need[#need+1]={7876,2,20} end
    else
      if itemCount(7643)+itemCount(266)==0 then need[#need+1]={7643,2,379} end
      if qaPlayer:getMaxMana()>0 and itemCount(268)==0 then need[#need+1]={268,3,56} end
    end
    local hungry=itemCount(3578)+itemCount(3577)+itemCount(3600)==0
    if #need==0 and not hungry then return true end
    local budget=hungry and (rook and 9 or 15) or 0
    for _,e in ipairs(need) do budget=budget+e[2]*e[3] end
    assert(cash()-reserve>=budget,"insufficient restock budget")
    if qaPlayer:hasCondition(PlayerStates.Swords) then return false end
    local origin=qaPlayer:getPosition()
    local resume={}
    while qaSteps[#qaSteps]~=mark do resume[#resume+1]=table.remove(qaSteps) end
    if rook then
      if hungry then shoppingStop("Norma",labNorma,"welcome",{{3600,3,3}},reserve) end
      if #need>0 then shoppingStop("Lily",labLily,"welcome",need,reserve) end
    else
      if #need>0 then shoppingStop("Xodet",labXodet,"please come in",need,reserve) end
      if hungry then shoppingStop("Frodo",labFrodo,"welcome to frodo",{{3577,3,5}},reserve) end
    end
    fieldTravel("return to quest after purchases",origin)
    for j=#resume,1,-1 do qaSteps[#qaSteps+1]=resume[j] end
    return true
  end,360,false)
end
