"""Runs cryptomator-cli: unlock (mount), lock (Ctrl+C, wait, kill), error translation."""
import os
import subprocess
import sys
import threading
import time

from .log import log
from .paths import app_dir, is_vault
from .winapi import NO_WINDOW, cleanup_stale_webdav, drive_exists, net_use_delete, winfsp_installed

MOUNTERS = {
    # drive letter via the WinFsp driver (fast, no limits; WinFsp must be installed once, needs admin)
    "winfsp": "org.cryptomator.frontend.fuse.mount.WinFspMountProvider",
    # drive letter via Windows' built-in WebDAV client (nothing to install; slower, and on a stock
    # Windows files over ~47 MB fail until HKLM\\...\\WebClient\\Parameters\\FileSizeLimitInBytes is raised)
    "webdav": "org.cryptomator.frontend.webdav.mount.WindowsMounter",
}
MOUNT_TIMEOUT = 40      # seconds to wait for the drive to appear
UNMOUNT_TIMEOUT = 15    # seconds to wait for the drive to disappear after Ctrl+C


def choose_mode(cfg):
    """'winfsp' when the driver is there, else 'webdav'. config.json may force one with "mounter"."""
    forced = (cfg.get("mounter") or "auto").lower()
    if forced in MOUNTERS:
        return forced
    return "winfsp" if winfsp_installed() else "webdav"


def helper_command(pid):
    if getattr(sys, "frozen", False):
        return [sys.executable, "--ctrlc", str(pid)]
    return [sys.executable, os.path.join(app_dir(), "main.py"), "--ctrlc", str(pid)]


def spawn_ctrl_c_helper(pid):
    return subprocess.run(helper_command(pid), creationflags=NO_WINDOW, timeout=15).returncode


def friendly_error(output):
    if "InvalidPassphraseException" in output:
        return "Wrong password."
    if "WinFsp" in output and ("not found" in output or "UnsatisfiedLink" in output):
        return "WinFsp does not seem to be installed."
    if "NoSuchFileException" in output or "vault.cryptomator" in output:
        return "This folder does not look like a Cryptomator vault."
    noise = ("Enter value for", "The service cryptomator-cli", "[main] INFO", "\tat ", "WARNING:")
    tail = [l for l in output.strip().splitlines() if l.strip() and not l.startswith(noise)]
    if tail:
        return "cryptomator-cli reported:\n" + "\n".join(tail[-6:])
    if "has been stopped" in output:
        return "The cryptomator-cli process stopped."
    return "No details were reported by cryptomator-cli."


class Mount:
    """Owns one cryptomator-cli process and its mount."""

    def __init__(self, cli_path, mode="winfsp"):
        self.cli = cli_path
        self.mode = mode
        self.proc = None
        self.letter = None
        self.vault = None
        self.output = ""
        self._reader = None

    @property
    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def mounted(self):
        return self.alive and self.letter is not None and drive_exists(self.letter)

    def _read_output(self):
        for line in self.proc.stdout:
            self.output += line

    def unlock(self, vault, letter, password, volume_name=None):
        """Blocking. Returns (ok: bool, message: str)."""
        if not is_vault(vault):
            return False, "This folder does not look like a Cryptomator vault."
        if drive_exists(letter) and not (self.mode == "webdav" and cleanup_stale_webdav(letter)):
            return False, f"Drive {letter}: is already in use."
        self.output = ""
        self.letter = letter
        self.vault = vault
        args = [self.cli, "unlock", "--password:stdin", f"--mounter={MOUNTERS[self.mode]}",
                f"--mountPoint={letter}:",
                f"--volumeName={volume_name or os.path.basename(os.path.normpath(vault))}",
                vault]
        log.info("unlock %s -> %s: (%s)", vault, letter, self.mode)
        self.proc = subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        self._reader = threading.Thread(target=self._read_output, daemon=True)
        self._reader.start()
        try:
            self.proc.stdin.write(password + "\n")   # stdin only: never on the command line
            self.proc.stdin.flush()
            self.proc.stdin.close()
        except OSError:
            pass
        deadline = time.time() + MOUNT_TIMEOUT
        while time.time() < deadline:
            if drive_exists(letter):
                log.info("mounted on %s:", letter)
                return True, f"Mounted on {letter}:" + (" (WebDAV mode)" if self.mode == "webdav" else "")
            if self.proc.poll() is not None:
                time.sleep(0.3)             # let the reader thread drain the output
                out = self.output
                self.kill()                 # forget the dead process so the watchdog stays quiet
                msg = friendly_error(out)
                log.warning("unlock failed: %s", msg.replace("\n", " | "))
                return False, msg
            time.sleep(0.25)
        log.error("unlock timed out; output: %s", self.output.replace("\n", " | ")[-800:])
        self.kill()
        if self.mode == "webdav":
            return False, ("Timed out waiting for the drive to appear.\n"
                           "WebDAV mode needs the Windows 'WebClient' service. Installing WinFsp avoids this.")
        return False, "Timed out waiting for the drive to appear."

    def lock(self):
        """Blocking. Graceful Ctrl+C, wait for unmount, then make sure the process is gone."""
        if self.proc is None:
            return
        log.info("lock %s:", self.letter)
        if self.alive:
            try:
                spawn_ctrl_c_helper(self.proc.pid)
            except Exception as e:
                log.warning("ctrl-c helper failed: %s", e)
            deadline = time.time() + UNMOUNT_TIMEOUT
            while time.time() < deadline and self.letter and drive_exists(self.letter):
                time.sleep(0.25)
            try:                            # the CLI unmounts promptly but does not exit on its own
                self.proc.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                pass
        self.kill()

    def kill(self):
        if self.proc is not None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                           capture_output=True, creationflags=NO_WINDOW)
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        if self.mode == "webdav" and self.letter and drive_exists(self.letter):
            net_use_delete(self.letter)      # a killed WebDAV server leaves the mapping behind
        self.proc = None
        self.letter = None
        self.vault = None
