"""Numbers for the promo video, taken from real runs of the bundled examples.

Writes scripts/promo/build/data.json: from the Mach 3.2 leading edge, the
hook temperatures, the first material's required stress, the screening
funnel (every material, and the step at which it leaves) and the first rows
of the verification matrix; from the Mach 3.2 skin panel, its temperature
and viable count; and the Concorde nose and skin temperatures for the
flight-data scene. The video shows these values, so they always match the
engine. Also renders three report pages to PNG when pdflatex and pdftoppm
(poppler) are installed.

Run from the repository root:  python scripts/promo/video_data.py
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.api import run_session  # noqa: E402
from core.matching_engine import MAX_DENSITY_KGM3  # noqa: E402
from core.physics_engine import run_analysis  # noqa: E402
from core.session import json_to_session  # noqa: E402
from core.verification_matrix import verification_rows  # noqa: E402
from ui.materials_table import failed_checks  # noqa: E402

# Report pages shown in the video: title, executive summary, equations.
REPORT_PAGES = (1, 3, 4)

# Verification-matrix rows shown in the results scene.
MATRIX_ROWS = 8
MATRIX_COLUMNS = ("Material", "Requirement", "Required", "Actual", "Unit", "Margin", "Result")

# Funnel steps in the order the video strikes them out.
STEPS = ("filtered", "thermal", "density", "creep", "marginal", "viable")


def funnel_step(candidate) -> str:
    """The step at which a screened material leaves the funnel."""
    if candidate.overall_status == "viable":
        return "viable"
    if candidate.overall_status == "marginal":
        return "marginal"
    failed = failed_checks(candidate)
    # A not-viable material that fails no check was removed by the
    # category's density limit (ui.materials_table.failure_counts).
    return failed[0] if failed else "density"


def render_report_pages(pdf_bytes: bytes, out_dir: Path) -> None:
    """Save REPORT_PAGES of the PDF as report_1.png, report_2.png ..."""
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "report.pdf"
        pdf.write_bytes(pdf_bytes)
        for i, page in enumerate(REPORT_PAGES, start=1):
            subprocess.run(
                ["pdftoppm", "-png", "-r", "150", "-singlefile",
                 "-f", str(page), "-l", str(page), str(pdf),
                 str(out_dir / f"report_{i}")],
                check=True)


def load(file_name: str):
    return json_to_session((ROOT / "presets" / file_name).read_text(encoding="utf-8"))


def concorde_temperatures() -> dict:
    """Concorde's cruise (Mach 2.04, 18 km, ISA) at the nose and on a skin
    panel, as compared with published values in VALIDATION.md."""
    temps = {}
    for location in ("stagnation", "panel"):
        physics = run_analysis(2.04, 18.0, 78000.0, 0.15, component_location=location)
        temps[location] = round(physics.thermal.T_wall_K)
    return temps


def main() -> None:
    out_dir = Path(__file__).parent / "build"
    out_dir.mkdir(exist_ok=True)
    session = load("mach_3_2_leading_edge.json")
    with_pdf = bool(shutil.which("pdflatex") and shutil.which("pdftoppm"))
    result = run_session(session, compile_pdf=with_pdf)
    if with_pdf and result.pdf_bytes:
        render_report_pages(result.pdf_bytes, out_dir)
    else:
        print("pdflatex or pdftoppm not found: report pages not rendered")
    thermal = result.physics.thermal
    match = result.match
    top = match.viable[0]

    materials = [(e.category, e.name, "filtered") for e in match.regime_rejected]
    for c in match.viable + match.marginal + match.not_viable:
        materials.append((c.material.category, c.material.name, funnel_step(c)))
    # Group the grid by family, so the survivors end up side by side.
    materials.sort(key=lambda m: (m[0], m[1].lower()))
    counts = {step: sum(m[2] == step for m in materials) for step in STEPS}
    unknown = {m[2] for m in materials} - set(STEPS)
    if unknown:
        raise SystemExit(f"Unexpected funnel steps: {unknown}")

    panel = run_session(load("mach_3_2_skin_panel.json"), compile_pdf=False)
    matrix = verification_rows(match, design_lifetime_hours=session.design_lifetime_hours)

    data = {
        "ambient_K": round(result.physics.atmosphere.temperature_K, 1),
        "wall_K": round(thermal.T_wall_K),
        "band_K": [round(thermal.T_wall_min_K), round(thermal.T_wall_max_K)],
        "density_limit": MAX_DENSITY_KGM3[session.vehicle_category],
        "lifetime_h": session.design_lifetime_hours,
        "top": {"name": top.material.name,
                "sigma_req_MPa": round(top.sigma_req_material_MPa)},
        "viable": [c.material.name for c in match.viable],
        "materials": [{"name": n, "step": s} for _, n, s in materials],
        "counts": counts,
        "panel": {"wall_K": round(panel.physics.thermal.T_wall_K),
                  "viable": [c.material.name for c in panel.match.viable]},
        "matrix": [{k: row[k] for k in MATRIX_COLUMNS} for row in matrix[:MATRIX_ROWS]],
        "concorde": concorde_temperatures(),
    }
    out = out_dir / "data.json"
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(materials)} materials, steps {counts}; wrote {out}")


if __name__ == "__main__":
    main()
