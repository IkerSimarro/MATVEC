"""Ashby mass indices: how heavy a part made of each material would be.

For a part whose shape is fixed and whose one free dimension (a
thickness or a cross-section) is sized to carry the load, the part's
mass is proportional to a material index (Ashby, *Materials Selection
in Mechanical Design*, 4th ed., 2011, ch. 5):

  tension member, strength-limited        m ∝ ρ / σ
  panel in bending, strength-limited      m ∝ ρ / σ^(1/2)
  panel in bending, stiffness-limited     m ∝ ρ / E^(1/3)

σ is the material's strength at the temperature it is checked at (the
same number the structural check uses); E is the room-temperature
modulus, the only one the database holds. The constants of
proportionality are the same for every material, so the ratio of two
indices is the ratio of the two parts' masses. That is all MATVEC uses
them for: to rank materials that already pass, lightest part first.

The ranking does not size the part: thermal stress, buckling and
minimum-gauge limits are not in the index. They are screened (thermal
stress) or left to detailed design (the rest).
"""

import math

# key -> (label, index as text)
LOAD_CASES = {
    "panel_bending":   ("Panel in bending, strength-limited", "ρ/σ^½"),
    "tension":         ("Tension member", "ρ/σ"),
    "panel_stiffness": ("Panel in bending, stiffness-limited", "ρ/E^⅓"),
}
DEFAULT_LOAD_CASE = "panel_bending"


def mass_index(material, strength_MPa: float, load_case: str) -> float:
    """The Ashby index for one material: lower is a lighter part.

    ``strength_MPa`` is the strength at the checked temperature; it is
    ignored for the stiffness-limited panel. A material with no strength
    left cannot carry the load at any size, so its index is infinite.
    """
    if load_case not in LOAD_CASES:
        raise ValueError(
            f"load_case must be one of {sorted(LOAD_CASES)}, got {load_case!r}")
    rho = material.density_kgm3
    if load_case == "panel_stiffness":
        return rho / material.youngs_modulus_GPa ** (1.0 / 3.0)
    if strength_MPa <= 0.0:
        return math.inf
    if load_case == "tension":
        return rho / strength_MPa
    return rho / math.sqrt(strength_MPa)
