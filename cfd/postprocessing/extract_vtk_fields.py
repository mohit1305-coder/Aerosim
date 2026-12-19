"""Convert OpenFOAM VTK surface/slice outputs into lightweight JSON assets for Three.js.

Usage inside OpenFOAM/ParaView container:
    pvpython extract_vtk_fields.py /workspace/case /workspace/case/aerosim_fields.json
"""

from __future__ import annotations

import json
from pathlib import Path
import sys


def extract_vtk_summary(case_dir: Path, output_json: Path) -> None:
    """Read OpenFOAM VTK post-processing files and emit decimated browser-ready JSON."""
    vtk_dir = case_dir / "VTK"
    surface_points = []
    streamlines = []

    if vtk_dir.is_dir():
        try:
            import vtk  # type: ignore

            vtp_files = sorted(vtk_dir.rglob("*.vtp"))
            if vtp_files:
                reader = vtk.vtkXMLPolyDataReader()
                reader.SetFileName(str(vtp_files[-1]))
                reader.Update()
                poly = reader.GetOutput()
                pts = poly.GetPoints()
                p_arr = poly.GetPointData().GetArray("p")
                n_pts = min(pts.GetNumberOfPoints(), 5000) if pts else 0
                stride = max(1, (pts.GetNumberOfPoints() // 5000)) if pts else 1
                for idx in range(0, pts.GetNumberOfPoints() if pts else 0, stride):
                    x, y, z = pts.GetPoint(idx)
                    cp = float(p_arr.GetTuple1(idx)) if p_arr else 0.0
                    surface_points.append({"x": x, "y": y, "z": z, "p": cp})
                    if len(surface_points) >= n_pts:
                        break
        except ImportError:
            pass

    payload = {
        "case_dir": str(case_dir),
        "has_vtk_data": len(surface_points) > 0,
        "surface_pressure_samples": surface_points,
        "streamlines": streamlines,
    }
    output_json.write_text(json.dumps(payload), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: extract_vtk_fields.py <case_dir> <output_json>")
        sys.exit(1)
    extract_vtk_summary(Path(sys.argv[1]), Path(sys.argv[2]))
