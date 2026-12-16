"""Results tab: per-zone heating and load estimates."""

import streamlit as st

from ui.formatting import card_row, category_label, instrument_card


# ---------------------------------------------------------------------------
# Diagnosis
# ---------------------------------------------------------------------------

def show_component_zones(physics, vehicle_category: str) -> None:
    """Per-zone material recommendations.

    The headline materials table above ranks materials against the
    vehicle's worst-case envelope (typically the leading edge or
    stagnation point). Real airframes are zoned: a fuselage panel sees
    a fraction of the leading-edge temperature; an internal spar sees a
    cooler soak temperature but concentrated bending stress. This
    section runs the matching engine separately for each zone with its
    own locally-scaled (T_wall, sigma_req), so a user can see how the
    recommendation shifts across the vehicle.

    Mirrors the LaTeX section emitted by ``latex_export._sec_component_zones``
    so the UI and PDF report show the same per-zone breakdown.
    """
    from core.component_zones import evaluate_zones

    zones = evaluate_zones(physics, vehicle_category)
    if not zones:
        return  # category has no per-zone catalog

    st.markdown(
        '<div class="section-header">Per-Zone Material Recommendations</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "The materials table above ranks against the worst-zone envelope "
        "(usually the leading edge or stagnation point). Below, each "
        "geometric zone is re-evaluated with its own local thermal and "
        "structural demands — useful for hot-leading-edge / cool-fuselage "
        "compositions."
    )

    cols = st.columns(min(len(zones), 3))
    for idx, zr in enumerate(zones):
        with cols[idx % len(cols)]:
            # Pick top candidates, preferring viable but falling back to
            # marginal so a zone with no fully-viable material still
            # shows something useful (often the case for the hottest
            # zone of a TPS-protected vehicle).
            top = list(zr.match.viable[:3])
            if len(top) < 3:
                top.extend(zr.match.marginal[: 3 - len(top)])
            top_html = ""
            if top:
                rows = []
                for c in top:
                    cat = category_label(c.material.category)
                    badge = ""
                    if c in zr.match.marginal:
                        badge = (
                            ' <span style="color:#d29922;font-size:11px;'
                            'font-weight:600">marginal</span>'
                        )
                    rows.append(
                        f'<div class="card-row">'
                        f'<span class="card-row-label">{c.material.name}'
                        f'{badge}</span>'
                        f'<span class="card-row-value" '
                        f'style="font-size:11px;color:#8b949e">{cat}</span>'
                        f'</div>'
                    )
                top_html = "".join(rows)
            else:
                top_html = (
                    '<div class="card-row">'
                    '<span class="card-row-label" style="color:#8b949e">'
                    'no viable or marginal candidates</span>'
                    '<span class="card-row-value"></span>'
                    '</div>'
                )

            body = ""
            body += (
                f'<div style="font-size:12px;color:#8b949e;line-height:1.4;'
                f'margin:2px 0 8px">{zr.zone.description}</div>'
            )
            body += card_row(
                "σ_req (local)",
                f"{zr.sigma_req_zone_MPa:.0f}",
                "MPa",
            )
            body += (
                '<div style="border-top:1px solid #21262d;margin-top:6px;'
                'padding-top:6px;color:#8b949e;font-size:11px;'
                'text-transform:uppercase;letter-spacing:0.5px">'
                'Top candidates</div>'
            )
            body += top_html

            st.markdown(
                instrument_card(
                    zr.zone.name,
                    f"{zr.T_wall_zone_K:.0f}",
                    "K  (T_wall local)",
                    body,
                ),
                unsafe_allow_html=True,
            )
