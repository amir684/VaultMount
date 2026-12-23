# winget manifest (template)

After the first GitHub release, submit a manifest to https://github.com/microsoft/winget-pkgs.
`wingetcreate new <release zip or installer URL>` generates the three YAML files; fill in:

- PackageIdentifier: `AmirYahud.VaultMount`
- Installer: the Inno Setup `VaultMount-<version>-setup.exe` from the release (portable zips need the `portable` type)
- InstallerSha256: from `Get-FileHash`
- License: GPL-3.0, LicenseUrl: the repo LICENSE
- Tags: cryptomator, encryption, vault, winfsp

Keep the manifest in sync with `APP_VERSION` in `app/vaultmount/__init__.py`.
