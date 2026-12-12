local function merchant(i,task,coins)
  qaJobs[i]={name=labBatch.." "..i,task=task,run=function()
    local opened,offer,price,charged=false,nil,nil,false
    local events={onOpenNpcTrade=function(items)
      opened=true
      for _,item in pairs(items) do
        if item[1]:getId()==8225 then charged=true; qaLog("BERT_CHARGED_OFFER") end
        if item[1]:getId()==8453 then
          offer,price=item[1],item[4]
          qaLog("BERT_PRICE "..tostring(price))
        end
      end
    end}
    openBag()
    step("verify funds",function()
      assert(itemCount(3043)==coins and itemCount(8453)==0,"wrong fixture")
    end,function() return true end,1)
    restockCheckpoint(coins*10000)
    greet("Black Bert","hi there")
    step("observe shop",function() connect(g_game,events) end,function() return true end,1)
    if i==1 then
      tell("trade refused","trade","finish your work for dorian")
      step("money unchanged",function() end,function(attempt)
        assert(not opened and itemCount(3043)==coins and itemCount(8453)==0,"unexpected trade")
        return attempt>=5
      end,10)
    else
      step("offer 50000",function()
        g_game.talkPrivate(11,npcName,"trade")
      end,function()
        if not opened then return false end
        assert(not charged and offer and price==50000,"missing or incorrect blood crystal offer")
        return true
      end,34)
      step("buy 8453",function()
        npcWords=""
        g_game.buyItem(offer,1,false,false)
      end,function()
        return itemCount(3043)==coins-5 and itemCount(8453)==1 and npcWords:find("50000",1,true)
      end,34,false)
    end
    step("wait for safe logout",function()
      disconnect(g_game,events)
      if opened then g_game.closeNpcTrade() end
    end,function() return not qaPlayer:hasCondition(PlayerStates.Swords) end,300)
  end}
end
merchant(1,"locked",5)
merchant(2,"exact",5)
merchant(3,"change",6)
