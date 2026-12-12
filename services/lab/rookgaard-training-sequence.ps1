param([string]$RegenerationReport)
$ErrorActionPreference='Stop'
$repo=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$staging=(Resolve-Path (Join-Path $repo '..\..\runtime-local\santiago-runner-860')).Path
$runner=Join-Path $PSScriptRoot 'santiago-runner.ps1'
function Read-VerifiedCase([string]$Path) {
  $path=(Resolve-Path -LiteralPath $Path).Path
  if (!$path.StartsWith($staging+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {throw 'Not a local QA report'}
  $report=Get-Content -Raw -LiteralPath $path | ConvertFrom-Json
  if ($report.Status -ne 'PASS' -or $report.Run -ne [IO.Path]::GetFileNameWithoutExtension($path) -or
      $report.Server.Protocol -ne 860 -or $report.Server.Registration -ne 'pinned-lab' -or
      $report.Server.Sha256 -ne '7D4911334A86E293CD9EEBDDFB7A38D7888668ADA48C51D24DC6B11D242568EC' -or
      @($report.Cases).Count -ne 1) {throw 'Unverified QA report; next segment not started'}
  $case=$report.Cases[0]
  if ($case.name -ne 'Rook Campaign Scout' -or $case.status -ne 'PASS' -or $case.position -ne '32097,32220,7') {throw 'Expected scout did not return to temple'}
  return $case
}
function Invoke-Segment([string]$Mode) {
  $argsForRunner=@{LabLowRam500=$true;LightProfile=$true;FreshCampaign=$true;FreshVillage=$true;VillageFromTemple=$true;FromPosition='32033,32273,6';RunPilot=$true}
  $argsForRunner[$Mode]=$true
  $answers=@(& $runner @argsForRunner)
  $stage=@($answers | Where-Object {$_ -is [string] -and $_ -match '"staging"'})
  if ($stage.Count -ne 1) {throw 'No unique QA launch record'}
  $record=$stage[0] | ConvertFrom-Json
  $from=Join-Path $record.staging 'reports'
  $reports=@(Get-ChildItem -LiteralPath $from -Filter '*.json' -File)
  if ($reports.Count -ne 1) {throw 'No unique result; next segment not started'}
  return $reports[0].FullName
}
Push-Location $repo
try {
  if (!$RegenerationReport) { $RegenerationReport=Invoke-Segment 'VillageRegeneration' }
  $case=Read-VerifiedCase $RegenerationReport
  $proof=[IO.Path]::ChangeExtension((Resolve-Path -LiteralPath $RegenerationReport).Path,'.log')
  if ($case.health -lt 120 -or !(Select-String -LiteralPath $proof -Pattern '^QUESTQA Rook Campaign Scout REGEN_RETURN (verified|already_healthy) HP [0-9]+ position=32097,32220,7\s*$' -Quiet)) {
    throw 'Recovery proof or 120 HP missing; no hunt'
  }
  "RECOVERY PASS; health $($case.health)"
  $hunt=Invoke-Segment 'CaveRotation'
  $case=Read-VerifiedCase $hunt
  $proof=[IO.Path]::ChangeExtension($hunt,'.log')
  if (!(Select-String -LiteralPath $proof -Pattern '^QUESTQA Rook Campaign Scout VILLAGE_XP \d+ -> \d+\s*$' -Quiet)) {throw 'No observed XP; no further segment'}
  "HUNT PASS; health $($case.health); evidence $hunt"
} finally { Pop-Location }
