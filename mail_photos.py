"""Small raster previews for an opted-in mailbox. No URL from message content is opened."""
import base64
import io
from pathlib import Path
import re
import sys

MAX_SOURCE = 8 * 1024 * 1024
MAX_PREVIEW = 32 * 1024
MAX_COUNT = 3


def preview(data, cid):
    if not data or len(data) > MAX_SOURCE:
        return None
    try:
        from PIL import Image, ImageOps
    except ImportError:
        vendor = str(Path(__file__).resolve().parent / "vendor")
        if vendor not in sys.path:
            sys.path.append(vendor)
        from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "GIF", "WEBP")) as image:
            if image.width * image.height > 32_000_000:
                return None
            image.thumbnail((960, 720))
            rgba = ImageOps.exif_transpose(image).convert("RGBA")
            rgb = Image.new("RGB", rgba.size, "white")
            rgb.paste(rgba, mask=rgba.getchannel("A"))
            for width in (960, 640, 400, 240):
                rgb.thumbnail((width, width))
                out = io.BytesIO()
                rgb.save(out, format="JPEG", quality=78, optimize=True)
                if out.tell() <= MAX_PREVIEW:
                    cid = (cid or "").strip("<>").lower()
                    return {"cid":cid if re.fullmatch(r"[a-z0-9._+@%-]{1,200}",cid) else "",
                            "data":base64.b64encode(out.getvalue()).decode("ascii")}
    except (OSError,ValueError,Image.DecompressionBombError):
        return None


def validated_photos(value):
    if not isinstance(value,list) or len(value)>MAX_COUNT:
        return []
    for photo in value:
        if (not isinstance(photo,dict) or set(photo)!={"cid","data"}
                or not isinstance(photo["cid"],str) or not re.fullmatch(r"[a-z0-9._+@%-]{0,200}",photo["cid"])
                or not isinstance(photo["data"],str) or len(photo["data"])>4*((MAX_PREVIEW+2)//3)):
            return []
        try:
            raw=base64.b64decode(photo["data"],validate=True)
        except ValueError:
            return []
        if len(raw)>MAX_PREVIEW or not raw.startswith(b"\xff\xd8\xff") or not raw.endswith(b"\xff\xd9"):
            return []
    return value
