-- Normal NPC dialogue only; this probe never leaves the temple.
qaJobs={{name="Rook Campaign Scout",run=function()
  local temple=point(32097,32220,7)
  local initial,afterGreet,xp,maximum
  step("Confirmar al scout en la zona protegida del templo",function()
    assert(at(temple) and qaPlayer:hasCondition(PlayerStates.Pz),"wrong temple checkpoint")
    initial,xp,maximum=qaPlayer:getHealth(),qaPlayer:getExperience(),qaPlayer:getMaxHealth()
    assert(qaPlayer:getLevel()==2 and xp==175 and initial>0,"wrong scout state")
    qaLog("CIPFRIED_BASE HP "..initial.." max "..maximum)
  end,function()
    for _,c in ipairs(g_map.getSpectators(temple,false)) do
      local p=c:getPosition()
      if c:isNpc() and c:getName()=="Cipfried" and p.z==temple.z and
         math.max(math.abs(p.x-temple.x),math.abs(p.y-temple.y))<=3 then return true end
    end
    return false
  end,45,false)
  step("Saludar a Cipfried y medir el efecto",function()
    g_game.talk("hi")
  end,function()
    if qaPlayer:getHealth()<=initial then return false end
    afterGreet=qaPlayer:getHealth()
    qaLog("CIPFRIED_GREET HP "..initial.." -> "..afterGreet)
    return true
  end,45,false)
  step("Pedir heal a Cipfried y verificar vida, XP y posicion",function()
    assert(at(temple),"temple checkpoint lost")
    g_game.talkPrivate(11,"Cipfried","heal")
  end,function()
    local hp=qaPlayer:getHealth()
    assert(qaPlayer:getExperience()==xp and at(temple),"unexpected position or XP")
    if hp<=afterGreet then return false end
    assert(hp<=maximum,"health above character maximum")
    qaLog("CIPFRIED_HEAL HP "..afterGreet.." -> "..hp.." max "..maximum)
    return hp>=120
  end,50,false)
  step("Cerrar el dialogo sin salir del templo",function() g_game.talkPrivate(11,"Cipfried","bye") end,function()
    return at(temple) and qaPlayer:hasCondition(PlayerStates.Pz)
  end,5,false)
end}}
