"""The data behind the results table, verdict strip and "why" panel.

These helpers turn a MatchResult into the rows and sentences the web UI
shows. They are pure functions (no Streamlit calls), so they are tested
directly against real pipeline runs.
"""

from __future__ import annotations

import dataclasses
import re
import sys
import unittest
from pathlib import Path

import pandas as pd

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_SCRIPTS_DIR = _PROJECT_ROOT / "scripts"
for _p in (_PROJECT_ROOT, _SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from core.api import run_session  # noqa: E402
from core.session import json_to_session  # noqa: E402
from run_validation import VALIDATION_CASES  # noqa: E402
from ui.materials_table import (  # noqa: E402
    STATUS_CSS,
    STATUS_LABEL,
    STRENGTH_MARGIN_CAP_PCT,
    candidates_frame,
    explain,
    failure_counts,
    filtered_frame,
    marginal_rule,
    ranking_rule,
    status_css,
    styled_candidates,
)


def _run(vehicle: str):
    case = next(c for c in VALIDATION_CASES if c.vehicle == vehicle)
    return run_session(case.envelope, compile_pdf=False)


def _run_preset(filename: str):
    path = _PROJECT_ROOT / "presets" / filename
    return run_session(json_to_session(path.read_text(encoding="utf-8")),
                       compile_pdf=False)


class TestCandidatesFrame(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.sr71 = _run("SR-71 Blackbird").match

    def test_creep_column_uses_words_not_status_codes(self):
        df = candidates_frame(self.sr71.viable + self.sr71.marginal)
        cmc = df[df["Material"] == "C/SiC CMC"].iloc[0]
        self.assertEqual(cmc["Creep"], "not relevant")
        self.assertNotIn("not_applicable", set(df["Creep"]))

    def test_one_row_per_candidate_in_engine_order(self):
        shortlist = self.sr71.viable + self.sr71.marginal
        df = candidates_frame(shortlist)
        self.assertEqual(list(df["Material"]), [c.material.name for c in shortlist])
        n_viable = len(self.sr71.viable)
        self.assertGreater(n_viable, 0)
        self.assertEqual(list(df["Status"][:n_viable]), ["✓ viable"] * n_viable)
        self.assertEqual(df["Status"][n_viable], "⚠ marginal")

    def test_columns(self):
        df = candidates_frame(self.sr71.viable)
        for col in ("Status", "Material", "Family", "Density (kg/m³)", "Limit (K)",
                    "Thermal margin (K)", "Strength at T (MPa)",
                    "Required stress (MPa)", "Strength margin (%)", "Creep"):
            self.assertIn(col, df.columns)
        self.assertNotIn("Soak (K)", df.columns)
        self.assertNotIn("Robustness", df.columns)

    def test_relative_mass_column(self):
        """Rows are ranked by part mass, so the table shows it: 1.00 on the
        first row, a blank for not-viable rows."""
        rows = self.sr71.viable + self.sr71.marginal + self.sr71.not_viable[:3]
        df = candidates_frame(rows)
        self.assertEqual(df["Relative mass"][0], 1.0)
        for i, c in enumerate(rows):
            if c.relative_mass is None:
                self.assertTrue(pd.isna(df["Relative mass"][i]))
            else:
                self.assertEqual(df["Relative mass"][i], round(c.relative_mass, 2))
        cols = list(df.columns)
        self.assertEqual(cols.index("Relative mass"), cols.index("Density (kg/m³)") + 1)

    def test_strength_margin_is_capped(self):
        everything = self.sr71.viable + self.sr71.marginal + self.sr71.not_viable
        raw = [c.structural_margin_fraction * 100 for c in everything]
        self.assertGreater(max(raw), STRENGTH_MARGIN_CAP_PCT)  # cap is exercised
        df = candidates_frame(everything)
        self.assertLessEqual(df["Strength margin (%)"].max(), STRENGTH_MARGIN_CAP_PCT)

    def test_values_match_the_candidate(self):
        c = self.sr71.viable[0]
        row = candidates_frame([c]).iloc[0]
        self.assertEqual(row["Limit (K)"], round(c.thermal_ceiling_K))
        self.assertEqual(row["Thermal margin (K)"], round(c.thermal_margin_K))
        self.assertEqual(row["Creep"], c.creep_status)

    def test_substructure_rows_are_labelled(self):
        x15 = _run("X-15").match
        names = list(candidates_frame(x15.viable)["Material"])
        self.assertIn("Inconel X-750 (under heat shield)", names)

    def test_soak_column_only_for_short_flights(self):
        rocket = _run_preset("collegiate_sounding_rocket.json").match
        df = candidates_frame(rocket.viable + rocket.marginal, show_soak=True)
        self.assertIn("Soak (K)", df.columns)


class TestFilteredFrame(unittest.TestCase):

    def test_lists_each_filtered_material_with_its_regimes(self):
        match = _run("SR-71 Blackbird").match
        df = filtered_frame(match.regime_rejected)
        self.assertEqual(len(df), len(match.regime_rejected))
        first = match.regime_rejected[0]
        self.assertEqual(df["Rated for"][0], ", ".join(first.applicable_regimes))


class TestFailureCounts(unittest.TestCase):

    def test_sr71_fails_mostly_on_thermal(self):
        counts = failure_counts(_run("SR-71 Blackbird").match)
        self.assertEqual(max(counts, key=counts.get), "thermal")

    def test_every_not_viable_material_has_a_reason(self):
        match = _run("SR-71 Blackbird").match
        counts = failure_counts(match)
        # each material counts once per failed check, at least once overall
        self.assertGreaterEqual(sum(counts.values()), len(match.not_viable))


class TestExplain(unittest.TestCase):

    def test_marginal_titanium_explains_the_worst_case(self):
        # SR-71 leading edge (stagnation point, 676 K): Ti-5Al-2.5Sn
        # clears the nominal temperature but not the +15 % worst case.
        case = next(c for c in VALIDATION_CASES if c.vehicle == "SR-71 Blackbird")
        match = run_session(
            dataclasses.replace(case.envelope, component_location="stagnation"),
            compile_pdf=False).match
        ti = next(c for c in match.marginal if c.material.name == "Ti-5Al-2.5Sn")
        text = "\n".join(explain(ti, design_lifetime_hours=3000.0))
        self.assertIn("755 K", text)        # its limit
        self.assertIn("777 K", text)        # the worst case it misses (engine note)
        self.assertIn("marginal", text)

    def test_creep_line_names_the_lifetime(self):
        match = _run("SR-71 Blackbird").match
        text = "\n".join(explain(match.viable[0], design_lifetime_hours=3000.0))
        self.assertIn("3,000 h", text)


def _coloured_cells(html: str, colour: str) -> set[tuple[int, int]]:
    """(row, column) of every table cell whose CSS rule sets this colour."""
    style = html.split("<style", 1)[1].split("</style>", 1)[0]
    cells = set()
    for selectors, body in re.findall(r"([^{}]+)\{([^}]*)\}", style):
        if colour in body:
            cells.update(
                (int(r), int(c)) for r, c in re.findall(r"_row(\d+)_col(\d+)", selectors))
    return cells


class TestStatusColour(unittest.TestCase):
    """The Status column is coloured by verdict; nothing else is."""

    def test_status_css_per_status(self):
        self.assertIn("#17663a", status_css(STATUS_LABEL["viable"]))
        self.assertIn("#8a5a00", status_css(STATUS_LABEL["marginal"]))
        self.assertIn("#a3221a", status_css(STATUS_LABEL["not_viable"]))
        self.assertEqual(status_css("x"), "")

    def test_styled_candidates_colours_status_cells_only(self):
        sr71 = _run("SR-71 Blackbird").match
        rows = sr71.viable[:1] + sr71.marginal[:1]
        df = candidates_frame(rows)
        html = styled_candidates(df).to_html()
        status_col = list(df.columns).index("Status")
        self.assertEqual(_coloured_cells(html, "#17663a"), {(0, status_col)})
        for css in STATUS_CSS.values():
            colour = re.search(r"#[0-9a-f]{6}", css).group(0)
            columns = {col for _, col in _coloured_cells(html, colour)}
            self.assertLessEqual(columns, {status_col}, colour)

    def test_soak_and_cost_are_nullable_integers(self):
        # A missing soak (no transient run) or cost (0 in the database)
        # must stay an integer column, not turn into floats like "373.0".
        rocket = _run_preset("collegiate_sounding_rocket.json").match
        first, second = rocket.viable[0], rocket.viable[1]
        no_data = dataclasses.replace(
            second, transient_peak_backface_K=None,
            material=dataclasses.replace(second.material, cost_usd_per_kg=0.0))
        df = candidates_frame([first, no_data], show_soak=True)
        for col in ("Soak (K)", "Cost ($/kg)"):
            self.assertEqual(str(df[col].dtype), "Int64", col)
            self.assertTrue(pd.isna(df[col][1]), col)
            self.assertEqual(df[col][0], df[col][0] // 1)
        # and the styled table shows a dash, not "<NA>"
        html = styled_candidates(df).to_html()
        self.assertNotIn("NA&gt;", html)
        self.assertNotIn("<NA>", html)
        self.assertIn("—", html)


if __name__ == "__main__":
    unittest.main()


class TestRankingRule(unittest.TestCase):
    """The caption above the table states the order the rows are in."""

    def test_names_the_part_the_ranking_weighs(self):
        self.assertEqual(ranking_rule("panel_bending"),
                         "lightest strength-limited panel first")
        self.assertEqual(ranking_rule("tension"), "lightest tension member first")
        self.assertEqual(ranking_rule("panel_stiffness"),
                         "lightest stiffness-limited panel first")

    def test_says_when_ceramic_composites_are_moved_last(self):
        # Below Mach 5 the engine moves CMCs to the end of their list
        # (MaterialCandidate.deprioritised), so "lightest ... first" alone
        # would contradict the SR-71 table (C/SiC listed after the
        # titanium alloys although its panel would be lighter).
        self.assertEqual(
            ranking_rule("panel_bending", deprioritised=True),
            "lightest strength-limited panel first, except that "
            "ceramic-matrix composites go last below Mach 5",
        )

    def test_marginal_definition(self):
        self.assertEqual(
            marginal_rule(),
            "*marginal* means the limit is inside the uncertainty band or "
            "a margin is under 20 %")

    def test_marginal_definition_names_ceramic_composites_below_mach_5(self):
        # The engine turns a viable CMC into marginal below Mach 5, so for
        # the SR-71 five marginal rows pass every check; the caption must
        # say why.
        self.assertEqual(
            marginal_rule(deprioritised=True),
            "*marginal* means the limit is inside the uncertainty band or "
            "a margin is under 20 %; below Mach 5, ceramic-matrix composites "
            "are marginal at best")

    def test_sr71_shortlist_contains_deprioritised_rows(self):
        m = _run("SR-71 Blackbird").match
        self.assertTrue(any(c.deprioritised for c in m.viable + m.marginal))
