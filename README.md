# VaultMount

**Open a Cryptomator vault as a regular Windows drive letter. One window, a password, a drive.**

[עברית](README.he.md)

VaultMount is a small, portable front-end for the official, open-source
[Cryptomator](https://cryptomator.org) engine. It does not implement any encryption of its own:
the unmodified `cryptomator-cli` (bundled, GPG-verified) decrypts the vault and mounts it through
WinFsp. VaultMount adds the part people actually interact with:

- a single window: vault folder, drive letter, password, **Unlock**
- the vault appears as a normal drive (`V:`), the app lives in the tray
- auto-lock after N idle minutes, on Win+L, on sleep, and when the vault's drive is unplugged
- remember password in Windows Credential Manager, unlock at startup, start with Windows
- portable: settings travel in `config.json` next to the exe, relative vault paths, nearby-vault detection,
  and a WebDAV fallback when WinFsp is not installed on the computer
- create new vaults (format 8, fully compatible), Cryptomator-compatible recovery keys, change or reset password
- English and Hebrew UI

Developed by Amir Yahud, software developer.

## Install / use

1. Download the portable zip from Releases and extract it anywhere (an external drive is fine).
2. Install [WinFsp](https://winfsp.dev) once (2 MB, needs admin). Without it VaultMount still works in
   WebDAV mode, which is slower and limited to files of about 47 MB on a stock Windows.
3. Run `VaultMount.exe`, choose the vault folder (or create one in the *New vault* tab), type the password, Unlock.

Portable layout that works on any PC with no setup:

```
E:\
├── VaultMount\     VaultMount.exe, _internal, cryptomator-cli, config.json
└── MyVault\        vault.cryptomator, masterkey.cryptomator, d\
```

The vault next to the app folder is detected automatically.

Command line:

```
VaultMount.exe --vault "D:\MyVault" --letter V --auto --password-env VAULT_PW
VaultMount.exe --create-vault "D:\NewVault" --password-env VAULT_PW     (exit code 0 = created)
```

`--password-env` is for scripts and tests only; environment variables are visible to other processes of the same user.

## Security

See [SECURITY.md](SECURITY.md) for the threat model and how the password is handled. In short: the
password goes to cryptomator-cli through stdin, never a command line, never a file. The encryption
is Cryptomator's, unchanged. The bundled CLI is verified against Cryptomator's release signing key.

## Build from source

```
pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File build.ps1      # fetches + GPG-verifies cryptomator-cli, builds dist\VaultMount\
python tests\test_vaultformat.py                        # unit tests (no mounting)
python tests\e2e_test.py                                # creates a vault, mounts it via cryptomator-cli in both modes
```

Run from source with `python app\main.py`. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Repository layout

| Path | What |
|---|---|
| `app/main.py` | entry point and command-line handling |
| `app/vaultmount/ui.py` | the window: Unlock / New vault / Tools / About, tray, watchdog |
| `app/vaultmount/mount.py` | runs cryptomator-cli, unlock / lock, error translation |
| `app/vaultmount/winapi.py` | job object, Ctrl+C delivery, idle time, session/power/device events, drives |
| `app/vaultmount/vaultformat.py` | create vaults, key file, change/reset password, vault inspection |
| `app/vaultmount/recovery.py` | Cryptomator-compatible 44-word recovery keys |
| `app/vaultmount/paths.py`, `i18n.py`, `log.py`, `update.py`, `tray.py` | config/portable paths, translations, logging, update check, icon |
| `tools/get-cli.ps1` | download + GPG-verify cryptomator-cli |
| `tests/` | unit and end-to-end tests |
| `installer/VaultMount.iss` | Inno Setup script (optional installer that can bundle WinFsp) |
| `.github/workflows/build.yml` | CI: lint, tests, build, release artifact |
| `docs/HANDOFF.md` | design notes and hard-won lessons for maintainers (and AI assistants) |

## License

GPL-3.0, see [LICENSE](LICENSE). Third-party components and their licenses are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Cryptomator is a trademark of Skymatic GmbH;
VaultMount is an independent project and is not affiliated with Skymatic.
