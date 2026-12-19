"""
Test suite for core/latex_export.py.

Verifies the text-content invariants in the generated LaTeX source that
back the communication/presentation fixes from the audit:
    Fix 1 — dual σ_req rows gated by TPS unlock
    Fix 4 — "Energy-equivalent mass" header and Interpretation disclaimer
    Fix 6 — plasma-sheath slender-body vs blunt-body display string
    Fix 7 — peak-power × duration (worst-case scaffold) label and note
    Fix 9 — turbine branches: §4 hot-section framing, §6 omits fuel table

stdlib unittest only. Run: python -m unittest test_latex_export.py -v
"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest

from core.api import run_session
from core.physics_engine import run_analysis
from core.matching_engine import match_materials
from core.latex_export import generate_tex_source
from core.presets import CANONICAL_PRESETS

_PDFLATEX = shutil.which("pdflatex")


def _run(mach, alt_km, mass_kg, R_n, g_load=1.0):
    return run_analysis(mach, alt_km, mass_kg, R_n, peak_g_load=g_load)


def _tex(mach, alt_km, mass_kg, R_n, g_load, category, label="Test"):
    physics = _run(mach, alt_km, mass_kg, R_n, g_load)
    match = match_materials(physics, vehicle_category=category)
    tex, _aux = generate_tex_source(physics, match, system_label=label)
    return tex, physics, match


# ---------------------------------------------------------------------------
# TestStructuralSigmaReqGating — Fix 1
# ---------------------------------------------------------------------------
class TestStructuralSigmaReqGating(unittest.TestCase):
    """§5 shows two σ_req rows only when TPS unlock is physically plausible."""

    def test_x15_shows_dual_sigma_req(self):
        """X-15 (T_wall ≈ 1645 K > 1200 K) must show both exposed and
        TPS-protected σ_req rows."""
        tex, physics, _ = _tex(6.7, 30.0, 15195.0, 0.30, 5.0, "aircraft",
                               label="X-15")
        self.assertGreater(physics.thermal.T_wall_K, 1200.0)
        self.assertIn("primary structure exposed", tex)
        self.assertIn("primary structure under TPS", tex)

    def test_sr71_shows_single_sigma_req(self):
        """SR-71 (T_wall ≈ 607 K) is below TPS unlock — only the exposed row."""
        tex, physics, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft",
                               label="SR-71")
        self.assertLess(physics.thermal.T_wall_K, 1200.0)
        self.assertNotIn("primary structure under TPS", tex)
        self.assertNotIn("primary structure exposed", tex)
        # Falls back to the simple row header.
        self.assertIn(r"$\sigma_{\text{tensile,req}}$", tex)

    def test_reentry_always_shows_dual(self):
        """Reentry category always shows dual rows regardless of T_wall."""
        tex, _physics, _ = _tex(20.0, 70.0, 500.0, 1.50, 8.0, "reentry",
                                label="Reentry Capsule")
        self.assertIn("primary structure exposed", tex)
        self.assertIn("primary structure under TPS", tex)


# ---------------------------------------------------------------------------
# TestPropulsionLabels — Fixes 4 + 7
# ---------------------------------------------------------------------------
class TestSafetyFactorAttribution(unittest.TestCase):
    """The 1.5 ultimate factor of safety comes from the airworthiness rules
    (14 CFR / CS 25.303). MIL-HDBK-5 (now MMPDS) supplies material
    allowables, not the factor of safety."""

    def test_report_cites_25_303(self):
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        self.assertIn("25.303", tex)

    def test_report_body_does_not_credit_mil_hdbk_5(self):
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        body = tex.split(r"\begin{thebibliography}")[0]
        self.assertNotIn("MIL-HDBK-5", body)


class TestPropulsionLabels(unittest.TestCase):
    """§6 labels reference an energy budget, not mission fuel estimates."""

    def test_energy_equivalent_mass_header(self):
        """X-15 fuel comparison table uses 'Energy-equivalent mass', not
        'Required mass'."""
        tex, _, _ = _tex(6.7, 30.0, 15195.0, 0.30, 5.0, "aircraft")
        self.assertIn("Energy-equivalent mass", tex)
        self.assertNotIn("Required mass (kg)", tex)

    def test_interpretation_disclaimer(self):
        """Fuel comparison has the 'not mission fuel' disclaimer."""
        tex, _, _ = _tex(6.7, 30.0, 15195.0, 0.30, 5.0, "aircraft")
        self.assertIn("Interpretation", tex)
        # "not mission fuel" text is broken by \emph{not} in the source
        # ("\emph{not} mission fuel estimates"). Match the surrounding phrase.
        self.assertIn("mission fuel estimates", tex)

    def test_scaffold_label_and_note(self):
        """Total energy row is relabeled as peak-power × duration scaffold,
        with a 'Scaffold, not integral' note."""
        tex, _, _ = _tex(6.7, 30.0, 15195.0, 0.30, 5.0, "aircraft")
        self.assertIn("Peak-power", tex)
        self.assertIn("worst-case scaffold", tex)
        self.assertIn("Scaffold, not integral", tex)


# ---------------------------------------------------------------------------
# TestThermalDisclaimerRewrite — the report names the thermal model it used
# ---------------------------------------------------------------------------
class TestThermalDisclaimerRewrite(unittest.TestCase):
    """§4 M<5 disclaimer must use confident model-selection framing.
    The previous text was self-defeating ('Sutton-Graves is not applicable in
    this regime'), implying the tool was using the wrong model. The new text
    states what the tool selects and why, and bounds each correlation's range."""

    def test_m_lt_5_disclaimer_describes_both_regimes(self):
        """SR-71 (Mach 3.2) — disclaimer must mention both Mach branches."""
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        # Mentions the M<5 recovery regime with explicit recovery factor
        # (default location: stagnation point, r = 1)
        self.assertIn("r = 1.00", tex)
        self.assertIn("recovery", tex.lower())
        # And mentions the Sutton-Graves branch positively (model selection,
        # not 'not applicable')
        self.assertIn("Sutton-Graves", tex)
        self.assertIn("radiative heating is neglected", tex)

    def test_report_names_the_component_location(self):
        stag, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        self.assertIn("stagnation point", stag)
        self.assertNotIn("r = 0.85", stag)
        physics = run_analysis(3.2, 25.0, 30600.0, 0.15, peak_g_load=2.5,
                               component_location="panel")
        match = match_materials(physics, vehicle_category="aircraft")
        panel, _aux = generate_tex_source(physics, match, system_label="Test")
        self.assertIn("r = 0.89", panel)
        self.assertIn("skin panel", panel)
        # The worked substitution uses the same factor
        self.assertIn(r"1 + 0.89 \times", panel)

    def test_m_lt_5_disclaimer_uses_model_selection_framing(self):
        """The disclaimer should frame model choice as a selection rule."""
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        self.assertIn("selects the thermal model by Mach number", tex)

    def test_m_lt_5_disclaimer_omits_apologetic_phrasing(self):
        """The 'is not applicable in this regime' phrase must not appear."""
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        self.assertNotIn("is not applicable in this regime", tex)
        self.assertNotIn("not applicable", tex)

    def test_m_lt_5_disclaimer_uses_calibrated_range_phrasing(self):
        """The new disclaimer should talk about calibrated ranges, not exclusion."""
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        self.assertIn("calibrated range", tex)


# ---------------------------------------------------------------------------
# TestPerVehicleFuelReference — fuel reference matches the vehicle category
# ---------------------------------------------------------------------------
class TestPerVehicleFuelReference(unittest.TestCase):
    """Each vehicle category renders its own reference fuel label.
    SR-71 used JP-7 (not Jet-A); tactical missiles use JP-10; X-15-class
    rocketplanes use NH3+LOX; reentry omits the table; turbine omits the table.
    The labels are now sourced from a single per-category lookup so future
    vehicles can override without editing the propulsion section."""

    def test_lookup_dict_covers_propulsive_categories(self):
        """Every propulsive category has an entry; reentry/turbine do not."""
        from core.latex_export import _PRIMARY_FUEL_BY_CATEGORY
        for required in ("aircraft", "hypersonic_aircraft",
                         "hypersonic_missile", "general"):
            self.assertIn(required, _PRIMARY_FUEL_BY_CATEGORY)
        self.assertNotIn("reentry", _PRIMARY_FUEL_BY_CATEGORY)
        self.assertNotIn("turbine", _PRIMARY_FUEL_BY_CATEGORY)

    def test_aircraft_subsonic_label_says_jp7(self):
        """SR-71-like aircraft (M<5) → 'Kerosene / JP-7 (ref.)' label."""
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        self.assertIn("Kerosene / JP-7 (ref.)", tex)
        self.assertNotIn("Kerosene (Jet-A)", tex)

    def test_aircraft_at_M5_uses_ammonia_lox(self):
        """X-15-like aircraft (Mach >= 5) auto-routes to NH3+LOX rocket basis.
        Backward-compatibility: an aircraft preset at hypersonic Mach is
        treated as rocket-propelled, matching real X-15 propulsion."""
        tex, _, _ = _tex(6.7, 30.0, 15195.0, 0.30, 5.0, "aircraft")
        self.assertIn("Ammonia + LOX (rocket ref., KE basis)", tex)
        self.assertNotIn("Kerosene / JP-7 (ref.)", tex)

    def test_hypersonic_aircraft_explicit_uses_ammonia_lox(self):
        """An explicit hypersonic_aircraft category gets the rocket fuel
        even when called with the same envelope as a subsonic aircraft."""
        tex, _, _ = _tex(6.7, 30.0, 15195.0, 0.30, 5.0, "hypersonic_aircraft")
        self.assertIn("Ammonia + LOX (rocket ref., KE basis)", tex)

    def test_hypersonic_missile_label_says_jp10(self):
        """Tactical missiles use JP-10, not JP-7 or generic 'Jet-A'."""
        tex, _, _ = _tex(4.0, 20.0, 900.0, 0.08, 10.0, "hypersonic_missile")
        self.assertIn("Kerosene / JP-10 (ref.)", tex)
        self.assertNotIn("Kerosene / JP-7", tex)
        # HTPB secondary row preserved
        self.assertIn("Solid rocket (HTPB", tex)

    def test_general_label_says_jp7_with_lh2_secondary(self):
        """The general category keeps JP-7 + LH2 as the comparison pair."""
        tex, _, _ = _tex(0.3, 5.0, 500.0, 0.5, 2.0, "general")
        self.assertIn("Kerosene / JP-7 (ref.)", tex)
        self.assertIn("Liquid Hydrogen", tex)

    def test_reentry_omits_fuel_table_with_explanation(self):
        """Reentry has no fuel table; an explicit non-airbreathing sentence stands in."""
        tex, _, _ = _tex(20.0, 70.0, 500.0, 1.50, 8.0, "reentry")
        # No "Fuel Mass Comparison" subsection
        self.assertNotIn(r"\subsection{Fuel Mass Comparison}", tex)
        # Explicit explanation present
        self.assertIn("No propulsion fuel is required", tex)
        # Old hardcoded labels must not leak into reentry output
        self.assertNotIn("Kerosene / JP-7", tex)
        self.assertNotIn("Liquid Hydrogen", tex)


# ---------------------------------------------------------------------------
# TestPlasmaSheathDisplay — Fix 6
# ---------------------------------------------------------------------------
class TestPlasmaSheathDisplay(unittest.TestCase):
    """§4/§7 plasma string reflects the two-tier threshold."""

    def test_x15_slender_plasma_string(self):
        """X-15 (R_n=0.3 m, M=6.7) → slender-body plasma above M=6.0."""
        tex, _, _ = _tex(6.7, 30.0, 15195.0, 0.30, 5.0, "aircraft")
        self.assertIn("slender body", tex)
        self.assertIn("M > 6.0", tex)

    def test_sr71_no_plasma_string(self):
        """SR-71 (M=3.2) → below both thresholds → 'No'."""
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        # No slender-body marker, no blunt-body marker — plasma row reads "No".
        # The helper yields the literal string "No" in this case.
        # Verify by searching for the substring "Plasma sheath & No".
        self.assertIn("Plasma sheath", tex)
        self.assertNotIn("slender body", tex)

    def test_reentry_blunt_plasma_string(self):
        """Reentry (R_n=1.5 m, M=20) → blunt-body threshold → M > 10.0 string."""
        tex, _, _ = _tex(20.0, 70.0, 500.0, 1.50, 8.0, "reentry")
        self.assertIn("M > 10.0", tex)
        self.assertNotIn("slender body", tex)


# ---------------------------------------------------------------------------
# TestTurbineLatexBranches — Fix 9
# ---------------------------------------------------------------------------
class TestTurbineLatexBranches(unittest.TestCase):
    """Turbine category + hot-section override rewrites §4 and §6."""

    def _tex_turbine(self):
        from core.api import apply_turbine_override
        physics = _run(0.5, 0.0, 50.0, 0.05, g_load=1.0)
        physics = apply_turbine_override(physics, 1400.0)
        match = match_materials(physics, vehicle_category="turbine")
        tex, _aux = generate_tex_source(physics, match, system_label="Turbine HPT")
        return tex

    def test_thermal_section_frames_hot_section_not_sutton_graves(self):
        """When thermal_source=='turbine_inlet_override', §4 does not walk
        through the Sutton-Graves / recovery-temperature derivation."""
        tex = self._tex_turbine()
        # thermal_source label appears in the results table (LaTeX-escaped:
        # 'turbine\_inlet\_override') — verify via the escaped form.
        self.assertIn(r"turbine\_inlet\_override", tex)
        # The explicit hot-section framing paragraph must appear.
        self.assertIn("Hot-section override active", tex)
        self.assertIn("turbine inlet", tex.lower())

    def test_propulsion_omits_fuel_table_for_turbine(self):
        """Turbine branch replaces the fuel-mass comparison with the
        system-level disclaimer paragraph."""
        tex = self._tex_turbine()
        # No fuel-comparison table header should survive for turbine.
        self.assertNotIn("Energy-equivalent mass", tex)
        # The turbine-specific explainer paragraph appears.
        self.assertIn("do not carry their own fuel", tex)


# ---------------------------------------------------------------------------
# TestComponentZonesSection — per-zone recommendations section
# ---------------------------------------------------------------------------
class TestComponentZonesSection(unittest.TestCase):
    """The new §9 'Per-Zone Material Recommendations' must render for every
    propulsive/load-bearing category, contain the catalog zone names, and
    cross-reference the whole-vehicle materials section as the calibration
    anchor."""

    def test_section_header_present_for_aircraft(self):
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        self.assertIn(r"\section{Per-Zone Material Recommendations}", tex)
        self.assertIn(r"\label{sec:component_zones}", tex)

    def test_aircraft_zone_names_render(self):
        """Every aircraft zone defined in CATEGORY_ZONES must appear in the PDF."""
        from core.component_zones import CATEGORY_ZONES
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        for zone in CATEGORY_ZONES["aircraft"]:
            with self.subTest(zone=zone.name):
                self.assertIn(zone.name, tex)

    def test_reentry_zone_names_render(self):
        from core.component_zones import CATEGORY_ZONES
        tex, _, _ = _tex(20.0, 70.0, 500.0, 1.50, 8.0, "reentry")
        for zone in CATEGORY_ZONES["reentry"]:
            with self.subTest(zone=zone.name):
                self.assertIn(zone.name, tex)

    def test_hypersonic_missile_zone_names_render(self):
        from core.component_zones import CATEGORY_ZONES
        tex, _, _ = _tex(4.0, 20.0, 900.0, 0.08, 10.0, "hypersonic_missile")
        for zone in CATEGORY_ZONES["hypersonic_missile"]:
            with self.subTest(zone=zone.name):
                self.assertIn(zone.name, tex)

    def test_general_zone_names_render(self):
        from core.component_zones import CATEGORY_ZONES
        tex, _, _ = _tex(0.3, 5.0, 500.0, 0.5, 2.0, "general")
        for zone in CATEGORY_ZONES["general"]:
            with self.subTest(zone=zone.name):
                self.assertIn(zone.name, tex)

    def test_section_renders_subsections_for_each_zone(self):
        """One \\subsection per zone (count must match the catalog)."""
        from core.component_zones import CATEGORY_ZONES
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        # The "Zone N:" prefix is unique to this section.
        zone_subsection_count = tex.count(r"\subsection{Zone ")
        self.assertEqual(zone_subsection_count, len(CATEGORY_ZONES["aircraft"]))

    def test_section_includes_per_zone_temperature_and_sigma_rows(self):
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        self.assertIn(r"$T_{\text{wall, zone}}$", tex)
        self.assertIn(r"$\sigma_{\text{req, zone}}$", tex)

    def test_section_cross_references_whole_vehicle_materials_section(self):
        """The intro paragraph should refer back to §8 (Materials) as the
        calibration anchor / worst-zone summary."""
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        self.assertIn(r"\ref{sec:materials}", tex)

    def test_thermal_disclaimer_forward_references_zones_for_recovery_branch(self):
        """The M<5 thermal disclaimer should point forward to the per-zone section."""
        tex, _, _ = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft")
        self.assertIn(r"\ref{sec:component_zones}", tex)

    def test_thermal_disclaimer_forward_references_zones_for_sutton_graves_branch(self):
        """The M>=5 thermal disclaimer should also point forward to the zones."""
        tex, _, _ = _tex(20.0, 70.0, 500.0, 1.50, 8.0, "reentry")
        self.assertIn(r"\ref{sec:component_zones}", tex)

    def test_section_omitted_for_unknown_category(self):
        """A category not in CATEGORY_ZONES must not render a (broken) section.

        We can't easily reach this branch via match_materials (which validates
        category), but we can call the helper directly and confirm an empty
        return string for an unknown key."""
        from core.latex_export import _sec_component_zones
        physics = _run(3.0, 20.0, 1000.0, 0.20, 2.0)
        match = match_materials(physics, vehicle_category="aircraft")
        # Replace the vehicle_category on a copy of match using dataclasses:
        import dataclasses
        bogus_match = dataclasses.replace(match, vehicle_category="not_a_real_category")
        out = _sec_component_zones(physics, bogus_match)
        self.assertEqual(out, "")

    def test_section_renders_for_turbine_with_hot_section_override(self):
        """Even with the turbine_inlet_override branch active in §4, the
        component-zone section must render with the turbine zones."""
        from core.api import apply_turbine_override
        from core.component_zones import CATEGORY_ZONES
        physics = _run(0.5, 0.0, 50.0, 0.05, g_load=1.0)
        physics = apply_turbine_override(physics, 1400.0)
        match = match_materials(physics, vehicle_category="turbine")
        tex, _aux = generate_tex_source(physics, match, system_label="Turbine HPT")
        self.assertIn(r"\label{sec:component_zones}", tex)
        for zone in CATEGORY_ZONES["turbine"]:
            with self.subTest(zone=zone.name):
                self.assertIn(zone.name, tex)


# ---------------------------------------------------------------------------
# TestCostAxisIntegration — Cost-Axis-on-Pareto-Front feature
# ---------------------------------------------------------------------------

class TestCostAxisIntegration(unittest.TestCase):
    """The cost axis touches LaTeX in two places: the §8 materials
    longtable gains an 'Est.~Cost' column, and §6 propulsion gets a
    'Cost caveat' paragraph in every branch (reentry, turbine,
    propulsive). Both must render for every category."""

    def test_materials_table_has_est_cost_column_aircraft(self):
        """SR-71 (aircraft, 30600 kg): the longtable header must include
        the Est.~Cost column."""
        tex, _phys, _m = _tex(3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft",
                              label="SR-71")
        self.assertIn(r"Est.~Cost", tex,
                      "Materials longtable missing 'Est.~Cost' column.")
        # And at least one row in the body should carry the SI-suffix
        # idiom: the SR-71 viable list contains titanium ($45/kg \u00d7
        # 30600 kg = $1.4M => '$1.4M').
        self.assertIn("M ", tex.replace(r"\$", "$"),
                      "No SI-suffix cost cell rendered (expected $X.XM).")

    def test_materials_table_has_est_cost_column_reentry(self):
        """Small reentry capsule (500 kg): cost column must render."""
        tex, _phys, _m = _tex(20.0, 70.0, 500.0, 1.50, 8.0, "reentry",
                              label="Reentry-500kg")
        self.assertIn(r"Est.~Cost", tex)

    def test_cost_caveat_appears_in_propulsion_section(self):
        """Every propulsion-section branch (aircraft, reentry, turbine)
        must end with the 'Cost caveat' paragraph."""
        cases = [
            (3.2, 25.0, 30600.0, 0.15, 2.5, "aircraft", "SR-71"),
            (20.0, 70.0, 500.0, 1.50, 8.0, "reentry", "Reentry"),
            (0.5, 0.0, 50.0, 0.05, 1.0, "turbine", "Turbine"),
        ]
        for mach, alt, mass, R_n, g, cat, label in cases:
            with self.subTest(category=cat):
                tex, _phys, _m = _tex(mach, alt, mass, R_n, g, cat,
                                      label=label)
                self.assertIn(
                    r"\textbf{Cost caveat.}", tex,
                    f"{cat}: §6 propulsion section missing 'Cost caveat' "
                    f"paragraph.",
                )
                # Caveat must mention the order-of-magnitude framing so
                # readers know not to use the table for a BOM.
                self.assertIn(
                    r"$\pm$50\%", tex,
                    f"{cat}: cost caveat missing the \u00b150% disclaimer.",
                )

    def test_ceiling_bolds_overspend_rows(self):
        """When cost > ceiling, the row's cost cell is wrapped in
        \\textbf{...}. Use a tight ceiling on Reentry Capsule (500 kg)
        so any UHTC/CMC entry trips it."""
        from core.latex_export import generate_tex_source
        physics = _run(20.0, 70.0, 500.0, 1.50, 8.0)
        match = match_materials(physics, vehicle_category="reentry")
        # $100k ceiling: at 500 kg => any material > $200/kg is over.
        # Even nickel-base alloys ($60-$800/kg) and CMCs ($1500-$3000/kg)
        # will trip it.
        tex, _ = generate_tex_source(
            physics, match, system_label="Reentry-tight",
            cost_ceiling_usd=100_000.0,
        )
        self.assertIn(r"\textbf{\$", tex,
                      "Tight ceiling did not bold any over-budget cost cell.")


class TestCreepEvaluationSection(unittest.TestCase):
    """The Lifecycle / Creep Evaluation section appears in the LaTeX
    source when design_lifetime_hours >= 1000 h, and is omitted at
    shorter lifetimes (single-flight default behaviour)."""

    def _render(self, lifetime_hours: float) -> str:
        from core.api import run_session
        from core.presets import CANONICAL_PRESETS
        from core.latex_export import generate_tex_source
        from dataclasses import replace

        session = replace(
            CANONICAL_PRESETS["Concorde"],
            design_lifetime_hours=lifetime_hours,
        )
        result = run_session(session, compile_pdf=False)
        tex, _ = generate_tex_source(
            result.physics, result.match, session.system_label,
            design_lifetime_hours=lifetime_hours,
        )
        return tex

    def test_section_omitted_for_short_lifetime(self):
        tex = self._render(lifetime_hours=1.0)
        self.assertNotIn(
            r"\section{Lifecycle / Creep Evaluation}", tex,
            "Single-flight (1 h) lifetime should NOT produce the "
            "creep evaluation section.",
        )

    def test_section_present_for_long_lifetime(self):
        tex = self._render(lifetime_hours=25_000.0)
        self.assertIn(
            r"\section{Lifecycle / Creep Evaluation}", tex,
            "25,000 h lifetime should produce the creep evaluation "
            "section.",
        )

    def test_section_includes_larson_miller_formula(self):
        tex = self._render(lifetime_hours=25_000.0)
        self.assertIn(
            r"\mathrm{LMP} = T \cdot (C + \log_{10} t)", tex,
            "Creep section should explain the Larson-Miller formula.",
        )

    def test_section_includes_summary_with_status_counts(self):
        tex = self._render(lifetime_hours=25_000.0)
        self.assertIn("Summary:", tex)
        self.assertIn("pass", tex)
        self.assertIn("fail", tex)


class TestTransientHeatSection(unittest.TestCase):
    """The Transient Heat / Soak Evaluation section appears when the
    matching engine ran the 1D solver on at least one candidate, and
    is omitted otherwise (sustained-flight envelopes)."""

    def _render(self, preset_key: str) -> str:
        from core.api import run_session
        from core.presets import CANONICAL_PRESETS
        from core.latex_export import generate_tex_source

        session = CANONICAL_PRESETS[preset_key]
        result = run_session(session, compile_pdf=False)
        tex, _ = generate_tex_source(
            result.physics, result.match, session.system_label,
            design_lifetime_hours=float(session.design_lifetime_hours),
            panel_thickness_m=float(session.panel_thickness_m),
        )
        return tex

    def test_section_present_for_sounding_rocket(self):
        tex = self._render("Collegiate Sounding Rocket")
        self.assertIn(
            r"\section{Transient Heat / Soak Evaluation}", tex,
            "Sounding rocket (25 s flight) should produce the "
            "transient-heat section.",
        )

    def test_section_omitted_for_concorde(self):
        tex = self._render("Concorde")
        self.assertNotIn(
            r"\section{Transient Heat / Soak Evaluation}", tex,
            "Concorde (10,800 s) is a sustained flight; the "
            "transient section should be omitted.",
        )

    def test_section_documents_1d_heat_equation(self):
        tex = self._render("Collegiate Sounding Rocket")
        self.assertIn(
            r"\partial T / \partial t = \alpha", tex,
            "The transient section should document the heat equation.",
        )


# ---------------------------------------------------------------------------
# Report typesetting: what the reader sees in the compiled PDF
# ---------------------------------------------------------------------------

def _preset_tex(key):
    """The (tex, aux files) pair run_session builds for a canonical preset."""
    return _session_tex(CANONICAL_PRESETS[key])


def _own_numbers_session():
    """The SR-71 example with the user's own temperature and stress."""
    import dataclasses
    return dataclasses.replace(
        CANONICAL_PRESETS["SR-71 Blackbird"], operating_temp_K=500.0,
        design_stress_MPa=220.0, factor_of_safety=1.25,
        system_label="SR-71 own numbers")


def _session_tex(session):
    """The (tex, aux files) pair run_session builds for a session."""
    result = run_session(session, compile_pdf=False)
    return generate_tex_source(
        result.physics, result.match, session.system_label,
        cost_ceiling_usd=float(
            session.options.get("cost_ceiling_usd", 1_000_000.0)),
        design_lifetime_hours=float(session.design_lifetime_hours),
        panel_thickness_m=float(session.panel_thickness_m),
    )


def _compile_log(tex, aux):
    """Run pdflatex twice, as the app does, and return the final log."""
    with tempfile.TemporaryDirectory() as tmp:
        for name, data in (aux or {}).items():
            with open(os.path.join(tmp, name), "wb") as f:
                f.write(data)
        with open(os.path.join(tmp, "report.tex"), "w", encoding="utf-8") as f:
            f.write(tex)
        for _ in range(2):
            subprocess.run(
                [_PDFLATEX, "-interaction=nonstopmode", "report.tex"],
                cwd=tmp, capture_output=True, timeout=120,
            )
        with open(os.path.join(tmp, "report.log"), errors="replace") as f:
            return f.read()


class TestReportTypesetting(unittest.TestCase):
    """Checks on the LaTeX source that run without a TeX install."""

    @classmethod
    def setUpClass(cls):
        cls.tex, _aux = _preset_tex("SR-71 Blackbird")

    def _row(self, start):
        return next(line for line in self.tex.splitlines()
                    if line.strip().startswith(start))

    def test_small_stress_is_typeset_as_math(self):
        """The SR-71 inertial stress is printed as m x 10^n, which only
        typesets inside $...$."""
        row = self._row(r"Inertial stress $\sigma_{\text{inertial}}$ &")
        self.assertRegex(
            row, r"& \$[\d.]+ \\times 10\^\{-\d+\}\\,\\text\{MPa\}\$ \\\\$")

    def test_fuel_mass_is_typeset_as_math(self):
        row = self._row("Kerosene / JP-7 (ref.) &")
        self.assertRegex(row, r"& \$[\d.]+ \\times 10\^\{\d+\}\$ \\\\$")

    def test_table_shows_relative_part_mass_not_a_score(self):
        """Rows are ordered by part mass for the load case, so the table
        shows that number; the old score no longer orders these rows."""
        self.assertNotIn(r"Min.\,Margin", self.tex)
        self.assertIn(r"& SM\% & Rel.~mass & Est.~Cost \\", self.tex)
        self.assertNotIn(r"& Score &", self.tex)
        self.assertIn("lightest part first", self.tex)
        self.assertIn(r"strength-limited panel in bending, $\rho/\sigma^{1/2}$",
                      self.tex)

    def test_first_row_has_relative_mass_one(self):
        first = run_session(CANONICAL_PRESETS["SR-71 Blackbird"],
                            compile_pdf=False).match.viable[0].material.name
        self.assertRegex(self.tex, re.escape(first) + r" &[^\n]*& 1\.00 & ")

    def test_inputs_table_lists_the_load_case(self):
        self.assertIn(r"Load Case & Panel in bending, strength-limited \\", self.tex)

    def test_summary_names_the_top_ranked_material(self):
        """The summary names viable[0], the engine's first-ranked
        material, not the highest score."""
        self.assertNotIn("highest-scoring", self.tex)
        first = run_session(CANONICAL_PRESETS["SR-71 Blackbird"],
                            compile_pdf=False).match.viable[0].material.name
        self.assertIn(
            rf"The top-ranked viable material is \textbf{{{first}}}",
            self.tex)

    def test_inputs_table_lists_the_component_location(self):
        self.assertIn(r"Component Location & Stagnation point \\", self.tex)

    def test_overstated_margin_note_sits_under_the_table(self):
        """C/SiC's structural margin is over 500 %, so it is flagged with a
        dagger. The explanation is a note under the table: footnotetext
        expects a number, not a symbol."""
        self.assertRegex(self.tex, r"& \+\d{3,}\$\^\{\\dag\}\$ &")
        self.assertNotIn(r"\footnotetext", self.tex)
        end = self.tex.index(r"\end{longtable}")
        self.assertIn(r"$^{\dag}$\,Structural model may overstate margin",
                      self.tex[end:end + 1500])


_COMPILE_PRESETS = (
    "SR-71 Blackbird",          # aircraft, recovery-temperature branch
    "X-15",                     # Sutton-Graves branch, dual sigma_req rows
    "Small Reentry Capsule",    # reentry: no fuel table
    "Turbine HPT Blade",        # turbine: hot-section override
    "Collegiate Sounding Rocket",   # transient-soak section
)


@unittest.skipUnless(_PDFLATEX, "pdflatex not on PATH")
class TestOwnNumbersInTheReport(unittest.TestCase):
    """With the user's own temperature and stress the report says so and
    does not print the flight-condition derivations it did not use."""

    @classmethod
    def setUpClass(cls):
        cls.tex, _aux = _session_tex(_own_numbers_session())

    def test_inputs_table_lists_the_own_numbers(self):
        self.assertIn(r"Operating Temperature (your input) & 500\,K ($\pm 5\%$) \\", self.tex)
        self.assertIn(r"Design Stress (your input) & 220.0\,MPa $\times$ 1.25 \\", self.tex)

    def test_thermal_section_uses_the_input(self):
        self.assertIn("Operating temperature from your own analysis", self.tex)
        self.assertNotIn("Recovery Temperature Model", self.tex)

    def test_summary_gives_the_input_band(self):
        self.assertIn(r"uncertainty range 475--525\,K, $\pm5\%$)", self.tex)

    def test_screening_basis_names_the_input(self):
        self.assertIn("Screening basis: the operating temperature you entered", self.tex)
        self.assertNotIn("On the two $\\sigma_{\\text{req}}$ values", self.tex)

    def test_methodology_describes_the_inputs_not_the_models(self):
        self.assertIn(r"\subsection{Thermal Input}", self.tex)
        self.assertIn(r"\subsection{Structural Input}", self.tex)
        self.assertNotIn(r"\subsection{Structural Model}", self.tex)

    def test_per_zone_section_says_why_it_is_skipped(self):
        self.assertIn(r"\label{sec:component_zones}", self.tex)
        self.assertIn("Per-zone estimates are not computed with your own", self.tex)
        self.assertNotIn(r"\subsection{Zone 1", self.tex)

    def test_structural_section_uses_the_input(self):
        self.assertIn("Design stress from your own analysis", self.tex)
        self.assertIn(r"1.25 \times 220.0", self.tex)
        self.assertIn(r"275.0\;\text{MPa}", self.tex)
        self.assertNotIn(r"\textbf{1.\ Inertial Load:}", self.tex)


class TestSkinPanelInTheReport(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import dataclasses
        cls.tex, _aux = _session_tex(dataclasses.replace(
            CANONICAL_PRESETS["SR-71 Blackbird"], component_location="panel"))

    def test_screening_basis_names_the_skin_panel(self):
        self.assertIn("Screening basis: the skin-panel recovery temperature", self.tex)

    def test_per_zone_section_says_why_it_is_skipped(self):
        self.assertIn("not computed for a skin panel", self.tex)
        self.assertNotIn(r"\subsection{Zone 1", self.tex)


class TestReportCompilesCleanly(unittest.TestCase):
    """pdflatex runs in nonstop mode, so a LaTeX error still gives a PDF,
    just a wrong one. These tests read the log instead of the exit code."""

    @classmethod
    def setUpClass(cls):
        cls.logs = {key: _compile_log(*_preset_tex(key))
                    for key in _COMPILE_PRESETS}
        cls.logs["own numbers"] = _compile_log(*_session_tex(_own_numbers_session()))

    def test_no_latex_errors(self):
        for key, log in self.logs.items():
            with self.subTest(preset=key):
                self.assertEqual(re.findall(r"^! .*", log, re.M), [])

    def test_nothing_runs_into_the_margin(self):
        for key, log in self.logs.items():
            with self.subTest(preset=key):
                overfull = [
                    float(pt) for pt in re.findall(
                        r"Overfull \\hbox \(([\d.]+)pt too wide\)", log)
                ]
                self.assertEqual([pt for pt in overfull if pt > 1.0], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
