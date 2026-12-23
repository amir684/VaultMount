"""Generates app/vaultmount.ico from the same drawing the tray icon uses."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from vaultmount import make_icon_image
out = os.path.join(os.path.dirname(__file__), "vaultmount.ico")
make_icon_image(False).resize((256, 256)).save(out, sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
print("wrote", out)
