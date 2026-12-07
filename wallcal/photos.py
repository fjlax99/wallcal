"""Photo storage: uploads are shrunk to ~1080px, rotated upright, and saved as JPEG."""
import re
import time
import uuid

from PIL import Image, ImageOps

from . import paths

try:  # iPhone HEIC photos, if pillow-heif is installed
    from pillow_heif import register_heif_opener
    register_heif_opener()
except Exception:
    pass

LONG_SIDE = 1080
THUMB_SIDE = 320
NAME_RE = re.compile(r"^[0-9]+_[0-9a-f]{8}\.jpg$")
Image.MAX_IMAGE_PIXELS = 120_000_000


def list_photos():
    paths.ensure_dirs()
    files = [p for p in paths.PHOTOS_DIR.iterdir() if NAME_RE.match(p.name)]
    return sorted(files, key=lambda p: p.name, reverse=True)  # newest first


def save_upload(fileobj):
    """Process one uploaded image. Returns the saved file name."""
    paths.ensure_dirs()
    with Image.open(fileobj) as im:
        if im.format == "JPEG":
            im.draft("RGB", (LONG_SIDE * 2, LONG_SIDE * 2))  # fast, decodes at reduced size
        im = ImageOps.exif_transpose(im)  # respect the phone's rotation flag
        if im.mode not in ("RGB", "L"):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            rgba = im.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[-1])
            im = bg
        im = im.convert("RGB")
        im.thumbnail((LONG_SIDE, LONG_SIDE), Image.LANCZOS)
        name = f"{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}.jpg"
        tmp = paths.PHOTOS_DIR / f".{name}.part"
        im.save(tmp, "JPEG", quality=88, optimize=True)  # no EXIF: already upright
        thumb = im.copy()
        thumb.thumbnail((THUMB_SIDE, THUMB_SIDE), Image.LANCZOS)
        thumb.save(paths.THUMBS_DIR / name, "JPEG", quality=80)
        tmp.rename(paths.PHOTOS_DIR / name)
    return name


def delete(name):
    if not NAME_RE.match(name):
        return False
    found = False
    for d in (paths.PHOTOS_DIR, paths.THUMBS_DIR):
        p = d / name
        if p.exists():
            p.unlink()
            found = True
    return found
