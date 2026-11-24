#!/usr/bin/env python3
"""Stitch multiple labelled CAD render PNGs into a clean inspection contact sheet."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def load_font(size: int):
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:
                pass
    return ImageFont.load_default()


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a labelled multi-view CAD contact sheet PNG.")
    parser.add_argument("--view", action="append", required=True, help="LABEL=path/to/view.png (repeatable)")
    parser.add_argument("--out", type=Path, required=True, help="Output contact sheet PNG path")
    parser.add_argument("--title", type=str, default="CAD Multi-Angle Inspection", help="Header title")
    parser.add_argument("--subtitle", type=str, default="", help="Optional metrics/dimensions footer")
    parser.add_argument("--cols", type=int, default=2, help="Number of grid columns (default: 2)")
    args = parser.parse_args()

    entries: list[tuple[str, Image.Image]] = []
    for spec in args.view:
        if "=" in spec:
            label, path_str = spec.split("=", 1)
        else:
            path_str = spec
            label = Path(path_str).stem.upper()
        p = Path(path_str)
        if not p.exists():
            print(f"Error: view image not found: {p}", file=sys.stderr)
            return 1
        entries.append((label.strip(), Image.open(p).convert("RGB")))

    cell_w = max(im.width for _, im in entries)
    cell_h = max(im.height for _, im in entries)
    cols = max(1, min(args.cols, len(entries)))
    rows = math.ceil(len(entries) / cols)

    pad = 16
    header_h = 54
    label_h = 30
    footer_h = 34 if args.subtitle else 12

    total_w = cols * cell_w + (cols + 1) * pad
    total_h = header_h + rows * (cell_h + label_h) + (rows + 1) * pad + footer_h

    canvas = Image.new("RGB", (total_w, total_h), (15, 23, 42))
    draw = ImageDraw.Draw(canvas)
    title_font = load_font(22)
    label_font = load_font(16)
    sub_font = load_font(14)

    draw.text((pad, 15), args.title, fill=(248, 250, 252), font=title_font)
    draw.line([(pad, header_h - 4), (total_w - pad, header_h - 4)], fill=(51, 65, 85), width=2)

    for idx, (label, img) in enumerate(entries):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cell_w + pad)
        y0 = header_h + pad + r * (cell_h + label_h + pad)

        # Card background & border
        draw.rectangle(
            [x0 - 2, y0 - 2, x0 + cell_w + 2, y0 + label_h + cell_h + 2],
            fill=(30, 41, 59),
            outline=(56, 189, 248),
            width=1,
        )
        draw.text((x0 + 10, y0 + 6), label, fill=(56, 189, 248), font=label_font)

        # Fit image centered inside cell
        scale = min(cell_w / img.width, cell_h / img.height)
        nw, nh = max(1, int(img.width * scale)), max(1, int(img.height * scale))
        resized = img if (nw == img.width and nh == img.height) else img.resize((nw, nh), Image.Resampling.LANCZOS)
        ox = x0 + (cell_w - nw) // 2
        oy = y0 + label_h + (cell_h - nh) // 2
        canvas.paste(resized, (ox, oy))

    if args.subtitle:
        draw.text((pad, total_h - footer_h + 8), args.subtitle, fill=(148, 163, 184), font=sub_font)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(args.out)
    print(str(args.out.resolve()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
