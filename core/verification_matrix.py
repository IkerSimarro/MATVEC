"""Verification matrix: the screen's checks as one row per material and
requirement, for a reviewer to check line by line or paste into a
requirements tool.

Every row restates a rule the matching engine already applies, with the
numbers that decided it; nothing here makes a new judgement:

  Temperature limit        limit >= top of the band (pass), >= nominal
                           (marginal); margin in K against the top of band
  Strength at temperature  MS = sigma(T) / sigma_req - 1 >= 0.20 (pass),
                           >= 0 (marginal)
  Creep rupture            Larson-Miller rupture stress at (T, design life)
                           against sigma_req, same thresholds
  Density limit            density <= the vehicle category's limit

Method is "Analysis (screening)" throughout: these are concept-phase
checks against handbook data, not qualification by test.
"""

from __future__ import annotations

import csv
import io
import math

from .creep import CREEP_MARGIN_FRACTION
from .matching_engine import MARGINAL_STRUCTURAL_FRACTION, MatchResult

COLUMNS = [
    "Material", "Overall status", "Requirement", "Method", "Criterion",
    "Required", "Actual", "Unit", "Margin", "Result", "Data source",
]

_METHOD = "Analysis (screening)"


def _num(value: float | None, digits: int) -> float | str:
    """Round for the matrix; blank for a missing or infinite value."""
    if value is None or not math.isfinite(value):
        return ""
    return round(float(value), digits)


def _material_label(c) -> str:
    if c.evaluation_mode == "substrate":
        return f"{c.material.name} (substructure under heat shield)"
    return c.material.name


def _sigma_req_text(physics) -> str:
    st = physics.structural
    if st.stress_source == "user_input":
        return (f"σ_req = {st.factor_of_safety:g} × {st.design_stress_MPa:.1f} MPa "
                f"(your design stress)")
    return "σ_req = 1.5 × mechanical stress + 0.4·E·α·ΔT"


def _row(c, requirement, criterion, required, actual, unit, margin, result,
         source) -> dict:
    return dict(zip(COLUMNS, [
        _material_label(c), c.overall_status, requirement, _METHOD, criterion,
        required, actual, unit, margin, result, source,
    ]))


def _temperature_row(c) -> dict:
    if c.T_checked_max_K > c.T_checked_K:
        criterion = (f"Limit ≥ worst case {c.T_checked_max_K:.0f} K (pass); "
                     f"≥ nominal {c.T_checked_K:.0f} K (marginal)")
    else:
        criterion = f"Limit ≥ {c.T_checked_K:.0f} K (no band at this temperature)"
    return _row(c, "Temperature limit", criterion,
                _num(c.T_checked_max_K, 1), _num(c.thermal_ceiling_K, 1), "K",
                _num(c.thermal_ceiling_K - c.T_checked_max_K, 1),
                c.thermal_status, c.material.citation)


def _strength_row(c, physics) -> dict:
    criterion = (f"MS = σ(T)/σ_req − 1 ≥ {MARGINAL_STRUCTURAL_FRACTION:.2f} (pass), "
                 f"≥ 0 (marginal), at {c.T_checked_K:.0f} K; {_sigma_req_text(physics)}")
    margin = c.structural_margin_fraction if c.sigma_req_material_MPa > 0 else None
    return _row(c, "Strength at temperature", criterion,
                _num(c.sigma_req_material_MPa, 1), _num(c.strength_at_T_wall_MPa, 1),
                "MPa", _num(margin, 3), c.structural_status, c.material.citation)


def _creep_row(c, design_lifetime_hours: float) -> dict:
    criterion = (f"Larson–Miller rupture stress at {c.T_checked_K:.0f} K over "
                 f"{design_lifetime_hours:,.0f} h: margin ≥ "
                 f"{CREEP_MARGIN_FRACTION:.2f} (pass), ≥ 0 (marginal)")
    if c.creep_status == "unknown":
        criterion += "; no Larson–Miller data for this material (flagged, not rejected)"
    return _row(c, "Creep rupture", criterion,
                _num(c.sigma_req_material_MPa, 1), _num(c.creep_rupture_stress_MPa, 1),
                "MPa", _num(c.creep_margin_fraction, 3), c.creep_status,
                c.creep_data_source or c.material.citation)


def _density_row(c, limit_kgm3: float, category: str) -> dict:
    rho = c.material.density_kgm3
    return _row(c, "Density limit", f"Density ≤ {limit_kgm3:,.0f} kg/m³ ({category} category)",
                _num(limit_kgm3, 1), _num(rho, 1), "kg/m³",
                _num(limit_kgm3 - rho, 1), "pass" if rho <= limit_kgm3 else "fail",
                c.material.citation)


def verification_rows(match: MatchResult, *, design_lifetime_hours: float) -> list[dict]:
    """One dict per material and requirement, keys in COLUMNS order.

    Covers the viable, marginal and not-viable lists (in that order, each
    in the engine's ranking) and, for heat-shield layers, the temperature
    requirement only: they carry no load.
    """
    rows: list[dict] = []
    physics = match.physics
    for c in match.viable + match.marginal + match.not_viable:
        rows.append(_temperature_row(c))
        rows.append(_strength_row(c, physics))
        if c.creep_status != "not_applicable":
            rows.append(_creep_row(c, design_lifetime_hours))
        if match.density_limit_kgm3 is not None:
            rows.append(_density_row(c, match.density_limit_kgm3, match.vehicle_category))
    for c in match.tps_coatings:
        rows.append(_temperature_row(c))
    return rows


def verification_csv(match: MatchResult, *, design_lifetime_hours: float) -> str:
    """The matrix as CSV text with a header row (UTF-8, comma-separated)."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(verification_rows(match, design_lifetime_hours=design_lifetime_hours))
    return buf.getvalue()
