"""OpenFOAM solver log, checkMesh, forceCoeffs, and convergence validity parsers."""

from __future__ import annotations

from dataclasses import dataclass
import math
import re
from typing import Dict, List, Optional


RESIDUAL_RE = re.compile(
    r"Solving for (\w+), Initial residual = ([0-9eE.+\-]+), Final residual = ([0-9eE.+\-]+)"
)
CELLS_RE = re.compile(r"cells:\s+(\d+)")
NON_ORTHO_RE = re.compile(r"Mesh non-orthogonality Max:\s+([0-9eE.+\-]+)")
SKEWNESS_RE = re.compile(r"Max skewness\s*=\s*([0-9eE.+\-]+)")
ASPECT_RE = re.compile(r"Max aspect ratio\s*=\s*([0-9eE.+\-]+)")


@dataclass(frozen=True)
class MeshMetrics:
    cell_count: Optional[int]
    max_non_orthogonality: Optional[float]
    max_skewness: Optional[float]
    max_aspect_ratio: Optional[float]
    warnings: List[str]


@dataclass(frozen=True)
class ConvergenceCheck:
    is_converged: bool
    validation_status: str
    cd_std_tail: Optional[float]
    final_residuals: Dict[str, float]
    reasons: List[str]


def parse_check_mesh_log(log_text: str) -> MeshMetrics:
    """Extract cell count and quality metrics from OpenFOAM checkMesh output."""
    cells_m = CELLS_RE.search(log_text)
    ortho_m = NON_ORTHO_RE.search(log_text)
    skew_m = SKEWNESS_RE.search(log_text)
    aspect_m = ASPECT_RE.search(log_text)

    cell_count = int(cells_m.group(1)) if cells_m else None
    non_ortho = float(ortho_m.group(1)) if ortho_m else None
    skew = float(skew_m.group(1)) if skew_m else None
    aspect = float(aspect_m.group(1)) if aspect_m else None

    warnings: List[str] = []
    if non_ortho is not None and non_ortho > 70.0:
        warnings.append(f"High mesh non-orthogonality ({non_ortho:.1f} deg > 70 deg).")
    if skew is not None and skew > 4.0:
        warnings.append(f"High mesh skewness ({skew:.2f} > 4.0).")
    if "Failed" in log_text or "MESH ERROR" in log_text:
        warnings.append("checkMesh reported mesh topology failures.")

    return MeshMetrics(
        cell_count=cell_count,
        max_non_orthogonality=non_ortho,
        max_skewness=skew,
        max_aspect_ratio=aspect,
        warnings=warnings,
    )


def parse_solver_residuals(log_text: str) -> Dict[str, List[float]]:
    """Parse initial residual histories per field from OpenFOAM solver stdout."""
    history: Dict[str, List[float]] = {}
    for field, init_res, _ in RESIDUAL_RE.findall(log_text):
        history.setdefault(field, []).append(float(init_res))
    return history


def parse_force_coeffs_dat(dat_text: str) -> List[Dict[str, float]]:
    """Parse OpenFOAM postProcessing/forceCoeffs/0/coefficient.dat rows."""
    rows: List[Dict[str, float]] = []
    for raw_line in dat_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 4:
            try:
                rows.append(
                    {
                        "time": float(parts[0]),
                        "cd": float(parts[1]),
                        "cs": float(parts[2]),
                        "cl": float(parts[3]),
                    }
                )
            except ValueError:
                continue
    return rows


def validate_cfd_convergence(
    residuals: Dict[str, List[float]],
    force_history: List[Dict[str, float]],
    mesh_metrics: Optional[MeshMetrics] = None,
    residual_threshold: float = 1e-4,
    cd_tail_std_limit: float = 0.005,
) -> ConvergenceCheck:
    """Assess genuine CFD numerical validity beyond simple zero-exit-code checks."""
    reasons: List[str] = []
    final_res: Dict[str, float] = {}

    if not residuals:
        reasons.append("No solver residual data captured.")
    for field, series in residuals.items():
        if series:
            final_val = series[-1]
            final_res[field] = final_val
            if final_val > residual_threshold:
                reasons.append(
                    f"Field '{field}' final residual {final_val:.2e} > {residual_threshold:.1e}."
                )

    cd_std = None
    if len(force_history) < 10:
        reasons.append("Insufficient forceCoeffs iterations (<10) to assess force stability.")
    else:
        tail = [row["cd"] for row in force_history[-min(100, len(force_history)) :]]
        mean_cd = sum(tail) / len(tail)
        variance = sum((x - mean_cd) ** 2 for x in tail) / len(tail)
        cd_std = math.sqrt(variance)
        if cd_std > cd_tail_std_limit:
            reasons.append(
                f"Cd oscillation std ({cd_std:.4f}) exceeds stability threshold ({cd_tail_std_limit:.4f})."
            )

    if mesh_metrics and mesh_metrics.warnings:
        reasons.extend(mesh_metrics.warnings)

    converged = len(reasons) == 0
    return ConvergenceCheck(
        is_converged=converged,
        validation_status="VALIDATED" if converged else "NEEDS_REVIEW",
        cd_std_tail=cd_std,
        final_residuals=final_res,
        reasons=reasons,
    )
