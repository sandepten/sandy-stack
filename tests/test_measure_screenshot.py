"""Tests for the screenshot measurement tool."""
import importlib.util
import io
import struct
import sys
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

HUB = Path(__file__).resolve().parents[1]


def load_tool(name: str):
    """Import a tools/bin script that has a dash in its name."""
    path = HUB / "tools/bin" / name
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_png(path: Path, width: int, height: int, pixels: bytes) -> None:
    """Write an 8-bit RGBA PNG with no filtering, so the decoder is exercised raw."""
    raw = b"".join(b"\x00" + pixels[row * width * 4:(row + 1) * width * 4]
                   for row in range(height))

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (struct.pack(">I", len(payload)) + kind + payload
                + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(raw))
                     + chunk(b"IEND", b""))


class MeasureScreenshotTests(unittest.TestCase):
    def test_decodes_rgba_pixels_in_top_left_origin_order(self) -> None:
        measure = load_tool("measure-screenshot.py")
        # One row: red, green, blue, white. Guards the y-flip mistake that made an
        # earlier hand-rolled decoder report a nav bar as a table header.
        pixels = bytes([255, 0, 0, 255, 0, 255, 0, 255,
                        0, 0, 255, 255, 255, 255, 255, 255])
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "row.png"
            write_png(path, 4, 1, pixels)
            frame = measure.Frame(str(path))
        self.assertEqual((frame.width, frame.height, frame.channels), (4, 1, 4))
        self.assertEqual(frame.rgb(0, 0), (255, 0, 0))
        self.assertEqual(frame.rgb(1, 0), (0, 255, 0))
        self.assertEqual(frame.rgb(2, 0), (0, 0, 255))
        self.assertEqual(frame.rgb(3, 0), (255, 255, 255))
        self.assertTrue(frame.is_blue(2, 0))
        self.assertFalse(frame.is_blue(0, 0))

    def test_luma_is_the_mean_of_the_three_channels(self) -> None:
        measure = load_tool("measure-screenshot.py")
        pixels = bytes([0, 0, 0, 255, 90, 150, 210, 255])
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "two.png"
            write_png(path, 2, 1, pixels)
            frame = measure.Frame(str(path))
        self.assertEqual(frame.luma(0, 0), 0)
        self.assertEqual(frame.luma(1, 0), 150)

    def test_runs_separate_glyphs_and_fuse_them_by_min_gap(self) -> None:
        measure = load_tool("measure-screenshot.py")
        # Dark glyphs at x=1-2 and x=6-7 on a light row, 3px of light between.
        row = [240] * 40
        for x in (1, 2, 6, 7):
            row[x] = 0
        pixels = bytes(v for luma in row for v in (luma, luma, luma, 255))
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "runs.png"
            write_png(path, len(row), 1, pixels)
            frame = measure.Frame(str(path))

        separate = measure.runs(frame, 0, 0, light=False, threshold=128, min_gap=1, x0=0, x1=len(row))
        self.assertEqual(separate, [(1, 2), (6, 7)])
        fused = measure.runs(frame, 0, 0, light=False, threshold=128, min_gap=4, x0=0, x1=len(row))
        self.assertEqual(fused, [(1, 7)])

    def test_bands_reports_a_contiguous_blue_strip(self) -> None:
        measure = load_tool("measure-screenshot.py")
        height, width = 10, 10
        pixels = bytearray()
        for y in range(height):
            blue = 2 <= y <= 5
            for _ in range(width):
                pixels += bytes((0, 0, 255, 255)) if blue else bytes((255, 255, 255, 255))
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "band.png"
            write_png(path, width, height, bytes(pixels))
            frame = measure.Frame(str(path))
        self.assertEqual(measure.bands(frame, 100, 120, 140, 0.35), [(2, 5)])

    def test_docstring_names_only_real_cli_flags(self) -> None:
        measure = load_tool("measure-screenshot.py")
        self.assertNotIn("--band-y", measure.__doc__)
        self.assertNotIn("--columns", measure.__doc__)

    def test_removed_columns_alias_is_rejected(self) -> None:
        measure = load_tool("measure-screenshot.py")
        stderr = io.StringIO()
        argv = ["measure-screenshot.py", "shot.png", "--columns"]
        with mock.patch.object(sys, "argv", argv), redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as caught:
                measure.main()
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("unrecognized arguments: --columns", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
