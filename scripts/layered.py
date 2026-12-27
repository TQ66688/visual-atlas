"""Write 8-bit sRGB PSD files with cropped, normal-blend raster layers."""

from pathlib import Path
from struct import pack

from PIL import ImageCms


def _block(data):
    return pack(">I", len(data)) + data


def _resource(key, data):
    return b"8BIM" + pack(">H2x", key) + _block(data) + b"\0" * (len(data) % 2)


def _record(index, name, box):
    # Legacy readers display a Pascal string. Unicode-aware readers use luni.
    short = name.encode("ascii", "ignore").strip()[:255] or f"Layer {index}".encode()
    legacy = bytes([len(short)]) + short
    legacy += b"\0" * (-len(legacy) % 4)
    text = name.encode("utf-16-be")
    extra = (bytes(8) + legacy  # No mask or blending ranges
             + b"8BIMluni" + _block(pack(">I", len(text) // 2) + text)
             + b"8BIMlyid" + _block(pack(">I", index)))

    left, top, right, bottom = box
    pixels = (right - left) * (bottom - top)
    length = 2 + pixels + pixels % 2  # Compression flag + plane + even padding
    record = (pack(">iiiiH", top, left, bottom, right, 4)
              + b"".join(pack(">hI", channel, length) for channel in (-1, 0, 1, 2))
              + b"8BIMnorm" + bytes([255, 0, 8, 0]) + _block(extra))
    return record, 4 * length


def write_psd(path, layers, composite, dpi=300):
    """Save bottom-to-top (name, full-canvas RGBA image) pairs and an RGB preview.

    The caller supplies the flattened RGB preview in sRGB. Text is stored as
    pixels. Empty layers retain their names as single transparent pixels.
    """
    width, height = composite.size
    if composite.mode != "RGB" or not (1 <= width <= 30000 and 1 <= height <= 30000):
        raise ValueError("PSD preview must be RGB and 1 to 30000 pixels on each side")
    if not 1 <= dpi <= 65535:
        raise ValueError("DPI must be between 1 and 65535")
    layers = list(layers)
    if not 1 <= len(layers) <= 8000:
        raise ValueError("PSD requires 1 to 8000 layers")

    resolution = round(dpi * 65536)
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    resources = (_resource(1005, pack(">IHHIHH", resolution, 1, 1, resolution, 1, 1))
                 + _resource(1039, profile))
    header = pack(">4sH6xHIIHHII", b"8BPS", 1, 3, height, width, 8, 3, 0, len(resources))
    records, boxes = [], []
    size = 2  # Signed layer count
    for i, (name, image) in enumerate(layers, 1):
        if not isinstance(name, str) or not name.strip() or "\0" in name:
            raise ValueError(f"Invalid name for layer {i}")
        if image.mode != "RGBA" or image.size != composite.size:
            raise ValueError(f"Layer {i} must be RGBA and match the preview size")
        box = image.getchannel("A").getbbox() or (0, 0, 1, 1)
        record, pixels = _record(i, name, box)
        size += len(record) + pixels
        records.append(record)
        boxes.append(box)

    if len(header) + len(resources) + size + 14 + 3 * width * height >= 2**31:
        raise ValueError("PSD would reach 2 GiB. Reduce the canvas size or layer count")

    # Stream a single channel at a time instead of caching every layer's bytes.
    with Path(path).open("wb") as out:
        out.write(header)
        out.write(resources)
        out.write(pack(">IIh", size + 8, size, len(layers)))
        out.writelines(records)
        for (_, image), box in zip(layers, boxes):
            for band in "ARGB":
                out.write(b"\0\0")
                plane = image.getchannel(band).crop(box).tobytes()
                out.write(plane)
                if len(plane) % 2:
                    out.write(b"\0")
        out.write(bytes(6))  # Empty global mask, uncompressed composite
        for band in "RGB":
            out.write(composite.getchannel(band).tobytes())
