r"""End-to-end test, run from source:  python tests\e2e_test.py
Creates a vault with vaultformat, then unlocks/locks it through cryptomator-cli with both mounters.
Needs cli\cryptomator-cli (tools\get-cli.ps1) and a free T: and W: drive letter."""
import ctypes
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)   # children must be able to receive Ctrl+C
from vaultmount import vaultformat as vf
from vaultmount.mount import Mount
from vaultmount.paths import find_cli
from vaultmount.winapi import drive_exists, winfsp_installed

cli = find_cli({})
assert cli, "cryptomator-cli not found; run tools\\get-cli.ps1"
tmp = tempfile.mkdtemp(prefix="vaultmount-test-")
vault = os.path.join(tmp, "TestVault")
failures = 0

def check(cond, what):
    global failures
    print(("PASS " if cond else "FAIL ") + what)
    failures += 0 if cond else 1

try:
    vf.create_vault(vault, "test-password-1")
    check(set(os.listdir(vault)) == {"d", "masterkey.cryptomator", "vault.cryptomator"}, "vault skeleton created")
    ek, mk = vf.unlock_masterkey(vault, "test-password-1")
    h = vf.hash_directory_id(ek, mk, "")
    check(os.path.isdir(os.path.join(vault, "d", h[:2], h[2:])), "root directory hash matches")
    try:
        vf.unlock_masterkey(vault, "wrong"); check(False, "wrong password rejected by unlock_masterkey")
    except ValueError:
        check(True, "wrong password rejected by unlock_masterkey")

    modes = ["winfsp", "webdav"] if winfsp_installed() else ["webdav"]
    # Windows Server (e.g. GitHub's runners) has no WebClient service, so WebDAV mounts cannot work there.
    if os.environ.get("VAULTMOUNT_E2E_SKIP_WEBDAV") == "1" and "winfsp" in modes:
        modes.remove("webdav")
        print("SKIP [webdav] (VAULTMOUNT_E2E_SKIP_WEBDAV=1)")
    for mode, letter in zip(modes, ["T", "W"]):
        m = Mount(cli, mode)
        ok, msg = m.unlock(vault, letter, "wrong-password")
        check(not ok and "Wrong password" in msg, f"[{mode}] CLI rejects wrong password ({msg})")
        t = time.time(); ok, msg = m.unlock(vault, letter, "test-password-1")
        check(ok, f"[{mode}] unlock: {msg} ({time.time()-t:.1f}s)")
        if ok:
            os.makedirs(f"{letter}:\\sub", exist_ok=True)
            with open(f"{letter}:\\sub\\a.txt", "w") as f: f.write("hello")
            check(open(f"{letter}:\\sub\\a.txt").read() == "hello", f"[{mode}] write + read back")
            t = time.time(); m.lock()
            check(not drive_exists(letter) and not m.alive, f"[{mode}] lock ({time.time()-t:.1f}s)")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("\n%d failure(s)" % failures)
sys.exit(1 if failures else 0)
