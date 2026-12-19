"""3D CAD/mesh validation, metadata extraction, and STEP conversion pipeline."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from typing import List, Optional

ALLOWED_GEOMETRY_EXTENSIONS = {".stl", ".obj", ".glb", ".gltf", ".step", ".stp"}


class GeometryValidationError(Exception):
    """Raised when an uploaded 3D vehicle file fails format, size, or mesh integrity checks."""


@dataclass
class GeometryInspection:
    file_format: str
    file_size_bytes: int
    sha256_hash: str
    bbox_min: Optional[List[float]]
    bbox_max: Optional[List[float]]
    triangle_count: Optional[int]
    validation_status: str
    validation_notes: str
    preview_stl_bytes: Optional[bytes] = None


def _update_bounds(
    bounds_min: List[float], bounds_max: List[float], x: float, y: float, z: float
) -> None:
    if x < bounds_min[0]:
        bounds_min[0] = x
    if y < bounds_min[1]:
        bounds_min[1] = y
    if z < bounds_min[2]:
        bounds_min[2] = z
    if x > bounds_max[0]:
        bounds_max[0] = x
    if y > bounds_max[1]:
        bounds_max[1] = y
    if z > bounds_max[2]:
        bounds_max[2] = z


def _inspect_stl(data: bytes) -> tuple[int, List[float], List[float]]:
    if len(data) < 15:
        raise GeometryValidationError("STL file is empty or truncated.")

    # Binary STL has 80-byte header + uint32 triangle count + 50 bytes per triangle
    if len(data) >= 84:
        tri_count = struct.unpack("<I", data[80:84])[0]
        expected_size = 84 + tri_count * 50
        if expected_size == len(data) and tri_count > 0:
            bmin = [float("inf"), float("inf"), float("inf")]
            bmax = [float("-inf"), float("-inf"), float("-inf")]
            offset = 84
            for _ in range(tri_count):
                # Skip normal (12 bytes), read 3 vertices (9 floats)
                verts = struct.unpack_from("<9f", data, offset + 12)
                _update_bounds(bmin, bmax, verts[0], verts[1], verts[2])
                _update_bounds(bmin, bmax, verts[3], verts[4], verts[5])
                _update_bounds(bmin, bmax, verts[6], verts[7], verts[8])
                offset += 50
            return tri_count, bmin, bmax

    # Fallback: ASCII STL
    text = data.decode("utf-8", errors="ignore")
    if "solid" not in text.lower() or "vertex" not in text.lower():
        raise GeometryValidationError("Invalid ASCII or binary STL payload.")

    bmin = [float("inf"), float("inf"), float("inf")]
    bmax = [float("-inf"), float("-inf"), float("-inf")]
    vertex_count = 0
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) == 4 and parts[0].lower() == "vertex":
            x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
            _update_bounds(bmin, bmax, x, y, z)
            vertex_count += 1

    if vertex_count < 3 or vertex_count % 3 != 0:
        raise GeometryValidationError("ASCII STL contains incomplete facet triangles.")

    return vertex_count // 3, bmin, bmax


def _inspect_obj(data: bytes) -> tuple[int, List[float], List[float]]:
    text = data.decode("utf-8", errors="ignore")
    bmin = [float("inf"), float("inf"), float("inf")]
    bmax = [float("-inf"), float("-inf"), float("-inf")]
    vertices = 0
    faces = 0
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("v "):
            parts = stripped.split()
            if len(parts) >= 4:
                _update_bounds(bmin, bmax, float(parts[1]), float(parts[2]), float(parts[3]))
                vertices += 1
        elif stripped.startswith("f "):
            parts = stripped.split()[1:]
            faces += max(1, len(parts) - 2)
    if vertices == 0 or faces == 0:
        raise GeometryValidationError("OBJ file contains no valid vertices or faces.")
    return faces, bmin, bmax


def _inspect_glb(data: bytes) -> str:
    if len(data) < 12 or data[:4] != b"glTF":
        raise GeometryValidationError("Invalid GLB binary header (expected 'glTF' magic).")
    version = struct.unpack("<I", data[4:8])[0]
    if version not in (1, 2):
        raise GeometryValidationError(f"Unsupported GLB version: {version}.")
    return f"Validated binary glTF v{version} asset."


def _inspect_gltf(data: bytes) -> str:
    try:
        doc = json.loads(data.decode("utf-8"))
    except Exception as exc:
        raise GeometryValidationError("GLTF file is not valid UTF-8 JSON.") from exc
    if "asset" not in doc or "meshes" not in doc:
        raise GeometryValidationError("GLTF JSON missing required 'asset' or 'meshes' keys.")
    return f"Validated glTF JSON ({len(doc.get('meshes', []))} meshes)."


def _try_convert_step_with_gmsh(data: bytes, filename: str) -> tuple[Optional[bytes], str]:
    gmsh_bin = shutil.which("gmsh")
    if not gmsh_bin:
        return (
            None,
            "STEP file stored. Host lacks 'gmsh' binary for automated STL tessellation; conversion will run inside CFD container.",
        )

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        step_path = tmp_path / Path(filename).name
        stl_path = tmp_path / "converted_surface.stl"
        step_path.write_bytes(data)
        proc = subprocess.run(
            [gmsh_bin, str(step_path), "-2", "-format", "stl", "-o", str(stl_path)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if proc.returncode == 0 and stl_path.is_file():
            return stl_path.read_bytes(), "STEP file tessellated to STL via Gmsh."
        return None, f"STEP stored; Gmsh conversion deferred ({proc.stderr[:200]})."


def validate_and_inspect_geometry(
    filename: str, data: bytes, max_size_mb: int = 100
) -> GeometryInspection:
    """Validate extension, byte budget, cryptographic hash, and geometric metadata."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_GEOMETRY_EXTENSIONS:
        raise GeometryValidationError(
            f"Unsupported geometry format '{ext}'. Allowed: STL, OBJ, GLB, GLTF, STEP."
        )

    size_bytes = len(data)
    if size_bytes == 0:
        raise GeometryValidationError("Uploaded geometry file is empty.")
    if size_bytes > max_size_mb * 1024 * 1024:
        raise GeometryValidationError(
            f"Geometry exceeds maximum allowed size of {max_size_mb} MB."
        )

    sha256_hash = hashlib.sha256(data).hexdigest()
    fmt = ext.lstrip(".").upper()
    if fmt == "STP":
        fmt = "STEP"

    if fmt == "STL":
        tri_count, bmin, bmax = _inspect_stl(data)
        return GeometryInspection(
            file_format=fmt,
            file_size_bytes=size_bytes,
            sha256_hash=sha256_hash,
            bbox_min=bmin,
            bbox_max=bmax,
            triangle_count=tri_count,
            validation_status="VALIDATED",
            validation_notes=f"Validated STL mesh ({tri_count} triangles).",
        )

    if fmt == "OBJ":
        tri_count, bmin, bmax = _inspect_obj(data)
        return GeometryInspection(
            file_format=fmt,
            file_size_bytes=size_bytes,
            sha256_hash=sha256_hash,
            bbox_min=bmin,
            bbox_max=bmax,
            triangle_count=tri_count,
            validation_status="VALIDATED",
            validation_notes=f"Validated Wavefront OBJ mesh ({tri_count} triangles).",
        )

    if fmt == "GLB":
        notes = _inspect_glb(data)
        return GeometryInspection(
            file_format=fmt,
            file_size_bytes=size_bytes,
            sha256_hash=sha256_hash,
            bbox_min=None,
            bbox_max=None,
            triangle_count=None,
            validation_status="VALIDATED",
            validation_notes=notes,
        )

    if fmt == "GLTF":
        notes = _inspect_gltf(data)
        return GeometryInspection(
            file_format=fmt,
            file_size_bytes=size_bytes,
            sha256_hash=sha256_hash,
            bbox_min=None,
            bbox_max=None,
            triangle_count=None,
            validation_status="VALIDATED",
            validation_notes=notes,
        )

    # STEP / STP
    preview_stl, notes = _try_convert_step_with_gmsh(data, filename)
    bmin = bmax = None
    tri_count = None
    status = "VALIDATED" if preview_stl else "PENDING_CAD_CONVERSION"
    if preview_stl:
        tri_count, bmin, bmax = _inspect_stl(preview_stl)
    return GeometryInspection(
        file_format="STEP",
        file_size_bytes=size_bytes,
        sha256_hash=sha256_hash,
        bbox_min=bmin,
        bbox_max=bmax,
        triangle_count=tri_count,
        validation_status=status,
        validation_notes=notes,
        preview_stl_bytes=preview_stl,
    )
