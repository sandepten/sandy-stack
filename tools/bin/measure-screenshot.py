#!/usr/bin/env python3
"""Measure a PNG screenshot: find bands, column extents, and glyph runs.

Built because reading pixel values out of a screenshot otherwise costs three
throwaway scripts and a timeout. `sips` reports size only, PIL is often absent,
and NSBitmapImageRep.colorAt is far too slow per pixel for a full frame.

Everything is decoded with the standard library, so there is nothing to install.

  # Where does the table header band start and end, and how wide is it?
  measure-screenshot.py shot.png --band 400-600

  # Which x positions hold glyphs inside that band, as contiguous runs.
  measure-screenshot.py shot.png --runs 480-530 --min-gap 14 --light

  # Column boundaries, from the header labels of a data table.
  measure-screenshot.py shot.png --columns --band-y 480-530 --light

  # Dark text runs inside one body row, skipping the left drawer.
  measure-screenshot.py shot.png --runs 535-575 --min-gap 20 --x 300-1900
"""
import argparse
import struct
import sys
import zlib


def load(path):
    """Decode a non-interlaced 8-bit PNG into (width, height, channels, pixels).

    pixels is a bytes object of length width * height * channels, row major,
    top-left origin, so index (x, y) is (y * width + x) * channels.
    """
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit(f"measure-screenshot: not a PNG: {path}")

    offset = 8
    idat = bytearray()
    width = height = depth = color_type = None
    while offset < len(data):
        (length,) = struct.unpack(">I", data[offset:offset + 4])
        kind = data[offset + 4:offset + 8]
        chunk = data[offset + 8:offset + 8 + length]
        offset += 12 + length
        if kind == b"IHDR":
            width, height, depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
            if depth != 8:
                raise SystemExit("measure-screenshot: only 8-bit PNGs are supported")
            if interlace != 0:
                raise SystemExit("measure-screenshot: interlaced PNGs are not supported")
        elif kind == b"IDAT":
            idat += chunk
        elif kind == b"IEND":
            break

    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    stride = width * channels
    raw = zlib.decompress(bytes(idat))

    out = bytearray(height * stride)
    previous = bytearray(stride)
    pos = 0
    for y in range(height):
        filter_type = raw[pos]
        pos += 1
        line = bytearray(raw[pos:pos + stride])
        pos += stride
        if filter_type == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif filter_type == 2:
            for i in range(stride):
                line[i] = (line[i] + previous[i]) & 0xFF
        elif filter_type == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + previous[i]) >> 1)) & 0xFF
        elif filter_type == 4:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                above = previous[i]
                upper_left = previous[i - channels] if i >= channels else 0
                estimate = left + above - upper_left
                d_left = abs(estimate - left)
                d_above = abs(estimate - above)
                d_upper = abs(estimate - upper_left)
                if d_left <= d_above and d_left <= d_upper:
                    predictor = left
                elif d_above <= d_upper:
                    predictor = above
                else:
                    predictor = upper_left
                line[i] = (line[i] + predictor) & 0xFF
        elif filter_type != 0:
            raise SystemExit(f"measure-screenshot: unknown PNG filter {filter_type} on row {y}")
        out[y * stride:(y + 1) * stride] = line
        previous = line

    return width, height, channels, bytes(out)


class Frame:
    def __init__(self, path):
        self.path = path
        self.width, self.height, self.channels, self.pixels = load(path)

    def rgb(self, x, y):
        i = (y * self.width + x) * self.channels
        return self.pixels[i], self.pixels[i + 1], self.pixels[i + 2]

    def luma(self, x, y):
        r, g, b = self.rgb(x, y)
        return (r + g + b) // 3

    def is_blue(self, x, y, r=100, g=120, b=140):
        red, green, blue = self.rgb(x, y)
        return red < r and green < g and blue > b


def parse_span(text, label):
    try:
        low, high = text.split("-", 1)
        return int(low), int(high)
    except ValueError:
        raise SystemExit(f"measure-screenshot: {label} must look like 480-530, got {text!r}")


def runs(frame, y0, y1, light, threshold, min_gap, x0, x1):
    """Contiguous x runs where a pixel in the y band passes the light/dark test.

    min_gap is the whitespace, in pixels, that ends a run. Raise it to fuse the
    words of a label into one run, lower it to split a label from its icon.
    """
    columns = bytearray(x1 - x0)
    for x in range(x0, x1):
        for y in range(y0, y1 + 1):
            value = frame.luma(x, y)
            if (value > threshold) if light else (value < threshold):
                columns[x - x0] = 1
                break
    found = []
    start = -1
    gap = 0
    for index, hit in enumerate(columns):
        if hit:
            if start < 0:
                start = index
            gap = 0
        elif start >= 0:
            gap += 1
            if gap > min_gap:
                found.append((x0 + start, x0 + index - gap))
                start = -1
                gap = 0
    if start >= 0:
        found.append((x0 + start, x1 - 1))
    return found


def bands(frame, r, g, b, coverage):
    """Rows whose blue-pixel coverage across the full width clears a threshold.

    Used to locate structural bands such as a table header, whose y extent
    reveals the rendered header height.
    """
    step = 3
    needed = int((frame.width / step) * coverage)
    found = []
    start = -1
    for y in range(frame.height):
        hits = 0
        for x in range(0, frame.width, step):
            if frame.is_blue(x, y, r, g, b):
                hits += 1
        if hits > needed:
            if start < 0:
                start = y
        elif start >= 0:
            found.append((start, y - 1))
            start = -1
    if start >= 0:
        found.append((start, frame.height - 1))
    return found


def main():
    parser = argparse.ArgumentParser(
        description="Measure a PNG screenshot: bands, column extents, glyph runs.")
    parser.add_argument("image")
    parser.add_argument("--band", metavar="Y0-Y1",
                        help="report the blue band covering this y range")
    parser.add_argument("--runs", metavar="Y0-Y1",
                        help="report glyph runs inside this y range")
    parser.add_argument("--columns", action="store_true",
                        help="alias for --runs using the default y band")
    parser.add_argument("--light", action="store_true",
                        help="match light pixels (text on a dark fill) instead of dark")
    parser.add_argument("--threshold", type=int, default=215,
                        help="luma cut for light runs (default 215)")
    parser.add_argument("--dark-threshold", type=int, default=170,
                        help="luma cut for dark runs (default 170)")
    parser.add_argument("--min-gap", type=int, default=14,
                        help="whitespace in px that ends a run (default 14)")
    parser.add_argument("--x", metavar="X0-X1", help="restrict the x range")
    parser.add_argument("--blue", default="100,120,140",
                        help="r,g,b below/above which a pixel counts as blue (default 100,120,140)")
    parser.add_argument("--coverage", type=float, default=0.35,
                        help="blue coverage of a band row to count as a band (default 0.35)")
    args = parser.parse_args()

    frame = Frame(args.image)
    print(f"{args.image}: {frame.width} x {frame.height}, {frame.channels} channels")

    if args.band:
        r, g, b = (int(v) for v in args.blue.split(","))
        y0, y1 = parse_span(args.band, "--band")
        mid = (y0 + y1) // 2
        for low, high in bands(frame, r, g, b, args.coverage):
            if high < y0 or low > y1:
                continue
            xs = [x for x in range(frame.width) if frame.is_blue(x, mid, r, g, b)]
            print(f"  band y={low}..{high} height={high - low + 1} "
                  f"x={min(xs)}..{max(xs)} width={max(xs) - min(xs) + 1}")

    target = args.runs or (args.columns and "0-0")
    if target:
        y0, y1 = parse_span(target, "--runs")
        x0, x1 = (0, frame.width - 1) if not args.x else parse_span(args.x, "--x")
        threshold = args.threshold if args.light else args.dark_threshold
        found = runs(frame, y0, y1, args.light, threshold, args.min_gap, x0, x1)
        print(f"  runs y={y0}..{y1} x={x0}..{x1} "
              f"({'light' if args.light else 'dark'}, min-gap {args.min_gap}): {len(found)}")
        for low, high in found:
            print(f"    {low:>5}..{high:<5} w={high - low + 1}")

    if not args.band and not target:
        print("  nothing measured: pass --band and/or --runs/--columns")


if __name__ == "__main__":
    main()
