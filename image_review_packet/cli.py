import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .sheet import collect, write_sheet


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Turn a folder of images into one portable offline review sheet.")
    parser.add_argument("--version", action="version", version=f"image-review-packet {__version__}")
    parser.add_argument("directory", type=Path)
    parser.add_argument("-o", "--output", type=Path, default=Path("contact-sheet.html"))
    parser.add_argument("--title", default="Image review")
    parser.add_argument("--recursive", action="store_true", help="include image files inside subfolders")
    parser.add_argument("--pattern", default="*", help="case-insensitive glob for relative paths, e.g. '*-final.png'")
    parser.add_argument("--max-mib", type=int, default=24, help="maximum combined image payload before base64 encoding (default: 24)")
    parser.add_argument("--max-images", type=int, default=250, help="maximum number of images (default: 250)")
    args = parser.parse_args(argv)
    if not 1 <= args.max_mib <= 1024 or not 1 <= args.max_images <= 10000:
        parser.error("--max-mib must be 1–1024 and --max-images must be 1–10000")
    if args.output.suffix.lower() not in {".html", ".htm"}:
        parser.error("output must have an .html or .htm extension")
    try:
        images = collect(args.directory, args.recursive, args.pattern, args.max_mib * 1024**2, args.max_images)
        raw_bytes = write_sheet(args.output, args.title, images, args.max_mib * 1024**2)
    except (OSError, ValueError) as error:
        print(f"image-review-packet: {error}", file=sys.stderr)
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    print(f"{len(images)} images | {raw_bytes / 1024**2:.2f} MiB original payload | {os.fspath(args.output)}")
    return 0
