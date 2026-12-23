# VaultMount: notes for AI coding assistants

Read `docs/HANDOFF.md` first. It holds the design and every non-obvious lesson (Ctrl+C delivery,
job objects, cryptomator-cli quirks, vault format details). This file is the short version.

## Ground rules
- Never test against a real vault with real data. Create a throw-away vault with
  `vaultformat.create_vault` or use `tests/e2e_test.py`, which does that for you.
- Code, comments, commit messages and docs are in English. UI strings exist in English and Hebrew.
- If the repo sits on an exFAT or other removable drive, git needs `safe.directory` for it, and
  builds are better done on an internal disk.

## Working on it
- Run from source: `python app\main.py`. Lint: `ruff check app tests`.
- Tests: `python tests\test_vaultformat.py` then `python tests\e2e_test.py` (needs WinFsp,
  free `T:` and `W:`). Before any test that mounts, the shell must re-enable Ctrl+C for children
  (`ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)`); the test scripts do it.
- Build: `powershell -ExecutionPolicy Bypass -File build.ps1` -> `dist\VaultMount\` (onedir; never onefile).
- Release: push a `vX.Y.Z` tag; the GitHub Actions workflow tests, builds and attaches
  `VaultMount-portable-win-x64.zip` to the release.

## Invariants
- VaultMount never touches encryption at runtime; mounting is always the unmodified cryptomator-cli.
- Passwords go to the CLI via stdin only; never on a command line, in logs, or in config files.
- Every UI string passes through `tr()` and has a Hebrew entry in `i18n.py`.
- Bump `APP_VERSION` in `app/vaultmount/__init__.py`, `pyproject.toml` and `installer/VaultMount.iss` together; add a `CHANGELOG.md` line.
