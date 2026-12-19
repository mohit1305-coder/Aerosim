"""Unit tests for 3D geometry format validation, STL/OBJ/GLB parsing, and bounds extraction."""

from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.geometry import GeometryValidationError, validate_and_inspect_geometry


def _make_binary_stl_triangle() -> bytes:
    header = b"AeroSim Binary STL Test".ljust(80, b"\x00")
    count = struct.pack("<I", 1)
    normal = struct.pack("<3f", 0.0, 0.0, 1.0)
    v1 = struct.pack("<3f", 0.0, 0.0, 0.0)
    v2 = struct.pack("<3f", 4.5, 0.0, 0.0)
    v3 = struct.pack("<3f", 0.0, 1.8, 1.4)
    attr = struct.pack("<H", 0)
    return header + count + normal + v1 + v2 + v3 + attr


class TestGeometryValidation(unittest.TestCase):
    def test_binary_stl_validation_and_bounds(self) -> None:
        raw = _make_binary_stl_triangle()
        info = validate_and_inspect_geometry("car_body.stl", raw)
        self.assertEqual(info.file_format, "STL")
        self.assertEqual(info.triangle_count, 1)
        self.assertEqual(info.bbox_min, [0.0, 0.0, 0.0])
        for actual, expected in zip(info.bbox_max, [4.5, 1.8, 1.4]):
            self.assertAlmostEqual(actual, expected, places=5)
        self.assertEqual(info.validation_status, "VALIDATED")

    def test_ascii_stl_validation(self) -> None:
        ascii_stl = (
            b"solid ahmed\n"
            b"facet normal 0 0 1\nouter loop\n"
            b"vertex 0.0 0.0 0.0\nvertex 1.044 0.0 0.0\nvertex 0.0 0.389 0.288\n"
            b"endloop\nendfacet\nendsolid ahmed\n"
        )
        info = validate_and_inspect_geometry("ahmed.stl", ascii_stl)
        self.assertEqual(info.triangle_count, 1)
        self.assertAlmostEqual(info.bbox_max[0], 1.044)

    def test_obj_validation(self) -> None:
        obj = b"v 0 0 0\nv 2 0 0\nv 0 1 1\nf 1 2 3\n"
        info = validate_and_inspect_geometry("sedan.obj", obj)
        self.assertEqual(info.file_format, "OBJ")
        self.assertEqual(info.triangle_count, 1)

    def test_unsupported_extension_rejected(self) -> None:
        with self.assertRaises(GeometryValidationError):
            validate_and_inspect_geometry("malware.exe", b"MZ...")

    def test_empty_file_rejected(self) -> None:
        with self.assertRaises(GeometryValidationError):
            validate_and_inspect_geometry("empty.stl", b"")


if __name__ == "__main__":
    unittest.main()
