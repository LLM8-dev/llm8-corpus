#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright Logically Magic Inc. <hello@logicallymagic.com>
# SPDX-FileCopyrightText: Copyright Hamid Jahanzad <Hamid@Jahanzad.com>
# SPDX-FileCopyrightText: Copyright Contributors to the LLM8:Corpus
# SPDX-License-Identifier: Apache-2.0

"""Build a vision dataset (`vision.dat`) for the llm8 trainer
(`design/llm8-vision-design.md` §7.4).

Two modes:

  1. No `--images`: the deterministic synthetic demo. Six shapes at two
     brightness levels, 8x8 grayscale, captions `shape=<name> brightness=<lvl>`.
     The tiny model memorizes them and proves the vision loop end to end.
  2. `--images <dir>`: every `.pgm` (P5) or `.ppm` (P6) file paired with a
     `.txt` caption of the same stem. Pixels normalize to [-1, 1].

Output format (VIS §4.4): magic "LLM8VIS1", record count, then
image geometry, caption length, caption bytes, and little-endian f32 pixels.
"""
import argparse
import struct
import sys
from pathlib import Path


def shape_fn(name: str):
    """Return a predicate over (x, y) on an h x w grid."""
    if name == "square":
        return lambda x, y, w, h: w // 4 <= x < 3 * w // 4 and h // 4 <= y < 3 * h // 4
    if name == "cross":
        return lambda x, y, w, h: x == w // 2 or y == h // 2
    if name == "bar_h":
        return lambda x, y, w, h: y == h // 2
    if name == "bar_v":
        return lambda x, y, w, h: x == w // 2
    if name == "diagonal":
        return lambda x, y, w, h: x == y
    if name == "ring":
        def ring(x, y, w, h):
            dx = x - w // 2
            dy = y - h // 2
            r2 = dx * dx + dy * dy
            lo = (w // 4) ** 2
            hi = (w // 3 + 1) ** 2
            return lo <= r2 <= hi

        return ring
    raise ValueError(f"unknown shape {name}")


SHAPES = ["square", "cross", "bar_h", "bar_v", "diagonal", "ring"]
LEVELS = [("low", 0.45), ("high", 0.95)]


def synthetic(h: int, w: int, c: int):
    """Deterministic six-shape x two-brightness demo set."""
    samples = []
    for name in SHAPES:
        fn = shape_fn(name)
        for lvl_name, lvl in LEVELS:
            pixels = []
            for y in range(h):
                for x in range(w):
                    on = fn(x, y, w, h)
                    v = lvl if on else -lvl * 0.32
                    for _ in range(c):
                        pixels.append(float(v))
            samples.append((f"shape={name} brightness={lvl_name}", pixels))
    return samples


def read_pnm(path: Path):
    """Read PGM (P5) or PPM (P6) with maxval 255. Returns (h, w, c, pixels)."""
    data = path.read_bytes()
    if not data.startswith(b"P5") and not data.startswith(b"P6"):
        raise ValueError(f"{path}: expected P5 or P6, got {data[:2]!r}")
    channels = 1 if data.startswith(b"P5") else 3
    # header tokens: magic, width, height, maxval, then binary payload
    tokens = []
    i = 2
    while len(tokens) < 3:
        while i < len(data) and data[i] in b" \t\r\n":
            i += 1
        if i < len(data) and data[i : i + 1] == b"#":
            while i < len(data) and data[i : i + 1] != b"\n":
                i += 1
            continue
        start = i
        while i < len(data) and data[i] not in b" \t\r\n":
            i += 1
        tokens.append(int(data[start:i]))
    # exactly one whitespace byte separates maxval from the binary payload
    i += 1
    w, h, maxval = tokens
    if maxval != 255:
        raise ValueError(f"{path}: maxval {maxval} unsupported (need 255)")
    payload = data[i:]
    need = h * w * channels
    if len(payload) < need:
        raise ValueError(f"{path}: truncated payload {len(payload)} < {need}")
    pixels = [(b / 127.5) - 1.0 for b in payload[:need]]
    return h, w, channels, pixels


def from_images(directory: Path, h: int, w: int, c: int):
    samples = []
    for p in sorted(directory.iterdir()):
        if p.suffix.lower() not in (".pgm", ".ppm"):
            continue
        cap_path = p.with_suffix(".txt")
        if not cap_path.exists():
            print(f"  skip {p.name}: no {cap_path.name}", file=sys.stderr)
            continue
        ih, iw, ic, pixels = read_pnm(p)
        if (ih, iw, ic) != (h, w, c):
            print(
                f"  skip {p.name}: geometry {iw}x{ih}x{ic} != {w}x{h}x{c}",
                file=sys.stderr,
            )
            continue
        caption = " ".join(cap_path.read_text().split())
        samples.append((caption, pixels))
    if not samples:
        raise SystemExit(f"no usable image/caption pairs under {directory}")
    return samples


def write_dataset(path: Path, h: int, w: int, c: int, patch: int, samples):
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = bytearray()
    buf += b"LLM8VIS1"
    buf += struct.pack("<I", len(samples))
    for caption, pixels in samples:
        if len(pixels) != h * w * c:
            raise ValueError(f"pixel count {len(pixels)} != {h * w * c}")
        cap = caption.encode("utf-8")
        buf += struct.pack("<IIIII", h, w, c, patch, len(cap))
        buf += cap
        buf += struct.pack(f"<{len(pixels)}f", *pixels)
    path.write_bytes(bytes(buf))
    print(
        f"wrote {len(samples)} records to {path} ({len(buf)} bytes, "
        f"{h}x{w}x{c} patch {patch})",
        file=sys.stderr,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/vision.dat")
    ap.add_argument("--h", type=int, default=8)
    ap.add_argument("--w", type=int, default=8)
    ap.add_argument("--c", type=int, default=1)
    ap.add_argument("--patch", type=int, default=4)
    ap.add_argument(
        "--images",
        default="",
        help="directory of .pgm/.ppm files paired with .txt captions",
    )
    args = ap.parse_args()

    if args.patch == 0 or args.h % args.patch or args.w % args.patch:
        raise SystemExit(f"patch {args.patch} does not tile {args.h}x{args.w}")

    if args.images:
        samples = from_images(Path(args.images), args.h, args.w, args.c)
    else:
        samples = synthetic(args.h, args.w, args.c)
    write_dataset(Path(args.out), args.h, args.w, args.c, args.patch, samples)


if __name__ == "__main__":
    main()
