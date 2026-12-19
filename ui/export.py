"""Export: PDF and LaTeX report, and the verification matrix as CSV."""

import datetime

import streamlit as st

from core.latex_export import generate_report, generate_tex_source
from core.sensitivity import SensitivityResult
from core.verification_matrix import verification_csv

from ui.formatting import make_slug


def show_export(
    physics, match_result, system_label: str,
    *, cost_ceiling_usd: float = 1_000_000.0,
    sensitivity: SensitivityResult | None = None,
    design_lifetime_hours: float = 1.0,
    panel_thickness_m: float = 0.002,
) -> None:
    """PDF report and LaTeX source for the current envelope."""
    st.caption("The full report: inputs, atmosphere, thermal and structural "
               "derivations, materials, per-zone, trade-off and method "
               "sections, with references. The command line writes the "
               "same report.")

    slug = make_slug(system_label)
    ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    # The PDF export must use the same cost ceiling as the on-screen Pareto
    # and materials table, otherwise a user who tightens the slider and
    # then exports gets a PDF with bolded rows that don't match what they
    # see in the browser.
    ceiling = float(cost_ceiling_usd) or 1_000_000.0

    col_pdf, col_tex, _ = st.columns([1, 1, 2])
    with col_pdf:
        if st.button("Build PDF report", width="stretch", key="btn_pdf"):
            _pdf_error: str | None = None
            with st.spinner("Compiling report with pdflatex…"):
                try:
                    pdf_bytes = generate_report(
                        physics, match_result, system_label,
                        cost_ceiling_usd=ceiling,
                        sensitivity=sensitivity,
                        design_lifetime_hours=design_lifetime_hours,
                        panel_thickness_m=panel_thickness_m,
                    )
                except RuntimeError as _exc:
                    pdf_bytes = None
                    _pdf_error = str(_exc)
            if pdf_bytes:
                st.download_button(
                    label="Download PDF",
                    data=pdf_bytes,
                    file_name=f"matvec_{slug}_{ts}.pdf",
                    mime="application/pdf",
                    key="dl_pdf",
                )
            else:
                if _pdf_error:
                    st.error("pdflatex failed. Log:")
                    st.code(_pdf_error, language="text")
                else:
                    st.error("pdflatex is not installed here. Download "
                             "the LaTeX source and compile it yourself.")
                tex_src, _ = generate_tex_source(
                    physics, match_result, system_label,
                    cost_ceiling_usd=ceiling,
                    sensitivity=sensitivity,
                    design_lifetime_hours=design_lifetime_hours,
                    panel_thickness_m=panel_thickness_m,
                )
                st.download_button(
                    label="Download .tex",
                    data=tex_src.encode("utf-8"),
                    file_name=f"matvec_{slug}_{ts}.tex",
                    mime="text/plain",
                    key="dl_tex_fallback",
                )
    with col_tex:
        if st.button("Build LaTeX source", width="stretch", key="btn_tex"):
            tex_src, _ = generate_tex_source(
                physics, match_result, system_label,
                cost_ceiling_usd=ceiling,
                sensitivity=sensitivity,
                design_lifetime_hours=design_lifetime_hours,
                panel_thickness_m=panel_thickness_m,
            )
            st.download_button(
                label="Download .tex",
                data=tex_src.encode("utf-8"),
                file_name=f"matvec_{slug}_{ts}.tex",
                mime="text/plain",
                key="dl_tex",
            )

    _show_verification_matrix(match_result, design_lifetime_hours, slug, ts)


def _show_verification_matrix(match_result, design_lifetime_hours: float,
                              slug: str, ts: str) -> None:
    st.subheader("Verification matrix")
    st.caption("One row per material and requirement (temperature limit, "
               "strength at temperature, creep rupture, density limit): the "
               "criterion, the required and actual values, the margin, the "
               "result and the data source. Method: analysis at screening "
               "level, not qualification by test.")
    st.download_button(
        label="Download verification matrix (CSV)",
        data=verification_csv(
            match_result, design_lifetime_hours=design_lifetime_hours,
        ).encode("utf-8"),
        file_name=f"matvec_{slug}_{ts}_verification.csv",
        mime="text/csv",
        key="dl_verification_csv",
        icon=":material/table_view:",
    )
