"""VaultMount - a minimal Windows front-end for cryptomator-cli.

One window: vault folder, drive letter, password, Unlock. After unlocking the
vault appears as a normal drive (via WinFsp) and the app lives in the tray.
"""
import ctypes
import json
import os
import queue
import string
import subprocess
import sys
import threading
import time
import tkinter as tk
from ctypes import wintypes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # so `import vaultformat` works however we are launched
from tkinter import filedialog, messagebox, ttk

APP_NAME = "VaultMount"
APP_VERSION = "1.0.0"
APP_AUTHOR = "Amir Yahud"
MOUNTERS = {
    # drive letter via the WinFsp driver (fast, no limits; WinFsp must be installed once, needs admin)
    "winfsp": "org.cryptomator.frontend.fuse.mount.WinFspMountProvider",
    # drive letter via Windows' built-in WebDAV client (nothing to install; slower, and on a stock
    # Windows files over ~47 MB fail until HKLM\...\WebClient\Parameters\FileSizeLimitInBytes is raised)
    "webdav": "org.cryptomator.frontend.webdav.mount.WindowsMounter",
}
APPDATA_CONFIG = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME, "config.json")
MOUNT_TIMEOUT = 40      # seconds to wait for the drive to appear
UNMOUNT_TIMEOUT = 15    # seconds to wait for the drive to disappear after Ctrl+C

kernel32 = ctypes.windll.kernel32
# 64-bit HANDLEs must not be truncated to int (GetCurrentProcess() is the pseudo-handle -1)
kernel32.GetCurrentProcess.restype = ctypes.c_void_p
kernel32.CreateJobObjectW.restype = ctypes.c_void_p
kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
kernel32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]


class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", ctypes.c_uint32), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", ctypes.c_uint32),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", ctypes.c_uint32),
                ("SchedulingClass", ctypes.c_uint32)]


class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint64) for n in ("ReadOperationCount", "WriteOperationCount",
                "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION), ("IoInfo", _IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


def make_kill_on_close_job():
    """Put ourselves in a job that kills every process in it (the CLI and its JVM child)
    when our process goes away, so a crash never leaves the vault mounted behind."""
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
        return None
    if not kernel32.AssignProcessToJobObject(job, kernel32.GetCurrentProcess()):
        return None
    return job


_JOB = None  # created in main(); children we start inherit the job


# --------------------------------------------------------------------------- helpers
def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def config_file():
    """Portable mode: a config.json next to the exe (and writable) wins, so settings travel
    with the drive. Otherwise %APPDATA%\\VaultMount\\config.json."""
    portable = os.path.join(app_dir(), "config.json")
    if os.path.isfile(portable) and os.access(portable, os.W_OK):
        return portable
    return APPDATA_CONFIG


def load_config():
    try:
        with open(config_file(), encoding="utf-8") as f:
            return json.load(f) or {}
    except (OSError, ValueError):
        return {}


def save_config(cfg):
    path = config_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def resolve_vault_path(path):
    """Relative paths are taken from the app folder, so '..\\MyVault' works on any drive letter."""
    path = (path or "").strip()
    if not path:
        return ""
    if not os.path.isabs(path):
        path = os.path.join(app_dir(), path)
    return os.path.normpath(path)


def find_vault_nearby():
    """A vault folder sitting next to the app folder (portable layout: X:\\VaultMount + X:\\MyVault)."""
    parent = os.path.dirname(app_dir())
    try:
        for name in sorted(os.listdir(parent)):
            cand = os.path.join(parent, name)
            if os.path.isdir(cand) and is_vault(cand):
                return cand
    except OSError:
        pass
    return ""


def find_cli(cfg):
    candidates = [
        cfg.get("cli_path", ""),
        os.path.join(app_dir(), "cryptomator-cli", "cryptomator-cli.exe"),
        os.path.join(app_dir(), "..", "cli", "cryptomator-cli", "cryptomator-cli.exe"),
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return os.path.abspath(c)
    return None


def winfsp_installed():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\WinFsp") as k:
            winreg.QueryValueEx(k, "InstallDir")
            return True
    except OSError:
        return os.path.isdir(r"C:\Program Files (x86)\WinFsp")


def used_drive_letters():
    mask = kernel32.GetLogicalDrives()
    return {L for i, L in enumerate(string.ascii_uppercase) if mask & (1 << i)}


def free_drive_letters():
    used = used_drive_letters()
    return [L for L in string.ascii_uppercase[3:] if L not in used]  # D..Z


def is_vault(path):
    return os.path.isfile(os.path.join(path, "vault.cryptomator")) or \
        os.path.isfile(os.path.join(path, "masterkey.cryptomator"))


def drive_exists(letter):
    return letter in used_drive_letters()


def choose_mode(cfg):
    """'winfsp' when the driver is there, else 'webdav'. config.json may force one with "mounter"."""
    forced = (cfg.get("mounter") or "auto").lower()
    if forced in MOUNTERS:
        return forced
    return "winfsp" if winfsp_installed() else "webdav"


def net_use_delete(letter):
    subprocess.run(["net", "use", f"{letter}:", "/delete", "/y"], capture_output=True,
                   creationflags=subprocess.CREATE_NO_WINDOW)


def cleanup_stale_webdav(letter):
    """If X: is a leftover WebDAV mapping to localhost (our own earlier session), drop it."""
    if not letter or not drive_exists(letter):
        return False
    out = subprocess.run(["net", "use"], capture_output=True, text=True, errors="replace",
                         creationflags=subprocess.CREATE_NO_WINDOW).stdout
    for line in out.splitlines():
        if f" {letter}:" in f" {line}" and "localhost" in line.lower():
            net_use_delete(letter)
            return not drive_exists(letter)
    return False


def portable_vault_path(vault):
    """Store the vault relative to the app folder when both sit on the same drive,
    so the portable config keeps working when the drive letter changes."""
    try:
        if os.path.splitdrive(vault)[0].lower() == os.path.splitdrive(app_dir())[0].lower():
            rel = os.path.relpath(vault, app_dir())
            if not rel.startswith(".." + os.sep + ".." + os.sep + ".." + os.sep):   # keep it readable
                return rel
    except ValueError:
        pass
    return vault


def send_ctrl_c(pid):
    """Deliver Ctrl+C to the console of another process.

    Must run in a helper process: attaching to a console requires that we have
    none ourselves, and the event hits every process on that console.
    """
    kernel32.FreeConsole()
    if not kernel32.AttachConsole(int(pid)):
        return 2
    kernel32.SetConsoleCtrlHandler(None, True)      # don't interrupt ourselves
    ok = kernel32.GenerateConsoleCtrlEvent(0, 0)    # CTRL_C_EVENT, whole console
    time.sleep(0.3)                                 # let it dispatch
    kernel32.FreeConsole()
    return 0 if ok else 3


def spawn_ctrl_c_helper(pid):
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--ctrlc", str(pid)]
    else:
        cmd = [sys.executable, os.path.abspath(__file__), "--ctrlc", str(pid)]
    return subprocess.run(cmd, creationflags=subprocess.CREATE_NO_WINDOW, timeout=10).returncode


def friendly_error(output):
    if "InvalidPassphraseException" in output:
        return "Wrong password."
    if "WinFsp" in output and ("not found" in output or "UnsatisfiedLink" in output):
        return "WinFsp does not seem to be installed.\nInstall it from https://winfsp.dev"
    if "NoSuchFileException" in output or "vault.cryptomator" in output:
        return "This folder does not look like a Cryptomator vault."
    noise = ("Enter value for", "The service cryptomator-cli", "[main] INFO", "\tat ", "WARNING:")
    tail = [l for l in output.strip().splitlines() if l.strip() and not l.startswith(noise)]
    if tail:
        return "cryptomator-cli reported:\n" + "\n".join(tail[-6:])
    if "has been stopped" in output:
        return "The cryptomator-cli process stopped."
    return "No details were reported by cryptomator-cli."


# --------------------------------------------------------------------------- idle time
class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def idle_seconds():
    """Seconds since the last keyboard/mouse input in this session."""
    override = os.environ.get("VAULTMOUNT_IDLE_OVERRIDE")   # test hook only
    if override:
        return float(override)
    lii = _LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(lii)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0.0
    return ((kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF) / 1000.0


# --------------------------------------------------------------------------- session / power events
SESSION_EVENTS = queue.Queue()   # "session_lock" | "suspend", filled by the watcher thread
WM_WTSSESSION_CHANGE, WTS_SESSION_LOCK = 0x02B1, 7
WM_POWERBROADCAST, PBT_APMSUSPEND = 0x0218, 4


def session_watch_thread():
    """A hidden top-level window that receives 'Windows locked' and 'going to sleep' messages."""
    user32 = ctypes.windll.user32
    WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)
    user32.DefWindowProcW.restype = ctypes.c_ssize_t
    user32.DefWindowProcW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    user32.CreateWindowExW.restype = ctypes.c_void_p
    user32.CreateWindowExW.argtypes = [ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    kernel32.GetModuleHandleW.restype = ctypes.c_void_p

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [("style", ctypes.c_uint), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int), ("hInstance", ctypes.c_void_p), ("hIcon", ctypes.c_void_p),
                    ("hCursor", ctypes.c_void_p), ("hbrBackground", ctypes.c_void_p),
                    ("lpszMenuName", ctypes.c_wchar_p), ("lpszClassName", ctypes.c_wchar_p)]

    def wndproc(hwnd, msg, wparam, lparam):
        if msg == WM_WTSSESSION_CHANGE and wparam == WTS_SESSION_LOCK:
            SESSION_EVENTS.put("session_lock")
        elif msg == WM_POWERBROADCAST and wparam == PBT_APMSUSPEND:
            SESSION_EVENTS.put("suspend")
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    proc = WNDPROC(wndproc)            # keep a reference for the lifetime of the window
    wc = WNDCLASSW()
    wc.lpfnWndProc = proc
    wc.lpszClassName = "VaultMountWatch"
    wc.hInstance = kernel32.GetModuleHandleW(None)
    if not user32.RegisterClassW(ctypes.byref(wc)):
        return
    hwnd = user32.CreateWindowExW(0, "VaultMountWatch", "VaultMountWatch", 0, 0, 0, 0, 0,
                                  None, None, wc.hInstance, None)
    if not hwnd:
        return
    try:
        wtsapi = ctypes.windll.wtsapi32
        wtsapi.WTSRegisterSessionNotification.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        wtsapi.WTSRegisterSessionNotification(hwnd, 0)   # NOTIFY_FOR_THIS_SESSION
    except OSError:
        pass
    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))


# --------------------------------------------------------------------------- mount controller
class Mount:
    """Owns one cryptomator-cli process and its mount."""

    def __init__(self, cli_path, mode="winfsp"):
        self.cli = cli_path
        self.mode = mode
        self.proc = None
        self.letter = None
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
        if not os.path.isdir(vault) or not is_vault(vault):
            return False, "This folder does not look like a Cryptomator vault."
        if drive_exists(letter) and not (self.mode == "webdav" and cleanup_stale_webdav(letter)):
            return False, f"Drive {letter}: is already in use."
        self.output = ""
        self.letter = letter
        args = [self.cli, "unlock", "--password:stdin", f"--mounter={MOUNTERS[self.mode]}",
                f"--mountPoint={letter}:",
                f"--volumeName={volume_name or os.path.basename(os.path.normpath(vault))}",
                vault]
        self.proc = subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW)
        self._reader = threading.Thread(target=self._read_output, daemon=True)
        self._reader.start()
        try:
            self.proc.stdin.write(password + "\n")
            self.proc.stdin.flush()
            self.proc.stdin.close()
        except OSError:
            pass
        deadline = time.time() + MOUNT_TIMEOUT
        while time.time() < deadline:
            if drive_exists(letter):
                return True, f"Mounted on {letter}:" + (" (WebDAV mode)" if self.mode == "webdav" else "")
            if self.proc.poll() is not None:
                time.sleep(0.3)             # let the reader thread drain the output
                out = self.output
                self.kill()                 # forget the dead process so the watchdog stays quiet
                return False, friendly_error(out)
            time.sleep(0.25)
        self.kill()
        if self.mode == "webdav":
            return False, ("Timed out waiting for the drive to appear.\n"
                           "WebDAV mode needs the Windows 'WebClient' service. Installing WinFsp avoids this.")
        return False, "Timed out waiting for the drive to appear."

    def lock(self):
        """Blocking. Graceful Ctrl+C, wait for unmount, then make sure the process is gone."""
        if self.proc is None:
            return
        if self.alive:
            try:
                spawn_ctrl_c_helper(self.proc.pid)
            except Exception:
                pass
            deadline = time.time() + UNMOUNT_TIMEOUT
            while time.time() < deadline and self.letter and drive_exists(self.letter):
                time.sleep(0.25)
            # the CLI unmounts promptly but does not always exit; give it a moment, then kill
            try:
                self.proc.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                pass
        self.kill()

    def kill(self):
        if self.proc is not None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                           capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        if self.mode == "webdav" and self.letter and drive_exists(self.letter):
            net_use_delete(self.letter)      # a killed WebDAV server leaves the mapping behind
        self.proc = None
        self.letter = None


# --------------------------------------------------------------------------- tray icon
def make_icon_image(unlocked):
    from PIL import Image, ImageDraw
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    body = (34, 139, 34) if unlocked else (110, 110, 110)
    d.rounded_rectangle((12, 28, 52, 58), radius=6, fill=body)
    # shackle: closed when locked, swung open when unlocked
    if unlocked:
        d.arc((22, 4, 52, 34), start=180, end=360, fill=body, width=6)
        d.line((49, 19, 49, 28), fill=body, width=6)
    else:
        d.arc((17, 6, 47, 36), start=180, end=360, fill=body, width=6)
        d.line((20, 21, 20, 30), fill=body, width=6)
        d.line((44, 21, 44, 30), fill=body, width=6)
    d.ellipse((28, 38, 36, 46), fill=(255, 255, 255))
    return img


# --------------------------------------------------------------------------- GUI
class App:
    def __init__(self, args=None):
        self.args = args or {}
        self.cfg = load_config()
        self.cli = find_cli(self.cfg)
        self.mode = choose_mode(self.cfg)
        self.mount = Mount(self.cli, self.mode) if self.cli else None
        self.tray = None
        self.busy = False

        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.resizable(False, False)
        try:
            ttk.Style().theme_use("vista")
        except tk.TclError:
            pass
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._build_ui()
        self._load_fields()
        self._start_tray()
        threading.Thread(target=session_watch_thread, daemon=True).start()
        self.root.after(1500, self._watchdog)
        self.root.after(500, self._poll_session_events)
        self.root.after(200, self._startup_checks)

    # ---- UI construction
    def _build_ui(self):
        pad = {"padx": 8, "pady": 4}
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(sticky="nsew")
        f = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(f, text="  Unlock  ")
        self._build_new_vault_tab(pad)
        self._build_about_tab()

        ttk.Label(f, text="Vault folder").grid(row=0, column=0, sticky="w", **pad)
        self.vault_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.vault_var, width=42).grid(row=0, column=1, sticky="we", **pad)
        ttk.Button(f, text="Browse…", command=self.browse).grid(row=0, column=2, **pad)

        ttk.Label(f, text="Drive letter").grid(row=1, column=0, sticky="w", **pad)
        self.letter_var = tk.StringVar()
        self.letter_box = ttk.Combobox(f, textvariable=self.letter_var, width=5, state="readonly")
        self.letter_box.grid(row=1, column=1, sticky="w", **pad)

        ttk.Label(f, text="Password").grid(row=2, column=0, sticky="w", **pad)
        self.pw_var = tk.StringVar()
        self.pw_entry = ttk.Entry(f, textvariable=self.pw_var, show="•", width=42)
        self.pw_entry.grid(row=2, column=1, sticky="we", **pad)
        self.pw_entry.bind("<Return>", lambda e: self.toggle())

        opts = ttk.Frame(f)
        opts.grid(row=3, column=0, columnspan=3, sticky="w", padx=4)
        self.remember_var = tk.BooleanVar()
        self.auto_var = tk.BooleanVar()
        self.explorer_var = tk.BooleanVar(value=True)
        self.startup_var = tk.BooleanVar()
        ttk.Checkbutton(opts, text="Remember password (Windows Credential Manager)",
                        variable=self.remember_var, command=self._remember_changed).grid(row=0, column=0, sticky="w", padx=4)
        ttk.Checkbutton(opts, text="Unlock automatically when the app starts",
                        variable=self.auto_var).grid(row=1, column=0, sticky="w", padx=4)
        ttk.Checkbutton(opts, text="Open the drive in Explorer after unlocking",
                        variable=self.explorer_var).grid(row=2, column=0, sticky="w", padx=4)
        ttk.Checkbutton(opts, text="Start with Windows",
                        variable=self.startup_var, command=self._startup_changed).grid(row=3, column=0, sticky="w", padx=4)

        self.idle_lock_var = tk.BooleanVar(value=True)
        self.idle_minutes_var = tk.IntVar(value=15)
        self.session_lock_var = tk.BooleanVar(value=True)
        idle = ttk.Frame(opts)
        idle.grid(row=4, column=0, sticky="w")
        ttk.Checkbutton(idle, text="Lock after", variable=self.idle_lock_var).pack(side="left", padx=(4, 2))
        ttk.Spinbox(idle, from_=1, to=720, width=4, textvariable=self.idle_minutes_var).pack(side="left")
        ttk.Label(idle, text="minutes without keyboard or mouse activity").pack(side="left", padx=4)
        ttk.Checkbutton(opts, text="Lock when Windows is locked or goes to sleep",
                        variable=self.session_lock_var).grid(row=5, column=0, sticky="w", padx=4)

        bottom = ttk.Frame(f)
        bottom.grid(row=4, column=0, columnspan=3, sticky="we", pady=(10, 0))
        bottom.columnconfigure(0, weight=1)
        self.status_var = tk.StringVar(value=self._locked_text())
        ttk.Label(bottom, textvariable=self.status_var, foreground="#555").grid(row=0, column=0, sticky="w", padx=4)
        self.button = ttk.Button(bottom, text="Unlock", command=self.toggle, width=14)
        self.button.grid(row=0, column=1, sticky="e", padx=4)

    def _build_new_vault_tab(self, pad):
        f = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(f, text="  New vault  ")
        ttk.Label(f, text="Create in folder").grid(row=0, column=0, sticky="w", **pad)
        self.new_parent_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.new_parent_var, width=42).grid(row=0, column=1, sticky="we", **pad)
        ttk.Button(f, text="Browse…", command=self.browse_new_parent).grid(row=0, column=2, **pad)
        ttk.Label(f, text="Vault name").grid(row=1, column=0, sticky="w", **pad)
        self.new_name_var = tk.StringVar(value="MyVault")
        ttk.Entry(f, textvariable=self.new_name_var, width=42).grid(row=1, column=1, sticky="we", **pad)
        ttk.Label(f, text="Password").grid(row=2, column=0, sticky="w", **pad)
        self.new_pw_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.new_pw_var, show="•", width=42).grid(row=2, column=1, sticky="we", **pad)
        ttk.Label(f, text="Confirm password").grid(row=3, column=0, sticky="w", **pad)
        self.new_pw2_var = tk.StringVar()
        e = ttk.Entry(f, textvariable=self.new_pw2_var, show="•", width=42)
        e.grid(row=3, column=1, sticky="we", **pad)
        e.bind("<Return>", lambda ev: self.do_create())
        ttk.Label(f, foreground="#555", justify="left", wraplength=430,
                  text="Creates an empty, standard Cryptomator vault (format 8) that the official apps can open too. "
                       "The vault is a normal folder: put it on an external drive or in a cloud-synced folder.\n\n"
                       "There is no password recovery. Remember the password and keep a copy of "
                       "masterkey.cryptomator somewhere safe.").grid(row=4, column=0, columnspan=3, sticky="w", padx=8, pady=(8, 4))
        bottom = ttk.Frame(f)
        bottom.grid(row=5, column=0, columnspan=3, sticky="we", pady=(10, 0))
        bottom.columnconfigure(0, weight=1)
        self.new_status_var = tk.StringVar(value="")
        ttk.Label(bottom, textvariable=self.new_status_var, foreground="#555").grid(row=0, column=0, sticky="w", padx=4)
        self.create_button = ttk.Button(bottom, text="Create vault", command=self.do_create, width=14)
        self.create_button.grid(row=0, column=1, sticky="e", padx=4)

    def _build_about_tab(self):
        f = ttk.Frame(self.notebook, padding=16)
        self.notebook.add(f, text="  About  ")
        ttk.Label(f, text=f"{APP_NAME} {APP_VERSION}", font=("Segoe UI", 14, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(f, text="Open a Cryptomator vault as a regular drive letter. One window, a password, a drive.",
                  wraplength=520, justify="left").grid(row=1, column=0, sticky="w", pady=(2, 12))
        ttk.Label(f, text=f"Developed by {APP_AUTHOR}, software developer.",
                  font=("Segoe UI", 10, "bold")).grid(row=2, column=0, sticky="w")
        ttk.Label(f, justify="left", wraplength=520, foreground="#444",
                  text="I wanted a vault that opens with just a password and behaves like any other drive, "
                       "on my own computers and from a portable drive, without a complicated interface. "
                       "So I built this front-end on top of the official, open-source Cryptomator engine: "
                       "the encryption and the drive mounting are done by cryptomator-cli, unchanged. "
                       "This app only provides the simple window, the tray icon, auto-locking and vault creation."
                  ).grid(row=3, column=0, sticky="w", pady=(4, 12))
        ttk.Separator(f, orient="horizontal").grid(row=4, column=0, sticky="we", pady=4)
        ttk.Label(f, justify="left", foreground="#555", wraplength=520,
                  text="Built on: cryptomator-cli 0.7.1 and cryptofs/cryptolib by Skymatic (Cryptomator), "
                       "WinFsp by Bill Zissimopoulos.\n"
                       "License: GPL-3.0. Cryptomator components are GPLv3/AGPLv3.\n"
                       f"\u00a9 2026 {APP_AUTHOR}").grid(row=5, column=0, sticky="w", pady=(6, 0))

    def browse_new_parent(self):
        d = filedialog.askdirectory(title="Where should the new vault folder be created?",
                                    initialdir=self.new_parent_var.get() or os.path.dirname(app_dir()))
        if d:
            self.new_parent_var.set(os.path.normpath(d))

    def do_create(self):
        import vaultformat
        parent = self.new_parent_var.get().strip()
        name = self.new_name_var.get().strip()
        pw, pw2 = self.new_pw_var.get(), self.new_pw2_var.get()
        if not parent or not os.path.isdir(parent):
            messagebox.showerror(APP_NAME, "Please choose the folder in which to create the vault.")
            return
        if not name or any(c in name for c in '\\/:*?"<>|'):
            messagebox.showerror(APP_NAME, "Please enter a valid vault name (it becomes a folder name).")
            return
        if len(pw) < vaultformat.MIN_PASSWORD_LEN:
            messagebox.showerror(APP_NAME, f"The password must be at least {vaultformat.MIN_PASSWORD_LEN} characters long.")
            return
        if pw != pw2:
            messagebox.showerror(APP_NAME, "The two passwords do not match.")
            return
        target = os.path.join(parent, name)
        if os.path.exists(target) and os.listdir(target):
            messagebox.showerror(APP_NAME, f"{target}\nalready exists and is not empty.")
            return
        self.create_button.state(["disabled"])
        self.new_status_var.set("Creating…")
        self.root.update_idletasks()
        try:
            vaultformat.create_vault(target, pw)
        except Exception as e:
            self.new_status_var.set("")
            self.create_button.state(["!disabled"])
            messagebox.showerror(APP_NAME, f"Could not create the vault:\n{e}")
            return
        self.create_button.state(["!disabled"])
        self.new_status_var.set("Created " + target)
        self.new_pw_var.set("")
        self.new_pw2_var.set("")
        messagebox.showinfo(APP_NAME, f"Vault created:\n{target}\n\nYou can unlock it now with its password.")
        self.vault_var.set(target)
        self.pw_var.set("")
        self.notebook.select(0)
        self.pw_entry.focus_set()

    def _load_fields(self):
        vault = resolve_vault_path(self.args.get("vault") or self.cfg.get("vault", ""))
        if not vault or not os.path.isdir(vault):
            vault = find_vault_nearby() or vault
        self.vault_var.set(vault)
        self._refresh_letters(self.args.get("letter") or self.cfg.get("letter"))
        self.remember_var.set(bool(self.cfg.get("remember")))
        self.auto_var.set(bool(self.cfg.get("auto_unlock")))
        self.explorer_var.set(self.cfg.get("open_explorer", True))
        self.idle_lock_var.set(self.cfg.get("idle_lock", True))
        self.idle_minutes_var.set(int(self.cfg.get("idle_minutes", 15)))
        self.session_lock_var.set(self.cfg.get("session_lock", True))
        self.startup_var.set(os.path.isfile(self._startup_link()))
        parent = os.path.dirname(app_dir())
        self.new_parent_var.set(parent if os.access(parent, os.W_OK) else os.path.expanduser("~"))
        if self.remember_var.get():
            pw = self._keyring_get()
            if pw:
                self.pw_var.set(pw)
        env_pw = self.args.get("password_env")
        if env_pw and os.environ.get(env_pw):
            self.pw_var.set(os.environ[env_pw])

    def _refresh_letters(self, preferred=None):
        letters = free_drive_letters()
        self.letter_box["values"] = letters
        if preferred and preferred in letters:
            self.letter_var.set(preferred)
        elif letters:
            self.letter_var.set(letters[-1] if "V" not in letters else "V")

    def _save_fields(self):
        vault = resolve_vault_path(self.vault_var.get())
        self.cfg.update({
            "vault": portable_vault_path(vault) if config_file() != APPDATA_CONFIG else vault,
            "letter": self.letter_var.get(),
            "remember": self.remember_var.get(),
            "auto_unlock": self.auto_var.get(),
            "open_explorer": self.explorer_var.get(),
            "idle_lock": self.idle_lock_var.get(),
            "idle_minutes": self._idle_minutes(),
            "session_lock": self.session_lock_var.get(),
        })
        self.cfg.pop("cli_path", None)   # found next to the exe; a stored absolute path breaks on other drives
        save_config(self.cfg)

    # ---- keyring (Windows Credential Manager)
    def _keyring_key(self):
        return self.vault_var.get().strip().lower() or "default"

    def _keyring_get(self):
        try:
            import keyring
            return keyring.get_password(APP_NAME, self._keyring_key())
        except Exception:
            return None

    def _keyring_set(self, pw):
        try:
            import keyring
            keyring.set_password(APP_NAME, self._keyring_key(), pw)
        except Exception as e:
            messagebox.showwarning(APP_NAME, f"Could not store the password:\n{e}")

    def _keyring_delete(self):
        try:
            import keyring
            keyring.delete_password(APP_NAME, self._keyring_key())
        except Exception:
            pass

    def _remember_changed(self):
        if not self.remember_var.get():
            self._keyring_delete()
            self.auto_var.set(False)

    # ---- start with Windows (shortcut in the Startup folder)
    def _startup_link(self):
        return os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows",
                            "Start Menu", "Programs", "Startup", APP_NAME + ".lnk")

    def _startup_changed(self):
        link = self._startup_link()
        if self.startup_var.get():
            if getattr(sys, "frozen", False):
                target, args = sys.executable, ""
            else:
                target, args = sys.executable.replace("python.exe", "pythonw.exe"), f'"{os.path.abspath(__file__)}"'
            ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{link}');"
                  f"$s.TargetPath='{target}';$s.Arguments='{args}';"
                  f"$s.WorkingDirectory='{os.path.dirname(target)}';$s.Save()")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                               capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            if r.returncode != 0:
                self.startup_var.set(False)
                messagebox.showwarning(APP_NAME, "Could not create the startup shortcut:\n" + r.stderr.strip())
        else:
            try:
                os.remove(link)
            except OSError:
                pass

    # ---- actions
    def browse(self):
        d = filedialog.askdirectory(title="Choose the Cryptomator vault folder",
                                    initialdir=self.vault_var.get() or os.path.expanduser("~"))
        if d:
            self.vault_var.set(os.path.normpath(d))
            if self.remember_var.get():
                pw = self._keyring_get()
                self.pw_var.set(pw or "")

    def toggle(self):
        if self.busy:
            return
        if self.mount and self.mount.alive:
            self.do_lock()
        else:
            self.do_unlock()

    def _set_busy(self, busy, status=None):
        self.busy = busy
        self.button.state(["disabled"] if busy else ["!disabled"])
        if status:
            self.status_var.set(status)

    def do_unlock(self):
        vault = resolve_vault_path(self.vault_var.get())
        letter = self.letter_var.get()
        pw = self.pw_var.get()
        if not self.cli:
            messagebox.showerror(APP_NAME, "cryptomator-cli.exe was not found next to the app.")
            return
        if not vault or not os.path.isdir(vault):
            messagebox.showerror(APP_NAME, "Please choose a vault folder.")
            return
        if not is_vault(vault):
            messagebox.showerror(APP_NAME, "This folder does not look like a Cryptomator vault\n(no vault.cryptomator / masterkey.cryptomator).")
            return
        if not letter:
            messagebox.showerror(APP_NAME, "No free drive letter.")
            return
        if not pw:
            self.pw_entry.focus_set()
            return
        self._save_fields()
        self._set_busy(True, "Unlocking…")

        def work():
            ok, msg = self.mount.unlock(vault, letter, pw)
            self.root.after(0, lambda: self._unlock_done(ok, msg, pw))
        threading.Thread(target=work, daemon=True).start()

    def _unlock_done(self, ok, msg, pw):
        self._set_busy(False)
        if ok:
            if self.remember_var.get():
                self._keyring_set(pw)
            else:
                self.pw_var.set("")
            self.status_var.set(msg)
            self.button.config(text="Lock")
            self._update_tray(True)
            if self.explorer_var.get():
                subprocess.Popen(["explorer.exe", f"{self.mount.letter}:\\"])
            self.hide()
        else:
            self.status_var.set(self._locked_text())
            self._update_tray(False)
            messagebox.showerror(APP_NAME, msg)
            self.pw_entry.focus_set()
            self.pw_entry.select_range(0, "end")

    def do_lock(self, then=None):
        self._set_busy(True, "Locking…")

        def work():
            self.mount.lock()
            self.root.after(0, lambda: self._lock_done(then))
        threading.Thread(target=work, daemon=True).start()

    def _lock_done(self, then=None):
        self._set_busy(False, self._locked_text())
        self.button.config(text="Unlock")
        self._refresh_letters(self.cfg.get("letter"))
        self._update_tray(False)
        if not self.remember_var.get():
            self.pw_var.set("")
        if then:
            then()

    def open_explorer(self):
        if self.mount and self.mount.letter:
            subprocess.Popen(["explorer.exe", f"{self.mount.letter}:\\"])

    # ---- window / tray
    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def hide(self):
        self.root.withdraw()

    def on_close(self):
        if self.mount and self.mount.alive:
            self.hide()
        else:
            self.quit()

    def quit(self):
        self._save_fields()
        if self.mount and self.mount.alive:
            self.do_lock(then=self._really_quit)
        else:
            self._really_quit()

    def _really_quit(self):
        if self.tray:
            try:
                self.tray.stop()
            except Exception:
                pass
        self.root.after(50, self.root.destroy)

    def _start_tray(self):
        try:
            import pystray
        except ImportError:
            return
        menu = pystray.Menu(
            pystray.MenuItem("Open", lambda: self.root.after(0, self.show), default=True),
            pystray.MenuItem("Open drive in Explorer", lambda: self.root.after(0, self.open_explorer),
                             visible=lambda item: bool(self.mount and self.mount.alive)),
            pystray.MenuItem("Lock", lambda: self.root.after(0, self.do_lock),
                             visible=lambda item: bool(self.mount and self.mount.alive)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit", lambda: self.root.after(0, self.quit)),
        )
        self.tray = pystray.Icon(APP_NAME, make_icon_image(False), APP_NAME + " – locked", menu)
        self.tray.run_detached()

    def _update_tray(self, unlocked):
        if self.tray:
            self.tray.icon = make_icon_image(unlocked)
            self.tray.title = f"{APP_NAME} – {self.mount.letter}: unlocked" if unlocked else f"{APP_NAME} – locked"

    def _locked_text(self):
        return "Locked" if self.mode == "winfsp" else "Locked  (WebDAV mode: install WinFsp for full speed)"

    def _idle_minutes(self):
        try:
            return max(1, int(self.idle_minutes_var.get()))
        except (tk.TclError, ValueError):
            return 15

    def _auto_lock(self, reason):
        self._save_fields()
        self.do_lock()
        if self.tray:
            try:
                self.tray.notify(f"Vault locked: {reason}.", APP_NAME)
            except Exception:
                pass

    def _poll_session_events(self):
        try:
            while True:
                ev = SESSION_EVENTS.get_nowait()
                if self.session_lock_var.get() and self.mount and self.mount.alive and not self.busy:
                    self._auto_lock("Windows locked" if ev == "session_lock" else "computer going to sleep")
        except queue.Empty:
            pass
        self.root.after(500, self._poll_session_events)

    def _watchdog(self):
        mounted = self.mount and self.mount.alive and not self.busy
        if mounted and self.idle_lock_var.get() and idle_seconds() >= self._idle_minutes() * 60:
            self._auto_lock(f"no activity for {self._idle_minutes()} minutes")
        # the CLI died or the drive vanished behind our back -> reflect it in the UI
        elif self.mount and self.mount.proc is not None and not self.busy:
            if not self.mount.alive or (self.mount.letter and not drive_exists(self.mount.letter)):
                out = self.mount.output
                self.mount.kill()
                self._lock_done()
                self.show()
                messagebox.showwarning(APP_NAME, "The vault was unmounted.\n\n" + friendly_error(out))
        self.root.after(1500, self._watchdog)

    def _startup_checks(self):
        if self.mode == "webdav":
            cleanup_stale_webdav(self.letter_var.get() or self.cfg.get("letter"))
            self._refresh_letters(self.cfg.get("letter"))
        if not self.cli:
            messagebox.showerror(APP_NAME, "cryptomator-cli.exe was not found.\nPut the cryptomator-cli folder next to the app.")
            return
        if self.mode == "webdav" and not self.cfg.get("webdav_notice_shown"):
            self.cfg["webdav_notice_shown"] = True
            save_config(self.cfg)
            messagebox.showinfo(APP_NAME, "WinFsp is not installed on this computer, so the vault will be mounted "
                                "through Windows' built-in WebDAV client.\n\nThis works without installing anything, "
                                "but it is slower and on a stock Windows files larger than about 47 MB cannot be "
                                "written. For full speed install WinFsp once (https://winfsp.dev).")
        auto = self.args.get("auto") or (self.auto_var.get() and self.remember_var.get())
        if auto and self.pw_var.get() and self.vault_var.get():
            self.do_unlock()
        else:
            self.pw_entry.focus_set()

    def run(self):
        self.root.mainloop()


def parse_args(argv):
    """--vault PATH  --letter X  --auto  --password-env NAME  --create-vault PATH  (all optional)"""
    args, it = {}, iter(argv)
    for a in it:
        if a == "--create-vault":
            args["create_vault"] = next(it, "")
        elif a == "--vault":
            args["vault"] = next(it, "")
        elif a == "--letter":
            args["letter"] = next(it, "")[:1].upper()
        elif a == "--auto":
            args["auto"] = True
        elif a == "--password-env":
            args["password_env"] = next(it, "")
    return args


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--ctrlc":
        sys.exit(send_ctrl_c(sys.argv[2]))
    args = parse_args(sys.argv[1:])
    if args.get("create_vault"):
        # scriptable: VaultMount.exe --create-vault X:\NewVault --password-env VAR  (exit code 0 = created)
        import vaultformat
        pw = os.environ.get(args.get("password_env") or "", "")
        try:
            vaultformat.create_vault(resolve_vault_path(args["create_vault"]), pw)
            sys.exit(0)
        except Exception as e:
            try:
                ctypes.windll.user32.MessageBoxW(None, str(e), APP_NAME, 0x10)
            except Exception:
                pass
            sys.exit(1)
    global _JOB
    _JOB = make_kill_on_close_job()
    # children inherit the "Ctrl+C disabled" flag; make sure it is off so Lock can work
    kernel32.SetConsoleCtrlHandler(None, False)
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App(args).run()


if __name__ == "__main__":
    main()
