param([ValidateSet('combat-knife','student-book')][string]$FieldQuest,[switch]$EmptySupplies,[switch]$DoorProbe,[switch]$DoorProbeReverse,
      [switch]$RunPilot,[switch]$UseReducedHeadroom,[switch]$ResumeAtVerifiedCheckpoint,[switch]$ResumeWithDetours,[switch]$ResumeAfterPartialDetour,
      [ValidatePattern('^\d{5},\d{5},[5-9]$')][string]$FromPosition,[switch]$LightProfile,[switch]$CheckChest,[switch]$ResumeJournalOne,[switch]$VerifyChestPersistence,[switch]$ResumeWeapon,[switch]$ResumeCellar,[switch]$ResumeHunt,[switch]$RecoverDiary,[switch]$RestartDiaryGreeting,[switch]$VisibleClient,[switch]$AcceptRecoveredCommission,[switch]$ObserveScout,[switch]$ScoutZirella,[switch]$FreshCampaign,[switch]$FreshSantiagoStart,[switch]$FreshAtCheckpoint,[switch]$FreshAfterChest,[switch]$FreshToBridge,[switch]$FullTutorialToBridge,[switch]$BlackBert,[switch]$BloodCrystal,[switch]$NewScout,[ValidatePattern('^[a-f0-9]{32}$')][string]$ResumePile,[switch]$BridgeAfterCart,[switch]$FreshVillage,[switch]$VillageRatResume,[switch]$VillageFromTemple,[switch]$CaveRotation,[switch]$VillageRegeneration,[switch]$LabLowRam500,[switch]$VillageRescue,[switch]$VillageCipfried,[switch]$VillageMarket,[switch]$AcademyMission,[switch]$BerrySupplies,[switch]$SuppliesReturn,[switch]$ContinuousScout,[switch]$ReconnectContinuousScout,[ValidatePattern('^[A-Za-z][A-Za-z0-9 ]{1,24}$')][string]$ScoutCharacter)
$ErrorActionPreference='Stop'
if ($BlackBert -and $BloodCrystal) {throw 'Select one crystal suite'}
$BloodCrystal=$BloodCrystal -or $BlackBert
if (($FieldQuest -and $BloodCrystal) -or ($DoorProbe -and ($FieldQuest -or $BloodCrystal))) {throw 'Select only one assignment'}
if ($DoorProbeReverse -and !$DoorProbe) {throw 'Reverse direction requires DoorProbe'}
$batchMode=$BloodCrystal -or [bool]$FieldQuest -or $DoorProbe
if ($EmptySupplies -and !$FieldQuest) {throw 'Empty supplies require a field quest'}
if ($batchMode) {
  foreach ($argName in $PSBoundParameters.Keys) {
    if ($argName -notin 'FieldQuest','EmptySupplies','DoorProbe','DoorProbeReverse','BlackBert','BloodCrystal','VisibleClient','RunPilot') {throw 'Isolated batch only'}
  }
  $LightProfile=$LabLowRam500=$true
}
if ($NewScout) {
  if (!$FullTutorialToBridge -or $ScoutCharacter) {throw 'NewScout requires full tutorial without a preset character'}
  $ScoutCharacter='Rook Lab '+[guid]::NewGuid().ToString('N').Substring(0,10)
}
$repo=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$lab=(Resolve-Path (Join-Path $repo '..\..\runtime-local')).Path
if ($ResumePile) {
  if ($NewScout -or $ScoutCharacter -or !$FullTutorialToBridge -or $FromPosition) {throw 'Select only the recorded pile checkpoint'}
  $priorPath=Join-Path $lab "santiago-runner-860\$ResumePile\tutorial-summary.json"
  $prior=Get-Content -LiteralPath $priorPath -Raw | ConvertFrom-Json
  if ($prior.failure.label -ne 'dig open the loose stone pile' -or $prior.failure.position -ne '32067,32265,7' -or $prior.character -cnotmatch '^Rook Lab [a-f0-9]{10}$') {throw 'No matching pile evidence'}
  $ScoutCharacter=$prior.character
  $FromPosition='32067,32265,7'
}
$original=Join-Path $HOME 'Desktop\Tester-Bot-TFS-1.8\assets\qa'
$client=Join-Path $lab 'astra-run-global-qa'
function RequireHash($Path,$Hash) {
  if ((Get-FileHash -LiteralPath $Path).Hash -ne $Hash) { throw "Hash mismatch: $(Split-Path $Path -Leaf)" }
}
RequireHash (Join-Path $original 'run.ps1') '438C42ABCD866C141D1DCF9DA83E813D5E9F725B01CE792BFD677FA842A0B383'
RequireHash (Join-Path $original 'runtime.lua') '3FB11A23639A180B097A411A2D8B1EED545542D576D48025EE01233E1A8939A2'
RequireHash (Join-Path $client 'AstraClient.exe') 'A3279F577FAB64CC7C23EBEDA107EB5F928F1A81AE0C90A2D70643387425A726'
RequireHash (Join-Path $client 'init.lua') '5FA9CEA1E96A8091169A2597E717F8192DCD49BC880C2A4B47DEC39D683DC7D5'
RequireHash (Join-Path $client 'modules\client_entergame\entergame.lua') '362468A74F3277DCCE7D33B2CA47C48BC1B9D9E60CB9EAA33FB8AADCF8F4DBE1'
if ($ResumeWeapon -or $ResumeCellar) {
  if ($FromPosition -ne '32033,32273,6' -or $CheckChest -or $ResumeJournalOne -or $VerifyChestPersistence -or ($ResumeWeapon -and $ResumeCellar)) { throw 'Santiago segment must start at the confirmed Santiago checkpoint' }
  RequireHash (Join-Path $lab 'mariadb-lab\tfs-run\data\scripts\quests\alkurius\tutorial_chests.lua') '499A5B0B08E6007F84D96B0AF854478C4498566EF907ED216D165B25A33F37C3'
}
if ($RestartDiaryGreeting -and ($FromPosition -ne '32033,32273,6' -or $RecoverDiary -or $CheckChest -or $ResumeJournalOne -or $VerifyChestPersistence -or $ResumeHunt -or $ResumeCellar -or $ResumeWeapon)) { throw 'Invalid Santiago greeting checkpoint' }
if ($ReconnectContinuousScout -and (!$ContinuousScout -or !$RunPilot)) {throw 'Reconnect needs continuous live mode'}
if ($ContinuousScout -and (!$LabLowRam500 -or !$VillageFromTemple -or $VillageMarket -or $VillageRescue -or $VillageRegeneration -or $VillageCipfried -or $CaveRotation)) {throw 'Continuous scout needs isolated light village mode'}
if ($SuppliesReturn -and (!$VillageMarket -or $AcademyMission -or $BerrySupplies)) {throw 'Invalid supply return mode'}
if ($BerrySupplies -and (!$VillageMarket -or $AcademyMission)) {throw 'Berry supplies need their own surface mode'}
if ($AcademyMission -and !$VillageMarket) {throw 'Academy mission needs surface mode'}
if ($VillageMarket -and (!$VillageFromTemple -or $CaveRotation -or $VillageRegeneration -or $VillageRescue -or $VillageCipfried)) {throw 'Market requires a separate temple mode'}
if ($VillageCipfried -and (!$VillageFromTemple -or $CaveRotation -or $VillageRegeneration -or $VillageRescue)) {throw 'Cipfried requires temple recovery mode'}
if ($VillageRescue -and (!$VillageFromTemple -or $CaveRotation -or $VillageRegeneration)) {throw 'Rescue requires dedicated village mode without hunting'}
if (!$batchMode -and $LabLowRam500 -and (!$LightProfile -or !($FreshVillage -and $VillageFromTemple -or $FreshCampaign -and ($FreshToBridge -or $FullTutorialToBridge -or !$FreshVillage) -or $ResumeWeapon))) { throw '500 MiB profile requires an approved light tutorial or temple scenario' }
if ($VillageRegeneration -and (!$VillageFromTemple -or $CaveRotation)) { throw 'Regeneration is a separate temple checkpoint mode' }
if ($CaveRotation -and !$VillageFromTemple) { throw 'Cave rotation requires the temple checkpoint' }
if ($VillageFromTemple -and (!$FreshVillage -or $VillageRatResume)) { throw 'Wrong temple checkpoint mode' }
if ($VillageRatResume -and !$FreshVillage) { throw 'Rat checkpoint requires village mode' }
if ($FreshVillage -and (!$FreshCampaign -or $FreshToBridge -or $FreshAtCheckpoint -or $FreshAfterChest -or $FreshSantiagoStart)) { throw 'Wrong village continuation options' }
if ($BridgeAfterCart -and !$FreshToBridge) { throw 'Cart continuation requires bridge mode' }
if ($FreshToBridge -and (!$FreshCampaign -or $FreshAfterChest -or $FreshAtCheckpoint)) { throw 'Wrong fresh bridge options' }
if ($FullTutorialToBridge -and (!$ScoutCharacter -or !$LightProfile -or !$LabLowRam500 -or !$FreshCampaign -or $FreshToBridge -or $FreshVillage -or $FreshAtCheckpoint -or $FreshAfterChest -or $FreshSantiagoStart -or (!$ResumePile -and $FromPosition -ne '31976,32277,7'))) { throw 'Full tutorial requires a clean campaign starting on the verified beach tile' }
if ($BridgeAfterCart -and $FromPosition -ne '32060,32271,7') { throw 'Wrong cart checkpoint' }
if ($FreshToBridge -and !$BridgeAfterCart -and $FromPosition -notin @('32033,32273,6','32034,32273,6')) { throw 'Bridge continuation must start on or beside Santiago' }
if ($FreshAfterChest -and (!$FreshCampaign -or $FreshAtCheckpoint -or $FreshSantiagoStart -or $FromPosition -notin @('32033,32273,6','32034,32273,6'))) { throw 'Wrong first chest continuation options' }
if ($FreshAtCheckpoint -and !$FreshCampaign) { throw 'Checkpoint requires clean campaign' }
if ($FreshSantiagoStart -and (!$FreshCampaign -or $FreshToBridge -or $FreshVillage -or $FreshAtCheckpoint -or $FreshAfterChest -or $FromPosition -ne '32030,32274,6')) { throw 'Santiago-start mode only accepts the verified clean scout tile' }
if ($FreshCampaign) {
  $freshStart=if($ResumePile -or $FreshToBridge -or $FreshAfterChest){$FromPosition}elseif($FreshVillage){'32033,32273,6'}elseif($FreshAtCheckpoint){'32032,32273,6'}elseif($FreshSantiagoStart){'32030,32274,6'}else{'31976,32277,7'}
  if ($FromPosition -ne $freshStart -or $CheckChest -or $ResumeJournalOne -or $VerifyChestPersistence -or $ResumeWeapon -or $ResumeCellar -or $ResumeHunt -or $RecoverDiary -or $RestartDiaryGreeting -or $ObserveScout -or $AcceptRecoveredCommission -or $ScoutZirella) { throw 'Wrong clean scenario options' }
}
if ($ScoutZirella -and !$ObserveScout) { throw 'Zirella requires visible read-only scouting mode' }
if ($ObserveScout -and (!$RestartDiaryGreeting -or !$VisibleClient -or $AcceptRecoveredCommission)) { throw 'Scout demo requires visible recovery checkpoint, without accepting the commission again' }
if ($AcceptRecoveredCommission -and !$RestartDiaryGreeting) { throw 'Commission requires the verified Santiago recovery checkpoint' }
$huntLegs=0
if ($RecoverDiary -and ($FromPosition -ne '32038,32295,9' -or $CheckChest -or $ResumeJournalOne -or $VerifyChestPersistence -or $ResumeHunt -or $ResumeCellar -or $ResumeWeapon)) {throw 'Invalid recovery mode'}
if ($ResumeHunt) {
  if ($FromPosition -notmatch '^320(29|3[0-9]|4[0-2]),322(8[3-9]|9[0-8]),9$' -or $CheckChest -or $ResumeJournalOne -or $VerifyChestPersistence -or $ResumeWeapon -or $ResumeCellar) { throw 'Hunt must start at a checkpoint inside the cave' }
  Push-Location $repo
  try {
    $attempt=(& python -B -c 'from bot.quest_runs import EVIDENCE_ROOT; from bot.quest_evidence import santiago_quest; print((EVIDENCE_ROOT / (santiago_quest()["id"] + ".attempt.json")).resolve())')
    if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve recorded evidence' }
    $prior=Get-Content -LiteralPath $attempt -Raw | ConvertFrom-Json
  } finally { Pop-Location }
  if ($prior.cellar_status -cne 'PASS') { throw 'Cave entrance has not been verified' }
  if ($prior.hunt_status -eq 'UNCONFIRMED' -and $null -ne $prior.hunt_legs) {
    if ($prior.hunt_position -ne $FromPosition -or $prior.hunt_legs -notin (0..2)) { throw 'Cannot resume at an unverified hunt checkpoint' }
    $huntLegs=[int]$prior.hunt_legs
  } elseif ($prior.hunt_status -eq 'PASS' -or $FromPosition -ne '32035,32285,9') {
    throw 'Hunt already completed or starting tile is unverified'
  }
}
$parent=Join-Path $lab 'santiago-runner-860'
if (!(Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Path $parent | Out-Null }
if ((Get-Item -LiteralPath $parent).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected runner directory link' }
if (@($ResumeWithDetours,$ResumeAtVerifiedCheckpoint,$ResumeAfterPartialDetour,[bool]$FromPosition | Where-Object {$_}).Count -gt 1) { throw 'Select one checkpoint' }
if ($batchMode) {
  $world=Join-Path $lab 'mariadb-lab\tfs-run\data'
RequireHash (Join-Path $world 'world\OTMap-ClientID.otbm') 'E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A'
RequireHash (Join-Path $world 'world\OTMap-spawn.xml') '58835F3D747BEEECADEEDBD667257CBA5C7166F9E9547E69FA0A35CC8B735893'
  Push-Location $repo
  try {
    $modeArgs=@()
    if ($BlackBert -or $DoorProbe) {$modeArgs+='--merchant'}
    if ($DoorProbe) {
      $fixture=& python -B -m bot.blood_crystal $world --merchant | ConvertFrom-Json
      if ($LASTEXITCODE -or !$fixture.navigation) {throw 'Missing Mateuz door data'}
      $start=if ($DoorProbeReverse) {@(32396,32224,7)} else {@(32396,32226,7)}
      $target=if ($DoorProbeReverse) {@(32396,32226,7)} else {@(32396,32224,7)}
      $fixture | Add-Member -NotePropertyName start -NotePropertyValue $start
      $fixture | Add-Member -NotePropertyName probeTarget -NotePropertyValue $target
    } elseif ($FieldQuest) {
      $fixture=& python -B -m bot.field_quest $world $FieldQuest | ConvertFrom-Json
      if ($LASTEXITCODE -or $fixture.slug -cne $FieldQuest -or !$fixture.reward) {throw 'Missing field objective'}
    } else {
      $fixture=& python -B -m bot.blood_crystal $world @modeArgs | ConvertFrom-Json
      if ($LASTEXITCODE -or !$fixture.mission) {throw 'Missing QA fixtures'}
    }
  } finally {Pop-Location}
  $scoutName='Lab Soul '+[guid]::NewGuid().ToString('N').Substring(0,10)
  $lua=@('local labBatch="'+$scoutName+'"')
  if ($BlackBert -or $FieldQuest -or $DoorProbe) {
    $lua+=$fixture.navigation
    $lua+=[IO.File]::ReadAllText((Join-Path $repo 'client/bridge/astra_lab_tester/navigation.lua'))
    $vendors=if ($BlackBert -or $DoorProbe) {'Xodet','Frodo'} else {'Lily','Norma'}
    foreach ($shop in $vendors) {
      $xyz=[int[]]$fixture.positions.$shop
      $lua+='local lab'+$shop+'=point('+($xyz -join ',')+')'
    }
    $lua+=[IO.File]::ReadAllText((Join-Path $repo 'client/bridge/astra_lab_tester/restock.lua'))
  }
  if ($FieldQuest -or $DoorProbe) {
    $reward=if ($FieldQuest) {$fixture.reward} else {0}
    $slug=if ($FieldQuest) {$FieldQuest} else {'door-probe'}
    $label=if ($FieldQuest) {$fixture.label} else {'Xodet door'}
    $target=if ($FieldQuest) {$fixture.target} elseif ($DoorProbe) {$fixture.probeTarget} else {@(32399,32222,7)}
    $reverse=if ($DoorProbeReverse) {'true'} else {'false'}
    $lua+='local labQuest={start=point('+($fixture.start -join ',')+'),target=point('+($target -join ',')+'),reverse='+$reverse+',slug="'+$slug+'",item='+$reward+',label="'+$label+'"}'
  }
  $routePath=if ($DoorProbe) {'Mateuz door probe'} elseif ($FieldQuest) {$FieldQuest} elseif ($BlackBert) {'Black Bert'} else {'Blood Brothers Mission05'}
} elseif ($FromPosition) {
  $xyz=@($FromPosition.Split(',') | ForEach-Object {[int]$_})
  $beachStart=!$ResumePile -and $FreshCampaign -and !$FreshToBridge -and !$FreshVillage -and !$FreshAtCheckpoint -and !$FreshSantiagoStart
  if ($beachStart -and ($xyz[0] -lt 31967 -or $xyz[0] -gt 32043 -or $xyz[1] -lt 32260 -or $xyz[1] -gt 32286 -or $xyz[2] -notin (5..8))) { throw 'Position outside clean Rookgaard beach' }
  if (!$beachStart -and !$ResumeHunt -and !$RecoverDiary -and ($xyz[0] -lt 32012 -or $xyz[0] -gt 32117 -or $xyz[1] -lt 32198 -or $xyz[1] -gt 32293)) { throw 'Position outside Rookgaard pilot' }
  $routePath=Join-Path $parent ("route-"+[guid]::NewGuid().ToString('N')+".json")
  $startExpected=$FromPosition
  Push-Location $repo
  try {
    $navArgs=if ($ResumeCellar) {@('--goal','32035','32285','9','--floors','5','6','7','8','9','--bounds','32022','32269','32049','32295','--radius','0')} elseif ($BridgeAfterCart) {@('--goal','32060','32271','7','--floors','7','--radius','0')} elseif ($FreshToBridge -or $FreshAfterChest) {@('--goal','32033','32273','6','--floors','6','--radius','0')} elseif ($FullTutorialToBridge) {@('--goal',$xyz[0],$xyz[1],$xyz[2],'--floors','5','6','7','8','9','--bounds','31967','32239','32117','32299','--radius','0')} elseif ($beachStart) {@('--goal',$xyz[0],$xyz[1],$xyz[2],'--floors',[string]$xyz[2],'--radius','0')} elseif ($FreshSantiagoStart) {@('--goal','32033','32273','6','--floors','6','--bounds','32022','32260','32043','32286','--radius','0')} elseif ($RestartDiaryGreeting -or $FreshCampaign) {@('--goal','32033','32273','6','--floors','6','--radius','0')} elseif ($ResumeHunt -or $RecoverDiary) {@('--goal',$xyz[0],$xyz[1],$xyz[2],'--floors','9','--bounds','32022','32269','32049','32298','--radius','0')} else {@('--goal','32032','32273','6')}
    & python -B -m bot.terrain_lab --lab (Join-Path $lab 'mariadb-lab\tfs-run') --start $xyz[0] $xyz[1] $xyz[2] @navArgs --detours --output $routePath | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Route generation failed; nothing launched' }
  } finally { Pop-Location }
} else {
  $routeName=if ($ResumeAfterPartialDetour) {'terrain-rookgaard-860-santiago-paced.json'} elseif ($ResumeWithDetours) {'terrain-rookgaard-860-santiago-detours.json'} else {'terrain-rookgaard-860-santiago-live-spawn.json'}
  $startExpected=if ($ResumeAfterPartialDetour) {'32087,32231,7'} elseif ($ResumeWithDetours) {'32089,32222,7'} else {'32097,32220,7'}
  $routePath=Join-Path $repo ('data\'+$routeName)
}
if (!$batchMode) {
$p=Get-Content -LiteralPath $routePath -Raw | ConvertFrom-Json
if ($p.source -cne 'OTBM_STATIC' -or $p.protocol -ne '8.60' -or $p.route_status -cne 'CANDIDATE' -or $p.route.Count -notin (0..200) -or ($p.start -join ',') -ne $startExpected) { throw 'Invalid Santiago route' }
$world=Join-Path $lab 'mariadb-lab\tfs-run\data'
foreach ($f in @('world\OTMap-ClientID.otbm','items\items.otb','items\items.xml')) {
  RequireHash (Join-Path $world $f) $p.hashes.PSObject.Properties[(Split-Path $f -Leaf)].Value
}
RequireHash (Join-Path $world 'world\OTMap-ClientID.otbm') 'E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A'
RequireHash (Join-Path $world 'world\OTMap-spawn.xml') '58835F3D747BEEECADEEDBD667257CBA5C7166F9E9547E69FA0A35CC8B735893'
RequireHash (Join-Path $world 'npc\crystalserver\quests\santiago.lua') 'FA0623A530B766965938487C4DA1154D6407A40C0ADDDE647DE887AD96921A64'
$maxFloor=if ($ResumeCellar -or $ResumeHunt) {9} else {8}
$edges=@($p.route)
if ($ResumeAtVerifiedCheckpoint) {
  $checkpoint='32090,32216,7'
  if (($edges[16].expected -join ',') -ne $checkpoint -or ($edges[17].from -join ',') -ne $checkpoint) {
    throw 'Route does not match the confirmed 17-step checkpoint'
  }
  $edges=@($edges | Select-Object -Skip 17)
}
$last=if ($edges.Count) {$edges[0].from} else {$p.start}
$lua=@('local labRoute = {')
foreach ($e in $edges) {
  foreach ($v in @($e.from,$e.enter,$e.expected)) {
    if ($v.Count -ne 3 -or @($v | Where-Object { $_ -isnot [int] -and $_ -isnot [long] }).Count -or
        $v[0] -lt 32012 -or $v[0] -gt 32117 -or $v[1] -lt 32198 -or $v[1] -gt 32293 -or $v[2] -notin (5..$maxFloor)) { throw 'Invalid coordinate' }
  }
  if (($e.from -join ',') -ne ($last -join ',') -or $e.from[2] -ne $e.enter[2] -or
      ([math]::Abs($e.from[0]-$e.enter[0])+[math]::Abs($e.from[1]-$e.enter[1])) -ne 1) { throw 'Invalid route continuity' }
  if (($e.enter -join ',') -ne ($e.expected -join ',')) {
    $t=@($p.floor_changes | Where-Object { ($_.position -join ',') -eq ($e.enter -join ',') -and ($_.destination -join ',') -eq ($e.expected -join ',') })
    if ($t.Count -ne 1 -or [math]::Abs($e.enter[2]-$e.expected[2]) -ne 1) { throw 'Unverified transition' }
  }
  $lua += ('  {{'+($e.from -join ',')+'},{'+($e.enter -join ',')+'},{'+($e.expected -join ',')+'}},')
  $last=$e.expected
}
if ($ResumeCellar) {
  if (($last -join ',') -ne '32035,32285,9' -or !$edges.Count) { throw 'Wrong cellar destination' }
} elseif ($FreshSantiagoStart -or $FreshAfterChest -or ($FreshToBridge -and !$BridgeAfterCart)) {
  if (($last -join ',') -ne '32033,32273,6' -or $edges.Count -gt 8 -or ($FreshSantiagoStart -and !$edges.Count)) { throw 'Wrong bounded route to Santiago' }
} elseif ($ResumeHunt -or $RecoverDiary -or $RestartDiaryGreeting -or $FreshCampaign) {
  if (($last -join ',') -ne $FromPosition -or $edges.Count) { throw 'Wrong hunt checkpoint' }
} elseif ($last[2] -ne 6 -or [math]::Max([math]::Abs($last[0]-32032),[math]::Abs($last[1]-32273)) -gt 1) { throw 'Wrong destination' }
$lua += '}'
if ($CheckChest) {
  if (($last -join ',') -ne '32033,32273,6') { throw 'Chest route requires the verified starting tile near Santiago' }
  RequireHash (Join-Path $world 'scripts\quests\alkurius\tutorial_chests.lua') '499A5B0B08E6007F84D96B0AF854478C4498566EF907ED216D165B25A33F37C3'
}
$lua += ('local labCheckChest = '+([string][bool]$CheckChest).ToLowerInvariant())
$lua += ('local labResumeOne = '+([string][bool]$ResumeJournalOne).ToLowerInvariant())
$lua += ('local labVerifyChest = '+([string][bool]$VerifyChestPersistence).ToLowerInvariant())

$lua += ('local labResumeWeapon = '+([string][bool]$ResumeWeapon).ToLowerInvariant())
$lua += ('local labResumeCellar = '+([string][bool]$ResumeCellar).ToLowerInvariant())
$lua += ('local labResumeHunt = '+([string][bool]$ResumeHunt).ToLowerInvariant())
$lua += ('local labHuntExpectedLegs = '+$huntLegs)
$huntFrom=if ($ResumeHunt) {$FromPosition} else {'0,0,0'}
$lua += ('local labHuntFrom = {'+$huntFrom+'}')
$lua += ('local labFreshCampaign = '+([string][bool]$FreshCampaign).ToLowerInvariant())
$lua += ('local labFreshSantiagoStart = '+([string][bool]$FreshSantiagoStart).ToLowerInvariant())
$scoutName=if($ScoutCharacter){$ScoutCharacter}elseif($FreshCampaign){'Rook Campaign Scout'}else{'Rook Tutorial Scout'}
$lua += ('local labScoutName = "'+$scoutName+'"')
if ($FreshCampaign -and !$FreshToBridge -and !$FullTutorialToBridge -and !$FreshVillage) {
  RequireHash (Join-Path $world 'scripts\quests\alkurius\tutorial_chests.lua') '499A5B0B08E6007F84D96B0AF854478C4498566EF907ED216D165B25A33F37C3'
  $freshPhase=if($FreshAfterChest){'after_chest'}elseif($FreshAtCheckpoint){'resume'}else{'beach'}
  $lua += ('local labFreshAfterChest = '+([string][bool]$FreshAfterChest).ToLowerInvariant())
  $lua += ('local labFreshAtCheckpoint = '+([string][bool]$FreshAtCheckpoint).ToLowerInvariant())
  $freshLua=@(& python -B -m bot.rookgaard_fresh_route (Join-Path $lab 'mariadb-lab\tfs-run') $freshPhase)
  $validFresh=if($FreshAfterChest){$freshLua.Count -in (3..26)}elseif($FreshAtCheckpoint){$freshLua.Count -in (18..66)}else{$freshLua.Count -eq 78}
  if ($LASTEXITCODE -ne 0 -or !$validFresh) { throw 'Clean tutorial route preflight failed' }
  $lua += $freshLua
}
$lua += ('local labScoutZirella = '+([string][bool]$ScoutZirella).ToLowerInvariant())
if ($ScoutZirella) {
  $zirellaLua=@(& python -B -m bot.zirella_scout_route (Join-Path $lab 'mariadb-lab\tfs-run'))
  if ($LASTEXITCODE -ne 0 -or $zirellaLua.Count -lt 44) { throw 'Zirella circuit preflight failed' }
  $lua += $zirellaLua
}
$lua += ('local labObserveScout = '+([string][bool]$ObserveScout).ToLowerInvariant())
$lua += ('local labAcceptRecoveredCommission = '+([string][bool]$AcceptRecoveredCommission).ToLowerInvariant())
$lua += ('local labRestartDiaryGreeting = '+([string][bool]$RestartDiaryGreeting).ToLowerInvariant())
$lua += ('local labRecoverDiary = '+([string][bool]$RecoverDiary).ToLowerInvariant())
if ($RecoverDiary) {
  $recoveryLua=@(& python -B -m bot.santiago_recovery_route (Join-Path $lab 'mariadb-lab\tfs-run'))
  if ($LASTEXITCODE -ne 0 -or $recoveryLua.Count -lt 4) { throw 'Recovery route failed' }
  $lua += $recoveryLua
}
$lua += 'local labDetours = {'
if ($ResumeWithDetours -or $ResumeAfterPartialDetour -or $FromPosition) {
  foreach ($prop in $p.detours.PSObject.Properties) {
    $i=0
    if (![int]::TryParse($prop.Name,[ref]$i) -or $i -lt 1 -or $i -ge $edges.Count) {throw 'Invalid detour index'}
    $d=$prop.Value
    $j=$d.rejoin
    if (($j -isnot [int] -and $j -isnot [long]) -or $j -le $i -or $j -gt $i+3 -or $j -gt $edges.Count -or
        $d.route.Count -notin (1..10)) {throw 'Invalid detour window'}
    $last=$edges[$i-1].from
    $blocked=$edges[$i-1].enter -join ','
    $lua += "  [$i]={rejoin=$j,route={"
    foreach ($e in $d.route) {
      foreach ($v in @($e.from,$e.enter,$e.expected)) {
        if ($v.Count -ne 3 -or @($v | Where-Object { $_ -isnot [int] -and $_ -isnot [long] }).Count -or
            $v[0] -lt 32012 -or $v[0] -gt 32117 -or $v[1] -lt 32198 -or $v[1] -gt 32293 -or $v[2] -notin (5..$maxFloor)) {throw 'Invalid detour coordinate'}
      }
      if (($e.from -join ',') -ne ($last -join ',') -or ($e.enter -join ',') -eq $blocked -or
          ($e.enter -join ',') -ne ($e.expected -join ',') -or $e.from[2] -ne $e.enter[2] -or
          [math]::Abs($e.from[0]-$e.enter[0])+[math]::Abs($e.from[1]-$e.enter[1]) -ne 1) {throw 'Invalid detour step'}
      $lua += ('    {{'+($e.from -join ',')+'},{'+($e.enter -join ',')+'},{'+($e.expected -join ',')+'}},')
      $last=$e.expected
    }
    if (($last -join ',') -ne ($edges[$j-1].expected -join ',')) {throw 'Invalid detour rejoin'}
    $lua += '  }},'
  }
}
$lua += '}'
}
$stage=Join-Path $parent ([guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stage | Out-Null
Copy-Item -LiteralPath (Join-Path $original 'run.ps1') -Destination $stage
if ($LightProfile) {
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'astra-qa-light.ps1') -Destination $stage
  . (Join-Path $stage 'astra-qa-light.ps1')
  $plan=@(Get-QALightPlan $client)
  $candidate=Join-Path $stage 'light-client-syntax.lua'
  [IO.File]::WriteAllBytes($candidate, ($plan | Where-Object rel -eq 'modules/client/client.lua').temp)
  & (Join-Path $lab 'mariadb-lab\lua_check.exe') $candidate | Out-Host
  if ($LASTEXITCODE -ne 0) { throw 'Light client Lua syntax check failed' }
  $entryRunner=Join-Path $stage 'run.ps1'
  $entryText=[IO.File]::ReadAllText($entryRunner)
  $before='    $original = [IO.File]::ReadAllBytes($entry)'
  $after='        $lock.Dispose()'
  foreach ($mark in @($before,$after)) {
    if ([regex]::Matches($entryText,[regex]::Escape($mark)).Count -ne 1) { throw 'Original runner layout changed' }
  }
  # The original runner checks for an open QA client and holds the exclusive lock.
  $entryText=$entryText.Replace($before,('    . (Join-Path $PSScriptRoot ''astra-qa-light.ps1'')'+"`n"+'    $overlay=@(Get-QALightPlan $client)'+"`n"+'    Enable-QALightPlan $overlay (Join-Path $PSScriptRoot ''light-originals'')'+"`n"+$before))
  $entryText=$entryText.Replace($after,('        try { if ($overlay) { Restore-QALightPlan $overlay } } finally { $lock.Dispose() }'))
  [IO.File]::WriteAllText($entryRunner,$entryText)
}

if ($VisibleClient) {
  $entryRunner=Join-Path $stage 'run.ps1'
  $entryText=[IO.File]::ReadAllText($entryRunner)
  $hidden='$start.WindowStyle = [Diagnostics.ProcessWindowStyle]::Hidden'
  $noWindow='$start.CreateNoWindow = $true'
  foreach ($marker in @($hidden,$noWindow)) {
    if ([regex]::Matches($entryText,[regex]::Escape($marker)).Count -ne 1) { throw 'Original launcher window options changed' }
  }
  $entryText=$entryText.Replace($hidden,'$start.WindowStyle = [Diagnostics.ProcessWindowStyle]::Normal').Replace($noWindow,'$start.CreateNoWindow = $false')
  [IO.File]::WriteAllText($entryRunner,$entryText)
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'santiago-mateuz-guard.ps1') -Destination (Join-Path $stage 'mateuz.ps1')
if ($batchMode) {
  $pilot=if ($DoorProbe) {'door-probe.lua'} elseif ($FieldQuest) {'field-quest.lua'} elseif ($BlackBert) {'black-bert.lua'} else {'blood-crystal.lua'}
  Copy-Item (Join-Path $PSScriptRoot $pilot) (Join-Path $stage 'santiago-pilot.lua')
} elseif ($FreshToBridge -or $FullTutorialToBridge) {
  $beginningPath=Join-Path $original 'the-beginning.lua'
  $beginningRoutes=Join-Path $original 'the-beginning-routes.json'
  RequireHash $beginningPath '3EF1CC46A4F5DED0F74A1543B8BDA9C7A526DBFF4AD726D1F952D761BC7B2BB5'
  RequireHash $beginningRoutes '2981E42FEABC0F93249E147400D8C3AF095CD3C12FFA674C625E436B9AA4D023'
  RequireHash (Join-Path $world 'scripts\quests\alkurius\tutorial_chests.lua') '499A5B0B08E6007F84D96B0AF854478C4498566EF907ED216D165B25A33F37C3'
  $bridgePhase=if($FullTutorialToBridge){'full'}elseif($BridgeAfterCart){'after-cart'}else{'start'}
  Push-Location $repo
  try {
    $bridgeLua=@(& python -B -m bot.rookgaard_bridge_route (Join-Path $lab 'mariadb-lab\tfs-run') $beginningRoutes $bridgePhase)
  } finally { Pop-Location }
  if ($LASTEXITCODE -ne 0 -or $bridgeLua.Count -lt $(if($FullTutorialToBridge){240}else{45})) { throw 'Tutorial route preflight failed' }
  if ($FullTutorialToBridge -and ($bridgeLua[-1] -ne 'local labBridgeStaticLimit = nil' -or @($bridgeLua -match '^  [a-zA-Z]+ = [{]').Count -ne 17)) { throw 'Incomplete tutorial routes' }
  $lua += $bridgeLua
  $source=[IO.File]::ReadAllText($beginningPath)
  $greetBefore='(?m)^  greet\(name,reply\)\r?\n  walk\(position\)$'
  if ([regex]::Matches($source,$greetBefore).Count -ne 1) { throw 'Unexpected greetFrom helper shape' }
  $source=[regex]::Replace($source,$greetBefore,('  walk(position)'+[Environment]::NewLine+'  greet(name,reply)'))
  if ($FullTutorialToBridge) {
    $oldRole='{name="Rook Tutorial Scout",run=function()'
    if ([regex]::Matches($source,[regex]::Escape($oldRole)).Count -ne 1) { throw 'Expected one clean tutorial scout job' }
    $source=$source.Replace($oldRole,('{name="'+$scoutName+'",run=function()'))
    $source=$source.Replace('    greetFrom(carlos,"Carlos","little favour")','    greet("Carlos","little favour")')
    $dig='      g_game.useInventoryItemWith(3457,assert(mapItem(pile,7749)),0)'
    if (!$source.Contains($dig)) { throw 'Unknown pile interaction' }
    $digCode=@'
      if mapItem(pile,7755) then qaLog("PILE_ALREADY_OPEN 7755"); return end
      local ground=mapItem(pile,7749)
      if not ground then
        local tile=g_map.getTile(pile)
        local ids={}
        if tile then for _,item in ipairs(tile:getItems()) do ids[#ids+1]=item:getId() end end
        error("Unexpected pile at "..coords(pile).." ids="..table.concat(ids,","))
      end
      g_game.useInventoryItemWith(3457,ground,0)
'@
    $source=$source.Replace($dig,$digCode)
    if ($ResumePile) {
      $start=$source.IndexOf('    local santiago=point(')
      $end=$source.IndexOf('    local pile=point(')
      if ($start -lt 0 -or $end -le $start) {throw 'Missing pile segment'}
      $resume=@'
    step("verify saved shovel checkpoint",function()
      assert(at(point(32067,32265,7)) and qaPlayer:getExperience()==150)
    end,function() return true end)
    examineContainer("open saved scout bag",function()
      local _,bag=itemCount(2853)
      return bag
    end,{})
    step("check carried shovel",function()
      assert(itemCount(3457)==1,"missing shovel in inventory")
    end,function() return true end)
'@
      $source=$source.Substring(0,$start)+$resume+[Environment]::NewLine+$source.Substring($end)
    }
    $front=''
    $prefix=''
    $back=$source
  } else {
    $one=$source.IndexOf('  step("second claim rejected')
    $two=$source.IndexOf('local function equip(', $one)
    $job=$source.IndexOf('  {name="Rook Tutorial Scout",run=function()')
    $first=$source.IndexOf('    followRoute(beginningRoutes.cockroachCellar)')
    if ($one -lt 0 -or $two -lt $one -or $job -lt $two -or $first -lt $job) {throw 'Unexpected tutorial suite layout'}
    $front=$source.Substring(0,$one)+"end"+[Environment]::NewLine+$source.Substring($two,$job-$two)
    $prefix=[string]::Join([Environment]::NewLine,@(('  {name="'+$scoutName+'",run=function()'),'    local santiago=point(32033,32273,6)','    walk(santiago)','    step("Confirmar personaje, posicion y equipo guardados", function()','      assert(at(santiago) and qaPlayer:getHealth()>=100 and qaPlayer:getLevel()==1 and qaPlayer:getExperience()==0,"wrong bridge campaign checkpoint")','      assert(qaPlayer:getInventoryItem(4) and qaPlayer:getInventoryItem(4):getId()==3562,"coat not equipped")','      assert(qaPlayer:getInventoryItem(6) and qaPlayer:getInventoryItem(6):getId()==3270,"club not equipped")','    end,function() return true end,1,false)','    examineContainer("Abrir bolsa para conservar el botin",function()','      local _,bag=itemCount(2853)','      return bag','    end,{})'))
    if ($BridgeAfterCart) {
      $first=$source.IndexOf('    followRoute(beginningRoutes.cartToZirella)')
      if ($first -lt $job) { throw 'Cart continuation not found' }
      $prefix = $prefix.Replace('    walk(santiago)','')
      $prefix = $prefix.Replace('assert(at(santiago) and qaPlayer:getHealth()>=100 and qaPlayer:getLevel()==1 and qaPlayer:getExperience()==0','assert(at(point(32060,32271,7)) and qaPlayer:getHealth()>=100 and qaPlayer:getLevel()==2 and qaPlayer:getExperience()==100')
      $prefix += [Environment]::NewLine+'    local zirella=point(32059,32269,7)'
    }
    $back=$source.Substring($first)
  }
  if (!$BridgeAfterCart -and !$ResumePile) {
    $cellarStart='    followRoute(beginningRoutes.cockroachCellar)'
    if ([regex]::Matches($back,[regex]::Escape($cellarStart)).Count -ne 1) { throw 'Expected one cellar route start' }
    $back=$back.Replace($cellarStart,'    walk(point(32034,32273,6))'+[Environment]::NewLine+$cellarStart)
  }
  $carlosBridge='    followRoute(beginningRoutes.carlosToBridge)'
  if ([regex]::Matches($back,[regex]::Escape($carlosBridge)).Count -ne 1) { throw 'Expected one Carlos bridge route' }
  $back=$back.Replace($carlosBridge,'    tell("Carlos confirms the tutorial is complete","ready","ready now to cross the bridge")'+[Environment]::NewLine+$carlosBridge)
  if (!$BridgeAfterCart -and !$ResumePile) {
    $foodLesson='    tell("learn to heal with food","yes","take this fish")'
    if ([regex]::Matches($back,[regex]::Escape($foodLesson)).Count -ne 1) { throw 'Expected one Santiago food lesson in the tutorial suite' }
    $foodProbe=[string]::Join([Environment]::NewLine,@(
      '    local foodHealBefore,foodHealCount',
      '    step("Auto-comer pescado y confirmar recuperacion",function()',
      '      foodHealBefore=qaPlayer:getHealth()',
      '      foodHealCount=itemCount(3578)',
      '      assert(foodHealBefore<qaPlayer:getMaxHealth(),"scout is not injured before the food-heal test")',
      '      assert(foodHealCount>=1,"Santiago fish is missing")',
      '      qaHealBelow=foodHealBefore+1; qaHealItem=0; qaHealFood=3578',
      '      qaLog("FOOD_HEAL_BASELINE HP "..foodHealBefore.." FOOD "..foodHealCount)',
      '    end,function()',
      '      local count=itemCount(3578)',
      '      if count<foodHealCount then qaHealBelow=130; qaHealItem=7876; qaHealFood=0 end',
      '      if count<foodHealCount and qaPlayer:getHealth()>foodHealBefore then',
      '        qaLog("FOOD_HEAL_CONFIRMED "..foodHealBefore.." -> "..qaPlayer:getHealth())',
      '        return true',
      '      end',
      '      return false',
      '    end,450,false)'
    ))
    $back=$back.Replace($foodLesson,$foodLesson+[Environment]::NewLine+$foodProbe)
    $cellar='    followRoute(beginningRoutes.cellarToSantiago)'
    $back=$back.Replace($cellar,'    followRoute({{"use",{32038,32273,8},{32038,32274,7},1948}})'+[Environment]::NewLine+$cellar)
    $rest='    followRoute(beginningRoutes.santiagoToZirella)'
    $back=$back.Replace($rest,'    if labBridgeStaticLimit then step("BRIDGE_PENDING "..labBridgeStaticLimit,function() error("remaining route not verified") end,function() return false end,1,false); return end'+[Environment]::NewLine+$rest)

  }
  $back=$back.Replace('    step("enter Rookgaard village on foot",function()', '    step("Confirmar cruce del puente a la villa de Rookgaard",function()')
  [IO.File]::WriteAllText((Join-Path $stage 'santiago-pilot.lua'),$front+$prefix+[Environment]::NewLine+$back)
} elseif ($ContinuousScout) {
  $grid=@(& python -B -m bot.rookgaard_continuous_route (Join-Path $lab 'mariadb-lab\tfs-run'))
  if ($LASTEXITCODE -ne 0 -or $grid.Count -lt 20) {throw 'Continuous safe surface failed preflight'}
  $lua += $grid
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'rookgaard-continuous-pilot.lua') -Destination (Join-Path $stage 'santiago-pilot.lua')
} elseif ($VillageMarket) {
  $marketMode=if ($AcademyMission) {'academy'} elseif ($BerrySupplies) {'berries'} elseif ($SuppliesReturn) {'supply-return'} else {'mercantile'}
  $marketLua=@(& python -B -m bot.rookgaard_market_route (Join-Path $lab 'mariadb-lab\tfs-run') $marketMode)
  if ($LASTEXITCODE -ne 0 -or !$marketLua) {throw 'Surface market route not validated'}
  $lua += $marketLua
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'rookgaard-market-pilot.lua') -Destination (Join-Path $stage 'santiago-pilot.lua')
} elseif ($VillageCipfried) {
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'rookgaard-cipfried-pilot.lua') -Destination (Join-Path $stage 'santiago-pilot.lua')
} elseif ($VillageRescue) {
  $lua += Get-Content -LiteralPath (Join-Path $PSScriptRoot 'rookgaard-rescue-route.lua')
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'rookgaard-rescue-pilot.lua') -Destination (Join-Path $stage 'santiago-pilot.lua')
} elseif ($VillageRegeneration) {
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'rookgaard-regeneration-pilot.lua') -Destination (Join-Path $stage 'santiago-pilot.lua')
} elseif ($FreshVillage) {
  $villageChoice=if($CaveRotation){'cave-rotation'}elseif($VillageFromTemple){'west'}else{'default'}
  $villageLua=@(& python -B -m bot.rookgaard_village_route (Join-Path $lab 'mariadb-lab\tfs-run') $villageChoice)
  if ($LASTEXITCODE -ne 0 -or $villageLua.Count -lt 20) { throw 'Village route preflight failed' }
  $lua += $villageLua
  $lua += ('local villageFromTemple = '+([string][bool]$VillageFromTemple).ToLowerInvariant())
  $lua += ('local villageRatResume = '+([string][bool]$VillageRatResume).ToLowerInvariant())
  $lua += ('local villageCaveRotation = '+([string][bool]$CaveRotation).ToLowerInvariant())
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'rookgaard-village-pilot.lua') -Destination (Join-Path $stage 'santiago-pilot.lua')
} else {
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'santiago-pilot.lua') -Destination $stage
}
@{engine='Mateuz TFS 1.8';protocol=860;host='127.0.0.1';loginPort=7171;gamePort=7172} | ConvertTo-Json | Set-Content (Join-Path $stage 'mateuz-profile.json') -Encoding utf8
$rt=(Get-Content -LiteralPath (Join-Path $original 'runtime.lua') -Raw).Replace('setCurrentOption("Alkurius Quest Test")','setCurrentOption("LocalTestServ")').Replace('g_app.setMaxFps(30)','g_app.setMaxFps(15)')
$oldLoginEndpoint='127.0.0.1:7571:860'
if ([regex]::Matches($rt,[regex]::Escape($oldLoginEndpoint)).Count -ne 1) { throw 'Unexpected login endpoint guard shape' }
$rt=$rt.Replace($oldLoginEndpoint,'127.0.0.1:7171:860')
$oldGamePort='worldPort=7572,vocation="None"'
if ([regex]::Matches($rt,[regex]::Escape($oldGamePort)).Count -ne 1) { throw 'Unexpected game port selector shape' }
$rt=$rt.Replace($oldGamePort,'worldPort=7172,vocation="None"')
if ($LightProfile) {
  $rt=$rt.Replace('g_app.setMaxFps(15)', 'g_app.setMaxFps(10); if g_sounds and g_sounds.disableAudio then g_sounds.disableAudio() end')
}
if ($VillageRegeneration -or $VillageCipfried) {
  $autoHeal='local qaHealBelow = 130'
  if ([regex]::Matches($rt,[regex]::Escape($autoHeal)).Count -ne 1) { throw 'Unexpected auto-heal shape' }
  $rt=$rt.Replace($autoHeal,'local qaHealBelow = 0')
}
if (($FreshToBridge -or $FreshVillage) -and !$FullTutorialToBridge -and !$VillageRescue -and !$VillageCipfried) {
  $healthGuard='          if qaPlayer:getHealth()<qaHealBelow'
  if ([regex]::Matches($rt,[regex]::Escape($healthGuard)).Count -ne 1) { throw 'Unexpected runtime tick shape' }
  $rt=$rt.Replace($healthGuard,'          assert(qaPlayer:getHealth()>=100,"stopped at health floor")'+[Environment]::NewLine+$healthGuard)
}
if ($FreshToBridge -and !$FullTutorialToBridge) {
  $foodVariable='local qaHealItem = 7876'
  $healthGuard='          if qaPlayer:getHealth()<qaHealBelow and itemCount(qaHealItem)>0 and g_clock.millis()-lastHeal>1350 then'
  if ([regex]::Matches($rt,[regex]::Escape($foodVariable)).Count -ne 1 -or
      [regex]::Matches($rt,[regex]::Escape($healthGuard)).Count -ne 1) { throw 'Unexpected auto-heal runtime shape' }
  $rt=$rt.Replace($foodVariable,$foodVariable+[Environment]::NewLine+'local qaHealFood = 0')
  $foodTick=[string]::Join([Environment]::NewLine,@(
    '          if qaHealFood>0 and qaPlayer:getHealth()<qaHealBelow and itemCount(qaHealFood)>0 and g_clock.millis()-lastHeal>1350 then',
    '            lastHeal=g_clock.millis()',
    '            g_game.useInventoryItem(qaHealFood)',
    '          elseif qaPlayer:getHealth()<qaHealBelow and itemCount(qaHealItem)>0 and g_clock.millis()-lastHeal>1350 then'
  ))
  $rt=$rt.Replace($healthGuard,$foodTick)
}
if ($FullTutorialToBridge -or $batchMode) {
  $moduleDir=Join-Path $repo 'client\bridge\astra_lab_tester'
  # A queued autoWalk can carry the scout out of speech range after greeting.
  $approach='  end,function() return reached and at(reached) end,30,true)'
  if (!$rt.Contains($approach)) { throw 'Unexpected NPC approach helper' }
  $approachCode=@'
  end,function()
    if not reached or not at(reached) then return false end
    g_game.stop()
    return true
  end,45,true)
  step("settle beside "..name,function() end,function(attempt)
    return attempt>=2 and not qaPlayer:isWalking()
  end,16)
'@
  $rt=$rt.Replace($approach,$approachCode)
  $tick='        local current=qaSteps[ix]'
  if ([regex]::Matches($rt,[regex]::Escape($tick)).Count -ne 1) {throw 'Unknown scout tick'}
  $rt=$rt.Replace($tick,$tick+[Environment]::NewLine+'        local halt=beforeStep(qaPlayer,current); if halt then return complete("FAIL",halt,current and current.label) end')
  $rt=$rt.Replace('local completedIndex=qaIndex','if reason=="operator_stop" or reason=="health_floor" or reason=="unexpected_session" then return finishRun(reason) end; local completedIndex=qaIndex')
  $rt=$rt.Replace('local qaTelemetry = false','local qaTelemetry = true')
  if ($batchMode) {
    $rt=$rt.Replace('math.abs(position.y-current.y))<=2 then','math.abs(position.y-current.y))<=1 then')
    $selector='  if selected and selected~="" then'
    if (!$rt.Contains($selector)) {throw 'Unexpected case selector'}
    $rt=$rt.Replace($selector,'  if selected~=labBatch or encoded and encoded~="" then return finishRun("wrong_batch") end; if selected and selected~="" then')
    # Only the six generated names may enter this run.
    $rt=$rt.Replace('if job.name==selected then','if job.name:match("^"..labBatch.." [1-6]$") then')
  }
  # Replace the inherited HP-only loop in the staged copy, after session/stop checks.
  $supplies=[IO.File]::ReadAllText((Join-Path $moduleDir 'supplies.lua'))
  $oldHeal=@'
          if qaPlayer:getHealth()<qaHealBelow and itemCount(qaHealItem)>0 and g_clock.millis()-lastHeal>1350 then
            lastHeal=g_clock.millis()
            g_game.useInventoryItemWith(qaHealItem,qaPlayer,0)
          end
'@
  $oldHeal=$oldHeal.Replace("`r`n","`n")
  $rt=$rt.Replace("`r`n","`n")
  $endCheck='        if not current then return complete("PASS") end'
  foreach ($marker in @($oldHeal,$endCheck,'local lastHeal=0','-- @ROUTES@')) {
    if ([regex]::Matches($rt,[regex]::Escape($marker)).Count -ne 1) {throw 'Unknown supply tick shape'}
  }
  $supplyTick=@'
        local okSupply,defer=pcall(supplyTick,current~=nil and current.label~="open backpack")
        if not okSupply then return complete("FAIL","supply_error",current and current.label,tostring(defer)) end
        if defer then scheduleEvent(tick,240); return end
'@
  $rt=$rt.Replace('-- @ROUTES@',"local qaHealFood=0`n"+$supplies+"`n-- @ROUTES@")
  $rt=$rt.Replace('local lastHeal=0','local supplyTick=newSupplyTick('+([string][bool]$BloodCrystal).ToLowerInvariant()+')')
  $rt=$rt.Replace($oldHeal,'').Replace($endCheck,$supplyTick+"`n"+$endCheck)
  $rt='G.astraLabStart=function(beforeStep)'+[Environment]::NewLine+$rt+[Environment]::NewLine+'end'
}
$routes=Join-Path $stage 'routes.lua'
$suite=Join-Path $stage 'santiago-pilot.lua'
[IO.File]::WriteAllText((Join-Path $stage 'runtime.lua'),$rt)
[IO.File]::WriteAllLines($routes,$lua)
$syntax=Join-Path $stage 'syntax-only.lua'
[IO.File]::WriteAllText($syntax,$rt.Replace('-- @ROUTES@',($lua -join [Environment]::NewLine)).Replace('-- @SUITE@',(Get-Content -Raw -LiteralPath $suite)))
& (Join-Path $lab 'mariadb-lab\lua_check.exe') $syntax | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'QA Lua syntax check failed' }
. (Join-Path $stage 'mateuz.ps1')
$blockers=@()
try { $null=Get-MateuzServer } catch { $blockers += $_.Exception.Message }
$ram=[math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)
$minStartup = if ($LabLowRam500) { 500 } elseif ($UseReducedHeadroom) { 1500 } else { 1800 }
$stopAt = if ($LabLowRam500) { 500 } else { 1024 }
if ($ram -lt $minStartup) { $blockers += "RAM $ram MiB; requiere $minStartup MiB antes de lanzar Astra" }
$cred=Join-Path $parent 'rook-tutorial-scout.password.local'
if (!(Test-Path -LiteralPath $cred -PathType Leaf)) { $blockers += 'Falta el perfil local QA limpio Rook Tutorial Scout' }
[pscustomobject]@{staging=$stage;cases=$(if ($DoorProbe) {1} elseif ($BlackBert) {3} elseif ($BloodCrystal) {6} else {1});steps=$(if ($FullTutorialToBridge) { @($bridgeLua -match '^    [{]"walk"').Count } else { $edges.Count });detours=@($p.detours.PSObject.Properties | Where-Object {$_}).Count;route=$routePath;syntax='PASS';light_profile=[bool]$LightProfile;free_ram_mib=$ram;stop_ram_mib=$stopAt;ready=($blockers.Count -eq 0);blockers=$blockers;live='NOT_RUN'} | ConvertTo-Json
if (!$RunPilot) { return }
if ($blockers.Count) { throw 'Preflight blocked; nothing launched' }
# The monitor and runner are coupled, including when launched from a new shell.
# Never select a process by image name alone.
$exe=(Resolve-Path -LiteralPath (Join-Path $client 'AstraClient.exe')).Path
$already=@(Get-CimInstance Win32_Process -Filter "Name='AstraClient.exe'" | Where-Object ExecutablePath -eq $exe)
if ($already.Count) {
  if (!$ReconnectContinuousScout -or $already.Count -ne 1) {throw 'Dedicated QA client already open'}
  $prior=Get-Content -Raw -LiteralPath (Join-Path $parent 'continuous-session.json') | ConvertFrom-Json
  if ([int]$prior.pid -ne $already[0].ProcessId) {throw 'Existing client is not the approved continuous scout'}
  $old=Get-Process -Id $prior.pid
  if ($old.Path -ne $exe -or !$old.CloseMainWindow() -or !$old.WaitForExit(15000)) {throw 'Could not close the old scout cleanly'}
  # Let the old writer finish its capture before reusing the session metadata.
  Start-Sleep -Seconds 13
}
$stopFile=Join-Path $stage 'ram-stop.json'
$readyFile=Join-Path $stage 'ram-ready'
$trace=Join-Path $stage 'ram-samples.csv'
if (!('AstraQaRamGuard' -as [type])) { Add-Type -LiteralPath (Join-Path $PSScriptRoot 'AstraQaRamGuard.cs') }
[AstraQaRamGuard]::Start($exe,$stopFile,$readyFile,$trace,$stopAt)
try {
  if (!(Test-Path -LiteralPath $readyFile)) { throw 'RAM monitor not ready; nothing launched' }
  if ([math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024) -lt $minStartup) { throw 'RAM dipped before launch; nothing launched' }
  try {
    $installed=@()
    $result=$null
    $caseName = $scoutName
    $timeout = if ($BloodCrystal) { 1100 } elseif ($FullTutorialToBridge) { 1800 } elseif ($FreshToBridge) { 1000 } else { 420 }
    if ($ContinuousScout) {
      $live = & (Join-Path $stage 'run.ps1') -ClientCopy $client -Suite $suite -Routes $routes -Account 'astra-santiago-qa' -PasswordFile $cred -Case $caseName
      $statusFile=Join-Path $parent 'continuous-session.json'
      $session=[ordered]@{run=$live.Run;scout=$scoutName;pid=$live.ProcessId;stage=$stage;log=$live.Log;map='E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A';stop_ram_mib=$stopAt}
      $session | ConvertTo-Json | Set-Content -LiteralPath $statusFile -Encoding utf8
      do {
        & python -B -m bot.scout_continuous_journal $statusFile
        Start-Sleep -Seconds 12
        $active=Get-Process -Id $live.ProcessId -ErrorAction SilentlyContinue
      } while ($active -and $active.Path -eq $exe)
      & python -B -m bot.scout_continuous_journal $statusFile --stopped
      return
    }
    if ($FullTutorialToBridge -or $batchMode) {
      $target=Join-Path $client 'mods\astra_lab_tester'
      if (Test-Path -LiteralPath $target) { throw 'QA tester module already installed. Check ownership before launching.' }
      New-Item -ItemType Directory -Path $target -ErrorAction Stop | Out-Null
      foreach ($file in 'tester.lua','astra_lab_tester.otmod') {
        $installed+=Copy-Item -LiteralPath (Join-Path $moduleDir $file) -Destination $target -PassThru
      }
    }
    if ($NewScout -or $batchMode) {
      $verified=Get-MateuzServer
      $cfg=[IO.File]::ReadAllText($verified.Config)
      $key=[regex]::Match($cfg,'(?m)^mysqlPass\s*=\s*"([^"]*)"')
      if (!$key.Success) {throw 'Missing local lab configuration'}
      $db=Join-Path $lab 'mariadb-lab\extracted\mariadb-11.4.14-winx64\bin\mariadb.exe'
      $sql="INSERT INTO players(name,account_id,group_id,level,experience,vocation,health,healthmax,mana,manamax,town_id,posx,posy,posz,cap) SELECT '$scoutName',id,1,1,0,0,150,150,0,0,22,31976,32277,7,400 FROM accounts WHERE name='astra-santiago-qa'; SELECT ROW_COUNT();"
      if ($DoorProbe) {
        $x,$y,$z=[int[]]$fixture.start
        $sql="START TRANSACTION; INSERT INTO players(name,account_id,group_id,level,experience,vocation,health,healthmax,mana,manamax,town_id,posx,posy,posz,cap) SELECT '$scoutName 1',id,1,200,129389800,4,3065,3065,1010,1010,22,$x,$y,$z,800 FROM accounts WHERE name='astra-santiago-qa'; SET @p=LAST_INSERT_ID(); INSERT INTO player_items(player_id,pid,sid,itemtype,count,attributes) VALUES (@p,3,101,2853,1,''),(@p,101,102,3043,1,''); COMMIT; SELECT 1;"
      } elseif ($FieldQuest) {
        $x,$y,$z=[int[]]$fixture.start
        $stock=if ($EmptySupplies) {''} else {"(@p,101,102,7876,10,''),(@p,101,103,3600,3,''),"}
        $sql="START TRANSACTION; INSERT INTO players(name,account_id,group_id,level,experience,vocation,health,healthmax,mana,manamax,town_id,posx,posy,posz,cap) SELECT '$scoutName 1',id,1,8,4200,0,185,185,0,0,22,$x,$y,$z,470 FROM accounts WHERE name='astra-santiago-qa'; SET @p=LAST_INSERT_ID(); INSERT INTO player_items(player_id,pid,sid,itemtype,count,attributes) VALUES (@p,3,101,2853,1,''),${stock}(@p,101,104,3031,80,''),(@p,6,105,3270,1,''),(@p,4,106,3562,1,''); COMMIT; SELECT 1;"
      } elseif ($BloodCrystal) {
        . (Join-Path $PSScriptRoot 'crystal-fixture.ps1')
        $sql=New-CrystalSql $fixture $scoutName -Merchant:$BlackBert
      }
      $previousPassword=$env:MYSQL_PWD
      try {
        $env:MYSQL_PWD=$key.Groups[1].Value
        # A disconnected scout can stay online in combat. Do not kick it or create more scouts.
        $onlineQuery="SELECT COUNT(*) FROM players_online o JOIN players p ON o.player_id=p.id JOIN accounts a ON p.account_id=a.id WHERE a.name='astra-santiago-qa';"
        $until=[DateTime]::UtcNow.AddSeconds(105)
        do {
          $online=& $db --no-defaults --batch --skip-column-names --protocol tcp --host 127.0.0.1 --port 3307 --user lab_user astra_lab --execute $onlineQuery
          if ($LASTEXITCODE -or "$online" -notmatch '^\d+$') {throw 'Cannot verify lab session'}
          if ([int]$online -eq 0) {break}
          if ([DateTime]::UtcNow -ge $until) {throw 'Lab account still online. No scout created.'}
          Start-Sleep -Seconds 5
        } while (!(Test-Path -LiteralPath $stopFile))
        if (Test-Path -LiteralPath $stopFile) {throw 'RAM guard stopped during login wait'}
        $created=& $db --no-defaults --batch --skip-column-names --protocol tcp --host 127.0.0.1 --port 3307 --user lab_user astra_lab --execute $sql
        if ($LASTEXITCODE -ne 0 -or "$created" -ne '1') {throw 'QA scout creation failed'}
      } finally { $env:MYSQL_PWD=$previousPassword }
      Write-Host "QA scout $scoutName"
    }
    if (Test-Path -LiteralPath $stopFile) { throw "RAM guard stopped before launch" }
    $result = & (Join-Path $stage 'run.ps1') -ClientCopy $client -Suite $suite -Routes $routes -Account 'astra-santiago-qa' -PasswordFile $cred -Case $caseName -Wait -TimeoutSeconds $timeout -ReportDirectory (Join-Path $stage 'reports')
    $result | Write-Output
    if ($FieldQuest) {
      $id=[int]$fixture.reward
      $query="SELECT CONCAT_WS(':',p.posx,p.posy,p.posz,COUNT(i.sid)) FROM players p LEFT JOIN player_items i ON i.player_id=p.id AND i.itemtype=$id WHERE p.name='$scoutName 1' AND p.group_id=1 GROUP BY p.id,p.posx,p.posy,p.posz;"
      try {
        $env:MYSQL_PWD=$key.Groups[1].Value
        $saved=& $db --no-defaults --batch --skip-column-names --protocol tcp --host 127.0.0.1 --port 3307 --user lab_user astra_lab --execute $query
        if ($LASTEXITCODE -or $saved -ne (($fixture.start -join ':')+':1')) {throw 'No matching saved position and reward'}
        $saved | Set-Content (Join-Path $stage 'saved.tsv')
      } finally { $env:MYSQL_PWD=$previousPassword }
    } elseif ($BloodCrystal) {
      try {
        $env:MYSQL_PWD=$key.Groups[1].Value
        $query=Get-CrystalQuery $fixture $scoutName -Merchant:$BlackBert
        $saved=@(& $db --no-defaults --batch --skip-column-names --protocol tcp --host 127.0.0.1 --port 3307 --user lab_user astra_lab --execute $query)
        $saved | Set-Content (Join-Path $stage 'saved.tsv')
        $saved | Out-Host
        if ($LASTEXITCODE) {throw 'Cannot verify saved crystal states'}
      } finally {$env:MYSQL_PWD=$previousPassword}
    }
  } finally {

  if (($FullTutorialToBridge -or $batchMode) -and $installed.Count) {
    foreach ($file in $installed) { Remove-Item -LiteralPath $file.FullName }
    [IO.Directory]::Delete($target,$false)
  }
  if ($BloodCrystal) {
    & python -B (Join-Path $repo 'bot\crystal_report.py') $stage @modeArgs | Out-Host
    if ($LASTEXITCODE -ne 0 -and $result.Status -eq 'PASS') {throw 'Incomplete crystal evidence'}
  }
  if ($FullTutorialToBridge) {
    & python -B (Join-Path $repo 'bot\tutorial_report.py') $stage | Out-Host
    if ($LASTEXITCODE -ne 0 -and $result.Status -eq 'PASS') { throw 'Incomplete tutorial evidence' }
  }
  $report=@(Get-ChildItem -LiteralPath (Join-Path $stage 'reports') -Filter '*.json' -File -ErrorAction SilentlyContinue)
  if ($FreshVillage -and !$VillageRegeneration -and !$VillageRescue -and !$VillageCipfried -and !$VillageMarket -and !$ContinuousScout -and $report.Count -eq 1) {
    Push-Location $repo
    try {
      & python -B -m bot.rookgaard_training_memory $report[0].FullName
      if ($LASTEXITCODE -ne 0) { Write-Warning 'Village evidence was not admitted to training memory' }
    } finally { Pop-Location }
  }
  if (!$batchMode -and $report.Count -eq 1 -and !$VerifyChestPersistence -and !$RecoverDiary -and !$RestartDiaryGreeting -and !$FreshCampaign) {
    Push-Location $repo
    try {
      if ($ResumeWeapon) { & python -B -m bot.santiago_checkpoints --weapon $report[0].FullName }
      elseif ($ResumeCellar) { & python -B -m bot.santiago_checkpoints --cellar $report[0].FullName }
      elseif ($ResumeHunt) { & python -B -m bot.santiago_checkpoints --hunt $report[0].FullName }
      else { & python -B -m bot.santiago_checkpoints $report[0].FullName }
      if ($LASTEXITCODE -ne 0) { throw 'Could not publish validated quest checkpoints locally' }
    } finally { Pop-Location }
  }

  }
} catch {
  if (Test-Path -LiteralPath $stopFile) {
    Get-Content -LiteralPath $stopFile -Raw | Out-Host
    throw 'BLOCKED: QA Astra stopped due to low RAM (not a game defect)'
  }
  throw
} finally {
  [AstraQaRamGuard]::Stop()
}
