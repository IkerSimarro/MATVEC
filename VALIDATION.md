# MATVEC Validation

## What this document checks, and what it does not

MATVEC screens one component at one worst-case flight condition. This
page collects the evidence that its numbers can be trusted, strongest
first:

1. **Temperature model against flight data.** The one place where a
   model output can be set beside a published measurement.
2. **One material's margins by hand.** Every number the app shows for
   one material, recomputed from the database values and the
   equations, so a reviewer can follow the pipeline with a calculator.
   `tests/test_validation.py` recomputes the same steps and fails if
   the engine or this page drifts from them.
3. **Sanity checks against historical vehicles.** Not validation. Each
   vehicle used many materials, chosen for reasons MATVEC does not
   model. These cases only check that the screening gives explainable
   answers in six well-known regimes, and show where it stops being
   meaningful.

Not checked against flight data here: the Sutton–Graves stagnation
heating used from Mach 5, the transient conduction solver, and the
material database itself (its values come from the handbooks cited in
`core/materials_db.py`). The ±15 % temperature band is a screening
allowance, not a measured uncertainty.

## 1. Temperature model against flight data

Concorde is the comparison: a published nose temperature and published
skin temperatures exist, and Mach 2 is inside the range of the
recovery-temperature model.

The model, at Mach 2.04 and 18 km in the International Standard
Atmosphere (T∞ = 216.65 K), with γ = 1.4:

- **Nose (stagnation point, r = 1):**
  T = 216.65 × (1 + 0.2 × 2.04²) = 216.65 × 1.8323 = **397.0 K** (123.8 °C)
- **Skin panel (turbulent boundary layer, r = 0.89):**
  T = 216.65 × (1 + 0.89 × 0.2 × 2.04²) = 216.65 × 1.7408 = **377.1 K** (104.0 °C)

| Location | Model | Published | Difference |
|---|---|---|---|
| Nose | 397.0 K | 400 K (127 °C), the highest nose temperature Concorde was allowed to reach | 3 K below |
| Skin | 377.1 K | 363–378 K (90–105 °C), varying with position along the aircraft | inside the range, at its top |

Sources: skin, Leeham News, *Bjorn's Corner: Supersonic transport
revival, Part 6* (2018); nose limit, PBS NOVA, and Grace's Guide for
its role in setting the top speed. All are secondary sources, and they
agree with each other.

How far this comparison goes:

- **Real days are not ISA days.** Both temperatures scale with the
  ambient temperature, so a day 10 K warmer than standard raises the
  model by 17–18 K. Agreement to a few kelvin is partly the luck of the
  standard day; the point is that the model lands in the right place,
  not that it is accurate to 3 K.
- **127 °C is a limit, not a reading.** It is the nose temperature
  Concorde was not allowed to exceed, which in practice set its top
  speed. The model at cruise sits just under it, which is what a limit
  flown close to should look like.
- **One panel temperature, many panels.** The skin cools along the
  aircraft as the boundary layer thickens. MATVEC gives one value for
  a skin panel, and it lands at the hot end of the range, which is the
  conservative side for screening.
- **No SR-71 comparison.** SR-71 skin temperatures are widely quoted,
  but they could not be traced to a primary NASA or Lockheed source
  while this page was written, so they are not used.

## 2. One material's margins by hand

The case is the bundled **Mach 3.2 skin panel**
(`presets/mach_3_2_skin_panel.json`): Mach 3.2, 25 km, 30,600 kg,
2.5 g, 32.7 m characteristic length, 3,000 h design life, aircraft
category, strength-limited panel. The material is **Ti-5Al-2.5Sn**,
one of the two alloys MATVEC passes for it.

**Free stream** (ISA, 25 km): T∞ = 221.65 K, ρ = 0.03947 kg/m³,
V = 3.2 × 298.45 = 955.06 m/s, so q = ½ρV² = 18,000 Pa.

**Wall temperature** (recovery factor 0.89):
T_w = 221.65 × (1 + 0.89 × 0.2 × 3.2²) = 221.65 × 2.8227 = **625.7 K**.
The ±15 % band runs from 531.8 K to **719.5 K**.

**Temperature limit.** The database ceiling for Ti-5Al-2.5Sn is
755 K (its service limit, which here equals its oxidation limit). The
check uses the top of the band: 755 − 719.5 = **+35.5 K**, a pass.

**Required stress.**
- Mechanical: the weight at 2.5 g over a disc of diameter 32.7 m gives
  30,600 × 9.80665 × 2.5 / (π × 16.35²) = 893 Pa. Adding q and the
  1.5 safety factor: 1.5 × (893 + 18,000) Pa = 0.0283 MPa.
- Thermal (restrained expansion, restraint factor 0.4):
  0.4 × E × α × (T_w − T∞) = 0.4 × 110,000 MPa × 9.4 × 10⁻⁶ /K ×
  404.0 K = 167.10 MPa.
- Total: σ_req = 0.03 + 167.10 = **167.1 MPa**. The mechanical term is
  tiny because the load model spreads the aircraft's weight over a
  disc the size of the aircraft; at this screening level the
  requirement is almost all thermal stress.

**Strength at temperature.** The database lists 620 MPa at 589 K and
310 MPa at 755 K. Linear interpolation at 625.7 K gives
620 − (36.66 / 166) × 310 = **551.5 MPa**. The margin of safety is
551.5 / 167.1 − 1, so **MS = 2.30**, above the 0.20 MATVEC asks for: a
pass.

**Creep.** The Larson–Miller parameter is
T(20 + log₁₀ t) = 625.7 × (20 + log₁₀ 3000) = **14,689**. The
rupture curve (Boyer, *Materials Properties Handbook: Titanium
Alloys*, 1994) starts at 16,100, where the rupture stress is 480 MPa.
This point is cooler and shorter than any point on the curve, so
MATVEC uses 480 MPa and flags the value as extrapolated; a lower
parameter means a longer rupture life, so this is the conservative
choice. Margin: 480 / 167.1 − 1 = 1.87, a pass.

**Relative mass.** For a strength-limited panel the mass index is
ρ / σ^½ (Ashby, *Materials Selection in Mechanical Design*, 2011).
Ti-5Al-2.5Sn: 4,480 / √551.5 = 190.8. The lightest passing alloy,
Ti-6Al-2Sn-4Zr-2Mo: 4,540 / √672.8 = 175.0. The ratio is **1.09**: a
Ti-5Al-2.5Sn panel carrying the same load would weigh about 9 % more,
which is why it is listed second.

These are the numbers the app, the PDF report and the verification
matrix show for this material. What the hand calculation shows is that
the pipeline applies its equations to the database values as written.
It does not show that the equations or the data are right for a real
design; section 1 is the only evidence of that kind on this page.

## 3. Sanity checks against historical vehicles (not validation)

These six cases are not a validation, and there is no pass mark. A
real vehicle uses many materials, chosen for reasons MATVEC does not
model: cost, formability, joining, inspection, heritage. Each case
here is screened at one peak condition. The question is narrower:
at that condition, does MATVEC keep the material actually flown on its
list, or reject it for a reason that can be explained? Where it
rejects it, the notes below say why.

### How the cases are run

1. **Envelope.** Each vehicle is evaluated at one peak condition (peak
   Mach and the altitude where it occurs), taken from the cited source.
   MATVEC screens the worst case, so the envelope is the hottest point,
   not a mission average.

2. **Historical material.** The primary structural or hot-face material
   actually flown. Where a vehicle used a family of related alloys, any
   member of that family in the database counts as a match. MATVEC is
   expected to land in the right family, not to pick the manufacturer's
   exact grade.

3. **Design lifetime** drives the Larson-Miller creep check: SR-71
   3,000 h, X-15 50 h, Concorde 25,000 h, Apollo CM 1 h, Shuttle
   Orbiter 25,000 h, CFM56-class blade 25,000 h. A material must pass
   creep at (T_wall, lifetime) as well as the thermal and structural
   checks. The check runs at every lifetime, but at short ones almost
   every material passes it; the PDF report only shows its creep
   section from 1,000 h.

4. **Panel thickness** feeds the 1D transient conduction solver, which
   only runs for flights shorter than 300 s. Every case here is
   evaluated at a sustained peak condition, so none of them triggers
   it; the transient check is exercised by the sounding rocket nose
   cone example instead.

5. **Where the historical material is looked for**, in this order:
   - **Viable list:** passes the thermal, structural and creep checks
     with margin. A hit is a strong match (✓).
   - **TPS list with positive thermal margin:** ablators (AVCOAT,
     PICA), reusable tiles (LI-900, AETB-8) and RCC are listed
     separately as coatings because they are not load-bearing. A hit
     with positive thermal margin is also a strong match (✓).
   - **Marginal list:** no check fails, but at least one is thin: the
     thermal ceiling clears the nominal wall temperature but not the
     worst case of the uncertainty band, or the structural or creep
     margin is below 20 %. CMCs below Mach 5 are also placed here, by
     a ranking penalty. A hit is a weak match (⚠).

   No hit in any of the three is a miss (✗); the table then names the
   historical material and the checks it failed.

6. **Substructure under an ablator.** For reentry and hypersonic
   aircraft (and any vehicle with T_wall ≥ 1200 K, except turbines),
   MATVEC assumes an ablative or TPS layer and re-checks the metals as
   the substructure beneath it, at an assumed soak temperature of
   400 K (or ambient, if higher). The soak temperature is an
   assumption, not a computed value, and almost every metal passes at
   400 K. A match that only exists in this mode is marked "as
   substructure under ablator" and should be read as weak evidence.

7. **What the rank means.** Ranks come from the order of each list:
   - viable and marginal: lightest part first for the load case (here
     the default, a strength-limited panel, ranked by the Ashby index
     ρ/σ^½ at the checked temperature; see `core/mass_index.py`);
   - TPS list: largest thermal margin first.

   A deep rank is therefore not a failure: it means a panel of the
   historical material would be heavier than the ones listed above it.

### Results
<!-- VALIDATION_TABLE_BEGIN (autogenerated by scripts/run_validation.py) -->
| Vehicle | Envelope | Expected family | MATVEC match | Rank | Status | Source |
|---|---|---|---|---|---|---|
| SR-71 Blackbird | M3.2 / 25 km / 30,600 kg | Titanium alloys | `Ti-5Al-2.5Sn` | #2 of 2 | ✓ | Goodall, *SR-71 Blackbird* (1995); SR-71A Flight Manual |
| X-15 | M6.7 / 30 km / 15,196 kg | Inconel X-750 (nickel superalloy) | `Inconel X-750` | #13 of 17 (as substructure under ablator) | ✓ | NASA SP-4221, *The X-15 Hypersonic Flight Research Program* |
| Concorde | M2.04 / 18 km / 78,000 kg | 2xxx-series Aluminum (Al 2618 not in DB) | `2219-T87` | #7 of 12 (marginal) | ⚠ | Owen, *Concorde and the Americans* (1997); Aérospatiale-BAe materials reports |
| Apollo Command Module | M22 / 70 km / 5,560 kg | Avcoat ablator (or PICA-class equivalent) | `AVCOAT` | #1 of 10 (TPS) | ✓ | NASA SP-368, *Biomedical Results of Apollo*; NASA TM-X-2069 |
| Space Shuttle Orbiter | M25 / 80 km / 78,000 kg | RCC + LI-900 (TPS) over Al 2024 substrate | `RCC` | #7 of 10 (TPS) | ✓ | NASA SP-2010-3408, *Wings in Orbit*; NASA TM-2011-216154 |
| CFM56-class HPT blade | M0.5 / 0 km / 50 kg | Single-crystal nickel (CMSX-4 or Rene N5) | `CMSX-4` fails thermal, structural, creep | — | ✗ | Cohen/Rogers/Saravanamuttoo, *Gas Turbine Theory* 6e Ch. 7; *ASM Specialty Handbook: Heat-Resistant Materials* |

**Where the historical material landed:** viable list 2, TPS list with positive thermal margin 2, marginal list 1, none of these 1 (of 6 vehicles). This is a tally, not a pass mark.


### Top-5 viable materials per vehicle (for context)

**SR-71 Blackbird** — Titanium alloys
  1. Ti-6Al-2Sn-4Zr-2Mo
  2. Ti-5Al-2.5Sn ← historical match

**X-15** — Inconel X-750 (nickel superalloy)
  1. Carbon-Carbon Composite
  2. C/SiC CMC
  3. MP35N (substructure under ablator)
  4. Elgiloy (substructure under ablator)
  5. Udimet 720 (substructure under ablator)

**Concorde** — 2xxx-series Aluminum (Al 2618 not in DB)
  1. Beta-C (Ti-3Al-8V-6Cr-4Mo-4Zr)
  2. Ti-6Al-6V-2Sn
  3. Ti-10V-2Fe-3Al
  4. Ti-6Al-2Sn-4Zr-2Mo
  5. Ti-6Al-4V
  > Note: Al 2618 (RR58) is not in materials_db.py; closest analogues are 2024-T3 and 2219-T87.

**Apollo Command Module** — Avcoat ablator (or PICA-class equivalent)
  1. Carbon-Carbon Composite
  2. C/SiC CMC
  3. MP35N (substructure under ablator)
  4. Elgiloy (substructure under ablator)
  5. Udimet 720 (substructure under ablator)

**Space Shuttle Orbiter** — RCC + LI-900 (TPS) over Al 2024 substrate
  1. MP35N (substructure under ablator)
  2. Elgiloy (substructure under ablator)
  3. Udimet 720 (substructure under ablator)
  4. Rene 41 (substructure under ablator)
  5. Inconel 718 (substructure under ablator)

**CFM56-class HPT blade** — Single-crystal nickel (CMSX-4 or Rene N5)
  1. C/SiC CMC

<!-- VALIDATION_TABLE_END -->

### Per-vehicle notes

#### SR-71 Blackbird

**Strong match, direct.** The comparison is with the skin, so the case
screens a skin panel. At Mach 3.2 / 25 km the recovery-temperature
model (recovery factor 0.89) gives a nominal wall temperature of 626 K,
with an uncertainty band of 532 to 720 K (±15 %). The aircraft category excludes
refractory metals, UHTCs and (above Mach 2) polymer composites, and
caps density at 5,000 kg/m³, which removes the nickel superalloys.

Two titanium alloys are viable: Ti-5Al-2.5Sn (thermal ceiling 755 K)
and Ti-6Al-2Sn-4Zr-2Mo (823 K). Both also pass creep at 3,000 h.
Ti-6Al-4V fails: its 625 K ceiling is 1 K below the nominal 626 K.
Aluminium alloys such as 2024-T3 (423 K ceiling) fail outright.

The real aircraft was built mostly from titanium alloys; its main
alloy, the beta alloy Ti-13V-11Cr-3Al (B-120VCA), is not in the
database. MATVEC lands on the right family, not the right grade, and
does not model formability or weldability, which drove the grade
choice.

#### X-15

**Match, but weak: it comes from the substructure re-check.** At
Mach 6.7 / 30 km with a 0.3 m nose radius, Sutton-Graves stagnation
heating gives a radiation-equilibrium wall temperature of 1645 K.
That is a stagnation-point value; the rest of the airframe ran much
cooler. Evaluated directly at 1645 K, Inconel X-750 (ceiling 1144 K)
fails.

The hypersonic-aircraft category always assumes an ablative layer, so
the metals are re-checked as substructure at the assumed 400 K soak.
Inconel X-750 passes there and appears at #13 of 17. The list is
lightest panel first, which is why Carbon-Carbon and C/SiC, the only two
materials that pass directly at 1645 K, come first.

This shows that the X-15's alloy family is admissible, not that MATVEC
predicts it: at 400 K almost any metal passes. The standard X-15 used
Inconel X-750 as an exposed hot structure, which MATVEC's
stagnation-point temperature cannot represent.

#### Concorde

**Weak match (marginal).** The case screens a skin panel. At Mach
2.04 / 18 km the nominal wall temperature is 377 K (measured Concorde
skin temperatures were 363 to 378 K), with a worst case of 434 K. The
viable list is nine titanium alloys, lightest panel first. Every aluminium
alloy is marginal on temperature, because their thermal ceilings (394
to 423 K) clear the nominal 377 K but not the 434 K worst case.

With the 25,000 h design lifetime the creep check separates the
aluminium alloys:
- **2219-T87** (#7 of 12 marginal) clears creep, but only just:
  Larson-Miller rupture stress of 118 MPa against 105 MPa required, a
  13 % margin, under the 20 % MATVEC asks for, so creep is marginal too.
- **2024-T3** fails creep (81 MPa against 109 MPa) and is not viable.

Concorde's skin was RR58 (Al 2618), an Al-Cu-Mg-Ni alloy chosen for
its creep resistance at sustained elevated temperature. It is not in
the database, and per this project's rule, materials are not added to
chase a validation result. 2219-T87 is the closest analogue present.

The tool's top recommendation for this envelope is titanium. That is
technically defensible at 377-434 K, but it ignores the cost and mass
trade that made aluminium the right answer for a 78-tonne airliner.

#### Apollo Command Module

**Strong match in the TPS list.** At Mach 22 / 70 km (6.5 km/s) with a
4.69 m blunt-body radius, the stagnation wall temperature is 1410 K.
AVCOAT ranks #1 of 10 TPS materials with a +2090 K thermal margin.
Ablators survive by charring and mass loss rather than by staying
below a service temperature, so the size of that margin reflects the
database ceiling, not a physical prediction.

The viable list starts with the materials that survive 1410 K
directly (Niobium C-103, C/SiC, Carbon-Carbon, Tungsten), followed by
nickel and cobalt alloys that only pass as substructure at 400 K.
No capsule was built from niobium; the TPS list is the
architecturally meaningful result here.

Caveat: 6.5 km/s is well below a lunar-return entry (about 11 km/s),
so this row tests the TPS routing at a lower-energy point, not the
peak Apollo heating case.

#### Space Shuttle Orbiter

**Strong match in the TPS list, at the edge.** At Mach 25 / 80 km with
a 0.3 m nose radius, the stagnation wall temperature is 1736 K. RCC,
the Orbiter's nose-cap and wing-leading-edge material, is #7 of 10 in
the TPS list. It is marginal, with a +47 K thermal margin. The six
entries above it are ablators, which have larger thermal margins but
are not what the Orbiter flew. LI-900 and AETB-8 tiles fail at
1736 K, which is consistent with their use on cooler acreage rather
than at the nose.

The viable list consists entirely of nickel and cobalt alloys checked
as substructure at 400 K. The real substructure was aluminium alloy.
Aluminium is not offered because the regime filter rates aluminium
alloys for subsonic and supersonic flight only, so it removes them
before the substructure re-check runs.

#### CFM56-class HPT blade

**Miss.** MATVEC does not reproduce the historical choice. Evaluated
directly at the 1400 K hot-section metal temperature, CMSX-4 fails all
three checks:

- **Thermal:** its database ceiling is 1255 K, below 1400 K.
- **Structural:** the required stress is 729 MPa against a derated
  strength of 198 MPa. Almost all of that requirement is the
  restrained thermal-stress term (0.4·E·α·ΔT with ΔT ≈ 1110 K), not
  centrifugal load, which MATVEC does not model.
- **Creep:** Larson-Miller rupture stress at 1400 K × 25,000 h is
  37 MPa.

The only material left in the viable list is C/SiC CMC.

Real HPT blades survive this environment through film cooling and a
thermal-barrier coating, which keep the alloy itself below its
limit, and their dominant stress is centrifugal rather than
restrained thermal expansion. MATVEC models none of these, so this
row marks the edge of what the tool can say: it is an airframe
screening tool, not a turbine-blade one.

Until December 2026 this row showed a ✓ for CMSX-4. That came from a
bug: any wall temperature above 1200 K switched on the "metal under
an ablative heat shield" second pass, including for the turbine
category, which has no heat shield. The metals were then checked at
an assumed 400 K soak, where almost anything passes (4340 steel and
Ti-3Al-2.5V were listed as viable turbine-blade materials). The
turbine category now never enters that mode.

## Reproducing this document

Run `python scripts/run_validation.py` from the project root. It
regenerates the block between the AUTOGEN markers in section 3;
everything else on this page is written by hand and kept across runs.
`python -m pytest tests/test_validation.py` re-runs the section 1 and
section 2 numbers and the section 3 cases against the engine.
