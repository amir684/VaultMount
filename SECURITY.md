# Security

## What VaultMount is, and is not

VaultMount is a front-end. All encryption, decryption and drive mounting is performed by the
official, unmodified `cryptomator-cli` (cryptofs / cryptolib by Skymatic) and WinFsp. VaultMount
starts that process, passes it the password, shows a window and a tray icon, and locks on idle,
screen lock, sleep and drive removal. It also creates new vaults and manages the key file
(`app/vaultmount/vaultformat.py`): vault format 8, scrypt, AES Key Wrap, AES-SIV, HS256, and
Cryptomator-compatible recovery keys. Every vault it creates is verified in CI by unlocking it
with the official `cryptomator-cli`.

## Threat model

Protects against: anyone who gets the encrypted folder (cloud provider, lost drive, backup) and
does not have the password or the recovery key. That protection is Cryptomator's, unchanged.

Does **not** protect against: malware or another user running with your Windows account while
the vault is unlocked (the drive is plaintext to every process you run); keyloggers; memory
dumps of the running process; someone who tampers with the VaultMount or cryptomator-cli files
on a portable drive you left unattended ("evil maid"). The official Cryptomator app has the same
limits.

## How the password is handled

- Typed into the window, held in process memory, written once to cryptomator-cli's stdin.
  Never placed on a command line, never written to disk, never logged.
- "Remember password" stores it in the Windows Credential Manager of the current Windows user
  (DPAPI). It is per computer and per Windows account.
- `--password-env` exists for scripting and tests only. Environment variables are readable by
  other processes of the same user; do not use it interactively.
- Python cannot wipe strings from memory deterministically. Treat an unlocked session as sensitive.

## Supply chain

- `tools/get-cli.ps1` downloads cryptomator-cli from the official GitHub release and verifies the
  detached GPG signature against Cryptomator's published release key
  `5811 7AFA 1F85 B3EE C154 677D 615D 449F E6E6 A235` (https://docs.cryptomator.org/security/verify-installers/).
  The build fails if the signature or the key fingerprint does not match.
- Release artifacts are built by GitHub Actions from the tagged source. Compare the SHA-256 in the
  release notes before running a download.
- Update checks (opt-out in About) are a single anonymous GET to the GitHub Releases API. Nothing
  is ever downloaded or installed automatically.

## Reporting a vulnerability

Please do not open a public issue for security problems. Report them privately through
[GitHub's private vulnerability reporting](https://github.com/amir684/VaultMount/security/advisories/new)
(the repository's *Security* tab, *Report a vulnerability*). You will get an acknowledgement within a few
days. Issues in Cryptomator itself belong to https://github.com/cryptomator/cryptomator/security.
