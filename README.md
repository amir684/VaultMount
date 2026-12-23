<div align="center">

<img src="app/vaultmount.ico" width="72" alt="VaultMount icon">

# VaultMount

**Open a Cryptomator vault as a regular Windows drive letter.<br>One window, a password, a drive.**

[![Latest release](https://img.shields.io/github/v/release/amir684/VaultMount?label=download&color=2ea44f)](https://github.com/amir684/VaultMount/releases/latest)
[![Build](https://github.com/amir684/VaultMount/actions/workflows/build.yml/badge.svg)](https://github.com/amir684/VaultMount/actions/workflows/build.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
![Windows 10/11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6)
![Portable](https://img.shields.io/badge/portable-no%20install-orange)

[**Download**](https://github.com/amir684/VaultMount/releases/latest) · [עברית](README.he.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

<img src="docs/screenshots/unlock-en.png" width="560" alt="VaultMount main window: vault folder, drive letter, password, Unlock">

</div>

VaultMount is a small, portable front-end for the official, open-source
[Cryptomator](https://cryptomator.org) engine. It does not implement any encryption of its own:
the unmodified `cryptomator-cli` (bundled, GPG-verified) decrypts the vault and mounts it through
WinFsp. VaultMount adds the part people actually interact with.

## Features

- **One window**: vault folder, drive letter, password, **Unlock**. The vault appears as a normal drive (`V:`) and the app sits in the tray.
- **Locks itself**: after N idle minutes, on Win+L, on sleep, and when the drive holding the vault is unplugged.
- **Convenience when you want it**: remember the password in Windows Credential Manager, unlock at startup, start with Windows.
- **Truly portable**: settings travel in `config.json` next to the exe, vault paths are relative, a vault next to the app folder is found automatically, and there is a WebDAV fallback for PCs without WinFsp.
- **Vault tools**: create new vaults (format 8, the same format the official apps use), 44-word recovery keys in Cryptomator's format, change the password, reset it with the recovery key.
- **Clear errors**: Cryptomator Hub vaults, old or future vault formats and missing key files are detected and explained instead of failing silently.
- **English and Hebrew UI.**
- **No telemetry.** The only network request is an optional update check against GitHub Releases, which you can turn off.

<table>
<tr>
<td><img src="docs/screenshots/new-vault-en.png" alt="New vault tab"></td>
<td><img src="docs/screenshots/tools-en.png" alt="Tools tab: recovery key, change and reset password"></td>
</tr>
<tr>
<td align="center"><sub>Create a vault</sub></td>
<td align="center"><sub>Recovery key, change or reset password</sub></td>
</tr>
</table>

## Why VaultMount?

Cryptomator's desktop app is excellent, but it is a full application with its own install,
a vault list, settings dialogs and a Java runtime. If all you want is *"type a password, get a drive"*,
especially from a USB stick on someone else's computer, VaultMount is that and nothing more.

| | VaultMount | Cryptomator desktop |
|---|---|---|
| Encryption engine | Cryptomator's own (`cryptomator-cli`, unmodified) | Cryptomator |
| Install needed | No, extract and run (WinFsp recommended) | Yes |
| Runs from a USB drive with its settings | Yes | No |
| Vault format | 8 (fully compatible both ways) | 8 |
| Platforms | Windows | Windows, macOS, Linux, mobile |

VaultMount and Cryptomator can open the same vaults. You can switch between them at any time.

## Install and use

1. [Download](https://github.com/amir684/VaultMount/releases/latest) `VaultMount-portable-win-x64.zip` and extract it anywhere (an external drive is fine).
2. Install [WinFsp](https://winfsp.dev) once (2 MB, needs admin). Without it VaultMount still works in
   WebDAV mode, which is slower and limited to files of about 47 MB on a stock Windows.
3. Run `VaultMount.exe`, choose the vault folder (or create one in the *New vault* tab), type the password, **Unlock**.

> **Windows SmartScreen** may say it "protected your PC" the first time, because the exe is not
> code-signed yet. Click *More info* → *Run anyway*. Every release is built from this repository by
> [GitHub Actions](https://github.com/amir684/VaultMount/actions), so you can check exactly what went into it.

Portable layout that works on any PC with no setup:

```
E:\
├── VaultMount\     VaultMount.exe, _internal, cryptomator-cli, config.json
└── MyVault\        vault.cryptomator, masterkey.cryptomator, d\
```

### Command line

```
VaultMount.exe --vault "D:\MyVault" --letter V --auto --password-env VAULT_PW
VaultMount.exe --create-vault "D:\NewVault" --password-env VAULT_PW     (exit code 0 = created)
```

`--password-env` is for scripts and tests only; environment variables are visible to other processes of the same user.

## FAQ

**Is my data safe if VaultMount has a bug?**
VaultMount never reads or writes your encrypted files itself. Mounting, encryption and decryption are
done by Cryptomator's own `cryptomator-cli`. VaultMount's code only touches vault files when you create a
vault or change its password, and those operations are covered by tests against the format.

**Where is my password stored?**
Nowhere, unless you tick *Remember password*; then it is in Windows Credential Manager. It is passed
to cryptomator-cli through stdin, never on a command line, in a log or in `config.json`. See [SECURITY.md](SECURITY.md).

**Does it work with Cryptomator Hub vaults?**
No. Hub vaults need the Hub server to unlock; VaultMount detects them and tells you so.

**macOS or Linux?**
Not at the moment. The window and tray code are Windows-specific.

## Security

See [SECURITY.md](SECURITY.md) for the threat model and how the password is handled. In short: the
password goes to cryptomator-cli through stdin, never a command line, never a file. The encryption
is Cryptomator's, unchanged. The bundled CLI is verified against Cryptomator's release signing key.
Please report vulnerabilities privately as described there.

## Build from source

```
pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File build.ps1      # fetches + GPG-verifies cryptomator-cli, builds dist\VaultMount\
python tests\test_vaultformat.py                        # unit tests (no mounting)
python tests\e2e_test.py                                # creates a vault, mounts it via cryptomator-cli in both modes
```

Run from source with `python app\main.py`. Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

<details>
<summary>Repository layout</summary>

| Path | What |
|---|---|
| `app/main.py` | entry point and command-line handling |
| `app/vaultmount/ui.py` | the window: Unlock / New vault / Tools / About, tray, watchdog |
| `app/vaultmount/mount.py` | runs cryptomator-cli, unlock / lock, error translation |
| `app/vaultmount/winapi.py` | job object, Ctrl+C delivery, idle time, session/power/device events, drives |
| `app/vaultmount/vaultformat.py` | create vaults, key file, change/reset password, vault inspection |
| `app/vaultmount/recovery.py` | 44-word recovery keys in Cryptomator's format |
| `app/vaultmount/paths.py`, `i18n.py`, `log.py`, `update.py`, `tray.py` | config/portable paths, translations, logging, update check, icon |
| `tools/get-cli.ps1` | download + GPG-verify cryptomator-cli |
| `tests/` | unit and end-to-end tests |
| `installer/VaultMount.iss` | Inno Setup script (optional installer that can bundle WinFsp) |
| `.github/workflows/build.yml` | CI: lint, tests, build, release on tag |
| `docs/HANDOFF.md` | design notes and hard-won lessons for maintainers (and AI assistants) |

</details>

## License

GPL-3.0, see [LICENSE](LICENSE). Third-party components and their licenses are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Cryptomator is a trademark of Skymatic GmbH;
VaultMount is an independent project and is not affiliated with or endorsed by Skymatic.

Developed by Amir Yahud. If VaultMount is useful to you, a ⭐ on GitHub helps other people find it.
