# Downloads the official cryptomator-cli Windows build, verifies its GPG signature against
# Cryptomator's published release key, and extracts it to <repo>\cli\cryptomator-cli.
# Usage:  powershell -ExecutionPolicy Bypass -File tools\get-cli.ps1 [-Version 0.7.1] [-SkipVerify]
param(
    [string]$Version = "0.7.1",
    [switch]$SkipVerify
)
$ErrorActionPreference = "Stop"
$Fingerprint = "58117AFA1F85B3EEC154677D615D449FE6E6A235"   # Cryptobot <releases@cryptomator.org>, per docs.cryptomator.org/security/verify-installers/
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$zipName = "cryptomator-cli-$Version-win-x64.zip"
$base = "https://github.com/cryptomator/cli/releases/download/$Version"
$tmp = Join-Path $env:TEMP "vaultmount-cli-$Version"
New-Item -ItemType Directory -Force $tmp | Out-Null

Write-Host "Downloading $zipName ..."
Invoke-WebRequest "$base/$zipName" -OutFile "$tmp\$zipName"
Invoke-WebRequest "$base/$zipName.asc" -OutFile "$tmp\$zipName.asc"

if (-not $SkipVerify) {
    $gpg = Get-Command gpg -ErrorAction SilentlyContinue
    if (-not $gpg) { $gpg = Get-Command "C:\Program Files\Git\usr\bin\gpg.exe" -ErrorAction SilentlyContinue }
    if (-not $gpg) { throw "gpg not found (Git for Windows ships one). Install it or rerun with -SkipVerify." }
    # a throw-away keyring; Git's gpg is an MSYS program and wants /c/Users/... style paths
    $homeWin = Join-Path $tmp "gnupg"
    New-Item -ItemType Directory -Force $homeWin | Out-Null
    $home_ = "/" + $homeWin.Substring(0, 1).ToLower() + ($homeWin.Substring(2) -replace "\\", "/")
    Invoke-WebRequest "https://github.com/cryptobot.gpg" -OutFile "$tmp\cryptobot.gpg"
    $ErrorActionPreference = "Continue"     # gpg writes progress to stderr; that is not an error
    & $gpg.Source --homedir $home_ --batch --quiet --import "$tmp\cryptobot.gpg"
    $fprs = & $gpg.Source --homedir $home_ --batch --with-colons --fingerprint | Where-Object { $_ -like "fpr:*" } | ForEach-Object { $_.Split(":")[9] }
    $out = & $gpg.Source --homedir $home_ --batch --status-fd 1 --verify "$tmp\$zipName.asc" "$tmp\$zipName"
    $ErrorActionPreference = "Stop"
    if ($fprs -notcontains $Fingerprint) { throw "Imported key fingerprint does not match the expected $Fingerprint" }
    if (-not ($out | Where-Object { "$_" -match "^\[GNUPG:\] VALIDSIG $Fingerprint" })) { throw "GPG signature verification FAILED for $zipName" }
    Write-Host "GPG signature OK (key $Fingerprint)"
} else {
    Write-Warning "Signature verification skipped."
}

$dest = Join-Path $root "cli"
if (Test-Path "$dest\cryptomator-cli") { Remove-Item -Recurse -Force "$dest\cryptomator-cli" }
New-Item -ItemType Directory -Force $dest | Out-Null
Expand-Archive "$tmp\$zipName" -DestinationPath $dest -Force
Write-Host "Extracted to $dest\cryptomator-cli"
