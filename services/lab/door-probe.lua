qaJobs={{name=labBatch.." 1",task="door-probe",run=function()
  openBag()
  step("verify door probe start",function()
    assert(at(labQuest.start),"wrong door probe position")
    assert(itemCount(7643)==0 and itemCount(268)==0 and itemCount(3578)==0,
      "fixture supplies should be empty")
  end,function() return true end,1)
  restockCheckpoint(0,false)
  step("verify door passage and supplies",function()
  end,function()
    return at(labQuest.start) and itemCount(7643)==2 and itemCount(268)==3
      and itemCount(3577)==3 and cash()==9059
  end,120)
  step("wait for safe logout",function() end,function()
    return not qaPlayer:hasCondition(PlayerStates.Swords)
  end,300)
end}}
