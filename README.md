# MATVEC

[![tests](https://github.com/IkerSimarro/MATVEC/actions/workflows/tests.yml/badge.svg)](https://github.com/IkerSimarro/MATVEC/actions/workflows/tests.yml)

**Concept-phase materials screening for high-speed flight components.**
Describe a component (where it sits on the vehicle, and the worst flight
condition it sees) and MATVEC works out its temperature and the stress it
must carry, checks each of the 97 aerospace materials in its database
against them (temperature limit, strength at temperature, creep over the
design life), ranks the ones that pass by part mass for your load case,
and says why the rest fail. The results export as a PDF report and a
verification matrix.

**[Live demo](https://matvec.streamlit.app)** · [What it is for](#what-it-is-for) ·
[How it works](#how-it-works) · [Worked example](#worked-example-one-aircraft-two-locations) ·
[Validation](#validation) · [Limitations](#limitations)

[![A Mach 3.2 leading edge screened step by step: 97 materials, 40 wrong class, 27 too hot, 15 too heavy, 8 fail creep, 6 marginal, 1 viable titanium alloy](docs/video/funnel.gif)](docs/video/matvec-promo.mp4)

*A Mach 3.2 leading edge screened from 97 materials to 1, from the
[60-second video tour](docs/video/matvec-promo.mp4). Every number in it
comes from a real run of the app (see [Promo video](#promo-video)).*

![MATVEC on the Mach 3.2 leading-edge example: example chips, the component row with location and load case, the flight-envelope bar, then wall temperature, viable count and main rejection reason](docs/img/hero.png)

The component (location and load case) and its flight condition sit in a
bar under the title, so changing one and seeing the answer move happens on
one screen. The rest (your own temperature and design stress, emissivity,
length, lifetime, panel thickness, budget, sensitivity sweep, save / load)
are in a "More inputs" window. Below the bar the app puts the answer first:
wall temperature, how many materials are viable and the main reason the
rest fail, then the ranked table with a "why" panel per material and a
margin map. Tabs below hold the equations with wall temperature plotted
against Mach, trade-offs (Pareto front, sensitivity sweep) and the export:
PDF / LaTeX report and verification matrix.

---

## What it is for

One early-design question: *for this part, at this condition, which
material families are worth a closer look, and how much margin do they
leave?* It is the step before sizing and FEM, when the choice is between
titanium, nickel or a ceramic composite, not between two tempers of one
alloy.

1. **Describe the component.** A leading edge or nose cap is a stagnation
   point: the flow stops there, so it is the hottest case. A skin panel
   sits under a turbulent boundary layer and runs cooler. If a thermal or
   load analysis already gives you an operating temperature or a design
   stress, enter it and MATVEC uses it instead of its own model.
2. **Set the flight condition and load case.** Mach, altitude, mass,
   g-load and design life. The load case (strength-limited panel, tension
   member, stiffness-limited panel) decides which part is lightest.
3. **Read the screen.** Each material is viable, marginal or not viable,
   with its margins and the check that failed. Passing materials are
   ranked by relative part mass.
4. **Export the evidence.** The PDF report shows every equation with its
   numbers. The verification matrix (CSV) has one row per material and
   requirement: method, criterion, required, actual, margin, result and
   data source, ready for a trade study or a requirements review.

The four bundled examples are components at documented flight conditions,
each with a note on what was actually flown ([presets/](presets/README.md)).

> **Scope.** MATVEC makes the short list, with reasons. It does not size
> structure, replace FEM, or predict fatigue life.

---

## How it works

```mermaid
flowchart LR
    A["Flight<br/>envelope"] --> B["ISA<br/>atmosphere"]
    B -- "M < 5" --> D["Recovery<br/>temperature"]
    B -- "M ≥ 5" --> E["Sutton–Graves<br/>heat flux"]
    D --> F["Required<br/>stress"]
    E --> F
    F --> G["Thermal, structural<br/>and creep checks*"]
    G --> H["Classify, rank<br/>by part mass, report"]
```

<sub>* plus a transient soak through the panel for flights shorter than 300 s.</sub>

Each material gets three verdicts (pass / marginal / fail) and its overall
status is the worst of them. A **thermal** pass needs the material's
temperature limit to clear the worst case of the wall-temperature band;
clearing only the nominal value is *marginal*. A **structural** pass needs
strength at temperature at least 20 % above the required stress, and a
**creep** pass needs Larson–Miller rupture stress at least 20 % above it
over the design lifetime. One rule overrides the checks: below Mach 5
(except for turbines), a ceramic-matrix composite is at best *marginal* and
listed last, because it is brittle and costly where titanium or steel will
do.

Viable and marginal materials are ranked by an Ashby mass index for the
load case: ρ/σ for a tension member, ρ/√σ for a strength-limited panel,
ρ/∛E for a stiffness-limited one, with σ the strength at the checked
temperature. The relative-mass column divides each index by that of the
first-ranked material, so 1.09 means a part about 9 % heavier for the same
load.

Above 1200 K (and always for re-entry and hypersonic aircraft, never for
turbines) MATVEC also lists heat-shield materials (ablators, tiles, RCC)
separately, and re-checks metals as the structure *under* such a shield at
an assumed 400 K.

### Models

| Stage | Model | Key assumption | Reference |
|---|---|---|---|
| Atmosphere | ISA, 7 layers, 0–86 km | Standard day | ICAO Doc 7488 (1993) |
| Wall temperature, M < 5 | $`T_w = T_\infty\left(1 + r\,\tfrac{\gamma-1}{2}M^2\right)`$, $`r = 1`$ at a stagnation point, $`r = 0.89`$ on a skin panel | Adiabatic wall. A stagnation point (nose cap, leading edge) brings the flow to rest; a skin panel uses the turbulent recovery factor $`\mathrm{Pr}^{1/3}`$. Band ±15 % on $`T_w`$ | Anderson, *Hypersonic and High-Temperature Gas Dynamics*, 2nd ed. |
| Wall temperature, M ≥ 5 | $`\dot q = 1.7415\times10^{-4}\sqrt{\rho/R_n}\;V^3`$, then $`T_w = (\dot q/\varepsilon\sigma)^{1/4}`$, $`\varepsilon = 0.85`$ | Stagnation point, convective heating only, wall in radiative equilibrium. Band ±20 % on $`\dot q`$ | Sutton & Graves (1971), NASA TR R-376 |
| Required stress | $`\sigma_{req} = 1.5\left(\frac{m\,g\,n}{\pi (L/2)^2} + q_\infty\right) + 0.4\,E\,\alpha\,\Delta T`$, or your design stress × factor of safety | Load spread over a disc whose diameter is the vehicle length $`L`$; $`\Delta T = T_w - T_\infty`$; $`E`$, $`\alpha`$ per material; 0.4 is an assumed relief factor for constrained thermal expansion | 1.5 = ultimate factor of safety, 14 CFR / CS 25.303 |
| Strength at temperature | Tabulated strength vs. temperature per material, interpolated | One curve per material, no A/B-basis distinction | MMPDS-17, *ASM Handbook*, manufacturer data sheets |
| Creep | $`\mathrm{LMP} = T\,(C + \log_{10} t)`$ → rupture stress from each material's LMP curve | Constant temperature $`T_w`$ for the whole design lifetime | Larson & Miller (1952), *Trans. ASME* 74 |
| Part mass ranking | Ashby index for the load case: $`\rho/\sigma`$, $`\rho/\sigma^{1/2}`$ or $`\rho/E^{1/3}`$ | Same geometry and load for every material; compares materials, does not size the part | Ashby, *Materials Selection in Mechanical Design*, 4th ed. (2011), ch. 5 |
| Transient soak (flights < 300 s) | 1D heat equation through the panel, explicit (forward Euler) or implicit (backward Euler) | Insulated back face (worst case) | Patankar (1980) |

---

## Worked example: one aircraft, two locations

Mach 3.2 at 25 km, 30,600 kg, 2.5 g, 3,000 h design life (the SR-71's
cruise), strength-limited panel. The two bundled examples
[mach_3_2_leading_edge.json](presets/mach_3_2_leading_edge.json) and
[mach_3_2_skin_panel.json](presets/mach_3_2_skin_panel.json) differ only in
where the part sits.

1. **Free stream.** At 25 km, $`T_\infty`$ = 221.7 K; Mach 3.2 is V = 955 m/s.
2. **Wall temperature, by location.** Below Mach 5, so the
   recovery-temperature model:
   - Leading edge, a stagnation point (r = 1): $`T_w`$ = 676 K, and
     574–777 K with the ±15 % band.
   - Skin panel, under a turbulent boundary layer (r = 0.89): 626 K, and
     532–720 K.
3. **Required stress.** The mechanical term is 0.028 MPa, so
   $`\sigma_{req}`$ is almost all thermal stress and depends on each
   material's stiffness and expansion.
4. **Screen.** MS is the margin of safety, strength at temperature ÷
   $`\sigma_{req}`$ − 1.

| Material | Limit | Leading edge (676 K, worst case 777 K) | Skin panel (626 K, worst case 720 K) |
|---|---|---|---|
| Ti-6Al-2Sn-4Zr-2Mo | 823 K | **viable**, MS 1.92, relative mass 1.00 | **viable**, MS 3.09, relative mass 1.00 |
| Ti-5Al-2.5Sn | 755 K | **marginal**: limit clears 676 K but not 777 K | **viable**, MS 2.30, relative mass 1.09 |
| Ti-6Al-4V | 625 K | **not viable**: limit below 676 K | **not viable**: limit 1 K below 626 K |
| 2024-T3 | 423 K | **not viable**: limit, strength and creep fail | **not viable**: limit, strength and creep fail |

The location changes the answer. Ti-5Al-2.5Sn is marginal on the leading
edge and viable on the skin. On the skin both titanium alloys pass, and
Ti-6Al-2Sn-4Zr-2Mo is listed first because a strength-limited panel of it
would be about 9 % lighter. Five ceramic-matrix composites are marginal at
both locations. Three of them would be lighter than either titanium alloy,
but below Mach 5 MATVEC lists them after the metals because they are
brittle and costly where titanium will do. The other 40
materials (heat-shield materials, ultra-high-temperature ceramics, polymer
composites, refractory metals, general engineering materials) are filtered
out up front for an aircraft in this regime.

The skin-panel numbers for Ti-5Al-2.5Sn are worked by hand, step by step,
in [VALIDATION.md](VALIDATION.md#2-one-materials-margins-by-hand). For
context, the SR-71 was built mostly of titanium, chiefly Ti-13V-11Cr-3Al,
which is not in the database: this example screens the flight condition,
it does not reconstruct the aircraft.

---

## Validation

[VALIDATION.md](VALIDATION.md) collects three kinds of evidence, strongest
first.

**1. The temperature model against flight data.** Concorde's cruise,
Mach 2.04 at 18 km, in the standard atmosphere:

| Location | MATVEC | Published |
|---|---|---|
| Nose (stagnation point) | 397 K | 400 K (127 °C), the limit it flew to |
| Skin panel | 377 K | 363–378 K (90–105 °C), varying along the aircraft |

That is close agreement, not a precision claim: a day 10 K warmer than
standard moves both model values by about 17 K, and the sources are
secondary. The Sutton–Graves heating used from Mach 5 has no flight
comparison here.

**2. One material by hand.** Every number the app shows for Ti-5Al-2.5Sn on
the Mach 3.2 skin panel, recomputed from the database values and the
equations. A test recomputes the same steps and fails if the engine or the
page drifts.

**3. Sanity checks against historical vehicles, not validation.** Six
vehicles screened at their peak condition, asking whether the material
actually flown stays on MATVEC's list. A real vehicle uses many materials,
chosen for cost, manufacturing and heritage as well as temperature, so
these cases only show that the screen gives explainable answers, and where
it stops being meaningful. There is no pass mark.

![MATVEC wall temperature vs. the limit of the material each vehicle flew](docs/img/validation.png)

| Vehicle | Material flown | Where MATVEC puts it |
|---|---|---|
| SR-71 skin (M3.2) | Titanium alloys | `Ti-5Al-2.5Sn` viable, #2 of 2 |
| X-15 (M6.7) | Inconel X-750 | Passes only as structure under an assumed heat shield |
| Concorde skin (M2.04) | Al 2618 (not in the database) | `2219-T87` marginal: limit inside the band, creep margin 13 % |
| Apollo CM (M22) | AVCOAT ablator | Heat-shield list, first |
| Space Shuttle (M25) | RCC + tiles | Heat-shield list, limit inside the band |
| CFM56-class turbine blade | Single-crystal nickel | `CMSX-4` fails: blade cooling is not modelled |

The X-15 and Shuttle results are weaker than they look, and the turbine
miss marks the edge of the tool: it screens airframe components, not
cooled turbine blades. The table and figure are regenerated by
`scripts/run_validation.py` and `scripts/make_readme_figures.py`.

---

## Limitations

- **Mass and g-load barely affect the result.** The load is spread over a
  disc of diameter equal to the vehicle length (840 m² for the Mach 3.2
  examples), so the mechanical stress is tiny and $`\sigma_{req}`$ is
  dominated by thermal stress. Read structural margins as thermal-stress
  margins, or enter a design stress from your own load analysis.
- **One condition, two locations, no trajectory.** Below Mach 5 MATVEC
  tells a stagnation point from a skin panel. From Mach 5 it uses the
  stagnation-point heat flux for both, which is conservative for a panel.
- **Mass ranking compares, it does not size.** The Ashby index assumes the
  same geometry and load for every material.
- **No radiative (shock-layer) heating.** It matters above roughly 10 km/s.
  The Apollo case is evaluated at 6.5 km/s, well below the ~11 km/s of a
  lunar return.
- **No active cooling, film cooling or thermal-barrier coatings.** This is
  why the turbine-blade validation case misses.
- **Heat shields are not sized.** Metal under a heat shield is checked at an
  assumed 400 K soak temperature, which almost every metal passes.
- **Fixed uncertainty bands** (±15 % / ±20 %), not a propagated uncertainty
  analysis.
- **97 materials, one property set each.** No A/B-basis distinction; check
  design allowables before relying on any margin.

---

## Run it

Tested on Python 3.11, 3.12 and 3.13.

```bash
git clone https://github.com/IkerSimarro/MATVEC.git
cd MATVEC
pip install -r requirements.txt
streamlit run app.py
```

**Tests:** `python -m pytest` (about a minute). GitHub Actions runs them on
every push. The tests that compile a PDF skip when `pdflatex` is absent, so
a second job installs the TeX packages Streamlit Cloud uses
([packages.txt](packages.txt)) and compiles the report for five envelopes,
failing on any LaTeX error or line that runs into the margin.

**Command line**, no Streamlit needed:

```bash
python -m matvec run presets/mach_3_2_leading_edge.json --out leading_edge.pdf \
    --verification-csv leading_edge_matrix.csv --tex-on-fail
```

The PDF report needs `pdflatex` (on Debian/Ubuntu: `sudo apt install
texlive-latex-extra texlive-fonts-recommended texlive-science`). Without it,
`--tex-on-fail` writes the LaTeX source, which compiles on Overleaf.

**Regenerate the validation results:**

```bash
python scripts/run_validation.py
python scripts/make_readme_figures.py
```

### Promo video

The video is drawn from HTML scenes, frame by frame, with Playwright and
encoded with ffmpeg. Its numbers come from real runs of the bundled examples
and its app shots from screenshots of the running app, so it is rebuilt
rather than edited. It needs Node, Playwright with Chromium and ffmpeg, plus `pdflatex`
and `pdftoppm` for the report pages.

```bash
python scripts/promo/video_data.py         # example runs -> numbers, report pages
streamlit run app.py --client.toolbarMode viewer   # in a second terminal
node scripts/promo/capture_app.js           # app screenshots
node scripts/promo/render.js                # docs/video: the MP4 and funnel.gif
```

---

## Project structure

```
app.py                    Streamlit entry point: page layout only (deployed on Streamlit Community Cloud)
core/                     Physics and screening; no Streamlit imports
  physics_engine.py       ISA atmosphere, aerodynamic heating, required stress
  matching_engine.py      Thermal / structural / creep screen, classification, ranking
  materials_db.py         97 materials: strength vs. temperature, limits, creep curves
  creep.py                Larson–Miller creep check
  transient_heat.py       1D transient conduction for short flights
  api.py                  run_session(): envelope in, all results out
  session.py              The envelope as a dataclass, with JSON round-trip
  presets.py              Named envelopes for the CLI and tests
  category_inference.py   Suggests a vehicle category from the envelope
  mass_index.py           Ashby mass indices: lightest part for the load case
  verification_matrix.py  One row per material and requirement, as CSV
  pareto.py               Pareto front over weight, thermal and strength shortfall, availability, cost
  sensitivity.py          Re-runs the screen with each input perturbed
  surrogate.py            Nearest neighbours in material-property space
  latex_export.py         LaTeX / PDF report
ui/                       Streamlit page sections
  envelope_bar.py         Example chips, flight-envelope bar, More inputs window
  setup_form.py           The bar's envelope inputs and vehicle-category notes
  state.py                Widget defaults, example loading, session JSON
  summary.py              Header, verdict strip, margin map
  materials_table.py      Ranked table, "why" panel, rejection counts
  charts.py               Altair charts: margin map, wall temperature vs. Mach, tornado
  physics_panel.py        Physics & equations tab
  tradeoffs.py            Trade-offs tab: Pareto front, sensitivity, nearest neighbours
  export.py               Export tab: PDF / LaTeX report, verification matrix
  styles.py               Page CSS (the theme is in .streamlit/config.toml)
matvec/                   Command-line interface (python -m matvec)
presets/                  Example components (envelope + location) as JSON
scripts/                  Validation run, README figure, hero screenshot
  promo/                  Promo video: run data, app screenshots, HTML scenes, renderer
tests/                    pytest suite (run by .github/workflows/tests.yml)
docs/img/                 README images
docs/video/               Promo video and the funnel GIF shown above
static/fonts/             Self-hosted Source Serif 4 and IBM Plex Mono (SIL OFL 1.1)
VALIDATION.md             Flight-data check, a hand calculation, historical sanity checks
```

---

## License

Source-available under the [Business Source License 1.1](LICENSE): free for
non-commercial use (personal, academic, student projects); commercial use
needs a license. It converts to the MIT License on 2035-05-25.

The fonts in [static/fonts](static/fonts) are not covered by that license:
they are under the SIL Open Font License 1.1, with the license files
alongside them.
