# MATVEC

**Concept-phase materials screening for high-speed flight.** You give it a
flight envelope (Mach, altitude, mass, g-load, nose radius, duration, design
lifetime). It computes the aerodynamic heating and structural load, checks
each of the 97 aerospace materials in its database against them, and
reports which are viable, which are marginal, and why the rest fail.

**[Live demo](https://matvec.streamlit.app)** · [How it works](#how-it-works)

<!-- Hero screenshot of the app goes here: docs/img/hero.png -->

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
over the design lifetime.

Above 1200 K (and always for re-entry and hypersonic aircraft, never for
turbines) MATVEC also lists heat-shield materials (ablators, tiles, RCC)
separately, and re-checks metals as the structure *under* such a shield at
an assumed 400 K.

### Models

| Stage | Model | Key assumption | Reference |
|---|---|---|---|
| Atmosphere | ISA, 7 layers, 0–86 km | Standard day | ICAO Doc 7488 (1993) |
| Wall temperature, M < 5 | $`T_w = T_\infty\left(1 + r\,\tfrac{\gamma-1}{2}M^2\right)`$, $`r = 0.85`$ | Adiabatic wall, turbulent recovery factor. Band ±15 % on $`T_w`$ | Anderson, *Hypersonic and High-Temperature Gas Dynamics*, 2nd ed. |
| Wall temperature, M ≥ 5 | $`\dot q = 1.7415\times10^{-4}\sqrt{\rho/R_n}\;V^3`$, then $`T_w = (\dot q/\varepsilon\sigma)^{1/4}`$, $`\varepsilon = 0.85`$ | Stagnation point, convective heating only, wall in radiative equilibrium. Band ±20 % on $`\dot q`$ | Sutton & Graves (1971), NASA TR R-376 |
| Required stress | $`\sigma_{req} = 1.5\left(\frac{m\,g\,n}{\pi (L/2)^2} + q_\infty\right) + 0.4\,E\,\alpha\,\Delta T`$ | Load spread over a disc whose diameter is the vehicle length $`L`$; $`\Delta T = T_w - T_\infty`$; $`E`$, $`\alpha`$ per material; 0.4 is an assumed relief factor for constrained thermal expansion | 1.5 = ultimate factor of safety, 14 CFR / CS 25.303 |
| Strength at temperature | Tabulated strength vs. temperature per material, interpolated | One curve per material, no A/B-basis distinction | MMPDS-17, *ASM Handbook*, manufacturer data sheets |
| Creep | $`\mathrm{LMP} = T\,(C + \log_{10} t)`$ → rupture stress from each material's LMP curve | Constant temperature $`T_w`$ for the whole design lifetime | Larson & Miller (1952), *Trans. ASME* 74 |
| Transient soak (flights < 300 s) | 1D heat equation through the panel, explicit or Crank–Nicolson | Insulated back face (worst case) | Patankar (1980); Crank & Nicolson (1947) |

---

## Run it

Requires Python 3.10+.

```bash
git clone https://github.com/IkerSimarro/MATVEC.git
cd MATVEC
pip install -r requirements.txt
streamlit run app.py
```

**Tests:** `python -m pytest` (about 40 s).

**Command line**, no Streamlit needed:

```bash
python -m matvec run presets/sr_71_blackbird.json --out sr71.pdf --tex-on-fail
```

The PDF report needs `pdflatex` (on Debian/Ubuntu: `sudo apt install
texlive-latex-extra texlive-fonts-recommended texlive-science`). Without it,
`--tex-on-fail` writes the LaTeX source, which compiles on Overleaf.

**Regenerate the validation results:**

```bash
python scripts/run_validation.py
python scripts/make_readme_figures.py
```

---

## Project structure

```
app.py                    Streamlit app (entry point for Streamlit Community Cloud)
core/                     Physics and screening; no Streamlit imports
  physics_engine.py       ISA atmosphere, aerodynamic heating, required stress
  matching_engine.py      Thermal / structural / creep screen, classification, ranking
  materials_db.py         97 materials: strength vs. temperature, limits, creep curves
  creep.py                Larson–Miller creep check
  transient_heat.py       1D transient conduction for short flights
  api.py                  run_session(): envelope in, all results out
  session.py              The envelope as a dataclass, with JSON round-trip
  presets.py              Bundled example envelopes
  category_inference.py   Suggests a vehicle category from the envelope
  component_zones.py      Per-zone heating and load multipliers
  pareto.py               Pareto front over weight and margins
  sensitivity.py          Re-runs the screen with each input perturbed
  surrogate.py            Nearest neighbours in material-property space
  latex_export.py         LaTeX / PDF report
matvec/                   Command-line interface (python -m matvec)
presets/                  Example envelopes as JSON
scripts/                  Validation run and README figure
tests/                    pytest suite
VALIDATION.md             Six historical vehicles: method, results, discussion
```

---

## License

Source-available under the [Business Source License 1.1](LICENSE): free for
non-commercial use (personal, academic, student projects); commercial use
needs a license. It converts to the MIT License on 2035-05-25.
