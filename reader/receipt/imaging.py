"""Image preparation for the vision model."""
import io

from PIL import Image, ImageFilter, ImageOps

from .config import settings

EncodedImage = tuple[bytes, str]


def decode(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data)).convert("RGB")
    side = settings.max_image_side_px
    if max(image.size) > side:
        image.thumbnail((side, side))
    return image


def encode_jpeg(image: Image.Image) -> EncodedImage:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=settings.jpeg_quality)
    return buffer.getvalue(), "image/jpeg"


def enhance(image: Image.Image, min_side: int = 1500) -> Image.Image:
    """Upscale small images, stretch contrast and sharpen lightly (an ablation option; it lowered accuracy)."""
    if max(image.size) < min_side:
        scale = min_side / max(image.size)
        image = image.resize((int(image.width * scale), int(image.height * scale)), Image.LANCZOS)
    image = ImageOps.autocontrast(image, cutoff=1)
    return image.filter(ImageFilter.UnsharpMask(radius=2, percent=120, threshold=2))


def zoomed_halves(image: Image.Image) -> list[EncodedImage]:
    """Top and bottom halves (15% overlap), upscaled up to 2x, to help read small print."""
    width, height = image.size
    crops = []
    for top, bottom in ((0, int(height * 0.58)), (int(height * 0.42), height)):
        crop = image.crop((0, top, width, bottom))
        scale = min(2.0, settings.max_image_side_px / max(crop.size))
        crops.append(encode_jpeg(crop.resize((int(crop.width * scale), int(crop.height * scale)), Image.LANCZOS)))
    return crops
