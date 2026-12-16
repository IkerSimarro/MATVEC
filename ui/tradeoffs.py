"""Trade-offs tab: Pareto front, sensitivity sweep and a property-
similarity cross-check.

pareto_frame is a pure function (tests/test_ui_tradeoffs.py); the
charts come from ui/charts.py.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from core.sensitivity import SensitivityResult, _INPUT_DISPLAY_NAMES

from ui.charts import tornado_chart
from ui.formatting import category_label

# core/pareto.py objectives, in order. Each is a penalty: lower is better,
# 0 means the material fully meets that need.
PARETO_COLUMNS = [
    "Weight (ρ / 5000)",
    "Thermal shortfall",
    "Strength shortfall",
    "Availability penalty",
    "Cost (× budget)",
]
_PARETO_HELP = {
    "Weight (ρ / 5000)": "Density divided by 5,000 kg/m³.",
    "Thermal shortfall": "How far the service temperature falls short of the "
                         "reference temperature, as a fraction of it.",
    "Strength shortfall": "How far strength at temperature falls short of the "
                          "reference required stress (steel E and α), as a "
                          "fraction of it.",
    "Availability penalty": "1 − availability score from the materials database.",
    "Cost (× budget)": "Price × vehicle mass ÷ material budget: as if the whole "
                       "vehicle were made of it. Order of magnitude only.",
}


def pareto_frame(pareto, *, under_heat_shield: bool = False) -> tuple[pd.DataFrame, list[str]]:
    """Front members and their objective values, without objectives that
    are zero for every member. Returns (frame, names of dropped columns).

    Pareto ranks materials exposed to the wall and structure under a
    heat shield separately; under_heat_shield picks the second front.
    """
    if under_heat_shield:
        front, values, mask = (pareto.pareto_front_substrate,
                               pareto.objective_values_substrate,
                               pareto.pareto_mask_substrate)
    else:
        front, values, mask = (pareto.pareto_front, pareto.objective_values,
                               pareto.pareto_mask)
    if not front:
        return pd.DataFrame(), []
    rows = values[mask]
    df = pd.DataFrame({
        "Material": [c.material.name for c in front],
        "Family": [category_label(c.material.category) for c in front],
    })
    dropped = []
    for j, name in enumerate(PARETO_COLUMNS):
        if np.any(rows[:, j] != 0):
            df[name] = rows[:, j]
        else:
            dropped.append(name)
    return df, dropped


def _show_front(pareto, *, under_heat_shield: bool) -> None:
    df, dropped = pareto_frame(pareto, under_heat_shield=under_heat_shield)
    if df.empty:
        return
    st.dataframe(
        df, hide_index=True, width="stretch",
        column_config={name: st.column_config.NumberColumn(format="%.2f", help=_PARETO_HELP[name])
                       for name in PARETO_COLUMNS},
    )
    if dropped:
        st.caption(f"Not shown, zero for every member: {', '.join(dropped).lower()}.")
    notes = (pareto.trade_off_descriptions_substrate if under_heat_shield
             else pareto.trade_off_descriptions)
    if notes:
        st.markdown("\n".join(f"- {note}" for note in notes))


def show_pareto(pareto) -> None:
    """The Pareto front from run_session (core/pareto.py)."""
    st.subheader("Pareto front")
    if not pareto.pareto_front and not pareto.pareto_front_substrate:
        st.write("Fewer than three passing materials, so there is no trade-off to show.")
        return
    st.caption(
        "Passing materials that no other passing material beats on every "
        "objective at once. Each column is a penalty: lower is better, "
        "0 means the need is fully met."
    )
    _show_front(pareto, under_heat_shield=False)
    if pareto.pareto_front_substrate:
        st.markdown("**Structure under the heat shield**")
        st.caption(f"Ranked separately, at the {pareto.T_substrate_K:.0f} K "
                   f"back-face temperature.")
        _show_front(pareto, under_heat_shield=True)


# ---------------------------------------------------------------------------
# Sensitivity sweep
# ---------------------------------------------------------------------------

_RISK = {"knife-edge": "✗ Knife-edge", "borderline": "⚠ Borderline", "robust": "✓ Robust"}


def zero_inputs_note(tornado_data: dict, *, peak_mach: float) -> str | None:
    """Explain inputs whose sweep did not move the margin at all."""
    zero = [_INPUT_DISPLAY_NAMES.get(k, k) for k, v in tornado_data.items() if v < 1e-4]
    if not zero:
        return None
    note = (f"{', '.join(zero)}: no effect over the swept range. Mass and load "
            f"factor barely change the stress in this model (README, Limitations)")
    if peak_mach < 5.0:
        note += "; below Mach 5 the nose radius does not enter the wall temperature"
    return note + "."


def show_sensitivity(sensitivity: SensitivityResult | None) -> None:
    """Results of the optional sweep (core/sensitivity.py)."""
    st.subheader("Sensitivity")
    if sensitivity is None:
        st.caption("Tick “Run sensitivity sweep” in the sidebar to see how "
                   "each passing material holds up when the inputs move.")
        return
    if not sensitivity.materials:
        st.write("No viable material to test.")
        return

    spec = sensitivity.spec
    st.caption(
        f"Each input swept on its own: Mach ±{spec.mach_delta_frac:.0%}, mass "
        f"±{spec.mass_delta_frac:.0%}, nose radius ±{spec.R_n_delta_frac:.0%}, "
        f"load factor ±{spec.g_load_delta_frac:.0%}, {spec.n_samples} points "
        f"each ({4 * spec.n_samples} runs). Robust: viable in ≥ 90 % of runs; "
        f"borderline: 50–90 %; knife-edge: < 50 %."
    )
    left, right = st.columns([1, 2])
    left.metric(
        f"Nominal margin, {sensitivity.top_material_name}",
        f"{sensitivity.baseline_min_margin:+.0%}",
        help="The smaller of thermal margin ÷ wall temperature and strength "
             "margin, for the first material in the ranking.",
    )
    with right:
        if sensitivity.tornado_data:
            st.altair_chart(tornado_chart(sensitivity.tornado_data), width="stretch")
            note = zero_inputs_note(sensitivity.tornado_data,
                                    peak_mach=sensitivity.nominal_physics.peak_mach)
            if note:
                st.caption(note)

    rows = sorted(sensitivity.materials, key=lambda m: m.robustness_fraction, reverse=True)
    st.dataframe(
        pd.DataFrame([
            {
                "Material": m.material_name,
                "Robustness": _RISK.get(m.robustness_label, m.robustness_label),
                "Viable in": f"{m.n_scenarios_viable} / {m.n_scenarios_total} runs",
                "Most sensitive to": _INPUT_DISPLAY_NAMES.get(m.critical_input, m.critical_input),
            }
            for m in rows
        ]),
        hide_index=True, width="stretch",
    )


# ---------------------------------------------------------------------------
# Property-similarity cross-check (core/surrogate.py)
# ---------------------------------------------------------------------------

def show_surrogate(surrogate, result) -> None:
    """Nearest materials in property space, next to the screen's verdict.

    A cross-check only: it does not run the physics checks.
    """
    with st.expander("Cross-check: nearest materials by properties"):
        st.caption(
            "The 10 materials whose properties (standardised) are closest to "
            "a target: the category's density limit, the reference required "
            "stress and the wall temperature, with fixed mid-range values for "
            "melting point, conductivity, stiffness and expansion. If this "
            "list and the screen disagree a lot, look at why. "
            f"Overlap with the viable and marginal list: "
            f"{surrogate.agreement_with_margin_ranking:.0%}."
        )
        passed = {c.material.name for c in result.viable + result.marginal}
        st.dataframe(
            [
                {
                    "Material": m.name,
                    "Distance": round(d, 2),
                    "Passed the screen": "yes" if m.name in passed else "no",
                }
                for m, d in zip(surrogate.candidates, surrogate.distances)
            ],
            hide_index=True,
            width="stretch",
        )
