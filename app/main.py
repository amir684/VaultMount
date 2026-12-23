"""VaultMount entry point.

  VaultMount.exe                                   the window
  VaultMount.exe --vault PATH --letter X --auto    prefill / unlock at start
  VaultMount.exe --create-vault PATH --password-env VAR   create a vault and exit (0 = ok)
  VaultMount.exe --ctrlc PID                        internal: deliver Ctrl+C to cryptomator-cli
"""
import ctypes
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # so `import vaultmount` works however we are launched

from vaultmount import APP_NAME, APP_VERSION  # noqa: E402
from vaultmount.winapi import enable_ctrl_c_for_children, join_kill_on_close_job, message_box, send_ctrl_c  # noqa: E402


def parse_args(argv):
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
        from vaultmount import vaultformat
        from vaultmount.paths import resolve_vault_path
        pw = os.environ.get(args.get("password_env") or "", "")
        try:
            vaultformat.create_vault(resolve_vault_path(args["create_vault"]), pw)
            sys.exit(0)
        except Exception as e:
            message_box(e, APP_NAME)
            sys.exit(1)

    from vaultmount.log import log, setup_logging
    setup_logging()
    log.info("%s %s starting (%s)", APP_NAME, APP_VERSION, "frozen" if getattr(sys, "frozen", False) else "source")
    main.job = join_kill_on_close_job()       # keep the handle alive for the whole run
    enable_ctrl_c_for_children()
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    from vaultmount.ui import App
    App(args).run()
    log.info("exit")


if __name__ == "__main__":
    main()
