"""Tray icon drawing (also the source of the .ico, see app/make_icon.py)."""


def make_icon_image(unlocked):
    from PIL import Image, ImageDraw
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    body = (34, 139, 34) if unlocked else (110, 110, 110)
    d.rounded_rectangle((12, 28, 52, 58), radius=6, fill=body)
    if unlocked:   # shackle swung open
        d.arc((22, 4, 52, 34), start=180, end=360, fill=body, width=6)
        d.line((49, 19, 49, 28), fill=body, width=6)
    else:
        d.arc((17, 6, 47, 36), start=180, end=360, fill=body, width=6)
        d.line((20, 21, 20, 30), fill=body, width=6)
        d.line((44, 21, 44, 30), fill=body, width=6)
    d.ellipse((28, 38, 36, 46), fill=(255, 255, 255))
    return img
