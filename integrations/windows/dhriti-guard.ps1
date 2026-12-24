<#
Dhriti Guard: the block layer that works with the extension switched off.

A copy of this file lives in C:\Program Files\Dhriti Guard (users cannot edit it)
and is run by the scheduled task "Dhriti Guard" as SYSTEM every 2 minutes. It reads
<home>\blocklist.txt and <home>\tester.json (data only, nothing is executed) and
writes the browsers' URLBlocklist policy. It touches no other setting.

Rules, same as in the extension:
  - block_list / image_search_block "on" in tester.json  -> rules in force
  - switched off through the tester page's typing lock   -> rules removed next run
  - an explicit site ([sites]) deleted from the file stays blocked for 24 hours;
    time sinks ([distraction_sites]) change on the next run
  - tester.json missing or unreadable                    -> the last known switches stay
Policy entries written by anything else are kept.

Installed by install-guard.ps1, removed by uninstall-guard.ps1 (both need admin).
#>
param(
    [string] $Dir = $PSScriptRoot,
    [string] $RegBase = 'HKLM:\SOFTWARE\Policies',      # tests point this at a scratch key
    [switch] $Clear                                     # take every rule of ours out, then stop
)
$ErrorActionPreference = 'Stop'
$CoolOffSeconds = 24 * 3600
$MaxRules = 900                                         # browsers read at most 1000 entries
$Browsers = 'BraveSoftware\Brave', 'Google\Chrome', 'Microsoft\Edge', 'Chromium'

function Get-ImageRules {
    foreach ($t in 'google.com', 'google.co.in', 'google.co.uk', 'google.ca', 'google.com.au', 'google.de', 'google.fr') {
        "$t/search?udm=2"; "$t/search?tbm=isch"; "$t/imghp"; "$t/imgres"
    }
    'images.google.com'; 'images.google.co.in'; 'lens.google.com'
    'search.brave.com/images'; 'bing.com/images'; 'duckduckgo.com/?ia=images'; 'duckduckgo.com/?iax=images'
    'yandex.com/images'; 'yandex.ru/images'; 'images.search.yahoo.com'
}

function Read-Text([string] $path) {
    # $null = missing or unreadable. The size cap keeps a runaway file from stalling the task.
    try {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
        if ((Get-Item -LiteralPath $path).Length -gt 1MB) { return $null }
        return [IO.File]::ReadAllText($path, [Text.Encoding]::UTF8)
    } catch { return $null }
}

function Get-Sites([string] $text, [string] $section) {
    # Same reading of the file as dhriti/blocklist.py parse(); plain domain names only.
    $on = $false
    foreach ($raw in ($text -split "\r?\n")) {
        $line = ($raw -split '#', 2)[0].Trim([char[]]" `t$([char]0xFEFF)")
        if (-not $line) { continue }
        if ($line -match '^\[(.*)\]$') { $on = $Matches[1].Trim().ToLowerInvariant() -eq $section; continue }
        if (-not $on) { continue }
        $v = $line.ToLowerInvariant().Trim([char[]]'*" ')
        $v = (($v -split '://')[-1] -split '/')[0].Trim([char[]]'*. ')
        if ($v.StartsWith('www.')) { $v = $v.Substring(4) }
        if ($v.Length -le 253 -and $v -match '^([a-z0-9-]+\.)+[a-z0-9-]{2,}$') { $v }
    }
}

function Read-Policy([string] $key) {
    if (-not (Test-Path $key)) { return @() }
    $item = Get-Item $key
    @($item.GetValueNames() | Where-Object { $_ -match '^\d+$' } | Sort-Object { [int]$_ } | ForEach-Object { [string]$item.GetValue($_) })
}

function Write-Policy([string] $key, [string[]] $values) {
    $have = @(Read-Policy $key)
    if (($have -join "`n") -eq ($values -join "`n")) { return }
    if ($values.Count -eq 0) { Remove-Item $key -Recurse -Force; return }
    if (-not (Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
    # Overwrite in place, then drop the tail: there is never a moment with no rules.
    for ($i = 0; $i -lt $values.Count; $i++) {
        New-ItemProperty -Path $key -Name ([string]($i + 1)) -Value $values[$i] -PropertyType String -Force | Out-Null
    }
    foreach ($n in (Get-Item $key).GetValueNames()) {
        if ($n -match '^\d+$' -and ([int]$n -gt $values.Count -or [int]$n -lt 1)) { Remove-ItemProperty -Path $key -Name $n }
    }
}

function Save-Json([string] $name, $obj) {
    $p = Join-Path $Dir $name
    [IO.File]::WriteAllText("$p.tmp", ($obj | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath "$p.tmp" -Destination $p -Force
}

$now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$state = $null
$stateText = Read-Text (Join-Path $Dir 'state.json')
if ($stateText) { try { $state = $stateText | ConvertFrom-Json } catch { } }
$sites = @{}                                            # explicit: site -> 0 (listed) or the time it was removed
$soft = @()                                             # time sinks: just the current list
$owned = @(); $listOn = $true; $imagesOn = $true; $live = $false
if ($state) {
    foreach ($p in $state.sites.PSObject.Properties) { $sites[$p.Name] = [long]$p.Value }
    $soft = @($state.soft | Where-Object { $_ }); $owned = @($state.owned); $listOn = [bool]$state.list_on; $imagesOn = [bool]$state.images_on; $live = [bool]$state.live
}

$rules = @()
if (-not $Clear) {
    $dhritiHome = (Read-Text (Join-Path $Dir 'config.json') | ConvertFrom-Json).home
    # First-install trial: a "guard_test" folder is used in place of the real one until
    # the guard has gone live once. After that it is ignored for good.
    $trial = Join-Path $dhritiHome 'guard_test'
    if (-not $live) {
        if (Test-Path -LiteralPath $trial -PathType Container) { $dhritiHome = $trial }
        else { $live = $true; $sites = @{}; $listOn = $true; $imagesOn = $true }
    }

    $t = $null
    $testerText = Read-Text (Join-Path $dhritiHome 'tester.json')
    if ($testerText) { try { $t = $testerText | ConvertFrom-Json } catch { } }
    if ($t -and $t.features) {
        # a switch absent from the file is at its default, which is on
        $listOn = (-not $t.features.block_list) -or $t.features.block_list -eq 'on'
        $imagesOn = (-not $t.features.image_search_block) -or $t.features.image_search_block -eq 'on'
        # testing mode, switched on by the typed text: the extension marks, nothing is refused here
        if ($t.features.mark_only -eq 'on') { $listOn = $false; $imagesOn = $false }
    }

    $present = @{}
    $listText = Read-Text (Join-Path $dhritiHome 'blocklist.txt')
    if ($listText) {
        $soft = @(Get-Sites $listText 'distraction_sites')
        # state from before the two kinds were kept apart: sort the old entries once
        if ($state -and -not $state.PSObject.Properties['soft']) {
            foreach ($s in @($soft) + @(Get-Sites $listText 'timed_sites')) { $sites.Remove($s) }
        }
        foreach ($s in (Get-Sites $listText 'sites')) { $present[$s] = $true; $sites[$s] = 0 }
    }
    foreach ($s in @($sites.Keys)) {
        if ($present[$s]) { continue }
        if ($sites[$s] -eq 0) { $sites[$s] = $now }
        elseif ($now - $sites[$s] -ge $CoolOffSeconds) { $sites.Remove($s) }
    }

    if ($imagesOn) { $rules += @(Get-ImageRules) }
    if ($listOn) { $rules += @(@($sites.Keys) + $soft | Sort-Object -Unique) }
    $rules = @($rules | Select-Object -First $MaxRules)
}

# Remember what is ours BEFORE writing, so a crash halfway never leaves rules nobody owns.
$newState = [ordered]@{ live = $live; list_on = $listOn; images_on = $imagesOn; sites = $sites; soft = @($soft)
                        owned = @(@($owned) + $rules | Where-Object { $_ } | Select-Object -Unique) }
Save-Json 'state.json' $newState

$errors = 0
foreach ($b in $Browsers) {
    try {
        $key = "$RegBase\$b\URLBlocklist"
        $others = @(Read-Policy $key | Where-Object { $owned -notcontains $_ -and $rules -notcontains $_ })
        Write-Policy $key @($others + $rules)
    } catch { $errors++ }
}
if ($errors -eq 0) { $newState.owned = @($rules); Save-Json 'state.json' $newState }

# Numbers only: this is what the tester page shows.
Save-Json 'status.json' ([ordered]@{
    last_run = $now; live = $live; list_on = $listOn; images_on = $imagesOn; errors = $errors
    sites = $(if ($listOn) { @(@($sites.Keys) + $soft | Select-Object -Unique).Count } else { 0 }); cooling = @($sites.Values | Where-Object { $_ -ne 0 }).Count
})
