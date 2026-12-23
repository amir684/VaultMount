# Changelog

## 1.1.2 (2026-12-23)
- First public release on GitHub.
- Update check enabled (GitHub Releases of amir684/VaultMount; can be turned off in About).
- CI publishes the portable zip to GitHub Releases on every version tag.

## 1.1.1 (2026-12-23)
- Fix: Ctrl+V / Ctrl+C / Ctrl+X / Ctrl+A now work in every text field under a Hebrew (non-Latin) keyboard layout; right-click edit menu added.

## 1.1.0 (2026-12-23)
- Code split into a package (`app/vaultmount/`): paths, winapi, mount, vaultformat, recovery, ui, i18n, update, log.
- New vault: shows a Cryptomator-compatible recovery key (44 words) after creation.
- Tools tab: show recovery key, change password, reset password with recovery key, open log folder.
- Detects unsupported vaults (Cryptomator Hub, older formats, future formats, missing key file) with a clear message.
- Rotating log file in %APPDATA%\VaultMount\logs (never contains passwords).
- Recent vaults dropdown.
- Auto-lock when the vault's drive is disconnected.
- Optional update check against GitHub Releases (disabled until GITHUB_REPO is set).
- Hebrew UI (About > Language).
- Proper window icon.
- CI workflow (lint, unit tests, GPG-verified CLI download, end-to-end mount test, build artifact).
- Inno Setup installer script and winget notes.

## 1.0.0 (2026-12-23)
- First version: unlock to a drive letter via cryptomator-cli + WinFsp, WebDAV fallback, tray icon,
  remember password (Credential Manager), start with Windows, auto-lock on idle / screen lock / sleep,
  portable config.json, nearby-vault detection, create new vaults, About tab.
