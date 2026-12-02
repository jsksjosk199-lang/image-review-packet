import base64
import hashlib
import os
import stat
from dataclasses import dataclass
from fnmatch import fnmatchcase
from html import escape
from importlib import resources
from pathlib import Path
from string import Template
from tempfile import NamedTemporaryFile

EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


@dataclass(frozen=True)
class Image:
    path: Path
    relative: str


def _linked(path: Path) -> bool:
    attributes = path.lstat()
    return stat.S_ISLNK(attributes.st_mode) or bool(
        getattr(attributes, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def collect(root: Path, recursive: bool, pattern: str, max_bytes: int, max_images: int) -> list[Image]:
    if not root.is_dir():
        raise ValueError(f"{root}: expected a directory")

    def walk_error(error: OSError) -> None:
        raise error

    total = 0
    images = []
    for base, dirs, files in os.walk(root, onerror=walk_error, followlinks=False):
        base_path = Path(base)
        dirs[:] = [name for name in dirs if not _linked(base_path / name)] if recursive else []
        for name in files:
            path = base_path / name
            if path.suffix.lower() not in EXTENSIONS:
                continue
            relative = path.relative_to(root).as_posix()
            if not fnmatchcase(relative.casefold(), pattern.casefold()):
                continue
            if _linked(path) or not path.is_file():
                continue
            total += path.stat().st_size
            if total > max_bytes:
                raise ValueError("Selected images exceed --max-mib. Narrow the selection or raise the limit.")
            images.append(Image(path, relative))
            if len(images) > max_images:
                raise ValueError("Selected images exceed --max-images. Narrow the selection or raise the limit.")
    if not images:
        raise ValueError("No PNG, JPG, GIF, or WebP images matched the selected folder and pattern.")
    return sorted(images, key=lambda image: (image.relative.casefold(), image.relative))


def _mime(data: bytes, suffix: str) -> str | None:
    if suffix == ".png" and len(data) >= 33 and data[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
        return "image/png"
    if suffix in {".jpg", ".jpeg"} and len(data) >= 12 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if suffix == ".gif" and len(data) >= 14 and data[:6] in {b"GIF87a", b"GIF89a"}:
        return "image/gif"
    if (suffix == ".webp" and len(data) >= 20 and data[:4] == b"RIFF"
            and data[8:12] == b"WEBP" and data[12:16] in {b"VP8 ", b"VP8L", b"VP8X"}):
        return "image/webp"
    return None


def _card(image: Image, data: bytes, mime: str, digest: str, image_id: str) -> str:
    name = escape(image.relative)
    payload = base64.b64encode(data).decode("ascii")
    return (
        f'<article class="image-card" data-card data-id="{image_id}" data-path="{name}" '
        f'data-sha256="{digest}" data-status="" tabindex="0" aria-label="{name}">'
        f'<button type="button" class="zoom" data-zoom aria-label="Enlarge {name}">'
        f'<img src="data:{mime};base64,{payload}" loading="lazy" alt=""></button>'
        f'<div class="meta"><h2>{name}</h2><span>{len(data):,} bytes</span></div>'
        '<div class="actions" aria-label="Review decision">'
        '<button type="button" data-mark="keep" aria-pressed="false">Keep</button>'
        '<button type="button" data-mark="revisit" aria-pressed="false">Revisit</button>'
        '<button type="button" data-mark="pass" aria-pressed="false">Pass</button>'
        '<button type="button" data-mark="" aria-label="Clear decision">Clear</button>'
        '</div></article>\n'
    )


def write_sheet(output: Path, title: str, images: list[Image], max_bytes: int) -> int:
    template = resources.files("image_review_packet").joinpath("sheet.html").read_text(encoding="utf-8")
    before, after = template.split("$cards", maxsplit=1)
    escaped_title = escape(title)
    prefix = Template(before).substitute(title=escaped_title, count=len(images))
    scratch = None
    total = 0
    bundle_hash = hashlib.sha256()
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=output.parent, delete=False) as stream:
            scratch = Path(stream.name)
            stream.write(prefix)
            for image in images:
                if _linked(image.path) or not image.path.is_file():
                    raise ValueError(f"{image.relative}: image changed during collection")
                with image.path.open("rb") as source:
                    data = source.read(max_bytes - total + 1)
                total += len(data)
                if total > max_bytes:
                    raise ValueError("Images grew beyond --max-mib while writing the sheet.")
                mime = _mime(data, image.path.suffix.lower())
                if mime is None:
                    raise ValueError(f"{image.relative}: image signature does not match its extension")
                digest = hashlib.sha256(data).hexdigest()
                identity = f"{image.relative}\0{digest}".encode("utf-8")
                image_id = hashlib.sha256(identity).hexdigest()
                bundle_hash.update(bytes.fromhex(image_id))
                stream.write(_card(image, data, mime, digest, image_id))
            stream.write(Template(after).substitute(sheet_id=bundle_hash.hexdigest()))
        os.replace(scratch, output)
    finally:
        if scratch is not None:
            scratch.unlink(missing_ok=True)
    return total
