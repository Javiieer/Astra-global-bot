# Loaded by the copied original runner; no registry or port override.
function Get-MateuzServer {
    $r = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
    $profile = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'mateuz-profile.json') -Raw | ConvertFrom-Json
    if ($profile.host -cne '127.0.0.1' -or $profile.protocol -ne 860 -or
        $profile.loginPort -ne 7171 -or $profile.gamePort -ne 7172) { throw 'Unexpected lab endpoint' }
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort 3307,7171,7172)
    if (($listeners | Where-Object LocalAddress -cne '127.0.0.1').Count) { throw 'Non-loopback listener' }
    $game = @($listeners | Where-Object LocalPort -in @(7171,7172))
    $db = @($listeners | Where-Object LocalPort -eq 3307)
    if ($game.Count -ne 2 -or $game[0].LocalPort -eq $game[1].LocalPort -or
        $game[0].OwningProcess -ne $game[1].OwningProcess -or $db.Count -ne 1) { throw 'Lab listeners missing or ambiguous' }
    $running = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $game[0].OwningProcess)
    $dbProc = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $db[0].OwningProcess)
    $expected = Join-Path $r 'mariadb-lab\tfs-run\tfs.exe'
    $dbExpected = Join-Path $r 'mariadb-lab\extracted\mariadb-11.4.14-winx64\bin\mariadbd.exe'
    if ($running.ExecutablePath -ne $expected -or $dbProc.ExecutablePath -ne $dbExpected) { throw 'Listener binary is not this isolated lab' }
    $sha = (Get-FileHash -LiteralPath $expected).Hash
    if ($sha -ne '7D4911334A86E293CD9EEBDDFB7A38D7888668ADA48C51D24DC6B11D242568EC') { throw 'Unknown TFS build' }
    $config = Join-Path (Split-Path $expected) 'config.lua'
    $pattern = '(?:^|\s)(?:"--config=([^"]+)"|--config="([^"]+)"|--config=([^\s"]+))(?=\s|$)'
    $argsFound = [regex]::Matches([string]$running.CommandLine,$pattern)
    $actual = if ($argsFound.Count -eq 1) { ($argsFound[0].Groups | Select-Object -Skip 1 | Where-Object Success | Select-Object -First 1).Value }
    if ($actual -ne $config) { throw 'TFS must be started with the exact absolute lab --config path' }
    $settings = @{ip='"127.0.0.1"';bindOnlyGlobalAddress='true';mysqlHost='"127.0.0.1"';mysqlPort='3307';mysqlDatabase='"astra_lab"';loginProtocolPort='7171';gameProtocolPort='7172';mapName='"OTMap-ClientID"'}
    $cfgText = Get-Content -LiteralPath $config -Raw
    foreach($k in $settings.Keys) {
        $lines = [regex]::Matches($cfgText, ('(?m)^\s*'+$k+'\s*=\s*([^\r\n]+)'))
        if ($lines.Count -ne 1 -or ($lines[0].Groups[1].Value -split '--',2)[0].Trim() -cne $settings[$k]) { throw "Unexpected lab config: $k" }
    }
    $data = Join-Path (Split-Path $expected) 'data'
    $map = Join-Path $data 'world\OTMap-ClientID.otbm'
    if ((Get-FileHash -LiteralPath $map).Hash -ne 'E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A') { throw 'Lab map changed' }
    [pscustomobject]@{Engine='Mateuz TFS 1.8';Protocol=860;ProcessId=$running.ProcessId;Executable=$expected;Config=$config;Sha256=$sha;Registration='pinned-lab'}
}

