# MATVEC

[![tests](https://github.com/IkerSimarro/MATVEC/actions/workflows/tests.yml/badge.svg)](https://github.com/IkerSimarro/MATVEC/actions/workflows/tests.yml)

**Concept-phase materials screening for high-speed flight.** You give it a
flight envelope (Mach, altitude, mass, g-load, nose radius, duration, design
lifetime). It computes the aerodynamic heating and structural load, checks
each of the 97 aerospace materials in its database against them, and
reports which are viable, which are marginal, and why the rest fail.

**[Live demo](https://matvec.streamlit.app)** · [How it works](#how-it-works) ·
[Validation](#validation) · [Worked example](#worked-example-sr-71) ·
[Limitations](#limitations)

[![The SR-71 envelope screened step by step: 97 materials, 40 wrong class, 24 too hot, 20 too heavy, 5 creep, 6 marginal, 2 viable titanium alloys](docs/video/funnel.gif)](docs/video/matvec-promo.mp4)

*The SR-71 envelope screened from 97 materials to 2, from the
[60-second video tour](docs/video/matvec-promo.mp4) (MP4, 3.7 MB). Every
number in it comes from a real run of the app (see [Promo video](#promo-video)).*

![MATVEC on the SR-71 envelope: example chips and the flight-envelope bar, then wall temperature, viable count and main rejection reason](docs/img/hero.png)

The main inputs sit in a bar under the title, so changing one and seeing
the answer move happens on one screen; the rest (emissivity, length,
lifetime, panel thickness, budget, sensitivity sweep, save / load) are in
a "More inputs" window. Below the bar the app puts the answer first: wall
temperature, how many materials are viable and the main reason the rest
fail, then the ranked table with a "why" panel per material and a margin
map (thermal vs. strength margin for every screened material). Tabs below hold the equations with wall
temperature plotted against Mach, trade-offs (Pareto
front, sensitivity sweep) and the PDF / LaTeX report.

> **Scope.** MATVEC answers one early-design question: *which material
> families are worth a closer look for this envelope?* It does not size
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
    G --> H["Classify,<br/>rank, report"]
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
| Required stress | $`\sigma_{req} = 1.5\left(\frac{m\,g\,n}{\pi (L/2)^2} + q_\infty\right) + 0.4\,E\,\alpha\,\Delta T`$ | Load spread over a disc whose diameter is the vehicle length $`L`$; $`\Delta T = T_w - T_\infty`$; $`E`$, $`\alpha`$ per material; 0.4 is an assumed relief factor for constrained thermal expansion | 1.5 = ultimate factor of safety, 14 CFR / CS 25.303 |
| Strength at temperature | Tabulated strength vs. temperature per material, interpolated | One curve per material, no A/B-basis distinction | MMPDS-17, *ASM Handbook*, manufacturer data sheets |
| Creep | $`\mathrm{LMP} = T\,(C + \log_{10} t)`$ → rupture stress from each material's LMP curve | Constant temperature $`T_w`$ for the whole design lifetime | Larson & Miller (1952), *Trans. ASME* 74 |
| Transient soak (flights < 300 s) | 1D heat equation through the panel, explicit (forward Euler) or implicit (backward Euler) | Insulated back face (worst case) | Patankar (1980) |

---

## Validation

MATVEC was run on six vehicles whose materials are well documented, each at
its peak condition. The question is whether the material actually flown
survives MATVEC's screen.

![MATVEC wall temperature vs. the limit of the material each vehicle flew](docs/img/validation.png)

| Vehicle | Material flown | MATVEC result |
|---|---|---|
| SR-71 Blackbird (M3.2) | Titanium alloys | ✓ `Ti-5Al-2.5Sn` viable, #1 of 2 |
| X-15 (M6.7) | Inconel X-750 | ✓ viable only as structure under an assumed heat shield |
| Concorde (M2.04) | Al 2618 (not in the database) | ⚠ `2219-T87` marginal: limit inside the band |
| Apollo CM (M22) | AVCOAT ablator | ✓ heat-shield list, +2090 K margin |
| Space Shuttle (M25) | RCC + tiles | ✓ heat-shield list, limit inside the band |
| CFM56-class turbine blade | Single-crystal nickel | ✗ `CMSX-4` fails: blade cooling is not modelled |

**4 of 6 strong matches, 1 marginal, 1 miss.** Two of the strong matches are
weaker than they look (X-15 and Shuttle), and the turbine miss is a real
gap, not a tuning problem. [VALIDATION.md](VALIDATION.md) has the method,
sources and a paragraph per vehicle. The table and figure are regenerated
by `scripts/run_validation.py` and `scripts/make_readme_figures.py`.

---

## Worked example: SR-71 skin panel

An SR-71 skin panel: Mach 3.2 at 25 km, 30,600 kg, 2.5 g, 3,000 h design
lifetime.

1. **Atmosphere.** At 25 km, $`T_\infty`$ = 221.7 K; Mach 3.2 is V = 955 m/s.
2. **Wall temperature.** Below Mach 5, so the recovery-temperature model with
   the skin-panel recovery factor 0.89: $`T_w`$ = 626 K nominal, 532–720 K with
   the ±15 % band. The screen uses 720 K as the worst case. (A leading edge on
   the same aircraft is a stagnation point and reaches 676 K.)
3. **Required stress.** The mechanical term is 0.028 MPa, so $`\sigma_{req}`$
   is almost all thermal stress and depends on each material's stiffness and
   expansion.
4. **Screen.**

| Material | Temperature limit | $`\sigma_{req}`$ | Strength at 626 K | Verdict | Why |
|---|---|---|---|---|---|
| Ti-5Al-2.5Sn | 755 K | 167 MPa | 552 MPa | **viable** | Limit clears the 720 K worst case; creep passes at 3,000 h |
| Ti-6Al-4V | 625 K | 159 MPa | 612 MPa | **not viable** | Limit is 1 K below the 626 K nominal temperature |
| 2024-T3 | 423 K | 274 MPa | 90 MPa | **not viable** | Limit is far below the nominal 626 K; strength and creep also fail |

Of the 97 materials, 2 are viable, 5 marginal (five ceramic-matrix
composites, which MATVEC ranks last below Mach 5) and 50 not viable. The other
40 (heat-shield materials, ultra-high-temperature ceramics, polymer
composites, refractory metals and general engineering materials) are
filtered out up front for an aircraft in this regime. The real SR-71 was
mostly the β-titanium alloy Ti-13V-11Cr-3Al, which is not in the database;
MATVEC lands in the right family.

---

## Limitations

- **Mass and g-load barely affect the result.** The load is spread over a
  disc of diameter equal to the vehicle length (840 m² for the SR-71), so
  the mechanical stress is tiny and $`\sigma_{req}`$ is dominated by thermal
  stress. Read structural margins as thermal-stress margins. A real
  structural model needs section properties MATVEC does not ask for.
- **One peak condition, no trajectory.** Above Mach 5 the heat flux is the
  stagnation-point value, the hottest spot; acreage panels run cooler.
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
encoded with ffmpeg. Its numbers come from a real SR-71 run and its app
shots from screenshots of the running app, so it is rebuilt rather than
edited. It needs Node, Playwright with Chromium and ffmpeg, plus `pdflatex`
and `pdftoppm` for the report pages.

```bash
python scripts/promo/video_data.py         # SR-71 run -> numbers, report pages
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
VALIDATION.md             Six historical vehicles: method, results, discussion
```

---

## License

Source-available under the [Business Source License 1.1](LICENSE): free for
non-commercial use (personal, academic, student projects); commercial use
needs a license. It converts to the MIT License on 2035-05-25.

The fonts in [static/fonts](static/fonts) are not covered by that license:
they are under the SIL Open Font License 1.1, with the license files
alongside them.
