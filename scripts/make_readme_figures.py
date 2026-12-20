"""Generate the README's validation figure and print its worked example.

Every number in the README's validation and worked-example sections is
copied from this script's output, so the README cannot drift from what
the code computes.

Usage (from project root):
    python scripts/make_readme_figures.py

Writes ``docs/img/validation.png`` and prints the worked example: the
Mach 3.2 leading edge and skin panel presets, side by side.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt                   # noqa: E402
from matplotlib.lines import Line2D               # noqa: E402

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
for _p in (_PROJECT_ROOT, _PROJECT_ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from core.api import run_session                  # noqa: E402
from core.session import json_to_session          # noqa: E402
from run_validation import VALIDATION_CASES, evaluate_case  # noqa: E402

VALIDATION_FIGURE = _PROJECT_ROOT / "docs" / "img" / "validation.png"
PRESETS_DIR = _PROJECT_ROOT / "presets"

# Chart colours. Blue and orange are the first two slots of a
# colour-blind-checked categorical palette; status colours are only ever
# shown next to a text label, never on their own.
_INK = "#191919"
_INK_SECONDARY = "#666666"
_GRID = "#e7e7e7"
_AXIS = "#c2c2c2"
_WALL = "#257de0"
_WALL_BAND = "#9dc8f7"
_CEILING = "#f47230"
_STATUS_COLOUR = {"good": "#0aac23", "warning": "#d28e05", "critical": "#dc3c3d"}


@dataclass(frozen=True)
class ValidationPoint:
    """One row of the validation figure: a vehicle's computed wall
    temperature against the temperature limit of the material it flew."""

    vehicle: str
    material: str          # historical material found (match or nearest miss)
    T_wall_K: float        # MATVEC nominal wall temperature
    T_wall_min_K: float    # lower edge of the uncertainty band
    T_wall_max_K: float    # upper edge (worst case used for screening)
    ceiling_K: float       # material temperature limit the screen uses (thermal_ceiling_K)
    status: str            # "viable" | "tps" | "marginal" | "miss"
    as_substructure: bool  # passed only as metal under an assumed ablator
    failed_checks: tuple[str, ...] = ()


def validation_points() -> list[ValidationPoint]:
    """Run every validation case and return the data the figure plots."""
    points = []
    for case in VALIDATION_CASES:
        r = evaluate_case(case)
        points.append(ValidationPoint(
            vehicle=case.vehicle,
            material=r.candidate.material.name,
            T_wall_K=r.thermal.T_wall_K,
            T_wall_min_K=r.thermal.T_wall_min_K,
            T_wall_max_K=r.thermal.T_wall_max_K,
            ceiling_K=r.candidate.thermal_ceiling_K,
            status=r.matched_status or "miss",
            as_substructure=r.candidate.evaluation_mode == "substrate",
            failed_checks=r.nearest_miss_failed_checks,
        ))
    return points


def status_label(p: ValidationPoint) -> tuple[str, str, str]:
    """(icon, text, status colour key) for the figure's right-hand column.

    A strong match whose limit still falls inside the uncertainty band
    (the Shuttle's RCC) says so, rather than reading as a clean pass.
    """
    if p.status == "miss":
        return "✗", "miss: fails " + ", ".join(p.failed_checks), "critical"
    if p.status == "marginal":
        return "⚠", "marginal: limit inside band", "warning"
    if p.as_substructure:
        return "✓", "match, only as substructure*", "good"
    text = "match (TPS list)" if p.status == "tps" else "match (viable list)"
    if p.ceiling_K < p.T_wall_max_K:
        text += ", limit inside band"
    return "✓", text, "good"


def plot_validation(points: list[ValidationPoint], out_path: Path) -> None:
    """Dumbbell chart: computed wall temperature (with its uncertainty
    band) against the flown material's temperature limit, one row per
    vehicle."""
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=200)
    fig.subplots_adjust(left=0.20, right=0.70, top=0.80, bottom=0.17)

    rows = list(range(len(points)))[::-1]  # first vehicle on top
    for y, p in zip(rows, points):
        ax.plot([p.T_wall_K, p.ceiling_K], [y, y], color=_AXIS, lw=1, zorder=1)
        ax.plot([p.T_wall_min_K, p.T_wall_max_K], [y, y], color=_WALL_BAND,
                lw=9, solid_capstyle="round", zorder=2)
        ax.plot(p.T_wall_K, y, "o", ms=8, color=_WALL, mec="white", mew=1.5, zorder=3)
        ax.plot(p.ceiling_K, y, "D", ms=7, color=_CEILING, mec="white", mew=1.5, zorder=3)

        ax.text(-0.02, y + 0.12, p.vehicle, transform=ax.get_yaxis_transform(),
                ha="right", va="center", fontsize=9.5, color=_INK)
        ax.text(-0.02, y - 0.22, p.material, transform=ax.get_yaxis_transform(),
                ha="right", va="center", fontsize=8.5, color=_INK_SECONDARY)

        icon, text, colour = status_label(p)
        ax.text(1.03, y, icon, transform=ax.get_yaxis_transform(), ha="left",
                va="center", fontsize=11, color=_STATUS_COLOUR[colour],
                fontweight="bold")
        ax.text(1.08, y, text, transform=ax.get_yaxis_transform(), ha="left",
                va="center", fontsize=8.5, color=_INK)

    ax.set_xlim(0, 3800)
    ax.set_ylim(-0.7, len(points) - 0.4)
    ax.set_yticks([])
    ax.set_xlabel("Temperature (K)", color=_INK_SECONDARY, fontsize=9)
    ax.tick_params(axis="x", colors=_INK_SECONDARY, labelsize=8.5, length=0)
    ax.grid(axis="x", color=_GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(_AXIS)

    fig.text(0.02, 0.95, "Computed wall temperature vs. the limit of the material each vehicle flew",
             fontsize=12, color=_INK, ha="left")
    fig.text(0.02, 0.905,
             "Band: ±15 % on recovery temperature (M < 5), ±20 % on heat flux (M ≥ 5), "
             "±5 % for the turbine override.",
             fontsize=8.5, color=_INK_SECONDARY, ha="left")
    ax.legend(
        handles=[
            Line2D([], [], marker="o", ls="none", ms=7, color=_WALL, mec="white",
                   label="MATVEC wall temperature"),
            Line2D([], [], color=_WALL_BAND, lw=7, solid_capstyle="round",
                   label="uncertainty band"),
            Line2D([], [], marker="D", ls="none", ms=6, color=_CEILING, mec="white",
                   label="material temperature limit"),
        ],
        loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=3, frameon=False,
        fontsize=8.5, labelcolor=_INK_SECONDARY, handlelength=1.6,
    )
    fig.text(0.02, 0.03,
             "* Inconel X-750 is above its own limit at the X-15's wall temperature. It passes only as "
             "the metal under an assumed ablator,\n   checked at an assumed 400 K, which almost any "
             "metal passes. Read it as weak evidence. Source: scripts/run_validation.py.",
             fontsize=7.5, color=_INK_SECONDARY, ha="left")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, facecolor="white")
    plt.close(fig)


# The README's worked example: one flight condition, two locations.
_WORKED_EXAMPLE_PRESETS = (
    ("Leading edge", "mach_3_2_leading_edge.json"),
    ("Skin panel", "mach_3_2_skin_panel.json"),
)
_WORKED_EXAMPLE_MATERIALS = ("Ti-6Al-2Sn-4Zr-2Mo", "Ti-5Al-2.5Sn", "Ti-6Al-4V", "2024-T3")


def _location_block(label: str, file_name: str) -> str:
    session = json_to_session((PRESETS_DIR / file_name).read_text(encoding="utf-8"))
    result = run_session(session, compile_pdf=False)
    thermal, structural, match = (
        result.physics.thermal, result.physics.structural, result.match)
    every_candidate = {
        c.material.name: c
        for bucket in (match.not_viable, match.marginal, match.tps_coatings, match.viable)
        for c in bucket
    }
    lines = [
        f"{label} (presets/{file_name}): M{session.mach:g}, {session.alt_km:g} km, "
        f"{session.component_location}, {session.design_lifetime_hours:,.0f} h, "
        f"load case {match.load_case}",
        f"  T_amb              {thermal.T_ambient_K:7.1f} K",
        f"  V                  {thermal.velocity_ms:7.1f} m/s",
        f"  T_wall nominal     {thermal.T_wall_K:7.1f} K",
        f"  T_wall band        {thermal.T_wall_min_K:7.1f} .. {thermal.T_wall_max_K:.1f} K",
        f"  sigma_mechanical   {structural.sigma_combined_MPa:7.3f} MPa",
        f"  {'material':18s} {'ceiling':>8s} {'sigma_req':>10s} {'strength':>9s} "
        f"{'MS':>6s} {'creep':>9s} {'rel.mass':>8s}  verdict",
    ]
    for name in _WORKED_EXAMPLE_MATERIALS:
        c = every_candidate[name]
        rel = f"{c.relative_mass:.2f}" if c.relative_mass is not None else "-"
        lines.append(
            f"  {name:18s} {c.thermal_ceiling_K:6.0f} K {c.sigma_req_material_MPa:6.1f} MPa "
            f"{c.strength_at_T_wall_MPa:5.0f} MPa {c.structural_margin_fraction:6.2f} "
            f"{c.creep_status:>9s} {rel:>8s}  {c.overall_status} (thermal {c.thermal_status})"
        )
    lines.append(
        f"  viable: {len(match.viable)}, marginal: {len(match.marginal)}, "
        f"not viable: {len(match.not_viable)}, filtered out: {len(match.regime_rejected)}"
    )
    return "\n".join(lines)


def worked_example() -> str:
    """The numbers quoted in the README's worked example, one block per
    location, separated by a blank line."""
    return "\n\n".join(_location_block(label, f) for label, f in _WORKED_EXAMPLE_PRESETS)


def main() -> None:
    plot_validation(validation_points(), VALIDATION_FIGURE)
    print(f"wrote {VALIDATION_FIGURE.relative_to(_PROJECT_ROOT)}\n")
    print(worked_example())


if __name__ == "__main__":
    main()
