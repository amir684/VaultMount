# VaultMount: design notes and lessons learned

For whoever picks this up next, human or AI assistant. Read this before changing `mount.py`,
`winapi.py` or `vaultformat.py`. Everything here was learned the hard way on 2026-12-23.

## What this is

A one-window Windows front-end that unlocks a Cryptomator vault to a drive letter. The owner,
Amir Yahud, disliked the official UI and wanted "password -> drive", portable from an external
drive, with no setup on foreign computers. Later goal: a public GitHub repo that many people use.
Android is explicitly out of scope for now (no drive letters there; the only option is a
DocumentsProvider, a separate project).

## Architecture in one paragraph

`main.py` parses args and starts `ui.App`. `App` runs `mount.Mount`, which launches the official
`cryptomator-cli.exe unlock` as a child process with the password on stdin and waits for the
drive letter to appear. Locking sends Ctrl+C to the CLI's hidden console through a helper
process (`VaultMount.exe --ctrlc PID`), waits for the drive to vanish, then kills the process
tree. `winapi.py` holds every Win32 detail. `vaultformat.py` creates vaults and manages the key
file, the only cryptography in the project; `recovery.py` encodes Cryptomator-compatible
recovery keys. No encryption happens in VaultMount at runtime.

## Hard-won facts about cryptomator-cli (0.7.1)

- Windows build exists on GitHub Releases (`cryptomator-cli-<ver>-win-x64.zip`), jpackage app
  image with a bundled JRE but **no `java.exe`**: you cannot bypass the launcher.
- The launcher spawns a second `cryptomator-cli.exe` (the JVM). Always kill with `taskkill /T`.
- `list-mounters` on Windows: `WinFspMountProvider`, `WinFspNetworkMountProvider`,
  `webdav...WindowsMounter`, `webdav...FallbackMounter`.
- Mount takes about 2 s (WinFsp) or 3 to 7 s (WebDAV). Wrong password: exits with code 1 in
  about 1.5 s and prints `InvalidPassphraseException`.
- **Ctrl+C unmounts cleanly but the process never exits afterwards.** Wait for the drive letter to
  disappear, give it 1.5 s, then kill the tree. Killing it hard *without* Ctrl+C is also safe
  with WinFsp (the driver removes the volume when the process dies). With WebDAV a hard kill
  leaves a dangling `net use` mapping; `net_use_delete` / `cleanup_stale_webdav` handle it.
- The CLI cannot create vaults. That is why `vaultformat.py` exists.
- WebDAV mode depends on the Windows `WebClient` service and on
  `HKLM\SYSTEM\CurrentControlSet\Services\WebClient\Parameters\FileSizeLimitInBytes`
  (default about 47 MB; the Cryptomator installer raises it to 0xFFFFFFFF).

## Hard-won facts about Windows

- Delivering Ctrl+C to another process: a **helper process** must `FreeConsole`,
  `AttachConsole(pid)`, `SetConsoleCtrlHandler(NULL, TRUE)` (protect itself),
  `GenerateConsoleCtrlEvent(CTRL_C_EVENT, 0)`, sleep 300 ms, `FreeConsole`.
- `CREATE_NEW_PROCESS_GROUP` **disables Ctrl+C** for the child and the flag is inherited by
  grandchildren. Never use it for the CLI. Also, a shell that runs with Ctrl+C disabled (the
  Claude Code Bash tool does) passes that state to every child: tests call
  `SetConsoleCtrlHandler(None, False)` first. In a GUI app started from Explorer this is a no-op.
- `CREATE_NO_WINDOW` gives the child its own hidden console, so Ctrl+C there never reaches us.
- Java treats Ctrl+Break as "print thread dump", not exit. Use Ctrl+C.
- Job object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`: assign **our own process** at startup
  (children inherit the job, no race). ctypes gotcha: declare `GetCurrentProcess.restype =
  c_void_p` and HANDLE argtypes, or the -1 pseudo-handle is truncated and
  `AssignProcessToJobObject` fails with error 6.
- Session lock / sleep / device removal: hidden top-level window (not message-only, which gets no
  broadcasts) + `WTSRegisterSessionNotification`; messages `WM_WTSSESSION_CHANGE`(7),
  `WM_POWERBROADCAST`(PBT_APMSUSPEND=4), `WM_DEVICECHANGE`(DBT_DEVICEREMOVECOMPLETE=0x8004).
- Idle time: `GetLastInputInfo`. Test hook: env `VAULTMOUNT_IDLE_OVERRIDE=<seconds>`.
- tkinter: never call `root.after` from a worker thread; post callables to a queue that the Tk
  thread drains (`App.post`). pystray runs detached in its own thread; stop it before `destroy`.
- PyInstaller: use **onedir**. onefile doubles startup time (4 to 6 s) and runs as two processes,
  which breaks "kill the app, children die" reasoning. Data files (`vaultmount.ico`,
  `4096words_en.txt`) go through `--add-data`; look them up via `paths.resource_path`.

## Vault format facts (format 8, verified against the official CLI)

- `masterkey.cryptomator`: scrypt(N=32768, r=8, p=1, 8-byte salt) -> KEK; `primaryMasterKey` and
  `hmacMasterKey` are RFC 3394 AES-key-wrapped 32-byte keys; `versionMac` = HMAC-SHA256(macKey,
  int32be(999)); `version` is 999.
- `vault.cryptomator`: JWT HS256 signed with encKey||macKey, header
  `{"kid":"masterkeyfile:masterkey.cryptomator","typ":"JWT","alg":"HS256"}`, payload
  `{"jti":uuid,"format":8,"cipherCombo":"SIV_GCM","shorteningThreshold":220}`.
- Root directory: `d/<2>/<30>` where the 32 chars are Base32(SHA1(AES-SIV(macKey||encKey, "")))
  with no associated data. The `cryptography` package's AESSIV refuses empty input, hence the
  hand-written S2V in `vaultformat.py`. Verified: reproduces the root folder of a vault made by
  another implementation.
- Backup naming like the official app: `masterkey.cryptomator.<first 4 bytes of SHA-256 hex,
  uppercase>.bkup` (checked against a real vault).
- Recovery key: 64 raw key bytes + low 2 bytes of CRC32 (little-endian, Guava `asBytes()`),
  encoded 12 bits/word with Cryptomator's `4096words_en.txt` -> 44 words. Algorithm copied from
  `RecoveryKeyFactory.java` / `WordEncoder.java`. Not yet cross-checked against a key produced by
  the official desktop app; do that once before advertising compatibility loudly.
- A Hub vault has `kid` starting with `hub+`; older vaults have no `vault.cryptomator`.

## Repository conventions

- Source of truth: the git repo (`D:\VaultMount-src` on the owner's external drive, mirrored in
  `C:\Users\r-d\VaultMount-src` for building). The owner asked to do heavy work on `C:` and copy
  the result to `D:` at the end. The deployed portable copy lives in `D:\VaultMount` next to the
  owner's real vault `D:\AmirProjects`, which must never be used for tests.
- The owner explicitly said: do **not** push to GitHub until they decide to. No remote is configured.
- `cli/` and `dist/` are gitignored; `tools/get-cli.ps1` fetches and GPG-verifies the CLI
  (key `5811 7AFA 1F85 B3EE C154 677D 615D 449F E6E6 A235`). Git's `gpg.exe` is MSYS: pass
  `--homedir /c/Users/...` style paths, and do not redirect its stderr in PowerShell 5.1.
- Tests: `tests/test_vaultformat.py` (fast) and `tests/e2e_test.py` (needs WinFsp, uses `T:` and
  `W:`). Both are plain scripts with exit codes, no pytest dependency.
- UI strings go through `tr()`; Hebrew lives in `i18n.py`. Keep both languages complete.
- Versions to bump together: `app/vaultmount/__init__.py`, `pyproject.toml`, `installer/VaultMount.iss`.

## Open items / ideas not done yet

- Code signing certificate (owner's task). Until then SmartScreen warns on other PCs.
- Set `GITHUB_REPO` in `__init__.py` after publishing; update checks switch on automatically.
- Cross-check a recovery key against the official desktop app once.
- Multiple vaults mounted at the same time (currently one `Mount`); mount to a folder instead of
  a drive letter; read-only mode (the CLI has no flag for it today).
- Portable drive hygiene: detect vault drive removal is done; maybe also warn when the app
  folder itself is on a removable drive and the user ticks "Remember password".
- Android: DocumentsProvider on top of cryptolib; weeks of work, separate repo.
