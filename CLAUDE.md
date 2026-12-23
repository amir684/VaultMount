# VaultMount: notes for Claude Code

Read `docs/HANDOFF.md` first. It holds the design and every non-obvious lesson (Ctrl+C delivery,
job objects, cryptomator-cli quirks, vault format details). This file is the short version.

## Ground rules from the owner (Amir Yahud)
- Do not push to GitHub or add a remote unless Amir asks in that session.
- Never test against the real vault `D:\AmirProjects`. Create a throw-away vault with
  `vaultformat.create_vault` or use `tests/e2e_test.py`, which does that for you.
- Do heavy work (builds, tests) on `C:` and copy results to the `D:` drive at the end; `D:` is a
  slow removable exFAT drive that has disconnected mid-build before. git needs
  `safe.directory` for it.
- Reply to Amir in Hebrew; code, comments, commit messages and docs in English.

## Working on it
- Run from source: `python app\main.py`. Lint: `ruff check app tests`.
- Tests: `python tests\test_vaultformat.py` then `python tests\e2e_test.py` (needs WinFsp,
  free `T:` and `W:`). Before any test that mounts, the shell must re-enable Ctrl+C for children
  (`ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)`); the test scripts do it.
- Build: `powershell -ExecutionPolicy Bypass -File build.ps1` -> `dist\VaultMount\` (onedir; never onefile).
- Deploy for the owner: robocopy `dist\VaultMount` to `D:\VaultMount` with `/MIR`, then write `{}`
  into `D:\VaultMount\config.json` only if you intend to reset settings (normally leave it).
- Sync repo copies: commit on `C:`, then `git -C D:/VaultMount-src pull --ff-only C:/Users/r-d/VaultMount-src main`.

## Invariants
- VaultMount never touches encryption at runtime; mounting is always the unmodified cryptomator-cli.
- Passwords go to the CLI via stdin only; never on a command line, in logs, or in config files.
- Every UI string passes through `tr()` and has a Hebrew entry in `i18n.py`.
- Bump `APP_VERSION` in `app/vaultmount/__init__.py`, `pyproject.toml` and `installer/VaultMount.iss` together; add a `CHANGELOG.md` line.
