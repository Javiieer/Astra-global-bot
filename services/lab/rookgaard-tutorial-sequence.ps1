param(
  [ValidatePattern('^[A-Za-z][A-Za-z0-9 ]{1,24}$')][string]$Character='Rook QA Heal',
  [string]$OpeningReport,
  [string]$SantiagoReport,
  [ValidateSet('32033,32273,6','32034,32273,6')][string]$AfterChestPosition='32033,32273,6',
  [switch]$VisibleClient
)
$ErrorActionPreference='Stop'
$repo=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$lab=(Resolve-Path (Join-Path $repo '..\..\runtime-local')).Path
$runner=Join-Path $PSScriptRoot 'santiago-runner.ps1'
$reportRoot=(Resolve-Path (Join-Path $lab 'santiago-runner-860')).Path
$expectedTfs='7D4911334A86E293CD9EEBDDFB7A38D7888668ADA48C51D24DC6B11D242568EC'

function Read-VerifiedCase([string]$Path,[string]$ExpectedPosition,[string]$ExpectedCharacter) {
  $full=(Resolve-Path -LiteralPath $Path).Path
  if (!$full.StartsWith($reportRoot+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {
    throw 'Report is outside the isolated local QA directory'
  }
  $report=Get-Content -Raw -LiteralPath $full | ConvertFrom-Json
  if ($report.Status -ne 'PASS' -or $report.Run -ne [IO.Path]::GetFileNameWithoutExtension($full) -or
      $report.Server.Engine -ne 'Mateuz TFS 1.8' -or $report.Server.Protocol -ne 860 -or
      $report.Server.Registration -ne 'pinned-lab' -or $report.Server.Sha256 -ne $expectedTfs -or
      @($report.Cases).Count -ne 1) { throw 'Unverified report; the next segment will not start' }
  $case=$report.Cases[0]
  if ($case.name -ne $ExpectedCharacter -or $case.status -ne 'PASS' -or $case.position -ne $ExpectedPosition) {
    throw 'Expected checkpoint not reached; the next segment will not start'
  }
  $log=(Resolve-Path -LiteralPath $report.Log).Path
  if (!$log.StartsWith($reportRoot+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {
    throw 'Evidence log is outside the isolated local QA directory'
  }
  [pscustomobject]@{Report=$report;Case=$case;Log=$log}
}

function Invoke-Runner([hashtable]$Options,[string]$ExpectedPosition) {
  $Options.RunPilot=$true
  $Options.LabLowRam500=$true
  $Options.LightProfile=$true
  $Options.ScoutCharacter=$Character
  if ($VisibleClient) { $Options.VisibleClient=$true }
  $output=@(& $runner @Options)
  $launch=@($output | Where-Object {$_ -is [string] -and $_ -match '"staging"\s*:'})
  if ($launch.Count -ne 1) { throw 'No unique QA launch record; stop sequence' }
  $record=$launch[0] | ConvertFrom-Json
  $reports=@(Get-ChildItem -LiteralPath (Join-Path $record.staging 'reports') -Filter '*.json' -File)
  if ($reports.Count -ne 1) { throw 'No unique QA report; stop sequence' }
  Read-VerifiedCase $reports[0].FullName $ExpectedPosition $Character
}

Push-Location $repo
try {
  if ($SantiagoReport) {
    $checkpoint=Read-VerifiedCase $SantiagoReport '32033,32273,6' $Character
    foreach ($proof in @('Santiago entrega el arma','Verificar arma de Santiago equipada','PASS position=32033,32273,6')) {
      if (!(Select-String -LiteralPath $checkpoint.Log -SimpleMatch $proof -Quiet)) {
        throw "Santiago checkpoint lacks evidence: $proof"
      }
    }
    "SANTIAGO CHECKPOINT PASS $($checkpoint.Report.Run) $($checkpoint.Case.position)"
  } else {
    if ($OpeningReport) {
      $opening=Read-VerifiedCase $OpeningReport '32033,32273,6' $Character
    } else {
      $opening=Invoke-Runner @{FreshCampaign=$true;FreshSantiagoStart=$true;FromPosition='32030,32274,6'} '32033,32273,6'
    }
    foreach ($proof in @('Santiago ofrece el encargo','Reclamar una sola vez el primer cofre','Santiago reconoce la recompensa')) {
      if (!(Select-String -LiteralPath $opening.Log -SimpleMatch $proof -Quiet)) {
        throw "Santiago opening lacks evidence: $proof"
      }
    }
    "SANTIAGO OPENING PASS $($opening.Report.Run) $($opening.Case.position)"

    $checkpoint=Invoke-Runner @{FreshCampaign=$true;FreshAfterChest=$true;FromPosition=$AfterChestPosition} '32033,32273,6'
    foreach ($proof in @('Santiago identifica el progreso guardado','Santiago entrega el arma','Verificar arma de Santiago equipada')) {
      if (!(Select-String -LiteralPath $checkpoint.Log -SimpleMatch $proof -Quiet)) {
        throw "Santiago segment lacks evidence: $proof"
      }
    }
    "SANTIAGO PASS $($checkpoint.Report.Run) $($checkpoint.Case.position)"
  }

  $journey=Invoke-Runner @{FreshCampaign=$true;FreshToBridge=$true;FromPosition='32033,32273,6'} '32075,32246,7'
  $milestones=@(
    'Santiago paid 100 EXP for exactly three cockroach legs',
    'Zirella added 50 EXP',
    'Carlos opens outfit selection',
    'sell one piece of game for two gold coins',
    'Carlos confirms the tutorial is complete',
    'Confirmar cruce del puente a la villa de Rookgaard'
  )
  foreach ($milestone in $milestones) {
    if (!(Select-String -LiteralPath $journey.Log -SimpleMatch $milestone -Quiet)) {
      throw "Bridge report lacks milestone evidence: $milestone"
    }
  }
  "TUTORIAL THROUGH BRIDGE PASS $($journey.Report.Run) $($journey.Case.position) HP=$($journey.Case.health)"
  "EVIDENCE $($journey.Log)"
} finally { Pop-Location }
