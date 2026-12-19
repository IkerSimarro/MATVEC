"""Per-zone tab: each vehicle zone re-screened with its own local
temperature and stress (core/component_zones.py)."""

import streamlit as st

from core.component_zones import evaluate_zones, zones_not_applicable_reason
from core.mass_index import DEFAULT_LOAD_CASE

from ui.formatting import category_label


def show_component_zones(physics, vehicle_category: str,
                         load_case: str = DEFAULT_LOAD_CASE) -> None:
    reason = zones_not_applicable_reason(physics)
    if reason:
        st.info(reason)
        return
    zones = evaluate_zones(physics, vehicle_category, load_case)
    if not zones:
        st.write("No zone breakdown for this vehicle category.")
        return

    st.caption(
        "The main table uses the hottest zone (nose or leading edge). Here "
        "each zone is screened again with the temperature rise above ambient "
        "and the mechanical stress scaled by fixed factors (engineering "
        "estimates, listed in core/component_zones.py), to show where "
        "lighter or cheaper materials would do."
    )
    cols = st.columns(min(len(zones), 3))
    for idx, zr in enumerate(zones):
        with cols[idx % len(cols)].container(border=True):
            st.markdown(f"**{zr.zone.name}**")
            st.caption(zr.zone.description)
            left, right = st.columns(2)
            left.metric("Local wall temperature", f"{zr.T_wall_zone_K:.0f} K")
            right.metric(
                "Stress factor", f"× {zr.zone.sigma_req_multiplier:.2f}",
                help="Multiplies the mechanical stress for this zone; each "
                     "material's thermal stress is then added at the local "
                     "temperature.",
            )
            # Viable first; marginal fills in when fewer than three pass.
            top = list(zr.match.viable[:3])
            top += zr.match.marginal[: 3 - len(top)]
            if not top:
                st.write("No viable or marginal material.")
                continue
            lines = []
            for c in top:
                tag = " (marginal)" if c in zr.match.marginal else ""
                lines.append(f"1. {c.material.name}{tag}, "
                             f"{category_label(c.material.category)}")
            st.markdown("\n".join(lines))
