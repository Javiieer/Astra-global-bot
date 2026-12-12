local function crystalCase(i,kind,first,last)
  qaJobs[i]={name=labBatch.." "..i,task=kind,run=function()
    local function check(label,id)
      step(label,function() end,function()
        return itemCount(8453)==(id==8453 and 1 or 0)
           and itemCount(8225)==(id==8225 and 1 or 0)
      end,12)
    end
    openBag()
    check("before "..first,first)
    if i<=3 then
      greet("A Wandering Soul","mourning")
      if kind=="charge" then
        tell("charge","blood crystal","less intense")
        check("transformed",8225)
        tell("repeat","blood crystal","already charged")
      else
        tell(kind,"blood crystal","don't know anything")
      end
    else
      greet("Julius","be greeted")
      if kind=="present" then
        tell("present","mission","did you find one")
        tell("show","yes","how it shimmers")
        tell("accept","yes","hurry back")
      else
        tell("return","mission","charged crystal")
        if kind=="reject" then
          tell("reject","yes","charged blood crystal first")
        else
          tell("show","yes","very good")
          tell("news","yes","good news first")
          -- A wandering Julius can explicitly end focus. Reconfirm the
          -- phase before retrying. Never repeat an ambiguous timeout.
          local retry, sent = false, 0
          local words={"hi","mission","yes","yes","yes"}
          local replies={"be greeted","charged crystal","very good","good news first","impressing me"}
          local function send(n)
            npcWords=""
            sent=n
            if n==1 then g_game.talk("hi") else g_game.talkPrivate(11,npcName,words[n]) end
          end
          step("accept",function() send(5) end,function()
            if npcWords:find(replies[sent],1,true) then
              if sent==5 then return true end
              send(sent+1)
            elseif npcWords:find("good bye",1,true) then
              assert(not retry,"Julius closed dialogue twice")
              retry=true
              qaLog("Julius closed focus, recheck Mission05 once")
              send(1)
            end
            return false
          end,95)
        end
      end
    end
    check("after "..last,last)
    step("wait for safe logout",function() g_game.setChaseMode(0) end,function(attempt)
      local pos=qaPlayer:getPosition()
      for _,c in ipairs(g_map.getSpectators(pos,false)) do
        local at=c:getPosition()
        if c:isMonster() and c:getName():lower()=="haunted treeling" and at.z==pos.z
          and math.max(math.abs(at.x-pos.x),math.abs(at.y-pos.y))<=1 then
          if not g_game.isAttacking() and attempt%4==0 then g_game.attack(c) end
          return false
        end
      end
      return not qaPlayer:hasCondition(PlayerStates.Swords) and not g_game.isAttacking()
    end,620)
  end}
end
crystalCase(1,"early",8453,8453)
crystalCase(2,"missing",0,0)
crystalCase(3,"charge",8453,8225)
crystalCase(4,"present",8453,8453)
crystalCase(5,"reject",8453,8453)
crystalCase(6,"charged",8225,8225)
