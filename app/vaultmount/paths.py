"""Where things live: app folder, bundled resources, config (portable or %APPDATA%), vault paths."""
import json
import os
import sys

from . import APP_NAME

APPDATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
APPDATA_CONFIG = os.path.join(APPDATA_DIR, "config.json")
LOG_DIR = os.path.join(APPDATA_DIR, "logs")


def app_dir():
    """Folder of VaultMount.exe when frozen, else the app/ source folder."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resource_path(name):
    """A bundled data file (icon, word list): next to the package, or in PyInstaller's _internal."""
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (getattr(sys, "_MEIPASS", None), here, app_dir()):
        if base and os.path.isfile(os.path.join(base, name)):
            return os.path.join(base, name)
    return None


def config_file():
    """Portable mode: a writable config.json next to the exe wins, so settings travel with the drive."""
    portable = os.path.join(app_dir(), "config.json")
    if os.path.isfile(portable) and os.access(portable, os.W_OK):
        return portable
    return APPDATA_CONFIG


def is_portable():
    return config_file() != APPDATA_CONFIG


def load_config():
    try:
        with open(config_file(), encoding="utf-8") as f:
            return json.load(f) or {}
    except (OSError, ValueError):
        return {}


def save_config(cfg):
    path = config_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def is_vault(path):
    return os.path.isdir(path) and (os.path.isfile(os.path.join(path, "vault.cryptomator")) or
                                    os.path.isfile(os.path.join(path, "masterkey.cryptomator")))


def resolve_vault_path(path):
    """Relative paths are taken from the app folder, so '..\\MyVault' works whatever the drive letter."""
    path = (path or "").strip().strip('"')
    if not path:
        return ""
    if not os.path.isabs(path):
        path = os.path.join(app_dir(), path)
    return os.path.normpath(path)


def portable_vault_path(vault):
    """Store the vault relative to the app folder when both sit on the same drive."""
    try:
        if os.path.splitdrive(vault)[0].lower() == os.path.splitdrive(app_dir())[0].lower():
            rel = os.path.relpath(vault, app_dir())
            if rel.count("..") <= 2:
                return rel
    except ValueError:
        pass
    return vault


def find_vault_nearby():
    """A vault folder next to the app folder (portable layout: X:\\VaultMount + X:\\MyVault)."""
    parent = os.path.dirname(app_dir())
    try:
        for name in sorted(os.listdir(parent)):
            cand = os.path.join(parent, name)
            if is_vault(cand):
                return cand
    except OSError:
        pass
    return ""


def find_cli(cfg=None):
    candidates = [
        (cfg or {}).get("cli_path", ""),
        os.path.join(app_dir(), "cryptomator-cli", "cryptomator-cli.exe"),
        os.path.join(app_dir(), "..", "cli", "cryptomator-cli", "cryptomator-cli.exe"),
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return os.path.abspath(c)
    return None
