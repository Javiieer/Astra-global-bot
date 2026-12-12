param([switch]$RunPilot,[switch]$UseReducedHeadroom,[switch]$ResumeAtVerifiedCheckpoint,[switch]$ResumeWithDetours,[switch]$ResumeAfterPartialDetour,
      [ValidatePattern('^\d{5},\d{5},[5-9]$')][string]$FromPosition,[switch]$LightProfile,[switch]$CheckChest,[switch]$ResumeJournalOne,[switch]$VerifyChestPersistence,[switch]$ResumeWeapon,[switch]$ResumeCellar,[switch]$ResumeHunt,[switch]$RecoverDiary,[switch]$RestartDiaryGreeting,[switch]$VisibleClient,[switch]$AcceptRecoveredCommission,[switch]$ObserveScout,[switch]$ScoutZirella,[switch]$FreshCampaign,[switch]$FreshSantiagoStart,[switch]$FreshAtCheckpoint,[switch]$FreshAfterChest,[switch]$FreshToBridge,[switch]$BridgeAfterCart,[switch]$FreshVillage,[switch]$VillageRatResume,[switch]$VillageFromTemple,[switch]$CaveRotation,[switch]$VillageRegeneration,[switch]$LabLowRam500,[switch]$VillageRescue,[switch]$VillageCipfried,[switch]$VillageMarket,[switch]$AcademyMission,[switch]$BerrySupplies,[switch]$SuppliesReturn,[switch]$ContinuousScout,[switch]$ReconnectContinuousScout,[ValidatePattern('^[A-Za-z][A-Za-z0-9 ]{1,24}$')][string]$ScoutCharacter)
$ErrorActionPreference='Stop'
$repo=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$lab=(Resolve-Path (Join-Path $repo '..\..\runtime-local')).Path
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
if ($LabLowRam500 -and (!$LightProfile -or !($FreshVillage -and $VillageFromTemple -or $FreshCampaign -and ($FreshToBridge -or !$FreshVillage) -or $ResumeWeapon))) { throw '500 MiB profile requires an approved light tutorial or temple scenario' }
if ($VillageRegeneration -and (!$VillageFromTemple -or $CaveRotation)) { throw 'Regeneration is a separate temple checkpoint mode' }
if ($CaveRotation -and !$VillageFromTemple) { throw 'Cave rotation requires the temple checkpoint' }
if ($VillageFromTemple -and (!$FreshVillage -or $VillageRatResume)) { throw 'Wrong temple checkpoint mode' }
if ($VillageRatResume -and !$FreshVillage) { throw 'Rat checkpoint requires village mode' }
if ($FreshVillage -and (!$FreshCampaign -or $FreshToBridge -or $FreshAtCheckpoint -or $FreshAfterChest -or $FreshSantiagoStart)) { throw 'Wrong village continuation options' }
if ($BridgeAfterCart -and !$FreshToBridge) { throw 'Cart continuation requires bridge mode' }
if ($FreshToBridge -and (!$FreshCampaign -or $FreshAfterChest -or $FreshAtCheckpoint)) { throw 'Wrong fresh bridge options' }
if ($FreshToBridge -and $FromPosition -notin @('32033,32273,6','32034,32273,6')) { throw 'Bridge continuation must start on or beside Santiago' }
if ($FreshAfterChest -and (!$FreshCampaign -or $FreshAtCheckpoint -or $FreshSantiagoStart -or $FromPosition -notin @('32033,32273,6','32034,32273,6'))) { throw 'Wrong first chest continuation options' }
if ($FreshAtCheckpoint -and !$FreshCampaign) { throw 'Checkpoint requires clean campaign' }
if ($FreshSantiagoStart -and (!$FreshCampaign -or $FreshToBridge -or $FreshVillage -or $FreshAtCheckpoint -or $FreshAfterChest -or $FromPosition -ne '32030,32274,6')) { throw 'Santiago-start mode only accepts the verified clean scout tile' }
if ($FreshCampaign) {
  $freshStart=if($FreshToBridge -or $FreshAfterChest){$FromPosition}elseif($FreshVillage){'32033,32273,6'}elseif($FreshAtCheckpoint){'32032,32273,6'}elseif($FreshSantiagoStart){'32030,32274,6'}else{'31976,32277,7'}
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
if ($FromPosition) {
  $xyz=@($FromPosition.Split(',') | ForEach-Object {[int]$_})
  $beachStart=$FreshCampaign -and !$FreshToBridge -and !$FreshVillage -and !$FreshAtCheckpoint -and !$FreshSantiagoStart
  if ($beachStart -and ($xyz[0] -lt 31967 -or $xyz[0] -gt 32043 -or $xyz[1] -lt 32260 -or $xyz[1] -gt 32286 -or $xyz[2] -notin (5..8))) { throw 'Position outside clean Rookgaard beach' }
  if (!$beachStart -and !$ResumeHunt -and !$RecoverDiary -and ($xyz[0] -lt 32012 -or $xyz[0] -gt 32117 -or $xyz[1] -lt 32198 -or $xyz[1] -gt 32293)) { throw 'Position outside Rookgaard pilot' }
  $routePath=Join-Path $parent ("route-"+[guid]::NewGuid().ToString('N')+".json")
  $startExpected=$FromPosition
  Push-Location $repo
  try {
    $navArgs=if ($ResumeCellar) {@('--goal','32035','32285','9','--floors','5','6','7','8','9','--bounds','32022','32269','32049','32295','--radius','0')} elseif ($FreshToBridge -or $FreshAfterChest) {@('--goal','32033','32273','6','--floors','6','--radius','0')} elseif ($beachStart) {@('--goal',$xyz[0],$xyz[1],$xyz[2],'--floors',[string]$xyz[2],'--radius','0')} elseif ($FreshSantiagoStart) {@('--goal','32033','32273','6','--floors','6','--bounds','32022','32260','32043','32286','--radius','0')} elseif ($RestartDiaryGreeting -or $FreshCampaign) {@('--goal','32033','32273','6','--floors','6','--radius','0')} elseif ($ResumeHunt -or $RecoverDiary) {@('--goal',$xyz[0],$xyz[1],$xyz[2],'--floors','9','--bounds','32022','32269','32049','32298','--radius','0')} else {@('--goal','32032','32273','6')}
    & python -B -m bot.terrain_lab --lab (Join-Path $lab 'mariadb-lab\tfs-run') --start $xyz[0] $xyz[1] $xyz[2] @navArgs --detours --output $routePath | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Route generation failed; nothing launched' }
  } finally { Pop-Location }
} else {
  $routeName=if ($ResumeAfterPartialDetour) {'terrain-rookgaard-860-santiago-paced.json'} elseif ($ResumeWithDetours) {'terrain-rookgaard-860-santiago-detours.json'} else {'terrain-rookgaard-860-santiago-live-spawn.json'}
  $startExpected=if ($ResumeAfterPartialDetour) {'32087,32231,7'} elseif ($ResumeWithDetours) {'32089,32222,7'} else {'32097,32220,7'}
  $routePath=Join-Path $repo ('data\'+$routeName)
}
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
} elseif ($FreshSantiagoStart -or $FreshAfterChest -or $FreshToBridge) {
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
if ($FreshCampaign -and !$FreshToBridge -and !$FreshVillage) {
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
if ($FreshToBridge) {
  $beginningPath=Join-Path $original 'the-beginning.lua'
  $beginningRoutes=Join-Path $original 'the-beginning-routes.json'
  RequireHash $beginningPath '3EF1CC46A4F5DED0F74A1543B8BDA9C7A526DBFF4AD726D1F952D761BC7B2BB5'
  RequireHash $beginningRoutes '2981E42FEABC0F93249E147400D8C3AF095CD3C12FFA674C625E436B9AA4D023'
  RequireHash (Join-Path $world 'scripts\quests\alkurius\tutorial_chests.lua') '499A5B0B08E6007F84D96B0AF854478C4498566EF907ED216D165B25A33F37C3'
  $bridgePhase=if($BridgeAfterCart){'after-cart'}else{'start'}
  $bridgeLua=@(& python -B -m bot.rookgaard_bridge_route (Join-Path $lab 'mariadb-lab\tfs-run') $beginningRoutes $bridgePhase)
  if ($LASTEXITCODE -ne 0 -or $bridgeLua.Count -lt 45) { throw 'Bridge route preflight failed' }
  $lua += $bridgeLua
  $source=[IO.File]::ReadAllText($beginningPath)
  $greetBefore='(?m)^  greet\(name,reply\)\r?\n  walk\(position\)$'
  if ([regex]::Matches($source,$greetBefore).Count -ne 1) { throw 'Unexpected greetFrom helper shape' }
  $source=[regex]::Replace($source,$greetBefore,('  walk(position)'+[Environment]::NewLine+'  greet(name,reply)'))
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
    $prefix = $prefix.Replace('assert(at(santiago) and qaPlayer:getHealth()>=100 and qaPlayer:getLevel()==1 and qaPlayer:getExperience()==0','assert(at(point(32060,32271,7)) and qaPlayer:getHealth()>=100 and qaPlayer:getLevel()==2 and qaPlayer:getExperience()==100')
    $prefix += [Environment]::NewLine+'    local zirella=point(32059,32269,7)'
  }
  $back=$source.Substring($first)
  $cellarStart='    followRoute(beginningRoutes.cockroachCellar)'
  if ([regex]::Matches($back,[regex]::Escape($cellarStart)).Count -ne 1) { throw 'Expected one cellar route start' }
  $back=$back.Replace($cellarStart,'    walk(point(32034,32273,6))'+[Environment]::NewLine+$cellarStart)
  $carlosBridge='    followRoute(beginningRoutes.carlosToBridge)'
  if ([regex]::Matches($back,[regex]::Escape($carlosBridge)).Count -ne 1) { throw 'Expected one Carlos bridge route' }
  $back=$back.Replace($carlosBridge,'    tell("Carlos confirms the tutorial is complete","ready","ready now to cross the bridge")'+[Environment]::NewLine+$carlosBridge)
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
    '      if count<foodHealCount then qaHealBelow=0 end',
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

  $back=$back.Replace('    step("enter Rookgaard village on foot",function()', '    step("Confirmar cruce del puente a la villa de Rookgaard",function()')
  $back=$back.Replace('    end,function() return true end)'+[Environment]::NewLine+'  end},', '    end,function() return true end)'+[Environment]::NewLine+'  end},')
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
if (($FreshToBridge -or $FreshVillage) -and !$VillageRescue -and !$VillageCipfried) {
  $healthGuard='          if qaPlayer:getHealth()<qaHealBelow'
  if ([regex]::Matches($rt,[regex]::Escape($healthGuard)).Count -ne 1) { throw 'Unexpected runtime tick shape' }
  $rt=$rt.Replace($healthGuard,'          assert(qaPlayer:getHealth()>=100,"stopped at health floor")'+[Environment]::NewLine+$healthGuard)
}
if ($FreshToBridge) {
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
[pscustomobject]@{staging=$stage;steps=$edges.Count;detours=@($p.detours.PSObject.Properties | Where-Object {$_}).Count;route=$routePath;syntax='PASS';light_profile=[bool]$LightProfile;free_ram_mib=$ram;stop_ram_mib=$stopAt;ready=($blockers.Count -eq 0);blockers=$blockers;live='NOT_RUN'} | ConvertTo-Json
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
if (!(Get-Command Start-ThreadJob -ErrorAction SilentlyContinue)) { throw 'Run with PowerShell 7 (pwsh) for the RAM monitor' }
$stopFile=Join-Path $stage 'ram-stop.json'
$readyFile=Join-Path $stage 'ram-ready'
$trace=Join-Path $stage 'ram-samples.csv'
[IO.File]::WriteAllText($trace,"utc,free_mib,qa_working_mib,qa_private_mib"+[Environment]::NewLine)
$job=Start-ThreadJob -ArgumentList $exe,$stopFile,$readyFile,$trace,$stopAt -ScriptBlock {
  param($exe,$stopFile,$readyFile,$trace,$stopAt)
  $ErrorActionPreference='Stop'
  while ($true) {
    $os=Get-CimInstance Win32_OperatingSystem
    if (!$os.FreePhysicalMemory) { throw 'Cannot measure free RAM' }
    $free=[math]::Floor($os.FreePhysicalMemory/1024)
    if (!(Test-Path -LiteralPath $readyFile)) { [IO.File]::WriteAllText($readyFile,'ok') }
    $qa=@(Get-Process AstraClient -ErrorAction SilentlyContinue | Where-Object Path -eq $exe)
    $working=if($qa.Count -eq 1){[math]::Round($qa[0].WorkingSet64/1MB)}else{0}
    $private=if($qa.Count -eq 1){[math]::Round($qa[0].PrivateMemorySize64/1MB)}else{0}
    [IO.File]::AppendAllText($trace,('{0},{1},{2},{3}' -f [DateTime]::UtcNow.ToString('o'),$free,$working,$private)+[Environment]::NewLine)
    if ($free -lt $stopAt -and $qa.Count -eq 1) {
      [IO.File]::WriteAllText($stopFile,(@{status='BLOCKED';reason='LOW_RAM';free_ram_mib=$free;stop_ram_mib=$stopAt}|ConvertTo-Json))
      if (!$qa[0].CloseMainWindow() -or !$qa[0].WaitForExit(750)) {
        Stop-Process -InputObject $qa[0] -ErrorAction SilentlyContinue
      }
      return
    }
    Start-Sleep -Milliseconds 750
  }
}
try {
  for ($i=0;$i -lt 25 -and !(Test-Path -LiteralPath $readyFile);$i++) { Start-Sleep -Milliseconds 200 }
  if (!(Test-Path -LiteralPath $readyFile) -or $job.State -ne 'Running') { throw 'RAM monitor not ready; nothing launched' }
  if ([math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024) -lt $minStartup) { throw 'RAM dipped before launch; nothing launched' }
  try {
    $caseName = $scoutName
    $timeout = if ($FreshToBridge) { 1000 } else { 420 }
    if ($ContinuousScout) {
      $live = & (Join-Path $stage 'run.ps1') -ClientCopy $client -Suite $suite -Routes $routes -Account 'astra-santiago-qa' -PasswordFile $cred -Case $caseName
      $statusFile=Join-Path $parent 'continuous-session.json'
      $session=[ordered]@{run=$live.Run;pid=$live.ProcessId;stage=$stage;log=$live.Log;map='E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A';stop_ram_mib=$stopAt}
      $session | ConvertTo-Json | Set-Content -LiteralPath $statusFile -Encoding utf8
      do {
        & python -B -m bot.scout_continuous_journal $statusFile
        Start-Sleep -Seconds 12
        $active=Get-Process -Id $live.ProcessId -ErrorAction SilentlyContinue
      } while ($active -and $active.Path -eq $exe -and $job.State -eq 'Running')
      & python -B -m bot.scout_continuous_journal $statusFile --stopped
      return
    }
    $result = & (Join-Path $stage 'run.ps1') -ClientCopy $client -Suite $suite -Routes $routes -Account 'astra-santiago-qa' -PasswordFile $cred -Case $caseName -Wait -TimeoutSeconds $timeout -ReportDirectory (Join-Path $stage 'reports')
    $result | Write-Output
  } finally {

  $report=@(Get-ChildItem -LiteralPath (Join-Path $stage 'reports') -Filter '*.json' -File -ErrorAction SilentlyContinue)
  if ($FreshVillage -and !$VillageRegeneration -and !$VillageRescue -and !$VillageCipfried -and !$VillageMarket -and !$ContinuousScout -and $report.Count -eq 1) {
    Push-Location $repo
    try {
      & python -B -m bot.rookgaard_training_memory $report[0].FullName
      if ($LASTEXITCODE -ne 0) { Write-Warning 'Village evidence was not admitted to training memory' }
    } finally { Pop-Location }
  }
  if ($report.Count -eq 1 -and !$VerifyChestPersistence -and !$RecoverDiary -and !$RestartDiaryGreeting -and !$FreshCampaign) {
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
  try {
    if ($job.State -eq 'Running') { Stop-Job $job }
    Receive-Job $job
  } finally { Remove-Job $job }
}
