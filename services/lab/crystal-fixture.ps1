function New-CrystalSql($fixture,$batch,[switch]$Merchant) {
  if ($batch -cnotmatch '^Lab Soul [a-f0-9]{10}$') {throw 'Invalid batch'}
  $sql="START TRANSACTION; SET @a=(SELECT id FROM accounts WHERE name='astra-santiago-qa');"
  $limit=if ($Merchant) {3} else {6}
  foreach ($i in 1..$limit) {
    $npc=if ($Merchant) {'Black Bert'} elseif ($i -le 3) {'A Wandering Soul'} else {'Julius'}
    $x,$y,$z=[int[]]$fixture.positions.$npc
    $phase=if ($i -in 1,4) {1} else {2}
    $id=if ($i -eq 6) {8225} else {8453}
    # Only the first merchant scout starts injured and low on mana, away from combat.
    $hp,$mp,$healthStock,$manaStock,$fishStock=if ($Merchant -and $i -eq 1) {2365,245,1,1,1} else {3065,1010,30,10,2}
    $sql+="INSERT INTO players(name,account_id,group_id,level,experience,vocation,health,healthmax,mana,manamax,town_id,posx,posy,posz,cap,skill_sword,skill_shielding) VALUES ('$batch $i',@a,1,200,129389800,4,$hp,3065,$mp,1010,22,$x,$y,$z,800,115,110); SET @p=LAST_INSERT_ID();"
    $sql+="INSERT INTO player_storage(player_id,``key``,``value``) VALUES (@p,$([int]$fixture.quest),1),(@p,$([int]$fixture.mission),$phase);"
    $sql+="INSERT INTO player_items(player_id,pid,sid,itemtype,count,attributes) VALUES (@p,3,101,2853,1,''),(@p,6,105,3288,1,''),(@p,5,106,3420,1,''),(@p,4,107,3366,1,''),(@p,9,103,3049,1,''),(@p,101,104,7643,$healthStock,'');"
    $sql+="INSERT INTO player_items(player_id,pid,sid,itemtype,count,attributes) VALUES (@p,101,108,268,$manaStock,''),(@p,101,109,3578,$fishStock,'');"
    if ($Merchant -and $i -eq 1) {
      $sql+="INSERT INTO player_items(player_id,pid,sid,itemtype,count,attributes) VALUES (@p,101,110,3035,10,'');"
    }
    if ($Merchant) {
      $rank=if ($i -eq 1) {8} else {9}
      $coins=if ($i -eq 3) {6} else {5}
      $sql+="INSERT INTO player_storage(player_id,``key``,``value``) VALUES (@p,$([int]$fixture.guild),$rank);"
      $sql+="INSERT INTO player_items(player_id,pid,sid,itemtype,count,attributes) VALUES (@p,101,102,3043,$coins,'');"
    } elseif ($i -ne 2) {$sql+="INSERT INTO player_items(player_id,pid,sid,itemtype,count,attributes) VALUES (@p,101,102,$id,1,'');"}
  }
  return $sql+'COMMIT; SELECT 1;'
}
function Get-CrystalQuery($fixture,$batch,[switch]$Merchant) {
  if ($batch -cnotmatch '^Lab Soul [a-f0-9]{10}$') {throw 'Invalid batch'}
  if ($Merchant) {
    return "SELECT CONCAT_WS(':',RIGHT(p.name,1),s.value,SUM(IF(i.itemtype=3043,i.count,0)),SUM(i.itemtype=8453),p.balance) FROM players p JOIN player_storage s ON p.id=s.player_id JOIN player_items i ON p.id=i.player_id WHERE p.name LIKE '$batch %' AND s.key=$([int]$fixture.guild) GROUP BY p.name,s.value,p.balance ORDER BY p.name;"
  }
  return "SELECT CONCAT_WS(':',RIGHT(p.name,1),s.value,SUM(i.itemtype=8453),SUM(i.itemtype=8225)) FROM players p JOIN player_storage s ON p.id=s.player_id JOIN player_items i ON p.id=i.player_id WHERE p.name LIKE '$batch %' AND s.key=$([int]$fixture.mission) GROUP BY p.name,s.value ORDER BY p.name;"
}
