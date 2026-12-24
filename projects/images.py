"""Upload safety for images.

Every uploaded image is opened with Pillow, checked, and re-encoded. Re-encoding
strips metadata (phone photos often carry GPS location in EXIF) and guarantees the
stored file really is an image, whatever the uploader claimed. Stored files get a
random name, so user-supplied file names never reach the disk.
"""

import io
import uuid

from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import serializers

MAX_BYTES = 5 * 1024 * 1024
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")
MIN_SIDE = 300
MAX_SIDE = 2000  # longest side after resizing
Image.MAX_IMAGE_PIXELS = 40_000_000  # refuse decompression bombs


def clean_image(upload, *, min_side: int = MIN_SIDE) -> ContentFile:
    if upload.size > MAX_BYTES:
        raise serializers.ValidationError("Each image must be 5 MB or smaller.")
    try:
        # Only these decoders ever touch the file: each other format Pillow can read (TIFF,
        # EPS, PSD…) is code an attacker could aim at.
        with Image.open(upload, formats=ALLOWED_FORMATS) as probe:
            probe.verify()
        upload.seek(0)
        image = Image.open(upload, formats=ALLOWED_FORMATS)
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError):
        raise serializers.ValidationError("That file isn't a valid image. Use a JPEG, PNG or WebP photo.")
    if min(image.size) < min_side:
        raise serializers.ValidationError(f"Images must be at least {min_side} pixels on each side.")

    image = ImageOps.exif_transpose(image)  # keep the photo the right way up
    if image.mode not in ("RGB", "L"):
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image.convert("RGBA"), mask=image.convert("RGBA").split()[-1])
        image = background
    image = image.convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE))

    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True, progressive=True)  # no EXIF written
    return ContentFile(buffer.getvalue(), name=f"{uuid.uuid4().hex}.jpg")
