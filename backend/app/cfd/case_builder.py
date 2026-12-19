"""OpenFOAM case directory builder, blockage-ratio validator, and turbulence BC calculator."""

from __future__ import annotations

from dataclasses import dataclass
import io
import math
from pathlib import Path
import re
import tarfile
from typing import Dict, Optional, Tuple

MESH_PRESETS: Dict[str, Dict[str, float | int]] = {
    "coarse": {
        "base_cell_size_m": 0.40,
        "boundary_layers": 3,
        "wake_refinement_level": 2,
        "surface_refinement_level": 3,
    },
    "medium": {
        "base_cell_size_m": 0.25,
        "boundary_layers": 5,
        "wake_refinement_level": 3,
        "surface_refinement_level": 4,
    },
    "fine": {
        "base_cell_size_m": 0.14,
        "boundary_layers": 8,
        "wake_refinement_level": 4,
        "surface_refinement_level": 5,
    },
}

ALLOWED_SOLVERS = {"simpleFoam", "pimpleFoam"}
ALLOWED_TURBULENCE_MODELS = {"kOmegaSST", "kEpsilon"}


@dataclass(frozen=True)
class BlockageCheck:
    blockage_ratio_pct: float
    status: str
    message: str


def compute_blockage_ratio(
    frontal_area_m2: float, domain_width_m: float, domain_height_m: float
) -> BlockageCheck:
    """Compute wind-tunnel blockage ratio A_vehicle / (W * H) * 100."""
    if frontal_area_m2 <= 0 or domain_width_m <= 0 or domain_height_m <= 0:
        raise ValueError("Frontal area and domain dimensions must be positive.")
    ratio_pct = (frontal_area_m2 / (domain_width_m * domain_height_m)) * 100.0
    if ratio_pct > 10.0:
        return BlockageCheck(
            blockage_ratio_pct=round(ratio_pct, 3),
            status="ERROR",
            message=f"Blockage ratio {ratio_pct:.2f}% exceeds 10% limit; enlarge domain width/height.",
        )
    if ratio_pct > 3.0:
        return BlockageCheck(
            blockage_ratio_pct=round(ratio_pct, 3),
            status="WARNING",
            message=f"Blockage ratio {ratio_pct:.2f}% exceeds recommended 3% automotive wind-tunnel target.",
        )
    return BlockageCheck(
        blockage_ratio_pct=round(ratio_pct, 3),
        status="OK",
        message=f"Blockage ratio {ratio_pct:.2f}% is within aerodynamic guidelines (<= 3%).",
    )


def compute_inlet_turbulence(
    velocity_mps: float,
    turbulence_intensity_pct: float,
    length_scale_m: float,
) -> Tuple[float, float, float]:
    """Compute k (m^2/s^2), omega (1/s), and epsilon (m^2/s^3) at the velocity inlet."""
    u = max(0.1, float(velocity_mps))
    intensity = max(0.001, float(turbulence_intensity_pct) / 100.0)
    l_scale = max(0.001, float(length_scale_m))
    c_mu = 0.09

    k = 1.5 * ((u * intensity) ** 2)
    omega = math.sqrt(k) / ((c_mu ** 0.25) * l_scale)
    epsilon = (c_mu ** 0.75) * (k ** 1.5) / l_scale
    return k, omega, epsilon


def sanitize_patch_token(raw: str) -> str:
    """Sanitize patch or geometry identifier strictly to alphanumeric/underscore."""
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", raw.strip())
    return cleaned or "vehicleBody"


def build_openfoam_case_files(
    *,
    vehicle_name: str,
    vehicle_length_m: float,
    vehicle_width_m: float,
    vehicle_height_m: float,
    frontal_area_m2: float,
    wheel_radius_m: float,
    solver_name: str,
    turbulence_model: str,
    inlet_velocity_mps: float,
    yaw_angle_deg: float,
    kinematic_viscosity_m2_s: float,
    air_density_kg_m3: float,
    turbulence_intensity_pct: float,
    turbulence_length_scale_m: float,
    moving_ground: bool,
    rotating_wheels: bool,
    max_iterations: int,
    domain_length_m: float,
    domain_width_m: float,
    domain_height_m: float,
    base_cell_size_m: float,
    boundary_layers: int,
    wake_refinement_level: int,
    surface_refinement_level: int,
    geometry_filename: str = "vehicle.stl",
) -> Dict[str, str]:
    """Generate a complete, valid OpenFOAM v2312 external-aerodynamics case dictionary tree."""
    if solver_name not in ALLOWED_SOLVERS:
        raise ValueError(f"Unsupported solver '{solver_name}'.")
    if turbulence_model not in ALLOWED_TURBULENCE_MODELS:
        raise ValueError(f"Unsupported turbulence model '{turbulence_model}'.")

    yaw_rad = math.radians(yaw_angle_deg)
    ux = inlet_velocity_mps * math.cos(yaw_rad)
    uy = inlet_velocity_mps * math.sin(yaw_rad)

    x_min = -0.30 * domain_length_m
    x_max = 0.70 * domain_length_m
    y_half = 0.50 * domain_width_m
    z_max = domain_height_m

    nx = max(12, int(round(domain_length_m / base_cell_size_m)))
    ny = max(8, int(round(domain_width_m / base_cell_size_m)))
    nz = max(8, int(round(domain_height_m / base_cell_size_m)))

    k_in, omega_in, eps_in = compute_inlet_turbulence(
        inlet_velocity_mps, turbulence_intensity_pct, turbulence_length_scale_m
    )
    geo_safe = Path(geometry_filename).name
    if not re.match(r"^[a-zA-Z0-9._\-]+$", geo_safe):
        geo_safe = "vehicle.stl"

    ground_bc = (
        f"type fixedValue; value uniform ({ux:.4f} {uy:.4f} 0);"
        if moving_ground
        else "type noSlip;"
    )
    wheel_omega = (inlet_velocity_mps / max(0.1, wheel_radius_m)) if rotating_wheels else 0.0

    files: Dict[str, str] = {}

    files["system/controlDict"] = f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      controlDict;
}}

application     {solver_name};
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         {max_iterations};
deltaT          1;
writeControl    timeStep;
writeInterval   100;
purgeWrite      2;
writeFormat     ascii;
writePrecision  7;
timeFormat      general;
runTimeModifiable true;

functions
{{
    forceCoeffs
    {{
        type            forceCoeffs;
        libs            ("libforces.so");
        writeControl    timeStep;
        writeInterval   1;
        patches         (vehicleBody);
        rho             rhoInf;
        rhoInf          {air_density_kg_m3:.5f};
        CofR            ({vehicle_length_m * 0.5:.3f} 0 {vehicle_height_m * 0.4:.3f});
        liftDir         (0 0 1);
        dragDir         ({math.cos(yaw_rad):.6f} {math.sin(yaw_rad):.6f} 0);
        pitchAxis       (0 1 0);
        magUInf         {inlet_velocity_mps:.4f};
        lRef            {vehicle_length_m:.4f};
        Aref            {frontal_area_m2:.4f};
    }}
}}
"""

    files["system/blockMeshDict"] = f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      blockMeshDict;
}}

scale 1;

vertices
(
    ({x_min:.3f} {-y_half:.3f} 0)
    ({x_max:.3f} {-y_half:.3f} 0)
    ({x_max:.3f} {y_half:.3f} 0)
    ({x_min:.3f} {y_half:.3f} 0)
    ({x_min:.3f} {-y_half:.3f} {z_max:.3f})
    ({x_max:.3f} {-y_half:.3f} {z_max:.3f})
    ({x_max:.3f} {y_half:.3f} {z_max:.3f})
    ({x_min:.3f} {y_half:.3f} {z_max:.3f})
);

blocks
(
    hex (0 1 2 3 4 5 6 7) ({nx} {ny} {nz}) simpleGrading (1 1 1)
);

boundary
(
    inlet
    {{
        type patch;
        faces ( (0 4 7 3) );
    }}
    outlet
    {{
        type patch;
        faces ( (1 2 6 5) );
    }}
    ground
    {{
        type wall;
        faces ( (0 3 2 1) );
    }}
    topAndSides
    {{
        type symmetry;
        faces
        (
            (4 5 6 7)
            (0 1 5 4)
            (3 7 6 2)
        );
    }}
);
"""

    files["system/snappyHexMeshDict"] = f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      snappyHexMeshDict;
}}

castellatedMesh true;
snap            true;
addLayers       true;

geometry
{{
    {geo_safe}
    {{
        type triSurfaceMesh;
        name vehicleBody;
    }}
    wakeBox
    {{
        type searchableBox;
        min ({-0.2 * vehicle_length_m:.3f} {-0.8 * vehicle_width_m:.3f} 0.0);
        max ({3.5 * vehicle_length_m:.3f} {0.8 * vehicle_width_m:.3f} {1.6 * vehicle_height_m:.3f});
    }}
}};

castellatedMeshControls
{{
    maxLocalCells 2000000;
    maxGlobalCells 8000000;
    minRefinementCells 10;
    nCellsBetweenLevels 3;
    features ();
    refinementSurfaces
    {{
        vehicleBody
        {{
            level ({surface_refinement_level - 1} {surface_refinement_level});
            patchInfo {{ type wall; }}
        }}
    }}
    refinementRegions
    {{
        wakeBox
        {{
            mode inside;
            levels ((1E15 {wake_refinement_level}));
        }}
    }}
    locationInMesh ({x_min + 1.0:.2f} 0 {z_max - 1.0:.2f});
    allowFreeStandingZoneFaces true;
}}

snapControls
{{
    nSmoothPatch 3;
    tolerance 2.0;
    nSolveIter 30;
    nRelaxIter 5;
}}

addLayersControls
{{
    relativeSizes true;
    layers
    {{
        "vehicleBody.*"
        {{
            nSurfaceLayers {boundary_layers};
        }}
    }}
    expansionRatio 1.25;
    finalLayerThickness 0.35;
    minThickness 0.1;
    nGrow 0;
    featureAngle 60;
    nRelaxIter 5;
    nSmoothSurfaceNormals 1;
    nSmoothNormals 3;
    nSmoothThickness 10;
    maxFaceThicknessRatio 0.5;
    maxThicknessToMedialRatio 0.3;
    minMedialAxisAngle 90;
    nBufferCellsNoExtrude 0;
    nLayerIter 50;
}}

meshQualityControls
{{
    maxNonOrtho 65;
    maxBoundarySkewness 20;
    maxInternalSkewness 4;
    maxConcave 80;
    minVol 1e-13;
    minTetQuality 1e-15;
    minArea -1;
    minTwist 0.02;
    minDeterminant 0.001;
    minFaceWeight 0.02;
    minVolRatio 0.01;
    minTriangleTwist -1;
    nSmoothScale 4;
    errorReduction 0.75;
}}

mergeTolerance 1e-6;
"""

    files["system/fvSchemes"] = """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      fvSchemes;
}
ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; grad(U) cellLimited Gauss linear 1; }
divSchemes
{
    default none;
    div(phi,U) bounded Gauss linearUpwindV grad(U);
    div(phi,k) bounded Gauss limitedLinear 1;
    div(phi,omega) bounded Gauss limitedLinear 1;
    div(phi,epsilon) bounded Gauss limitedLinear 1;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
wallDist { method meshWave; }
"""

    files["system/fvSolution"] = """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      fvSolution;
}
solvers
{
    p { solver GAMG; smoother GaussSeidel; tolerance 1e-6; relTol 0.01; }
    "(U|k|omega|epsilon)" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-6; relTol 0.1; }
}
SIMPLE
{
    nNonOrthogonalCorrectors 1;
    consistent yes;
    residualControl
    {
        p 1e-4;
        U 1e-5;
        "(k|omega|epsilon)" 1e-5;
    }
}
relaxationFactors
{
    equations { U 0.7; k 0.7; omega 0.7; epsilon 0.7; }
    fields { p 0.3; }
}
"""

    files["constant/transportProperties"] = f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      transportProperties;
}}
transportModel Newtonian;
nu [0 2 -1 0 0 0 0] {kinematic_viscosity_m2_s:.6e};
"""

    files["constant/turbulenceProperties"] = f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      turbulenceProperties;
}}
simulationType RAS;
RAS
{{
    RASModel {turbulence_model};
    turbulence on;
    printCoeffs on;
}}
"""

    files["0/U"] = f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       volVectorField;
    object      U;
}}
dimensions [0 1 -1 0 0 0 0];
internalField uniform ({ux:.4f} {uy:.4f} 0);
boundaryField
{{
    inlet {{ type fixedValue; value uniform ({ux:.4f} {uy:.4f} 0); }}
    outlet {{ type inletOutlet; inletValue uniform (0 0 0); value uniform ({ux:.4f} {uy:.4f} 0); }}
    ground {{ {ground_bc} }}
    topAndSides {{ type symmetry; }}
    vehicleBody {{ type noSlip; }}
    // Wheel rotation angular velocity reference (rad/s): {wheel_omega:.3f}
}}
"""

    files["0/p"] = """FoamFile
{
    version     2.0;
    format      ascii;
    class       volScalarField;
    object      p;
}
dimensions [0 2 -2 0 0 0 0];
internalField uniform 0;
boundaryField
{
    inlet { type zeroGradient; }
    outlet { type fixedValue; value uniform 0; }
    ground { type zeroGradient; }
    topAndSides { type symmetry; }
    vehicleBody { type zeroGradient; }
}
"""

    files["0/k"] = f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       volScalarField;
    object      k;
}}
dimensions [0 2 -2 0 0 0 0];
internalField uniform {k_in:.6f};
boundaryField
{{
    inlet {{ type fixedValue; value uniform {k_in:.6f}; }}
    outlet {{ type zeroGradient; }}
    ground {{ type kqRWallFunction; value uniform {k_in:.6f}; }}
    topAndSides {{ type symmetry; }}
    vehicleBody {{ type kqRWallFunction; value uniform {k_in:.6f}; }}
}}
"""

    files["0/omega"] = f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       volScalarField;
    object      omega;
}}
dimensions [0 0 -1 0 0 0 0];
internalField uniform {omega_in:.6f};
boundaryField
{{
    inlet {{ type fixedValue; value uniform {omega_in:.6f}; }}
    outlet {{ type zeroGradient; }}
    ground {{ type omegaWallFunction; value uniform {omega_in:.6f}; }}
    topAndSides {{ type symmetry; }}
    vehicleBody {{ type omegaWallFunction; value uniform {omega_in:.6f}; }}
}}
"""

    files["0/epsilon"] = f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       volScalarField;
    object      epsilon;
}}
dimensions [0 2 -3 0 0 0 0];
internalField uniform {eps_in:.6f};
boundaryField
{{
    inlet {{ type fixedValue; value uniform {eps_in:.6f}; }}
    outlet {{ type zeroGradient; }}
    ground {{ type epsilonWallFunction; value uniform {eps_in:.6f}; }}
    topAndSides {{ type symmetry; }}
    vehicleBody {{ type epsilonWallFunction; value uniform {eps_in:.6f}; }}
}}
"""

    files["0/nut"] = """FoamFile
{
    version     2.0;
    format      ascii;
    class       volScalarField;
    object      nut;
}
dimensions [0 2 -1 0 0 0 0];
internalField uniform 0;
boundaryField
{
    inlet { type calculated; value uniform 0; }
    outlet { type calculated; value uniform 0; }
    ground { type nutkWallFunction; value uniform 0; }
    topAndSides { type symmetry; }
    vehicleBody { type nutkWallFunction; value uniform 0; }
}
"""

    files["Allrun"] = f"""#!/bin/sh
cd "${{0%/*}}" || exit 1
echo "Running AeroSim OpenFOAM case for {sanitize_patch_token(vehicle_name)}"
blockMesh > log.blockMesh 2>&1 || exit 1
snappyHexMesh -overwrite > log.snappyHexMesh 2>&1 || exit 1
checkMesh > log.checkMesh 2>&1 || exit 1
{solver_name} > log.{solver_name} 2>&1 || exit 1
foamToVTK -surfaceFields > log.foamToVTK 2>&1 || true
"""
    return files


def package_case_tar_gz(
    case_files: Dict[str, str],
    geometry_bytes: Optional[bytes] = None,
    geometry_filename: str = "vehicle.stl",
) -> bytes:
    """Create an in-memory .tar.gz OpenFOAM case bundle ready for execution or download."""
    buf = io.BytesIO()
    safe_geo = Path(geometry_filename).name
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for rel_path, content in case_files.items():
            raw = content.encode("utf-8")
            info = tarfile.TarInfo(name=rel_path)
            info.size = len(raw)
            info.mode = 0o755 if rel_path == "Allrun" else 0o644
            tar.addfile(info, io.BytesIO(raw))
        if geometry_bytes:
            geo_info = tarfile.TarInfo(name=f"constant/triSurface/{safe_geo}")
            geo_info.size = len(geometry_bytes)
            geo_info.mode = 0o644
            tar.addfile(geo_info, io.BytesIO(geometry_bytes))
    return buf.getvalue()
