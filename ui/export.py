"""Report export: PDF and LaTeX download buttons."""

import datetime

import streamlit as st

from core.latex_export import generate_report, generate_tex_source
from core.sensitivity import SensitivityResult

from ui.formatting import make_slug


# ---------------------------------------------------------------------------
# Export stub
# ---------------------------------------------------------------------------

def show_export(
    physics, match_result, system_label: str,
    *, cost_ceiling_usd: float = 1_000_000.0,
    sensitivity: SensitivityResult | None = None,
    design_lifetime_hours: float = 1.0,
    panel_thickness_m: float = 0.002,
) -> None:
    st.markdown("""
<div class="export-section">
  <div class="export-title">Report Export</div>
  <p style="font-size:12px;color:#8b949e;margin:0 0 0.75rem">
    Generate a full technical report with equations, tables, and material assessments.
  </p>
</div>""", unsafe_allow_html=True)

    slug = make_slug(system_label)
    ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    # The PDF export must use the same cost ceiling as the on-screen Pareto
    # and materials table, otherwise a user who tightens the slider and
    # then exports gets a PDF with bolded rows that don't match what they
    # see in the browser.
    ceiling = float(cost_ceiling_usd) or 1_000_000.0

    col_pdf, col_tex, _ = st.columns([2, 2, 6])
    with col_pdf:
        if st.button("📄  Export Report (PDF)", use_container_width=True, key="btn_pdf"):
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
                    label="⬇  Download PDF Report",
                    data=pdf_bytes,
                    file_name=f"matvec_{slug}_{ts}.pdf",
                    mime="application/pdf",
                    key="dl_pdf",
                )
            else:
                if _pdf_error:
                    st.error("pdflatex compilation failed — log:")
                    st.code(_pdf_error, language="text")
                else:
                    st.error(
                        "pdflatex not found. "
                        "Download the LaTeX source and compile manually."
                    )
                tex_src, _ = generate_tex_source(
                    physics, match_result, system_label,
                    cost_ceiling_usd=ceiling,
                    sensitivity=sensitivity,
                    design_lifetime_hours=design_lifetime_hours,
                    panel_thickness_m=panel_thickness_m,
                )
                st.download_button(
                    label="⬇  Download LaTeX Source (.tex)",
                    data=tex_src.encode("utf-8"),
                    file_name=f"matvec_{slug}_{ts}.tex",
                    mime="text/plain",
                    key="dl_tex_fallback",
                )
    with col_tex:
        if st.button("📋  Export LaTeX Source (.tex)", use_container_width=True, key="btn_tex"):
            tex_src, _ = generate_tex_source(
                physics, match_result, system_label,
                cost_ceiling_usd=ceiling,
                sensitivity=sensitivity,
                design_lifetime_hours=design_lifetime_hours,
                panel_thickness_m=panel_thickness_m,
            )
            st.download_button(
                label="⬇  Download .tex Source",
                data=tex_src.encode("utf-8"),
                file_name=f"matvec_{slug}_{ts}.tex",
                mime="text/plain",
                key="dl_tex",
            )
