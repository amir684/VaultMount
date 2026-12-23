"""Generates app/vaultmount.ico from the same drawing the tray icon uses."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vaultmount.tray import make_icon_image  # noqa: E402

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vaultmount.ico")
make_icon_image(False).resize((256, 256)).save(out, sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
print("wrote", out)
