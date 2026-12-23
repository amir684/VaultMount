"""Thin Win32 layer: job object, Ctrl+C delivery, idle time, session/power/device events, drives."""
import ctypes
import os
import queue
import string
import subprocess
import time
from ctypes import wintypes

kernel32 = ctypes.windll.kernel32
user32 = ctypes.windll.user32
# 64-bit HANDLEs must not be truncated to int (GetCurrentProcess() is the pseudo-handle -1)
kernel32.GetCurrentProcess.restype = ctypes.c_void_p
kernel32.CreateJobObjectW.restype = ctypes.c_void_p
kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
kernel32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
kernel32.GetModuleHandleW.restype = ctypes.c_void_p

NO_WINDOW = subprocess.CREATE_NO_WINDOW


# ---------------------------------------------------------------- job object: children die with us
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


def join_kill_on_close_job():
    """Put this process in a job that kills every process in it (cryptomator-cli and its JVM child)
    when we go away, so a crash never leaves a vault mounted behind. Returns the job handle or None."""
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


def enable_ctrl_c_for_children():
    """Children inherit the 'Ctrl+C disabled' flag (CREATE_NEW_PROCESS_GROUP); make sure it is off."""
    kernel32.SetConsoleCtrlHandler(None, False)


def send_ctrl_c(pid):
    """Deliver Ctrl+C to another process's console. Must run in a helper process: attaching needs
    that we have no console of our own, and the event hits every process on that console."""
    kernel32.FreeConsole()
    if not kernel32.AttachConsole(int(pid)):
        return 2
    kernel32.SetConsoleCtrlHandler(None, True)      # don't interrupt ourselves
    ok = kernel32.GenerateConsoleCtrlEvent(0, 0)    # CTRL_C_EVENT to the whole console
    time.sleep(0.3)                                 # let it dispatch before we detach
    kernel32.FreeConsole()
    return 0 if ok else 3


# ---------------------------------------------------------------- idle time
class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def idle_seconds():
    """Seconds since the last keyboard/mouse input in this session."""
    override = os.environ.get("VAULTMOUNT_IDLE_OVERRIDE")   # test hook only
    if override:
        return float(override)
    lii = _LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(lii)
    if not user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0.0
    return ((kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF) / 1000.0


# ---------------------------------------------------------------- session / power / device events
SESSION_EVENTS = queue.Queue()   # "session_lock" | "suspend" | "device_removed"
WM_WTSSESSION_CHANGE, WTS_SESSION_LOCK = 0x02B1, 7
WM_POWERBROADCAST, PBT_APMSUSPEND = 0x0218, 4
WM_DEVICECHANGE, DBT_DEVICEREMOVECOMPLETE = 0x0219, 0x8004


def session_watch_thread():
    """A hidden top-level window that receives 'Windows locked', 'going to sleep' and 'device removed'."""
    WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)
    user32.DefWindowProcW.restype = ctypes.c_ssize_t
    user32.DefWindowProcW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    user32.CreateWindowExW.restype = ctypes.c_void_p
    user32.CreateWindowExW.argtypes = [ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]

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
        elif msg == WM_DEVICECHANGE and wparam == DBT_DEVICEREMOVECOMPLETE:
            SESSION_EVENTS.put("device_removed")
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


# ---------------------------------------------------------------- drives
def used_drive_letters():
    mask = kernel32.GetLogicalDrives()
    return {L for i, L in enumerate(string.ascii_uppercase) if mask & (1 << i)}


def free_drive_letters():
    used = used_drive_letters()
    return [L for L in string.ascii_uppercase[3:] if L not in used]  # D..Z


def drive_exists(letter):
    return bool(letter) and letter.upper() in used_drive_letters()


def winfsp_installed():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\WinFsp") as k:
            winreg.QueryValueEx(k, "InstallDir")
            return True
    except OSError:
        return os.path.isdir(r"C:\Program Files (x86)\WinFsp")


def net_use_delete(letter):
    subprocess.run(["net", "use", f"{letter}:", "/delete", "/y"], capture_output=True, creationflags=NO_WINDOW)


def cleanup_stale_webdav(letter):
    """If X: is a leftover WebDAV mapping to localhost (our own earlier session), drop it."""
    if not drive_exists(letter):
        return False
    out = subprocess.run(["net", "use"], capture_output=True, text=True, errors="replace",
                         creationflags=NO_WINDOW).stdout
    for line in out.splitlines():
        if f" {letter}:" in f" {line}" and "localhost" in line.lower():
            net_use_delete(letter)
            return not drive_exists(letter)
    return False


def message_box(text, title, flags=0x10):
    try:
        user32.MessageBoxW(None, str(text), title, flags)
    except Exception:
        pass
