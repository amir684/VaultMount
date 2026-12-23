# Builds the portable app folder:  dist\VaultMount\  (VaultMount.exe, _internal, cryptomator-cli, config.json)
# Requirements: Python 3.11+ and  pip install -r requirements.txt
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
if (-not (Test-Path "$root\cli\cryptomator-cli\cryptomator-cli.exe")) {
    Write-Host "cryptomator-cli not found, fetching and verifying it..."
    & powershell -NoProfile -ExecutionPolicy Bypass -File "$root\tools\get-cli.ps1"
}
if (-not (Test-Path "$root\app\vaultmount.ico")) { python "$root\app\make_icon.py" }
python -m PyInstaller --noconfirm --clean --noconsole --onedir --name VaultMount `
    --icon "$root\app\vaultmount.ico" `
    --paths "$root\app" `
    --add-data "$root\app\vaultmount.ico;." `
    --add-data "$root\app\vaultmount\4096words_en.txt;vaultmount" `
    --hidden-import keyring.backends.Windows --collect-submodules pystray `
    --distpath "$root\dist" --workpath "$root\build" --specpath "$root\build" `
    "$root\app\main.py"
Copy-Item -Recurse -Force "$root\cli\cryptomator-cli" "$root\dist\VaultMount\cryptomator-cli"
# an (empty) config.json next to the exe makes the app portable: settings travel with the folder
Set-Content -Path "$root\dist\VaultMount\config.json" -Value "{}" -Encoding ascii
Copy-Item "$root\LICENSE" "$root\dist\VaultMount\LICENSE.txt"
Copy-Item "$root\THIRD_PARTY_NOTICES.md" "$root\dist\VaultMount\THIRD_PARTY_NOTICES.txt" -ErrorAction SilentlyContinue
Write-Host "Done: $root\dist\VaultMount\VaultMount.exe"
