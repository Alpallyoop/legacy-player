<#
 Installs the latest Legacy Player release for the current user (no administrator needed).

   irm https://raw.githubusercontent.com/Alpallyoop/legacy-player/main/install.ps1 | iex

 (or, with the repository cloned:  .\lp.cmd install)

 Options (run the file instead of piping):  .\install.ps1 -Tag v0.7.51  -NoLaunch  -NoShortcut  -Token <github token, for a private repo>
#>
param(
    [string]$Repo = 'Alpallyoop/legacy-player',
    [string]$Tag = '',
    [string]$Token = "",
    [switch]$NoLaunch,
    [switch]$NoShortcut,
    [string]$Dest = '',
    [switch]$Pause
)

# Run through `irm ... | iex` there is no script file. In that case a failure must never call `exit`
# (that would close the person's PowerShell window before they could read the message), and we
# always wait for Enter so the message stays on screen.
$lpViaIex = -not $PSCommandPath -and -not $MyInvocation.MyCommand.Path

# ---------------------------------------------------------------------------------------------------------------------
# Update signing (docs/RELEASE.md, "Update signing"). Releases from 0.7.51 on carry <zip>.sig: an Ed25519 signature
# by the maintainers' key over the tag, the zip's name and its SHA-256 (launcher/selfupdate.py, signed_message). The
# app checks it before every update; the installer checks it here before installing. Keep this list the same as
# UPDATE_SIGNING_KEYS in launcher/version.py (a test compares them).
$LpUpdateSigningKeys = @(
    'c2109f91534e579f19a5e79e8df20192acf92046f423e9ffccfc6724ff371054'
)
$LpFirstSignedVersion = [version]'0.7.51'

# Ed25519 signature check (RFC 8032, verification only), in plain PowerShell: Windows PowerShell 5.1 has no Ed25519.
# Public data only, so it does not need to run in constant time.
Add-Type -AssemblyName System.Numerics
function LpEdMod([System.Numerics.BigInteger]$a) {
    $p = $script:LpEdP; $r = [System.Numerics.BigInteger]::Remainder($a, $p)
    if ($r.Sign -lt 0) { $r = $r + $p }
    return $r
}
function LpEdInv([System.Numerics.BigInteger]$a) { return [System.Numerics.BigInteger]::ModPow((LpEdMod $a), $script:LpEdP - 2, $script:LpEdP) }
function LpEdInt([byte[]]$le) { return [System.Numerics.BigInteger]::new([byte[]]($le + [byte]0)) }   # little-endian, unsigned
function LpEdAdd($P, $Q) {
    $x1 = $P[0]; $y1 = $P[1]; $x2 = $Q[0]; $y2 = $Q[1]
    $t = LpEdMod ($script:LpEdD * $x1 * $x2 * $y1 * $y2)
    $x3 = LpEdMod (($x1 * $y2 + $y1 * $x2) * (LpEdInv ($t + 1)))
    $y3 = LpEdMod (($y1 * $y2 + $x1 * $x2) * (LpEdInv ([System.Numerics.BigInteger]::One - $t)))
    return ,@($x3, $y3)
}
function LpEdMul([System.Numerics.BigInteger]$k, $P) {
    $R = @([System.Numerics.BigInteger]::Zero, [System.Numerics.BigInteger]::One)
    $Q = $P
    while ($k.Sign -gt 0) {
        if (-not $k.IsEven) { $R = LpEdAdd $R $Q }
        $Q = LpEdAdd $Q $Q
        $k = $k / 2
    }
    return ,$R
}
function LpEdDecode([byte[]]$b) {
    if ($b.Length -ne 32) { return $null }
    $c = [byte[]]$b.Clone(); $sign = ($c[31] -shr 7) -band 1; $c[31] = $c[31] -band 0x7f
    $y = LpEdInt $c
    if ($y -ge $script:LpEdP) { return $null }
    $u = LpEdMod ($y * $y - 1); $v = LpEdMod ($script:LpEdD * $y * $y + 1)
    $x2 = LpEdMod ($u * (LpEdInv $v))
    $x = [System.Numerics.BigInteger]::ModPow($x2, ($script:LpEdP + 3) / 8, $script:LpEdP)
    if ((LpEdMod ($x * $x - $x2)) -ne 0) { $x = LpEdMod ($x * $script:LpEdI) }
    if ((LpEdMod ($x * $x - $x2)) -ne 0) { return $null }
    if ($x.IsZero -and $sign -eq 1) { return $null }
    if ([int]($x % 2) -ne $sign) { $x = $script:LpEdP - $x }
    return ,@($x, $y)
}
function LpEdEncode($P) {
    $out = New-Object byte[] 32
    $bytes = $P[1].ToByteArray()
    [Array]::Copy($bytes, $out, [Math]::Min(32, $bytes.Length))
    if (-not $P[0].IsEven) { $out[31] = $out[31] -bor 0x80 }
    return ,$out
}
function LpHex([string]$hex) {
    if ($hex.Length % 2) { return $null }
    try { return ,[byte[]](0..($hex.Length / 2 - 1) | ForEach-Object { [Convert]::ToByte($hex.Substring($_ * 2, 2), 16) }) } catch { return $null }
}
function Test-LpEd25519([byte[]]$Public, [byte[]]$Message, [byte[]]$Signature) {
    if (-not $script:LpEdP) {
        $script:LpEdP = [System.Numerics.BigInteger]::Pow(2, 255) - 19
        $script:LpEdL = [System.Numerics.BigInteger]::Pow(2, 252) + [System.Numerics.BigInteger]::Parse('27742317777372353535851937790883648493')
        $script:LpEdD = LpEdMod ([System.Numerics.BigInteger](-121665) * (LpEdInv 121666))
        $script:LpEdI = [System.Numerics.BigInteger]::ModPow(2, ($script:LpEdP - 1) / 4, $script:LpEdP)
        $script:LpEdB = @([System.Numerics.BigInteger]::Parse('15112221349535400772501151409588531511454012693041857206046113283949847762202'),
                          [System.Numerics.BigInteger]::Parse('46316835694926478169428394003475163141307993866256225615783033603165251855960'))
    }
    if (-not $Public -or -not $Signature -or $Public.Length -ne 32 -or $Signature.Length -ne 64) { return $false }
    $A = LpEdDecode $Public
    $Rb = [byte[]]$Signature[0..31]
    $R = LpEdDecode $Rb
    if (-not $A -or -not $R) { return $false }
    $S = LpEdInt ([byte[]]$Signature[32..63])
    if ($S -ge $script:LpEdL) { return $false }
    $sha = [System.Security.Cryptography.SHA512]::Create()
    try { $h = LpEdInt $sha.ComputeHash([byte[]]($Rb + $Public + $Message)) } finally { $sha.Dispose() }
    $h = [System.Numerics.BigInteger]::Remainder($h, $script:LpEdL)
    $left = LpEdEncode (LpEdMul $S $script:LpEdB)
    $right = LpEdEncode (LpEdAdd $R (LpEdMul $h $A))
    return (($left -join ',') -eq ($right -join ','))
}
function Test-LpUpdateSignature([string]$Tag, [string]$Name, [string]$Sha256, [string]$SigText) {
    $words = @(($SigText.Trim()) -split '\s+')
    $sig = LpHex $words[0]
    if (-not $sig) { return $false }
    $msg = [Text.Encoding]::UTF8.GetBytes("legacy-player-update-v1`n$Tag`n$Name`n$($Sha256.ToLower())`n")
    foreach ($k in $LpUpdateSigningKeys) {
        $pub = LpHex $k
        if ($pub -and (Test-LpEd25519 $pub $msg $sig)) { return $true }
    }
    return $false
}
# ---------------------------------------------------------------------------------------------------------------------

function Install-LegacyPlayer {
    param([string]$Repo, [string]$Tag, [string]$Token, [switch]$NoLaunch, [string]$Dest, [switch]$Pause, [switch]$NoShortcut)
    # Function scope: these do not leak into the caller's session when run through iex.
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'      # Windows PowerShell 5.1 downloads many times slower while drawing the progress bar
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $headers = @{ 'User-Agent' = 'LegacyPlayer-installer'; 'Accept' = 'application/vnd.github+json' }
    if ($Token) { $headers['Authorization'] = "Bearer $Token" }

    $api = if ($Tag) { "https://api.github.com/repos/$Repo/releases/tags/$Tag" } else { "https://api.github.com/repos/$Repo/releases/latest" }
    Write-Host "Looking up the release..."
    try { $release = Invoke-RestMethod -Uri $api -Headers $headers }
    catch { throw "Could not find a release at $api. If the repository is private, pass -Token. ($($_.Exception.Message))" }

    $zipAsset = $release.assets | Where-Object { $_.name -like 'LegacyPlayer-*-win64.zip' } | Select-Object -First 1
    $sumAsset = $release.assets | Where-Object { $_.name -like 'LegacyPlayer-*-win64.zip.sha256' } | Select-Object -First 1
    if (-not $zipAsset) { throw "Release $($release.tag_name) has no Windows package." }

    # -Dest lets a caller install somewhere other than the usual per-user folder. The download is unpacked in a folder
    # inside it (never %TEMP%), which is removed afterwards.
    $dest = if ($Dest) { $Dest } else { Join-Path $env:LOCALAPPDATA 'Programs\LegacyPlayer' }
    New-Item -ItemType Directory -Path $dest -Force | Out-Null
    $tmp = Join-Path $dest (".download-" + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tmp | Out-Null
    try {
        $dl = @{ 'User-Agent' = 'LegacyPlayer-installer'; 'Accept' = 'application/octet-stream' }
        if ($Token) { $dl['Authorization'] = "Bearer $Token" }
        $zip = Join-Path $tmp $zipAsset.name
        Write-Host "Downloading $($zipAsset.name) ($([math]::Round($zipAsset.size / 1MB, 1)) MB)..."
        Invoke-WebRequest -Uri $zipAsset.url -Headers $dl -OutFile $zip -UseBasicParsing

        if ($sumAsset) {
            $sumFile = Join-Path $tmp $sumAsset.name
            Invoke-WebRequest -Uri $sumAsset.url -Headers $dl -OutFile $sumFile -UseBasicParsing
            $expected = ((Get-Content -LiteralPath $sumFile -Raw).Trim() -split '\s+')[0].ToLower()
            $actual = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLower()
            if ($expected -ne $actual) { throw "The download is damaged or was changed (checksum mismatch). Nothing was installed." }
            Write-Host "Checksum OK."
        } else { throw "This release has no checksum file, so I can not check the download. Nothing was installed." }

        # Who published it: the maintainers' update signature (releases from 0.7.51 on are all signed).
        $sigAsset = $release.assets | Where-Object { $_.name -eq ($zipAsset.name + '.sig') } | Select-Object -First 1
        $relVersion = $null
        try { $relVersion = [version](($release.tag_name -replace '^v', '') -replace '[^0-9.].*$', '') } catch { }
        if ($sigAsset) {
            $sigFile = Join-Path $tmp $sigAsset.name
            Invoke-WebRequest -Uri $sigAsset.url -Headers $dl -OutFile $sigFile -UseBasicParsing
            if (-not (Test-LpUpdateSignature $release.tag_name $zipAsset.name $actual (Get-Content -LiteralPath $sigFile -Raw))) {
                throw "The release's update signature does not match the maintainers' key, so it may not be genuine. Nothing was installed."
            }
            Write-Host "Update signature OK (signed by the maintainers)."
        } elseif (-not $relVersion -or $relVersion -ge $LpFirstSignedVersion) {
            throw "Release $($release.tag_name) has no update signature, but every release from $LpFirstSignedVersion on is signed. Nothing was installed."
        } else {
            Write-Host "Note: $($release.tag_name) is older than update signing ($LpFirstSignedVersion), so only its checksum was checked."
        }

        $stuck = @()
        foreach ($p in @(Get-Process -Name LegacyPlayer -ErrorAction SilentlyContinue)) {
            Write-Host "Closing the running Legacy Player (process $($p.Id))..."
            try {
                $p.CloseMainWindow() | Out-Null
                Start-Sleep 2
                if (-not $p.HasExited) { $p.Kill(); $p.WaitForExit(5000) | Out-Null }
                if (-not $p.HasExited) { $stuck += $p.Id }
            } catch { $stuck += $p.Id }
        }
        if ($stuck.Count) { Write-Host "Could not close Legacy Player process(es) $($stuck -join ', '). If copying fails, close it yourself and run this again." -ForegroundColor Yellow }
        $stage = Join-Path $tmp 'unpacked'
        Expand-Archive -LiteralPath $zip -DestinationPath $stage -Force          # unpack aside first, so a bad archive never leaves a half-installed app
        $sigExe = Join-Path $stage 'LegacyPlayer.exe'
        if (Test-Path -LiteralPath $sigExe) {
            $sig = Get-AuthenticodeSignature -LiteralPath $sigExe
            if ($sig.Status -eq 'Valid') { Write-Host "Code signature OK: $($sig.SignerCertificate.Subject)" }
            elseif ($sig.Status -eq 'NotSigned') { Write-Host "Note: this release is not code-signed, so only the download was checked, not who published it." }
            else { throw "The program's signature is $($sig.Status) (tampered or untrusted). Nothing was installed." }
        }
        if (-not (Test-Path -LiteralPath $sigExe)) { throw "The package has no LegacyPlayer.exe. Nothing was installed." }
        # Releases from 0.7.46 on are a folder (LegacyPlayer.exe + _internal); older ones are a single LegacyPlayer.exe.
        # Either way the old _internal goes first so no stale file stays behind; LegacyPlayerData (your settings,
        # emulators and saves) and data-location.txt are never touched.
        $internal = Join-Path $dest '_internal'
        if (Test-Path -LiteralPath $internal) { Remove-Item -LiteralPath $internal -Recurse -Force }
        Get-ChildItem -LiteralPath $stage -Force | Copy-Item -Destination $dest -Recurse -Force
        Get-ChildItem -LiteralPath $stage -Force | ForEach-Object {
            $placed = Join-Path $dest $_.Name
            if (Test-Path -LiteralPath $placed -PathType Container) { Get-ChildItem -LiteralPath $placed -Recurse -File | Unblock-File }
            elseif (Test-Path -LiteralPath $placed) { Unblock-File -LiteralPath $placed }
        }

        $release.tag_name | Set-Content -LiteralPath (Join-Path $dest 'VERSION.txt') -Encoding ASCII   # so `lp version` can say what is installed
        $exe = Join-Path $dest 'LegacyPlayer.exe'
        $lnk = Join-Path ([Environment]::GetFolderPath('Programs')) 'Legacy Player.lnk'
        if ($NoShortcut) {
            Write-Host "Installed Legacy Player $($release.tag_name) to $dest (no Start menu shortcut, as asked)."
        } else {
            # the one change outside the program folder: a Start menu shortcut (-NoShortcut skips it; uninstalling removes it)
            $shell = New-Object -ComObject WScript.Shell
            $shortcut = $shell.CreateShortcut($lnk); $shortcut.TargetPath = $exe; $shortcut.WorkingDirectory = $dest; $shortcut.Save()
            Write-Host "Installed Legacy Player $($release.tag_name) to $dest (Start menu: Legacy Player)."
        }
        Write-Host "Your files stay in that folder too ($(Join-Path $dest 'LegacyPlayerData')), unless you choose another one in the app."
        Write-Host "Windows may warn that the app is from an unknown publisher: choose More info > Run anyway."
        if ($Pause) { Write-Host "Now running $($release.tag_name). Starting it..."; Start-Sleep 2 }
        if (-not $NoLaunch) { Start-Process -FilePath $exe }
    } finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

$lpFailed = $false
try {
    Install-LegacyPlayer -Repo $Repo -Tag $Tag -Token $Token -NoLaunch:$NoLaunch -Dest $Dest -Pause:$Pause -NoShortcut:$NoShortcut
} catch {
    $lpFailed = $true
    Write-Host ''
    Write-Host "The update did not finish: $($_.Exception.Message)" -ForegroundColor Red
    if ($Pause -or $lpViaIex) { Read-Host 'Press Enter to continue' | Out-Null }
}
# Only a script file may set an exit code; through iex `exit` would close the window.
if ($lpFailed -and -not $lpViaIex) { exit 1 }
