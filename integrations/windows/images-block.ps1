<#
Dhriti - Image-search exile, toggleable (D-082, operator edition).

Blocks image-search verticals at the BROWSER POLICY layer. Policies apply to
every window, including Private / Incognito, and do not depend on any
extension being installed, enabled, or "allowed in private".

  -Action Apply   add the rules (merges with any URLBlocklist entries you already have)
  -Action Remove  take exactly our rules back out (your other entries are kept)
  -Action Status  show what is currently in force (no admin needed)

  -Level Images   (default) image verticals of Google, Brave Search, Bing,
                  DuckDuckGo, Yandex, Yahoo + Google Lens. Normal search, and
                  Private windows themselves, keep working.
  -Level Strict   Images + Google thumbnail CDN (encrypted-tbn*.gstatic.com,
                  kills the inline image strips on normal results too) +
                  Private/Incognito windows disabled + Secure DNS forced off +
                  Brave Tor windows disabled.

Apply / Remove need an elevated PowerShell (policies live under HKLM).
Policies usually take effect within seconds; if not, open brave://policy
(or chrome://policy, edge://policy) and click "Reload policies".

Query matching in URLBlocklist is token-based and order-insensitive, so
"google.com/search?udm=2" matches ?udm=2&q=..., ?q=...&udm=2, etc.
#>
param(
    [ValidateSet('Apply', 'Remove', 'Status')] [string] $Action = 'Status',
    [ValidateSet('Images', 'Strict')] [string] $Level = 'Images'
)

$ErrorActionPreference = 'Stop'

$Browsers = [ordered]@{
    'Brave'  = 'HKLM:\SOFTWARE\Policies\BraveSoftware\Brave'
    'Chrome' = 'HKLM:\SOFTWARE\Policies\Google\Chrome'
    'Edge'   = 'HKLM:\SOFTWARE\Policies\Microsoft\Edge'
}

$GoogleTlds = @('google.com', 'google.co.in', 'google.co.uk', 'google.ca',
                'google.com.au', 'google.de', 'google.fr')

function Get-ImagesRules {
    $r = New-Object System.Collections.Generic.List[string]
    foreach ($t in $GoogleTlds) {
        $r.Add("$t/search?udm=2")       # current Images vertical
        $r.Add("$t/search?tbm=isch")    # legacy Images vertical
        $r.Add("$t/imghp")              # Images home page
        $r.Add("$t/imgres")             # single-image viewer
    }
    $r.Add('images.google.com')
    $r.Add('images.google.co.in')
    $r.Add('lens.google.com')
    # Other engines: the same springboard, one click away.
    $r.Add('search.brave.com/images')
    $r.Add('bing.com/images')
    $r.Add('duckduckgo.com/?ia=images')
    $r.Add('duckduckgo.com/?iax=images')
    $r.Add('yandex.com/images')
    $r.Add('yandex.ru/images')
    $r.Add('images.search.yahoo.com')
    return $r
}

function Get-StrictExtraRules {
    return @('encrypted-tbn0.gstatic.com', 'encrypted-tbn1.gstatic.com',
             'encrypted-tbn2.gstatic.com', 'encrypted-tbn3.gstatic.com')
}

# Every rule this script may ever add, so Remove cleans up both levels.
$AllOurRules = @(Get-ImagesRules) + @(Get-StrictExtraRules)

function Read-List([string] $key) {
    # Chromium reads list policies as values named 1, 2, 3, ... consecutively.
    $out = New-Object System.Collections.Generic.List[string]
    if (-not (Test-Path $key)) { return $out }
    $item = Get-Item $key
    $names = $item.GetValueNames() | Where-Object { $_ -match '^\d+$' } |
             Sort-Object { [int]$_ }
    foreach ($n in $names) { $out.Add([string]$item.GetValue($n)) }
    return $out
}

function Write-List([string] $key, $values) {
    if (Test-Path $key) { Remove-Item $key -Recurse -Force }
    $unique = @($values | Select-Object -Unique)
    if ($unique.Count -eq 0) { return }
    New-Item -Path $key -Force | Out-Null
    $i = 1
    foreach ($v in $unique) {
        New-ItemProperty -Path $key -Name ([string]$i) -Value $v -PropertyType String -Force | Out-Null
        $i++
    }
}

function Assert-Admin {
    $p = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Write-Host 'Apply/Remove need an elevated PowerShell (Run as administrator).' -ForegroundColor Yellow
        exit 1
    }
}

function Set-Dword([string] $key, [string] $name, [int] $value) {
    if (-not (Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
    New-ItemProperty -Path $key -Name $name -Value $value -PropertyType DWord -Force | Out-Null
}

function Show-Status {
    foreach ($b in $Browsers.Keys) {
        $base = $Browsers[$b]
        $list = Read-List "$base\URLBlocklist"
        $ours = @($list | Where-Object { $AllOurRules -contains $_ })
        $strict = @($list | Where-Object { (Get-StrictExtraRules) -contains $_ }).Count -gt 0
        $incog = $null; $doh = $null
        if (Test-Path $base) {
            $props = Get-ItemProperty $base
            if ($b -eq 'Edge') { $incog = $props.InPrivateModeAvailability } else { $incog = $props.IncognitoModeAvailability }
            $doh = $props.DnsOverHttpsMode
        }
        $state = if ($ours.Count -eq 0) { 'OFF' } elseif ($strict) { 'STRICT' } else { 'IMAGES' }
        $privateWin = if ($incog -eq 1) { 'disabled' } else { 'allowed (image search blocked inside it too)' }
        if ($ours.Count -eq 0) { $privateWin = 'allowed (no image block)' }
        Write-Host ("{0,-7} image block: {1,-7} rules: {2,3}  private windows: {3}  secure DNS: {4}" -f `
            $b, $state, $ours.Count, $privateWin, $(if ($doh) { $doh } else { 'browser default' }))
    }
}

switch ($Action) {
    'Status' { Show-Status }

    'Apply' {
        Assert-Admin
        $rules = @(Get-ImagesRules)
        if ($Level -eq 'Strict') { $rules += Get-StrictExtraRules }
        foreach ($b in $Browsers.Keys) {
            $base = $Browsers[$b]
            $existing = Read-List "$base\URLBlocklist"
            # drop our old rules first so switching Strict -> Images really downgrades
            $kept = @($existing | Where-Object { $AllOurRules -notcontains $_ })
            Write-List "$base\URLBlocklist" (@($kept) + $rules)
            if ($Level -eq 'Strict') {
                if ($b -eq 'Edge') { Set-Dword $base 'InPrivateModeAvailability' 1 }
                else { Set-Dword $base 'IncognitoModeAvailability' 1 }
                New-ItemProperty -Path $base -Name 'DnsOverHttpsMode' -Value 'off' -PropertyType String -Force | Out-Null
                if ($b -eq 'Brave') { Set-Dword $base 'TorDisabled' 1 }
            } else {
                foreach ($n in 'IncognitoModeAvailability', 'InPrivateModeAvailability', 'DnsOverHttpsMode', 'TorDisabled') {
                    if (Test-Path $base) { Remove-ItemProperty -Path $base -Name $n -ErrorAction SilentlyContinue }
                }
            }
        }
        Write-Host "Applied level $Level. Reload policies in the browser if it has not picked them up." -ForegroundColor Green
        Show-Status
    }

    'Remove' {
        Assert-Admin
        foreach ($b in $Browsers.Keys) {
            $base = $Browsers[$b]
            $existing = Read-List "$base\URLBlocklist"
            $kept = @($existing | Where-Object { $AllOurRules -notcontains $_ })
            Write-List "$base\URLBlocklist" $kept
            foreach ($n in 'IncognitoModeAvailability', 'InPrivateModeAvailability', 'DnsOverHttpsMode', 'TorDisabled') {
                if (Test-Path $base) { Remove-ItemProperty -Path $base -Name $n -ErrorAction SilentlyContinue }
            }
        }
        Write-Host 'Removed. Your other policy entries were left as they were.' -ForegroundColor Green
        Show-Status
    }
}
