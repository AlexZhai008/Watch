"""Phase 2 Exterior CAD Package — Vacheron Constantin Traditionnelle Tourbillon Ref. 6000T/000R-B346.

Exports:
- `build_dial_parts() -> Dict[str, Solid]`
- `build_hands_parts() -> Dict[str, Dict[str, Solid]]`
- `build_case_parts() -> Dict[str, Solid]`
- `build_crystal_parts() -> Dict[str, Solid]`

Global datum: 1.0 unit = 1.0 mm, +Y = 12 o'clock, +X = 3 o'clock, +Z = dial.
"""

from cad.exterior.case_crystal import build_case_parts, build_crystal_parts
from cad.exterior.dial_hands import build_dial_parts, build_hands_parts

__all__ = [
    "build_dial_parts",
    "build_hands_parts",
    "build_case_parts",
    "build_crystal_parts",
]
