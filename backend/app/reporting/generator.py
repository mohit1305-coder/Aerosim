"""Engineering PDF (ReportLab) and CSV report generator with explicit data provenance."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import io
from typing import Any, Dict, List


def build_engineering_csv(report_data: Dict[str, Any]) -> bytes:
    """Export structured experiment, CFD, sensor, and AI comparison rows to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Metric", "Value", "Unit", "Provenance"])

    writer.writerow(["Experiment", "Title", report_data.get("title", ""), "-", "METADATA"])
    writer.writerow(["Experiment", "Experiment ID", report_data.get("experiment_id", ""), "-", "METADATA"])
    writer.writerow(["Experiment", "Methodology", report_data.get("methodology", ""), "-", "METADATA"])
    writer.writerow(["Vehicle", "Name", report_data.get("vehicle_name", ""), "-", "METADATA"])
    writer.writerow(["Vehicle", "Frontal Area", report_data.get("frontal_area_m2", ""), "m^2", "SPEC"])

    for sc in report_data.get("scenarios", []):
        res = sc.get("results_json") or {}
        prov = sc.get("provenance_type", "THEORETICAL")
        writer.writerow(["Scenario", f"{sc.get('name')} Speed", sc.get("vehicle_speed_mps"), "m/s", prov])
        if res:
            writer.writerow(["Scenario", f"{sc.get('name')} Drag Force", res.get("drag_force_wind_axis_n"), "N", prov])
            writer.writerow(["Scenario", f"{sc.get('name')} Effective Cd", res.get("effective_cd"), "-", prov])
            writer.writerow(["Scenario", f"{sc.get('name')} Aero Power", res.get("aerodynamic_power_kw"), "kW", prov])

    for sim in report_data.get("simulations", []):
        writer.writerow(["CFD", f"{sim.get('name')} Solver", sim.get("solver_name"), "-", "NUMERICAL_CFD"])
        writer.writerow(["CFD", f"{sim.get('name')} Cd", sim.get("cd"), "-", "NUMERICAL_CFD"])
        writer.writerow(["CFD", f"{sim.get('name')} Cl", sim.get("cl"), "-", "NUMERICAL_CFD"])
        writer.writerow(["CFD", f"{sim.get('name')} Drag Force", sim.get("drag_force_n"), "N", "NUMERICAL_CFD"])
        writer.writerow(["CFD", f"{sim.get('name')} Converged", sim.get("is_converged"), "-", "NUMERICAL_CFD"])

    for mf in report_data.get("experimental_forces", []):
        writer.writerow(["Experimental", mf.get("source"), mf.get("drag_force_n"), "N", "EXPERIMENTAL"])
        writer.writerow(["Experimental", f"{mf.get('source')} Est. Cd", mf.get("estimated_cd"), "-", "EXPERIMENTAL"])

    for ai in report_data.get("ai_predictions", []):
        writer.writerow(["AI", "Predicted Cd", ai.get("predicted_cd"), "-", "AI_PREDICTED"])
        writer.writerow(["AI", "Uncertainty +/-", ai.get("uncertainty_cd"), "-", "AI_PREDICTED"])

    return buf.getvalue().encode("utf-8")


def build_engineering_pdf(report_data: Dict[str, Any]) -> bytes:
    """Generate a formal multi-section engineering PDF report using ReportLab."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title=report_data.get("title", "AeroSim Report"))
    styles = getSampleStyleSheet()
    story: List[Any] = []

    story.append(Paragraph(f"<b>AeroSim Engineering Report</b>", styles["Title"]))
    story.append(Paragraph(report_data.get("title", "Aerodynamic Investigation"), styles["Heading2"]))
    story.append(
        Paragraph(
            f"Generated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))

    meta_rows = [
        ["Field", "Value"],
        ["1. Experiment ID", str(report_data.get("experiment_id", "N/A"))],
        ["2. Vehicle", str(report_data.get("vehicle_name", "N/A"))],
        ["3. Geometry Version / Hash", str(report_data.get("geometry_version", "N/A"))],
        ["4. Test Methodology", str(report_data.get("methodology", "N/A"))],
        ["5. Frontal Area (m^2)", str(report_data.get("frontal_area_m2", "N/A"))],
    ]
    meta_table = Table(meta_rows, colWidths=[180, 320])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b1120")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 14))

    story.append(Paragraph("<b>6–12. Theoretical, CFD, Experimental & AI Results</b>", styles["Heading3"]))
    result_rows = [["Provenance", "Case / Source", "Drag (N)", "Cd", "Notes"]]

    for sc in report_data.get("scenarios", []):
        res = sc.get("results_json") or {}
        result_rows.append(
            [
                sc.get("provenance_type", "THEORETICAL"),
                sc.get("name", "Scenario"),
                f"{res.get('drag_force_wind_axis_n', 0):.2f}" if res else "N/A",
                f"{res.get('effective_cd', 0):.4f}" if res else "N/A",
                f"V={sc.get('vehicle_speed_mps', 0):.2f} m/s, rho={res.get('air_density_kg_m3', 0):.3f}",
            ]
        )

    for sim in report_data.get("simulations", []):
        result_rows.append(
            [
                "NUMERICAL_CFD",
                sim.get("name", "CFD Run"),
                f"{sim.get('drag_force_n'):.2f}" if sim.get("drag_force_n") is not None else "Pending",
                f"{sim.get('cd'):.4f}" if sim.get("cd") is not None else "Pending",
                f"Solver={sim.get('solver_name')}, Converged={sim.get('is_converged')}",
            ]
        )

    for mf in report_data.get("experimental_forces", []):
        result_rows.append(
            [
                "EXPERIMENTAL",
                mf.get("source", "Sensor"),
                f"{mf.get('drag_force_n'):.2f}" if mf.get("drag_force_n") is not None else "N/A",
                f"{mf.get('estimated_cd'):.4f}" if mf.get("estimated_cd") is not None else "N/A",
                f"Direct Force={mf.get('is_direct', False)}",
            ]
        )

    for ai in report_data.get("ai_predictions", []):
        result_rows.append(
            [
                "AI_PREDICTED",
                ai.get("model_name", "ML Model"),
                f"{ai.get('predicted_drag_force_n'):.2f}",
                f"{ai.get('predicted_cd'):.4f}",
                f"Uncertainty +/- {ai.get('uncertainty_cd'):.4f}",
            ]
        )

    if len(result_rows) == 1:
        result_rows.append(["NONE", "No recorded runs", "-", "-", "Run scenarios/CFD/tests to populate."])

    res_table = Table(result_rows, colWidths=[95, 120, 75, 65, 145])
    res_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0e7490")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(res_table)
    story.append(Spacer(1, 14))

    story.append(Paragraph("<b>18–20. Uncertainty, Validation & Engineering Conclusions</b>", styles["Heading3"]))
    story.append(
        Paragraph(
            report_data.get(
                "conclusions",
                "Provenance boundaries preserved: theoretical equations, numerical OpenFOAM CFD, experimental sensors, and AI surrogate predictions are reported separately.",
            ),
            styles["Normal"],
        )
    )

    doc.build(story)
    return buffer.getvalue()
