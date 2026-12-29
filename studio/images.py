"""Validation and preparation of uploaded photographs."""
import io
import uuid

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image, ImageOps

from .i18n import L

MAX_UPLOAD_MB = 15
MAX_SIDE = 1800
MAX_PIXELS = 50_000_000


def validate_photo(file):
    if file.size > MAX_UPLOAD_MB * 1024 * 1024:
        raise ValidationError(L(f"Файл больше {MAX_UPLOAD_MB} МБ.", f"Файл {MAX_UPLOAD_MB} МБдан чоң."))
    position = file.tell() if hasattr(file, "tell") else 0
    try:
        file.seek(0)
        with Image.open(file) as image:
            too_big = image.width * image.height > MAX_PIXELS
            bad_format = image.format not in {"JPEG", "PNG", "WEBP"}
    except Exception:
        raise ValidationError(L("Не удалось прочитать изображение.", "Сүрөттү окуу мүмкүн болгон жок."))
    finally:
        file.seek(position)
    if bad_format:
        raise ValidationError(L("Подходят только JPG, PNG и WEBP.", "JPG, PNG жана WEBP гана жарайт."))
    if too_big:
        raise ValidationError(L("Слишком большое разрешение.", "Сүрөттүн өлчөмү өтө чоң."))


def process_upload(field_file):
    """Rotate by EXIF, shrink large photos and store as JPEG under a random name."""
    if not field_file or field_file._committed:
        return
    field_file.file.seek(0)
    with Image.open(field_file.file) as source:
        image = ImageOps.exif_transpose(source)
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        if image.mode != "RGB":
            rgba = image.convert("RGBA")
            image = Image.new("RGB", rgba.size, (255, 255, 255))
            image.paste(rgba, mask=rgba.split()[-1])
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=87, optimize=True)
    field_file.save(f"{uuid.uuid4().hex}.jpg", ContentFile(buffer.getvalue()), save=False)
