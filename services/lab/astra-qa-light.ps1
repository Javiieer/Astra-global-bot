# Scoped startup overlay for the pinned, dedicated Astra QA copy only.
function Get-QALightPlan([string]$client) {
    $expected=(Resolve-Path (Join-Path $PSScriptRoot '..\..\astra-run-global-qa')).Path
    if ($client -ne $expected) { throw 'Light profile is limited to the dedicated lab client' }
    $rules=@(
        @{ file='modules/client/client.otmod'; hash='C35300453B19B9B4217D70AFFD282EB1B8A7A2ABD9448155C15C9F3F8DCCC65B'; skip=@('client_autoreloadmodule','client_videoplayer','game_schedule') },
        @{ file='modules/game_interface/interface.otmod'; hash='0E489557A392339088B26D8617878B5F2474279300CEC7C4A9EFAFB6878F01E2'; skip=@('client_camviewer','game_bot','game_wheel','game_monster_podium','game_player_podium') },
        @{ file='modules/game_sidebuttons/sidebuttons.otmod'; hash='9ED1C9DF978C5C89BA1FE39B45671B59FA6C92E1D66B54FA2478606D3EB6DDA6'; skip=@('game_compendium','game_cyclopedia','game_analyser') },
        @{ file='mods/game_cyclopedia/cyclopedia.otmod'; hash='071471CA1A69048C00D8591107248AB882DE3EA94EBDB9A7748995F5C4AF9A8E'; priority=1001 },
        @{ file='mods/game_podium_monster/mpodium.otmod'; hash='48040BA1C62B1D8AD3228D57F9024452CF57214C73A4DE44CB107F190AFAFF47'; priority=1001 },
        @{ file='mods/game_podium_player/player_podium.otmod'; hash='DFA138F129E37DE0AA89CDF6D292E6BCC8D96D0F1CBA1E250A10AB25063EABC5'; priority=1001 },
        @{ file='mods/game_schedule/schedule.otmod'; hash='99F226E9BA93066C515196B0E4312B9280AC78FE62C55409B7274CB5D47C7B98'; priority=1001 },
        @{ file='mods/game_wheel/wheel.otmod'; hash='0135BC3A00230D5CB5C9B0CB9AF2E4B606A6943227277CE82633855CC663EC8A'; priority=1002 },
        @{ file='mods/game_sidebars/sidebars.lua'; hash='A36F9B50A07776DEDA951BAB801D615DC57F3B236041E552C9DF33D2DA9CDDF9'; sidebar=$true },
        @{ file='modules/client/client.lua'; hash='788EC7CA68E5B7EFD80D7881BE04FAD3492F8ABB70BFA514F2520AAC7172A89D'; small=$true }
    )
    $encoding=[Text.UTF8Encoding]::new($false,$true)
    foreach ($rule in $rules) {
        $path=Join-Path $client $rule.file
        if ((Get-Item -LiteralPath $path).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected profile link' }
        if ((Get-FileHash -LiteralPath $path).Hash -ne $rule.hash) { throw "Changed QA base: $($rule.file)" }
        $bytes=[IO.File]::ReadAllBytes($path)
        $edited=$encoding.GetString($bytes)
        foreach ($skip in $rule.skip) {
            $rx='(?m)^[ \t]+- '+[regex]::Escape($skip)+'[ \t]*(?:\r?\n|\z)'
            $count=if ($skip -eq 'client_autoreloadmodule') {2} else {1}
            if ([regex]::Matches($edited,$rx).Count -ne $count) { throw "Unexpected QA module: $skip" }
            $edited=[regex]::Replace($edited,$rx,'')
        }
        if ($rule.priority) {
            $rx='(?m)^[ \t]+autoload-priority: '+$rule.priority+'[ \t]*(?:\r?\n|\z)'
            if ([regex]::Matches($edited,$rx).Count -ne 1) { throw 'Unexpected autoload priority' }
            $edited=[regex]::Replace($edited,$rx,'')
        }
        if ($rule.sidebar) {
            $hook='modules.game_analyser.onPlayerUnload()'
            if (!$edited.Contains($hook)) {throw 'Unknown QA sidebar hook'}
            $edited=$edited.Replace($hook,('if modules.game_analyser then '+$hook+' end'))
        }
        if ($rule.small) {
            $edited=$edited.Replace('width = 1490, height = 714','width = 640, height = 360')
            $edited=$edited.Replace("size = g_settings.getSize('window-size', size)",'size = { width = 800, height = 480 }')
            $edited=$edited.Replace("local maximized = g_settings.getBoolean('window-maximized', false)",'local maximized = false')
            $edited=$edited.Replace("  g_window.setTitle(g_app.getName())", "  g_logger.info('ASTRA_QA_LIGHT 800x480')"+[Environment]::NewLine+"  g_window.setTitle(g_app.getName())")
        }
        [pscustomobject]@{path=$path; rel=$rule.file; hash=$rule.hash; original=$bytes; temp=$encoding.GetBytes($edited)}
    }
}
function Enable-QALightPlan($plan,$backup) {
    New-Item -ItemType Directory -Path $backup | Out-Null
    foreach ($item in $plan) {
        $file=Join-Path $backup ($item.rel.Replace('/','_'))
        [IO.File]::WriteAllBytes($file,$item.original)
    }
    foreach ($item in $plan) { [IO.File]::WriteAllBytes($item.path,$item.temp) }
}
function Restore-QALightPlan($plan) {
    foreach ($item in $plan) { [IO.File]::WriteAllBytes($item.path,$item.original) }
    foreach ($item in $plan) {
        if ((Get-FileHash -LiteralPath $item.path).Hash -ne $item.hash) { throw "Restore failed: $($item.rel)" }
    }
}

