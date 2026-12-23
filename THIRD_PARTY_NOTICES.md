# Third-party notices

VaultMount is licensed under GPL-3.0 (see LICENSE). It bundles or depends on:

| Component | Author | License | Role |
|---|---|---|---|
| cryptomator-cli, cryptofs, cryptolib, fuse-nio-adapter, webdav-nio-adapter | Skymatic GmbH (Cryptomator) | GPLv3 / AGPLv3 | all encryption and mounting; shipped unmodified in `cryptomator-cli/` with its own LICENSE.txt and bundled Java runtime |
| 4096words_en.txt (recovery-key word list) | Skymatic GmbH (Cryptomator) | GPLv3 | `app/vaultmount/4096words_en.txt`, needed for recovery keys compatible with the official app |
| WinFsp | Bill Zissimopoulos | GPLv3 with FLOSS exception | user-space file system driver, installed separately by the user |
| Python, tkinter / Tcl/Tk | PSF, Tcl core team | PSF / BSD | runtime and UI |
| pystray | Moses Palmér | LGPL-3.0 | tray icon |
| Pillow | Jeffrey A. Clark and contributors | MIT-CMU (HPND) | icon drawing |
| keyring, pywin32-ctypes | Jason R. Coombs and contributors | MIT | Windows Credential Manager access |
| cryptography | PyCA | Apache-2.0 / BSD-3 | AES Key Wrap, CMAC, AES-GCM, AES-CTR for vault creation |
| PyInstaller | PyInstaller team | GPL-2.0 with bootloader exception | packaging |

Cryptomator is a registered trademark of Skymatic GmbH. VaultMount is an independent project and
is not affiliated with or endorsed by Skymatic.
