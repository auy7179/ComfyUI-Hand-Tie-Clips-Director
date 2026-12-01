"""Local display-only video previews; no reference or renderer integration."""
import base64
import binascii
import hashlib
import re
from pathlib import Path

MAX_CLIP_BYTES = 8 * 1024 * 1024
CLIP_NAME = re.compile(r"[0-9a-f]{64}\.(?:mp4|webm)")


def decode_clip(encoded, ext):
    if ext not in ("mp4", "webm") or not isinstance(encoded, str):
        raise ValueError("Only MP4 and WebM clips are supported")
    if len(encoded) > ((MAX_CLIP_BYTES + 2) // 3) * 4:
        raise ValueError("Clip exceeds 8 MiB")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Invalid clip encoding") from exc
    if len(data) > MAX_CLIP_BYTES:
        raise ValueError("Clip exceeds 8 MiB")
    if ext == "mp4":
        valid = len(data) >= 16 and data[4:8] == b"ftyp" and 16 <= int.from_bytes(data[:4], "big") <= len(data)
    else:
        valid = data.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in data[:4096]
    if not valid:
        raise ValueError("Clip container header does not match extension")
    return data


def clip_name(data, ext):
    return hashlib.sha256(data).hexdigest() + "." + ext


def clip_path(root, name):
    if not isinstance(name, str) or not CLIP_NAME.fullmatch(name):
        raise ValueError("Invalid clip name")
    root = Path(root)
    if root.is_symlink():
        raise ValueError("Unsafe preview directory")
    file = root / name
    if file.is_symlink() or not file.resolve().is_relative_to(root.resolve()):
        raise ValueError("Unsafe clip path")
    return file
