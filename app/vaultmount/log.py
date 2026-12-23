"""Rotating log file in %APPDATA%\\VaultMount\\logs. Never log passwords or key material."""
import logging
import logging.handlers
import os

from .paths import LOG_DIR

log = logging.getLogger("vaultmount")


def setup_logging():
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            os.path.join(LOG_DIR, "vaultmount.log"), maxBytes=512 * 1024, backupCount=3, encoding="utf-8")
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
