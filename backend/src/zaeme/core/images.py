"""Receipt photos: made small before they go into git.

Receipts are kept for 10 years (Art. 958f OR), and every byte stays in the git history forever.
A phone photo has 3–8 MB; re-encoded to JPEG with at most 2 000 px on the long side it has about
300 KB and is still easy to read. PDFs and other files are stored as uploaded.

HEIC (the iPhone's own format) is refused with a message: Pillow can't read it without a plugin
(``pillow-heif``, a binary dependency with its own codec), so it could neither be made small nor
lose its GPS position, and most browsers can't show it to the treasurer. An iPhone sends a photo
picked in the browser as JPEG anyway; only a HEIC file chosen from the files app reaches us.
Overwriting the EXIF item inside the HEIC container without decoding would be possible, but a
receipt that might not open in 10 years is worse than one the member uploads again as JPEG.

``shrink()`` decodes the whole photo: call it before ``repo.write()``, so the write lock is not held
while it runs.
"""

from __future__ import annotations

import io

from .errors import UserError
from .i18n import _

MAX_SIDE = 2000
QUALITY = 82
PHOTO_TYPES = {"jpg", "jpeg", "png", "webp"}   # what Pillow reads without extra plugins (not HEIC)
HEIC_TYPES = {"heic", "heif"}                   # refused with a clear message (see above)
# pixels decoded at most: a few hundred KB of PNG can unpack into gigabytes of memory. A JPEG is
# decoded at a reduced size first (``draft``), so large phone photos still fit (up to Pillow's own limit of
# about 179 MP, refused on open).
MAX_PIXELS = 40_000_000
# what can tell where, when and with which device a photo was taken
METADATA = ("exif", "xmp", "XML:com.adobe.xmp", "icc_profile", "photoshop", "comment")


class ImageTooLarge(UserError):
    pass


class HeicNotSupported(UserError):
    pass


def _too_large() -> ImageTooLarge:
    return ImageTooLarge(_("Bild zu gross (max. %(mp)s Megapixel). Bitte ein kleineres Foto hochladen.",
                           mp=MAX_PIXELS // 1_000_000))


def shrink(data: bytes, ext: str) -> tuple[bytes, str]:
    """Return ``(data, ext)``: a smaller JPEG for photos, else the input unchanged.

    The photo is turned upright (EXIF orientation, which is then dropped together with the other
    metadata such as GPS position). It is replaced when the result is smaller, and always when the
    upload carries metadata. Raises ``ImageTooLarge`` for an image with too many pixels and
    ``HeicNotSupported`` for a HEIC photo.
    """
    ext = ext.lower()
    if ext in HEIC_TYPES:
        raise HeicNotSupported(_("HEIC-Fotos kann Zäme nicht verkleinern und nicht von Standort- und Gerätedaten "
                                 "befreien. Bitte das Foto als JPG oder PDF hochladen (iPhone: Einstellungen › "
                                 "Kamera › Formate › «Maximale Kompatibilität»)."))
    if ext not in PHOTO_TYPES:
        return data, ext
    from PIL import Image, ImageOps

    try:
        with Image.open(io.BytesIO(data)) as img:
            img.draft("RGB", (MAX_SIDE, MAX_SIDE))   # JPEG only: decode at 1/2, 1/4 or 1/8 size
            if img.width * img.height > MAX_PIXELS:
                raise _too_large()
            img.load()
            meta = any(k in img.info for k in METADATA) or bool(getattr(img, "text", None))
            if img.mode not in ("RGB", "L", "RGBA", "LA"):
                img = img.convert("RGBA")             # palette images: scaled smoothly, not pixel by pixel
            img.thumbnail((MAX_SIDE, MAX_SIDE))      # first, so the steps below work on the small image
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "L"):
                # transparent screenshots: on white, like paper
                rgba = img.convert("RGBA")
                img = Image.new("RGB", rgba.size, "white")
                img.paste(rgba, mask=rgba.getchannel("A"))
            out = io.BytesIO()
            img.save(out, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    except ImageTooLarge:
        raise
    except Image.DecompressionBombError:   # Pillow's own limit (twice MAX_IMAGE_PIXELS), checked on open
        raise _too_large() from None
    except Exception:  # noqa: BLE001 - an unreadable image is kept as it is: the receipt matters more
        return data, ext
    small = out.getvalue()
    return (small, "jpg") if meta or len(small) < len(data) else (data, ext)
