"""Unit tests for OpenFOAM case generation, blockage checks, log parsing, and convergence."""

import io
from pathlib import Path
import sys
import tarfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.cfd.case_builder import (
    build_openfoam_case_files,
    compute_blockage_ratio,
    compute_inlet_turbulence,
    package_case_tar_gz,
)
from app.cfd.parsers import (
    parse_check_mesh_log,
    parse_force_coeffs_dat,
    parse_solver_residuals,
    validate_cfd_convergence,
)


class TestCFDModule(unittest.TestCase):
    def test_blockage_ratio_thresholds(self) -> None:
        ok = compute_blockage_ratio(frontal_area_m2=2.2, domain_width_m=16.0, domain_height_m=10.0)
        self.assertEqual(ok.status, "OK")
        self.assertAlmostEqual(ok.blockage_ratio_pct, 1.375, places=3)

        warn = compute_blockage_ratio(frontal_area_m2=5.0, domain_width_m=10.0, domain_height_m=10.0)
        self.assertEqual(warn.status, "WARNING")

        err = compute_blockage_ratio(frontal_area_m2=5.0, domain_width_m=6.0, domain_height_m=6.0)
        self.assertEqual(err.status, "ERROR")

    def test_turbulence_inlet_quantities(self) -> None:
        k, omega, eps = compute_inlet_turbulence(30.0, 1.0, 0.05)
        self.assertGreater(k, 0.0)
        self.assertGreater(omega, 0.0)
        self.assertGreater(eps, 0.0)

    def test_openfoam_case_files_and_tarball(self) -> None:
        files = build_openfoam_case_files(
            vehicle_name="Ahmed_25deg",
            vehicle_length_m=1.044,
            vehicle_width_m=0.389,
            vehicle_height_m=0.288,
            frontal_area_m2=0.112,
            wheel_radius_m=0.05,
            solver_name="simpleFoam",
            turbulence_model="kOmegaSST",
            inlet_velocity_mps=40.0,
            yaw_angle_deg=0.0,
            kinematic_viscosity_m2_s=1.516e-5,
            air_density_kg_m3=1.225,
            turbulence_intensity_pct=1.0,
            turbulence_length_scale_m=0.02,
            moving_ground=True,
            rotating_wheels=False,
            max_iterations=500,
            domain_length_m=10.0,
            domain_width_m=4.0,
            domain_height_m=3.0,
            base_cell_size_m=0.1,
            boundary_layers=5,
            wake_refinement_level=3,
            surface_refinement_level=4,
            geometry_filename="ahmed.stl",
        )
        self.assertIn("system/controlDict", files)
        self.assertIn("system/snappyHexMeshDict", files)
        self.assertIn("0/U", files)
        self.assertIn("simpleFoam", files["Allrun"])

        tar_bytes = package_case_tar_gz(files, b"solid ahmed\nendsolid ahmed\n", "ahmed.stl")
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tar:
            names = tar.getnames()
            self.assertIn("system/blockMeshDict", names)
            self.assertIn("constant/triSurface/ahmed.stl", names)

    def test_solver_log_and_convergence_validation(self) -> None:
        sample_log = "\n".join(
            [
                "Solving for Ux, Initial residual = 1.0e-03, Final residual = 1.0e-04",
                "Solving for p, Initial residual = 2.0e-03, Final residual = 2.0e-04",
                "Solving for Ux, Initial residual = 4.0e-06, Final residual = 4.0e-07",
                "Solving for p, Initial residual = 3.0e-05, Final residual = 3.0e-06",
            ]
        )
        res = parse_solver_residuals(sample_log)
        mesh_log = "cells: 1250000\nMesh non-orthogonality Max: 54.2 average: 12.1\nMax skewness = 1.85\nMax aspect ratio = 14.2"
        mesh = parse_check_mesh_log(mesh_log)
        self.assertEqual(mesh.cell_count, 1250000)

        dat = "\n".join(f"{i} 0.289 0.001 -0.05" for i in range(1, 25))
        forces = parse_force_coeffs_dat(dat)
        check = validate_cfd_convergence(res, forces, mesh)
        self.assertTrue(check.is_converged)
        self.assertEqual(check.validation_status, "VALIDATED")


if __name__ == "__main__":
    unittest.main()
