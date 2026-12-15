from __future__ import annotations

from io import BytesIO
from typing import Tuple

import numpy as np
from PIL import Image, UnidentifiedImageError

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png"}
ALLOWED_PIL_FORMATS = {"JPEG", "PNG"}


class ImageValidationError(ValueError):
    """Raised when an uploaded image is invalid or unsupported."""


def _validate_filename(filename: str | None) -> str:
    if not filename:
        raise ImageValidationError("A filename is required.")
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ImageValidationError(
            f"Unsupported file extension '{suffix or '(none)'}'. Allowed: {allowed}."
        )
    return filename


def _validate_content_type(content_type: str | None) -> None:
    # Content-Type may be missing in some clients; we still validate actual bytes.
    if content_type and content_type.lower() not in ALLOWED_CONTENT_TYPES:
        allowed = ", ".join(sorted(ALLOWED_CONTENT_TYPES))
        raise ImageValidationError(
            f"Unsupported content type '{content_type}'. Allowed: {allowed}."
        )


def _read_preprocess_core(
    *,
    file_bytes: bytes,
    filename: str | None,
    content_type: str | None,
    target_size: Tuple[int, int] = (224, 224),
    max_bytes: int | None = None,
) -> tuple[np.ndarray, tuple[int, int], np.ndarray]:
    """Validate and preprocess an uploaded image.

    Returns:
        (image_batch, (original_width, original_height), original_rgb_uint8)
    """
    safe_name = _validate_filename(filename)
    _validate_content_type(content_type)

    if not file_bytes:
        raise ImageValidationError("The uploaded file is empty.")
    if max_bytes is not None and len(file_bytes) > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise ImageValidationError(
            f"File is too large ({len(file_bytes) / (1024 * 1024):.2f} MB). "
            f"Maximum allowed size is {max_mb:.2f} MB."
        )

    try:
        with Image.open(BytesIO(file_bytes)) as img:
            # Verify integrity before use. verify() can invalidate the lazy loader,
            # so we reopen after verification.
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ImageValidationError(
            f"Could not read '{safe_name}' as a valid image. The file may be corrupted or unsupported."
        ) from exc

    try:
        with Image.open(BytesIO(file_bytes)) as img:
            img_format = (img.format or "").upper()
            if img_format not in ALLOWED_PIL_FORMATS:
                raise ImageValidationError(
                    f"Unsupported image format '{img_format or 'unknown'}'. Allowed: JPEG, PNG."
                )

            original_width, original_height = img.size
            if original_width < 1 or original_height < 1:
                raise ImageValidationError("Image dimensions must be positive.")

            # Normalize modes safely.
            # - RGB: as-is
            # - L (grayscale): convert to RGB
            # - RGBA/LA: composite on white then RGB (avoids black halos / alpha loss)
            # - CMYK and other modes: convert to RGB
            if img.mode == "RGB":
                normalized = img.copy()
            elif img.mode in ("RGBA", "LA") or (
                img.mode == "P" and "transparency" in img.info
            ):
                rgba = img.convert("RGBA")
                background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                normalized = Image.alpha_composite(background, rgba).convert("RGB")
            elif img.mode == "CMYK":
                normalized = img.convert("RGB")
            else:
                # Handles L, P (no transparency), 1, I;F, etc.
                normalized = img.convert("RGB")

            original_rgb = np.asarray(normalized, dtype=np.uint8)

            # PIL resize expects (width, height). Use bilinear resampling.
            resized = normalized.resize(
                (target_size[0], target_size[1]),
                resample=Image.Resampling.BILINEAR,
            )
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ImageValidationError(
            f"Failed to process '{safe_name}'. The image may be corrupted or unsupported."
        ) from exc

    array = np.asarray(resized, dtype=np.float32)
    if array.shape != (target_size[1], target_size[0], 3):
        raise ImageValidationError(
            f"Preprocessed image has unexpected shape {array.shape}; expected "
            f"({target_size[1]}, {target_size[0]}, 3)."
        )

    # Defensive range check (should already be 0-255).
    if not np.isfinite(array).all():
        raise ImageValidationError("Image contains non-finite pixel values.")
    if array.min() < 0.0 or array.max() > 255.0:
        # Clip only in pathological cases; do not rescale.
        array = np.clip(array, 0.0, 255.0).astype(np.float32)

    batch = np.expand_dims(array, axis=0)
    return batch, (original_width, original_height), original_rgb


def read_and_preprocess_image(
    *,
    file_bytes: bytes,
    filename: str | None,
    content_type: str | None,
    target_size: Tuple[int, int] = (224, 224),
    max_bytes: int | None = None,
) -> tuple[np.ndarray, tuple[int, int]]:
    """Validate and preprocess an uploaded image for model inference.

    Returns:
        (image_array, (original_width, original_height))

    Preprocessing:
        - Validates extension/content type and actual image content.
        - Handles RGB, grayscale, RGBA, and CMYK inputs safely.
        - Converts to RGB.
        - Resizes to target_size using bilinear resampling (PIL default), matching
          the standard Keras image loading/training resize behavior.
        - Converts to float32 with pixel values preserved in [0, 255].
        - Adds batch dimension -> shape (1, H, W, 3).

    IMPORTANT: Does NOT rescale by 1/255 and does NOT apply model-specific
    preprocessing. Both deployed models contain internal Rescaling layers.
    """
    batch, dims, _original_rgb = _read_preprocess_core(
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
        target_size=target_size,
        max_bytes=max_bytes,
    )
    return batch, dims


def read_and_preprocess_image_with_original(
    *,
    file_bytes: bytes,
    filename: str | None,
    content_type: str | None,
    target_size: Tuple[int, int] = (224, 224),
    max_bytes: int | None = None,
) -> tuple[np.ndarray, tuple[int, int], np.ndarray]:
    """Like read_and_preprocess_image, but also returns the original RGB image.

    Returns:
        (image_batch, (original_width, original_height), original_rgb_uint8)
    """
    return _read_preprocess_core(
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
        target_size=target_size,
        max_bytes=max_bytes,
    )
