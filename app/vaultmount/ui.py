"""The window: Unlock / New vault / Tools / About tabs, tray icon, watchdog and auto-lock."""
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

from . import APP_AUTHOR, APP_NAME, APP_VERSION, GITHUB_REPO, vaultformat
from . import update as updatecheck
from .i18n import LANGUAGES, language, set_language, tr
from .log import log
from .mount import Mount, choose_mode, friendly_error
from .paths import (
    LOG_DIR,
    app_dir,
    find_cli,
    find_vault_nearby,
    is_portable,
    is_vault,
    load_config,
    portable_vault_path,
    resolve_vault_path,
    resource_path,
    save_config,
)
from .tray import make_icon_image
from .winapi import SESSION_EVENTS, cleanup_stale_webdav, drive_exists, free_drive_letters, idle_seconds, session_watch_thread

MAX_RECENT = 8
UPDATE_INTERVAL = 24 * 3600


def open_folder(path):
    os.makedirs(path, exist_ok=True)
    subprocess.Popen(["explorer.exe", path])


# --------------------------------------------------------------------------- clipboard shortcuts
# Tk's default <Control-v> etc. only match when the key produces that Latin letter. With a Hebrew
# (or any non-Latin) keyboard layout the same physical key produces another keysym, so pasting into
# the recovery-key box silently did nothing. Bind by Windows virtual-key code instead, and add a
# right-click menu. Class bindings are app-wide, so dialogs get them too.
_EDIT_CLASSES = ("Text", "Entry", "TEntry", "TCombobox")
_VK_EVENTS = {86: "<<Paste>>", 67: "<<Copy>>", 88: "<<Cut>>", 65: "<<SelectAll>>"}


def _select_all(w):
    if isinstance(w, tk.Text):
        w.tag_add("sel", "1.0", "end-1c")
        w.mark_set("insert", "end-1c")
    else:
        w.select_range(0, "end")
        w.icursor("end")
    return "break"


def _ctrl_key(e):
    ev = _VK_EVENTS.get(e.keycode)
    if not ev or (len(e.keysym) == 1 and e.keysym.isascii() and e.keysym.isalpha()):
        return None    # Latin layout: Tk's own specific binding already handled it
    if ev == "<<SelectAll>>":
        return _select_all(e.widget)
    e.widget.event_generate(ev)
    return "break"


def _context_menu(e):
    w = e.widget
    try:
        w.focus_set()
    except tk.TclError:
        return
    m = tk.Menu(w, tearoff=0)
    m.add_command(label=tr("Cut"), command=lambda: w.event_generate("<<Cut>>"))
    m.add_command(label=tr("Copy"), command=lambda: w.event_generate("<<Copy>>"))
    m.add_command(label=tr("Paste"), command=lambda: w.event_generate("<<Paste>>"))
    m.add_separator()
    m.add_command(label=tr("Select all"), command=lambda: _select_all(w))
    try:
        m.tk_popup(e.x_root, e.y_root)
    finally:
        m.grab_release()


def install_edit_shortcuts(root):
    for cls in _EDIT_CLASSES:
        root.bind_class(cls, "<Control-KeyPress>", _ctrl_key)
        root.bind_class(cls, "<Button-3>", _context_menu)
        root.bind_class(cls, "<Control-a>", lambda e: _select_all(e.widget))


# --------------------------------------------------------------------------- small dialogs
class FormDialog(tk.Toplevel):
    """A modal form. fields: list of (key, label, kind) with kind in 'text' | 'secret' | 'multiline'."""

    def __init__(self, parent, title, fields, ok_text="OK", note=None):
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        self.vars = {}
        f = ttk.Frame(self, padding=12)
        f.grid()
        row = 0
        if note:
            ttk.Label(f, text=note, wraplength=420, justify="left", foreground="#444").grid(
                row=row, column=0, columnspan=2, sticky="w", pady=(0, 8))
            row += 1
        first = None
        for key, label, kind in fields:
            ttk.Label(f, text=label).grid(row=row, column=0, sticky="nw", padx=(0, 8), pady=3)
            if kind == "multiline":
                w = tk.Text(f, width=48, height=5, wrap="word", font=("Segoe UI", 10))
                self.vars[key] = w
            else:
                v = tk.StringVar()
                w = ttk.Entry(f, textvariable=v, width=44, show="•" if kind == "secret" else "")
                self.vars[key] = v
            w.grid(row=row, column=1, sticky="we", pady=3)
            first = first or w
            row += 1
        b = ttk.Frame(f)
        b.grid(row=row, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(b, text=tr("Cancel"), command=self.destroy).pack(side="right", padx=4)
        ttk.Button(b, text=ok_text, command=self._ok).pack(side="right", padx=4)
        self.bind("<Escape>", lambda e: self.destroy())
        if first is not None:
            first.focus_set()
        self.grab_set()
        self.wait_window()

    def _ok(self):
        out = {}
        for k, v in self.vars.items():
            out[k] = v.get("1.0", "end").strip() if isinstance(v, tk.Text) else v.get()
        self.result = out
        self.destroy()


class RecoveryKeyDialog(tk.Toplevel):
    def __init__(self, parent, words, vault_name):
        super().__init__(parent)
        self.title(tr("Recovery key"))
        self.resizable(False, False)
        self.transient(parent)
        f = ttk.Frame(self, padding=12)
        f.grid()
        ttk.Label(f, text=tr("Recovery key for") + f" {vault_name}", font=("Segoe UI", 11, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(f, wraplength=460, justify="left", foreground="#444",
                  text=tr("These 44 words are the only way to regain access if you forget the password. "
                          "Print them or save them somewhere safe, away from the vault. Anyone who has them can open the vault. "
                          "The key also works in the official Cryptomator app.")).grid(row=1, column=0, sticky="w", pady=(4, 8))
        t = tk.Text(f, width=56, height=6, wrap="word", font=("Consolas", 10))
        t.insert("1.0", words)
        t.config(state="disabled")
        t.grid(row=2, column=0, sticky="we")
        b = ttk.Frame(f)
        b.grid(row=3, column=0, sticky="e", pady=(10, 0))

        def copy():
            self.clipboard_clear()
            self.clipboard_append(words)

        def save():
            p = filedialog.asksaveasfilename(parent=self, title=tr("Save recovery key"),
                                             initialfile=f"{vault_name} recovery key.txt",
                                             defaultextension=".txt", filetypes=[("Text", "*.txt")])
            if p:
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write(f"{APP_NAME} / Cryptomator recovery key for vault '{vault_name}'\n\n{words}\n")
        ttk.Button(b, text=tr("Copy"), command=copy).pack(side="left", padx=4)
        ttk.Button(b, text=tr("Save to file…"), command=save).pack(side="left", padx=4)
        ttk.Button(b, text=tr("Close"), command=self.destroy).pack(side="left", padx=4)
        self.grab_set()
        self.wait_window()


# --------------------------------------------------------------------------- the app
class App:
    def __init__(self, args=None):
        self.args = args or {}
        self.cfg = load_config()
        set_language(self.cfg.get("language", "en"))
        self.cli = find_cli(self.cfg)
        self.mode = choose_mode(self.cfg)
        self.mount = Mount(self.cli, self.mode) if self.cli else None
        self.tray = None
        self.busy = False
        self.update_info = None
        self._calls = queue.Queue()      # callables posted from worker threads, run on the Tk thread

        self.root = tk.Tk()
        self.root.title(APP_NAME)
        install_edit_shortcuts(self.root)
        self.root.resizable(False, False)
        ico = resource_path("vaultmount.ico")
        if ico:
            try:
                self.root.iconbitmap(default=ico)
            except tk.TclError:
                pass
        try:
            ttk.Style().theme_use("vista")
        except tk.TclError:
            pass
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._build_ui()
        self._load_fields()
        self._start_tray()
        threading.Thread(target=session_watch_thread, daemon=True).start()
        self.root.after(100, self._run_posted)
        self.root.after(1500, self._watchdog)
        self.root.after(500, self._poll_session_events)
        self.root.after(200, self._startup_checks)

    def post(self, fn):
        """Run fn on the Tk thread (safe to call from any thread)."""
        self._calls.put(fn)

    def _run_posted(self):
        try:
            while True:
                self._calls.get_nowait()()
        except queue.Empty:
            pass
        self.root.after(100, self._run_posted)

    # ------------------------------------------------------------------ UI construction
    def _build_ui(self):
        pad = {"padx": 8, "pady": 4}
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(sticky="nsew")
        self._build_unlock_tab(pad)
        self._build_new_vault_tab(pad)
        self._build_tools_tab()
        self._build_about_tab()

    def _build_unlock_tab(self, pad):
        f = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(f, text="  " + tr("Unlock") + "  ")
        ttk.Label(f, text=tr("Vault folder")).grid(row=0, column=0, sticky="w", **pad)
        self.vault_var = tk.StringVar()
        self.vault_box = ttk.Combobox(f, textvariable=self.vault_var, width=40)
        self.vault_box.grid(row=0, column=1, sticky="we", **pad)
        self.vault_box.bind("<<ComboboxSelected>>", lambda e: self._vault_changed())
        ttk.Button(f, text=tr("Browse…"), command=self.browse).grid(row=0, column=2, **pad)

        ttk.Label(f, text=tr("Drive letter")).grid(row=1, column=0, sticky="w", **pad)
        self.letter_var = tk.StringVar()
        self.letter_box = ttk.Combobox(f, textvariable=self.letter_var, width=5, state="readonly")
        self.letter_box.grid(row=1, column=1, sticky="w", **pad)

        ttk.Label(f, text=tr("Password")).grid(row=2, column=0, sticky="w", **pad)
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
        self.idle_lock_var = tk.BooleanVar(value=True)
        self.idle_minutes_var = tk.IntVar(value=15)
        self.session_lock_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opts, text=tr("Remember password (Windows Credential Manager)"),
                        variable=self.remember_var, command=self._remember_changed).grid(row=0, column=0, sticky="w", padx=4)
        ttk.Checkbutton(opts, text=tr("Unlock automatically when the app starts"),
                        variable=self.auto_var).grid(row=1, column=0, sticky="w", padx=4)
        ttk.Checkbutton(opts, text=tr("Open the drive in Explorer after unlocking"),
                        variable=self.explorer_var).grid(row=2, column=0, sticky="w", padx=4)
        ttk.Checkbutton(opts, text=tr("Start with Windows"),
                        variable=self.startup_var, command=self._startup_changed).grid(row=3, column=0, sticky="w", padx=4)
        idle = ttk.Frame(opts)
        idle.grid(row=4, column=0, sticky="w")
        ttk.Checkbutton(idle, text=tr("Lock after"), variable=self.idle_lock_var).pack(side="left", padx=(4, 2))
        ttk.Spinbox(idle, from_=1, to=720, width=4, textvariable=self.idle_minutes_var).pack(side="left")
        ttk.Label(idle, text=tr("minutes without keyboard or mouse activity")).pack(side="left", padx=4)
        ttk.Checkbutton(opts, text=tr("Lock when Windows is locked or goes to sleep"),
                        variable=self.session_lock_var).grid(row=5, column=0, sticky="w", padx=4)

        bottom = ttk.Frame(f)
        bottom.grid(row=4, column=0, columnspan=3, sticky="we", pady=(10, 0))
        bottom.columnconfigure(0, weight=1)
        self.status_var = tk.StringVar(value=self._locked_text())
        ttk.Label(bottom, textvariable=self.status_var, foreground="#555", wraplength=380, justify="left").grid(row=0, column=0, sticky="w", padx=4)
        self.button = ttk.Button(bottom, text=tr("Unlock"), command=self.toggle, width=14)
        self.button.grid(row=0, column=1, sticky="e", padx=4)

    def _build_new_vault_tab(self, pad):
        f = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(f, text="  " + tr("New vault") + "  ")
        ttk.Label(f, text=tr("Create in folder")).grid(row=0, column=0, sticky="w", **pad)
        self.new_parent_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.new_parent_var, width=42).grid(row=0, column=1, sticky="we", **pad)
        ttk.Button(f, text=tr("Browse…"), command=self.browse_new_parent).grid(row=0, column=2, **pad)
        ttk.Label(f, text=tr("Vault name")).grid(row=1, column=0, sticky="w", **pad)
        self.new_name_var = tk.StringVar(value="MyVault")
        ttk.Entry(f, textvariable=self.new_name_var, width=42).grid(row=1, column=1, sticky="we", **pad)
        ttk.Label(f, text=tr("Password")).grid(row=2, column=0, sticky="w", **pad)
        self.new_pw_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.new_pw_var, show="•", width=42).grid(row=2, column=1, sticky="we", **pad)
        ttk.Label(f, text=tr("Confirm password")).grid(row=3, column=0, sticky="w", **pad)
        self.new_pw2_var = tk.StringVar()
        e = ttk.Entry(f, textvariable=self.new_pw2_var, show="•", width=42)
        e.grid(row=3, column=1, sticky="we", **pad)
        e.bind("<Return>", lambda ev: self.do_create())
        ttk.Label(f, foreground="#555", justify="left", wraplength=430,
                  text=tr("Creates an empty, standard Cryptomator vault (format 8) that the official apps can open too. "
                          "The vault is a normal folder: put it on an external drive or in a cloud-synced folder.") + "\n\n" +
                  tr("You will be shown a recovery key. It is the only way back in if you forget the password.")
                  ).grid(row=4, column=0, columnspan=3, sticky="w", padx=8, pady=(8, 4))
        bottom = ttk.Frame(f)
        bottom.grid(row=5, column=0, columnspan=3, sticky="we", pady=(10, 0))
        bottom.columnconfigure(0, weight=1)
        self.new_status_var = tk.StringVar(value="")
        ttk.Label(bottom, textvariable=self.new_status_var, foreground="#555").grid(row=0, column=0, sticky="w", padx=4)
        self.create_button = ttk.Button(bottom, text=tr("Create vault"), command=self.do_create, width=14)
        self.create_button.grid(row=0, column=1, sticky="e", padx=4)

    def _build_tools_tab(self):
        f = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(f, text="  " + tr("Tools") + "  ")
        ttk.Label(f, wraplength=500, justify="left", foreground="#444",
                  text=tr("These tools work on the vault selected in the Unlock tab, while it is locked. "
                          "The old key file is always kept as a .bkup copy next to the new one.")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        self.tools_vault_var = tk.StringVar()
        ttk.Label(f, textvariable=self.tools_vault_var, foreground="#555").grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))
        rows = [
            (tr("Show recovery key…"), tr("44 words that restore access if the password is lost (asks for the current password)."), self.tool_show_recovery),
            (tr("Change password…"), tr("Re-encrypts the key file with a new password. The data itself is untouched."), self.tool_change_password),
            (tr("Reset password with recovery key…"), tr("Lost the password? Enter the recovery key and choose a new password."), self.tool_reset_password),
            (tr("Open log folder"), tr("The log never contains passwords. Attach it when reporting a problem."), lambda: open_folder(LOG_DIR)),
        ]
        for i, (label, desc, cmd) in enumerate(rows, start=2):
            ttk.Button(f, text=label, command=cmd, width=34).grid(row=i, column=0, sticky="w", pady=4, padx=(0, 10))
            ttk.Label(f, text=desc, wraplength=300, justify="left", foreground="#555").grid(row=i, column=1, sticky="w")

    def _build_about_tab(self):
        f = ttk.Frame(self.notebook, padding=16)
        self.notebook.add(f, text="  " + tr("About") + "  ")
        ttk.Label(f, text=f"{APP_NAME} {APP_VERSION}", font=("Segoe UI", 14, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(f, text=tr("Open a Cryptomator vault as a regular drive letter. One window, a password, a drive."),
                  wraplength=520, justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 10))
        ttk.Label(f, text=tr("Developed by") + f" {APP_AUTHOR}, " + tr("software developer."),
                  font=("Segoe UI", 10, "bold")).grid(row=2, column=0, columnspan=2, sticky="w")
        ttk.Label(f, justify="left", wraplength=520, foreground="#444",
                  text=tr("I wanted a vault that opens with just a password and behaves like any other drive, "
                          "on my own computers and from a portable drive, without a complicated interface. "
                          "So I built this front-end on top of the official, open-source Cryptomator engine: "
                          "the encryption and the drive mounting are done by cryptomator-cli, unchanged. "
                          "This app only provides the simple window, the tray icon, auto-locking and vault creation.")
                  ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 10))
        ttk.Separator(f, orient="horizontal").grid(row=4, column=0, columnspan=2, sticky="we", pady=4)

        opts = ttk.Frame(f)
        opts.grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Label(opts, text=tr("Language")).grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.lang_var = tk.StringVar(value=LANGUAGES.get(language(), "English"))
        lb = ttk.Combobox(opts, textvariable=self.lang_var, values=list(LANGUAGES.values()), width=10, state="readonly")
        lb.grid(row=0, column=1, sticky="w")
        lb.bind("<<ComboboxSelected>>", lambda e: self._language_changed())
        self.updates_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opts, text=tr("Check for updates when the app starts (one request to GitHub, no personal data)"),
                        variable=self.updates_var, command=self._save_fields).grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        upd = ttk.Frame(opts)
        upd.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.update_button = ttk.Button(upd, text=tr("Check now"), command=lambda: self._check_updates(manual=True))
        self.update_button.pack(side="left")
        self.update_var = tk.StringVar(value="" if GITHUB_REPO else tr("Update checks are not configured in this build."))
        self.update_label = ttk.Label(upd, textvariable=self.update_var, foreground="#555", cursor="hand2")
        self.update_label.pack(side="left", padx=8)
        self.update_label.bind("<Button-1>", lambda e: self.update_info and webbrowser.open(self.update_info[1]))
        if not GITHUB_REPO:
            self.update_button.state(["disabled"])

        ttk.Separator(f, orient="horizontal").grid(row=6, column=0, columnspan=2, sticky="we", pady=8)
        ttk.Label(f, justify="left", foreground="#555", wraplength=520,
                  text=tr("Built on: cryptomator-cli 0.7.1 and cryptofs/cryptolib by Skymatic (Cryptomator), WinFsp by Bill Zissimopoulos.") + "\n" +
                       tr("License: GPL-3.0. Cryptomator components are GPLv3/AGPLv3. "
                          "Cryptomator is a trademark of Skymatic GmbH; this is an independent project.") + "\n" +
                       f"\u00a9 2026 {APP_AUTHOR}").grid(row=7, column=0, columnspan=2, sticky="w")

    # ------------------------------------------------------------------ fields / config
    def _load_fields(self):
        recent = [r for r in self.cfg.get("recent", []) if r]
        self.vault_box["values"] = [resolve_vault_path(r) for r in recent]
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
        self.updates_var.set(self.cfg.get("check_updates", True))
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
        self._vault_changed()

    def _vault_changed(self):
        self.tools_vault_var.set(tr("Vault:") + " " + (resolve_vault_path(self.vault_var.get()) or tr("(none selected)")))

    def _refresh_letters(self, preferred=None):
        letters = free_drive_letters()
        self.letter_box["values"] = letters
        if preferred and preferred in letters:
            self.letter_var.set(preferred)
        elif letters:
            self.letter_var.set("V" if "V" in letters else letters[-1])

    def _idle_minutes(self):
        try:
            return max(1, int(self.idle_minutes_var.get()))
        except (tk.TclError, ValueError):
            return 15

    def _save_fields(self):
        vault = resolve_vault_path(self.vault_var.get())
        store = portable_vault_path if is_portable() else (lambda v: v)
        recent = [v for v in self.cfg.get("recent", []) if resolve_vault_path(v) != vault]
        if vault:
            recent.insert(0, store(vault))
        self.cfg.update({
            "vault": store(vault) if vault else "",
            "recent": recent[:MAX_RECENT],
            "letter": self.letter_var.get(),
            "remember": self.remember_var.get(),
            "auto_unlock": self.auto_var.get(),
            "open_explorer": self.explorer_var.get(),
            "idle_lock": self.idle_lock_var.get(),
            "idle_minutes": self._idle_minutes(),
            "session_lock": self.session_lock_var.get(),
            "check_updates": self.updates_var.get(),
            "language": language(),
        })
        self.cfg.pop("cli_path", None)   # found next to the exe; a stored absolute path breaks on other drives
        save_config(self.cfg)
        self.vault_box["values"] = [resolve_vault_path(r) for r in self.cfg["recent"]]

    def _language_changed(self):
        code = next((c for c, name in LANGUAGES.items() if name == self.lang_var.get()), "en")
        if code != language():
            set_language(code)
            self._save_fields()
            messagebox.showinfo(APP_NAME, tr("The language changes the next time the app starts."))

    # ------------------------------------------------------------------ keyring (Windows Credential Manager)
    def _keyring_key(self):
        return resolve_vault_path(self.vault_var.get()).lower() or "default"

    def _keyring_get(self):
        try:
            import keyring
            return keyring.get_password(APP_NAME, self._keyring_key())
        except Exception as e:
            log.warning("keyring get failed: %s", e)
            return None

    def _keyring_set(self, pw):
        try:
            import keyring
            keyring.set_password(APP_NAME, self._keyring_key(), pw)
        except Exception as e:
            log.warning("keyring set failed: %s", e)
            messagebox.showwarning(APP_NAME, tr("Could not store the password:") + f"\n{e}")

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

    # ------------------------------------------------------------------ start with Windows
    def _startup_link(self):
        return os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows",
                            "Start Menu", "Programs", "Startup", APP_NAME + ".lnk")

    def _startup_changed(self):
        link = self._startup_link()
        if self.startup_var.get():
            if getattr(sys, "frozen", False):
                target, args = sys.executable, ""
            else:
                target, args = sys.executable.replace("python.exe", "pythonw.exe"), f'"{os.path.join(app_dir(), "main.py")}"'
            ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{link}');"
                  f"$s.TargetPath='{target}';$s.Arguments='{args}';"
                  f"$s.WorkingDirectory='{os.path.dirname(target)}';$s.Save()")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                               capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            if r.returncode != 0:
                self.startup_var.set(False)
                messagebox.showwarning(APP_NAME, tr("Could not create the startup shortcut:") + "\n" + r.stderr.strip())
        else:
            try:
                os.remove(link)
            except OSError:
                pass

    # ------------------------------------------------------------------ unlock / lock
    def _locked_text(self):
        if self.mode == "winfsp":
            return tr("Locked")
        return tr("Locked") + "  " + tr("(WebDAV mode: install WinFsp for full speed)")

    def browse(self):
        d = filedialog.askdirectory(title=tr("Choose the Cryptomator vault folder"),
                                    initialdir=resolve_vault_path(self.vault_var.get()) or os.path.expanduser("~"))
        if d:
            self.vault_var.set(os.path.normpath(d))
            self._vault_changed()
            if self.remember_var.get():
                self.pw_var.set(self._keyring_get() or "")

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

    def _vault_problem(self, vault):
        """A user-facing message for vaults we cannot open, or None."""
        status, detail = vaultformat.inspect_vault(vault)
        if status == "ok":
            return None
        if status == "not_vault":
            return tr("This folder does not look like a Cryptomator vault\n(no vault.cryptomator / masterkey.cryptomator).")
        if status == "hub":
            return tr("This vault belongs to a Cryptomator Hub. Hub vaults need the official Cryptomator app.")
        if status == "old_format":
            return (tr("This vault uses an older vault format") + f" ({detail}). " +
                    tr("Open it once in the official Cryptomator app to upgrade it, then it will work here."))
        if status == "new_format":
            return tr("This vault uses a newer vault format") + f" ({detail}) " + tr("than the bundled cryptomator-cli supports. Please update VaultMount.")
        if status == "missing_masterkey":
            return tr("The key file is missing:") + f" {detail}"
        return None

    def do_unlock(self):
        vault = resolve_vault_path(self.vault_var.get())
        letter = self.letter_var.get()
        pw = self.pw_var.get()
        if not self.cli:
            messagebox.showerror(APP_NAME, tr("cryptomator-cli.exe was not found next to the app."))
            return
        if not vault or not os.path.isdir(vault):
            messagebox.showerror(APP_NAME, tr("Please choose a vault folder."))
            return
        problem = self._vault_problem(vault)
        if problem:
            messagebox.showerror(APP_NAME, problem)
            return
        if not letter:
            messagebox.showerror(APP_NAME, tr("No free drive letter."))
            return
        if not pw:
            self.pw_entry.focus_set()
            return
        self._save_fields()
        self._set_busy(True, tr("Unlocking…"))

        def work():
            ok, msg = self.mount.unlock(vault, letter, pw)
            self.post(lambda: self._unlock_done(ok, msg, pw))
        threading.Thread(target=work, daemon=True).start()

    def _unlock_done(self, ok, msg, pw):
        self._set_busy(False)
        if ok:
            if self.remember_var.get():
                self._keyring_set(pw)
            else:
                self.pw_var.set("")
            self.status_var.set(msg)
            self.button.config(text=tr("Lock"))
            self._update_tray(True)
            if self.explorer_var.get():
                subprocess.Popen(["explorer.exe", f"{self.mount.letter}:\\"])
            self.hide()
        else:
            self.status_var.set(self._locked_text())
            self._update_tray(False)
            messagebox.showerror(APP_NAME, tr(msg))
            self.pw_entry.focus_set()
            self.pw_entry.select_range(0, "end")

    def do_lock(self, then=None):
        self._set_busy(True, tr("Locking…"))

        def work():
            self.mount.lock()
            self.post(lambda: self._lock_done(then))
        threading.Thread(target=work, daemon=True).start()

    def _lock_done(self, then=None):
        self._set_busy(False, self._locked_text())
        self.button.config(text=tr("Unlock"))
        self._refresh_letters(self.cfg.get("letter"))
        self._update_tray(False)
        if not self.remember_var.get():
            self.pw_var.set("")
        if then:
            then()

    def _auto_lock(self, reason):
        log.info("auto-lock: %s", reason)
        self._save_fields()
        self.do_lock()
        if self.tray:
            try:
                self.tray.notify(tr("Vault locked:") + " " + reason, APP_NAME)
            except Exception:
                pass

    def open_explorer(self):
        if self.mount and self.mount.letter:
            subprocess.Popen(["explorer.exe", f"{self.mount.letter}:\\"])

    # ------------------------------------------------------------------ new vault
    def browse_new_parent(self):
        d = filedialog.askdirectory(title=tr("Where should the new vault folder be created?"),
                                    initialdir=self.new_parent_var.get() or os.path.dirname(app_dir()))
        if d:
            self.new_parent_var.set(os.path.normpath(d))

    def do_create(self):
        parent = self.new_parent_var.get().strip()
        name = self.new_name_var.get().strip()
        pw, pw2 = self.new_pw_var.get(), self.new_pw2_var.get()
        if not parent or not os.path.isdir(parent):
            messagebox.showerror(APP_NAME, tr("Please choose the folder in which to create the vault."))
            return
        if not name or any(c in name for c in '\\/:*?"<>|'):
            messagebox.showerror(APP_NAME, tr("Please enter a valid vault name (it becomes a folder name)."))
            return
        if len(pw) < vaultformat.MIN_PASSWORD_LEN:
            messagebox.showerror(APP_NAME, tr("The password must be at least 8 characters long."))
            return
        if pw != pw2:
            messagebox.showerror(APP_NAME, tr("The two passwords do not match."))
            return
        target = os.path.join(parent, name)
        if os.path.exists(target) and os.listdir(target):
            messagebox.showerror(APP_NAME, f"{target}\n" + tr("already exists and is not empty."))
            return
        self.create_button.state(["disabled"])
        self.new_status_var.set(tr("Creating…"))
        self.root.update_idletasks()
        try:
            vaultformat.create_vault(target, pw)
            words = vaultformat.recovery_key(target, pw)
        except Exception as e:
            log.exception("create vault failed")
            self.new_status_var.set("")
            self.create_button.state(["!disabled"])
            messagebox.showerror(APP_NAME, tr("Could not create the vault:") + f"\n{e}")
            return
        log.info("created vault %s", target)
        self.create_button.state(["!disabled"])
        self.new_status_var.set(tr("Created") + " " + target)
        self.new_pw_var.set("")
        self.new_pw2_var.set("")
        RecoveryKeyDialog(self.root, words, name)
        self.vault_var.set(target)
        self._vault_changed()
        self.pw_var.set("")
        self.notebook.select(0)
        self.pw_entry.focus_set()

    # ------------------------------------------------------------------ tools
    def _tools_vault(self):
        vault = resolve_vault_path(self.vault_var.get())
        if not vault or not is_vault(vault):
            messagebox.showerror(APP_NAME, tr("Please choose a vault folder in the Unlock tab first."))
            return None
        if self.mount and self.mount.alive:
            messagebox.showerror(APP_NAME, tr("Lock the vault first."))
            return None
        problem = self._vault_problem(vault)
        if problem:
            messagebox.showerror(APP_NAME, problem)
            return None
        return vault

    def tool_show_recovery(self):
        vault = self._tools_vault()
        if not vault:
            return
        d = FormDialog(self.root, tr("Show recovery key"), [("pw", tr("Current password"), "secret")], ok_text=tr("Show"))
        if not d.result:
            return
        try:
            words = vaultformat.recovery_key(vault, d.result["pw"])
        except ValueError as e:
            messagebox.showerror(APP_NAME, tr(str(e)))
            return
        RecoveryKeyDialog(self.root, words, os.path.basename(vault))

    def tool_change_password(self):
        vault = self._tools_vault()
        if not vault:
            return
        d = FormDialog(self.root, tr("Change password"),
                       [("old", tr("Current password"), "secret"), ("new", tr("New password"), "secret"),
                        ("new2", tr("Confirm new password"), "secret")], ok_text=tr("Change"))
        if not d.result:
            return
        r = d.result
        if len(r["new"]) < vaultformat.MIN_PASSWORD_LEN:
            messagebox.showerror(APP_NAME, tr("The password must be at least 8 characters long."))
            return
        if r["new"] != r["new2"]:
            messagebox.showerror(APP_NAME, tr("The two passwords do not match."))
            return
        try:
            vaultformat.change_password(vault, r["old"], r["new"])
        except ValueError as e:
            messagebox.showerror(APP_NAME, tr(str(e)))
            return
        log.info("password changed for %s", vault)
        if self.remember_var.get():
            self._keyring_set(r["new"])
            self.pw_var.set(r["new"])
        messagebox.showinfo(APP_NAME, tr("The password was changed."))

    def tool_reset_password(self):
        vault = self._tools_vault()
        if not vault:
            return
        d = FormDialog(self.root, tr("Reset password with recovery key"),
                       [("key", tr("Recovery key (44 words)"), "multiline"), ("new", tr("New password"), "secret"),
                        ("new2", tr("Confirm new password"), "secret")], ok_text=tr("Reset"),
                       note=tr("The recovery key proves you own the vault; a new key file is written with the new password. "
                               "The previous key file is kept as a .bkup copy."))
        if not d.result:
            return
        r = d.result
        if len(r["new"]) < vaultformat.MIN_PASSWORD_LEN:
            messagebox.showerror(APP_NAME, tr("The password must be at least 8 characters long."))
            return
        if r["new"] != r["new2"]:
            messagebox.showerror(APP_NAME, tr("The two passwords do not match."))
            return
        try:
            vaultformat.reset_password(vault, r["key"], r["new"])
        except ValueError as e:
            messagebox.showerror(APP_NAME, tr(str(e)))
            return
        log.info("password reset from recovery key for %s", vault)
        if self.remember_var.get():
            self._keyring_set(r["new"])
            self.pw_var.set(r["new"])
        messagebox.showinfo(APP_NAME, tr("The password was reset. You can unlock the vault with the new password now."))

    # ------------------------------------------------------------------ updates
    def _check_updates(self, manual=False):
        if not GITHUB_REPO:
            return
        self.update_var.set(tr("Checking…"))

        def work():
            try:
                info = updatecheck.check_latest(GITHUB_REPO)
            except Exception as e:
                log.warning("update check failed: %s", e)
                info = None
            self.post(lambda: self._update_result(info, manual))
        threading.Thread(target=work, daemon=True).start()

    def _update_result(self, info, manual):
        self.cfg["last_update_check"] = time.time()
        save_config(self.cfg)
        if not info:
            self.update_var.set(tr("Could not reach GitHub.") if manual else "")
            return
        latest, url = info
        if updatecheck.is_newer(latest):
            self.update_info = (latest, url)
            self.update_var.set(tr("Version") + f" {latest} " + tr("is available. Click to open the download page."))
            self.status_var.set(self.status_var.get() + "   " + tr("Update available:") + f" {latest}")
        else:
            self.update_var.set(tr("You have the latest version."))

    # ------------------------------------------------------------------ window / tray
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
            pystray.MenuItem(tr("Open"), lambda: self.post(self.show), default=True),
            pystray.MenuItem(tr("Open drive in Explorer"), lambda: self.post(self.open_explorer),
                             visible=lambda item: bool(self.mount and self.mount.alive)),
            pystray.MenuItem(tr("Lock"), lambda: self.post(self.do_lock),
                             visible=lambda item: bool(self.mount and self.mount.alive)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tr("Exit"), lambda: self.post(self.quit)),
        )
        self.tray = pystray.Icon(APP_NAME, make_icon_image(False), APP_NAME + " – " + tr("locked"), menu)
        self.tray.run_detached()

    def _update_tray(self, unlocked):
        if self.tray:
            self.tray.icon = make_icon_image(unlocked)
            if unlocked:
                self.tray.title = f"{APP_NAME} – {self.mount.letter}: " + tr("unlocked")
            else:
                self.tray.title = f"{APP_NAME} – " + tr("locked")

    # ------------------------------------------------------------------ watchdog / events
    def _mounted_and_idle_ok(self):
        return bool(self.mount and self.mount.alive and not self.busy)

    def _poll_session_events(self):
        try:
            while True:
                ev = SESSION_EVENTS.get_nowait()
                if not self._mounted_and_idle_ok():
                    continue
                if ev in ("session_lock", "suspend") and self.session_lock_var.get():
                    self._auto_lock(tr("Windows locked") if ev == "session_lock" else tr("computer going to sleep"))
                elif ev == "device_removed" and self.mount.vault and not os.path.isdir(self.mount.vault):
                    self._auto_lock(tr("the vault's drive was disconnected"))
        except queue.Empty:
            pass
        self.root.after(500, self._poll_session_events)

    def _watchdog(self):
        if self._mounted_and_idle_ok():
            if self.idle_lock_var.get() and idle_seconds() >= self._idle_minutes() * 60:
                self._auto_lock(tr("no activity for") + f" {self._idle_minutes()} " + tr("minutes"))
            elif self.mount.vault and not os.path.isdir(self.mount.vault):
                self._auto_lock(tr("the vault's drive was disconnected"))
        elif self.mount and self.mount.proc is not None and not self.busy:
            # the CLI died or the drive vanished behind our back -> reflect it in the UI
            if not self.mount.alive or (self.mount.letter and not drive_exists(self.mount.letter)):
                out = self.mount.output
                log.warning("vault unmounted unexpectedly")
                self.mount.kill()
                self._lock_done()
                self.show()
                messagebox.showwarning(APP_NAME, tr("The vault was unmounted.") + "\n\n" + tr(friendly_error(out)))
        self.root.after(1500, self._watchdog)

    def _startup_checks(self):
        if self.mode == "webdav":
            cleanup_stale_webdav(self.letter_var.get() or self.cfg.get("letter"))
            self._refresh_letters(self.cfg.get("letter"))
        if not self.cli:
            messagebox.showerror(APP_NAME, tr("cryptomator-cli.exe was not found.") + "\n" + tr("Put the cryptomator-cli folder next to the app."))
            return
        if self.mode == "webdav" and not self.cfg.get("webdav_notice_shown"):
            self.cfg["webdav_notice_shown"] = True
            save_config(self.cfg)
            messagebox.showinfo(APP_NAME, tr("WinFsp is not installed on this computer, so the vault will be mounted "
                                             "through Windows' built-in WebDAV client.") + "\n\n" +
                                tr("This works without installing anything, but it is slower and on a stock Windows files larger "
                                   "than about 47 MB cannot be written. For full speed install WinFsp once (https://winfsp.dev)."))
        if GITHUB_REPO and self.updates_var.get() and time.time() - float(self.cfg.get("last_update_check", 0)) > UPDATE_INTERVAL:
            self._check_updates()
        auto = self.args.get("auto") or (self.auto_var.get() and self.remember_var.get())
        if auto and self.pw_var.get() and self.vault_var.get():
            self.do_unlock()
        else:
            self.pw_entry.focus_set()

    def run(self):
        self.root.mainloop()
