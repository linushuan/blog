"""Convert wide-gamut images (Mac screenshots, phone photos) to sRGB before Hugo runs.

Hugo drops the colour profile when it writes WebP, so an image that is not sRGB would
change colour. This rewrites only such files, in the CI checkout; the repo keeps the originals.
A file it cannot handle is reported and left as it is.
"""
import io
import sys
from pathlib import Path

from PIL import Image, ImageCms

SRGB = ImageCms.createProfile("sRGB")
SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def differs_from_srgb(profile):
    """True when colours in this profile look different once read as sRGB."""
    levels = (0, 64, 128, 192, 255)
    sample = Image.new("RGB", (125, 1))
    sample.putdata([(r, g, b) for r in levels for g in levels for b in levels])
    converted = ImageCms.profileToProfile(sample, profile, SRGB)
    return max(abs(a - b) for a, b in zip(sample.tobytes(), converted.tobytes())) > 4


def convert(path):
    with Image.open(path) as image:
        icc = image.info.get("icc_profile")
        if not icc or image.mode not in ("RGB", "RGBA") or getattr(image, "n_frames", 1) > 1:
            return False
        profile = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        if not differs_from_srgb(profile):
            return False
        alpha = image.getchannel("A") if image.mode == "RGBA" else None
        result = ImageCms.profileToProfile(image.convert("RGB"), profile, SRGB)
        if alpha:
            result.putalpha(alpha)
        result.info.pop("icc_profile", None)
        options = {"exif": image.getexif()}
        if image.format == "JPEG":
            options |= {"quality": 95, "subsampling": 0}
        elif image.format == "WEBP":
            options |= {"lossless": True}
        buffer = io.BytesIO()
        result.save(buffer, image.format, icc_profile=None, **options)
    path.write_bytes(buffer.getvalue())
    return True


for folder in sys.argv[1:]:
    for path in sorted(Path(folder).rglob("*")):
        if path.suffix.lower() in SUFFIXES:
            try:
                if convert(path):
                    print(f"Converted to sRGB: {path}")
            except Exception as error:
                print(f"::warning file={path}::Not converted to sRGB: {error}")
