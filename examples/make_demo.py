"""Generate six synthetic color studies for the Image Review Packet demo."""

import math
import struct
import sys
import zlib
from pathlib import Path

PALETTES = {
    "01-paper-moss.png": ((236, 226, 186), (82, 104, 75), (39, 57, 43)),
    "02-paper-lake.png": ((222, 230, 225), (83, 137, 145), (33, 57, 80)),
    "03-paper-plum.png": ((236, 205, 200), (145, 76, 97), (68, 41, 73)),
    "04-paper-lichen.png": ((230, 224, 180), (135, 142, 76), (63, 72, 50)),
    "05-paper-clay.png": ((240, 211, 178), (190, 107, 68), (93, 55, 57)),
    "06-paper-night.png": ((210, 209, 233), (88, 89, 154), (45, 41, 74)),
}
WIDTH, HEIGHT = 352, 240


def _chunk(kind: bytes, content: bytes) -> bytes:
    return (struct.pack(">I", len(content)) + kind + content
            + struct.pack(">I", zlib.crc32(kind + content)))


def sample_image(palette: tuple, variant: int) -> bytes:
    rows = bytearray()
    for y in range(HEIGHT):
        rows.append(0)
        for x in range(WIDTH):
            wave = 60 * math.sin((x + variant * 18) / 96) + 20 * math.sin((x + 24) / 42)
            index = 0 if y < wave + 61 else 1 if y < wave + 151 else 2
            color = palette[index]
            texture = (x * 31 + y * 73 + (x * y) % 13) % 9 - 4
            rows.extend(max(0, min(255, channel + texture)) for channel in color)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">2I5B", WIDTH, HEIGHT, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + _chunk(b"IEND", b"")
    )


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python examples/make_demo.py OUTPUT_FOLDER", file=sys.stderr)
        return 2
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for position, (filename, palette) in enumerate(PALETTES.items()):
        (folder / filename).write_bytes(sample_image(palette, position))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
