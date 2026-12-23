# Contributing

Thanks for helping. Short version:

1. **Set up:** Python 3.11+, `pip install -r requirements.txt ruff`, then
   `powershell -ExecutionPolicy Bypass -File tools\get-cli.ps1` (downloads and GPG-verifies cryptomator-cli).
2. **Run from source:** `python app\main.py`
3. **Test:** `python tests\test_vaultformat.py` (fast, no mounting) and `python tests\e2e_test.py`
   (needs WinFsp and free T: and W: drive letters).
4. **Lint:** `ruff check app tests`
5. **Build:** `powershell -ExecutionPolicy Bypass -File build.ps1` -> `dist\VaultMount\`

Guidelines

- VaultMount never touches encryption at runtime: mounting always goes through the unmodified
  cryptomator-cli. Keep it that way. The only crypto in this repo is vault/key-file creation in
  `vaultformat.py`, and anything you change there must still pass `tests/e2e_test.py`, which opens
  the created vault with the official CLI.
- Never log, print or persist passwords, keys or recovery words.
- UI strings go through `tr()`; add the Hebrew translation in `i18n.py` when you add a string.
- Bump `APP_VERSION` in `app/vaultmount/__init__.py`, `pyproject.toml` and `installer/VaultMount.iss`
  together, and add a line to `CHANGELOG.md`.
- One feature per pull request, with a note on how you tested it.
