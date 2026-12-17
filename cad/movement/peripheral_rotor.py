"""Calibre 2160 22K Gold Peripheral Oscillating Weight & Captive Guide Rollers (Phase 3).

Ref. 6000T / Calibre 2160 caseback parity (`docs/reference_photos/03_2160_caseback.png`):
- Annular steel carrier ring (R = 13.80..15.26 mm, Z = +0.05..+0.35 mm)
- Heavy 155-degree 22K gold oscillating weight (R_out = 15.32 mm -> 0.28 mm radial clearance
  to Ø31.20 mm case cavity!) featuring:
  * Crisp twin chevron / guilloché fluted outer wings (40 deg on each end)
  * Smooth brushed central nameplate tablet (75 deg center arc framed by raised border lips)
    for `VACHERON CONSTANTIN` engraving
- 3 peripheral synthetic ruby guide rollers (60 / 180 / 300 deg) seated inside recessed
  mainplate outer-shelf pockets on short captive pins (ZERO dangling pins in open air!).
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from build123d import Cylinder, Location, Solid

from cad.horology.gears import _extrude_2d_pts, build_horological_pinion
from cad.params_full import FULL_AXIAL, ROTOR


def _annular_sector_solid(
    r_in: float,
    r_out: float,
    ang_start_deg: float,
    ang_end_deg: float,
    z_min: float,
    z_max: float,
    steps: int = 64,
) -> Solid:
    """Create a smooth annular arc solid between r_in and r_out."""
    pts: List[Tuple[float, float]] = []
    a0 = math.radians(ang_start_deg)
    a1 = math.radians(ang_end_deg)
    for k in range(steps + 1):
        a = a0 + (a1 - a0) * (k / steps)
        pts.append((r_out * math.cos(a), r_out * math.sin(a)))
    for k in range(steps + 1):
        a = a1 - (a1 - a0) * (k / steps)
        pts.append((r_in * math.cos(a), r_in * math.sin(a)))
    return _extrude_2d_pts(pts, z_min, z_max)


def _chevron_rib_solid(
    r_in: float,
    r_out: float,
    ang_center_deg: float,
    half_width_deg: float,
    chevron_skew_deg: float,
    z_min: float,
    z_max: float,
) -> Solid:
    """Build a single 3D V-chevron guilloché rib spanning r_in -> r_mid -> r_out."""
    r_mid = 0.5 * (r_in + r_out)
    a_c = math.radians(ang_center_deg)
    da = math.radians(half_width_deg)
    sk = math.radians(chevron_skew_deg)

    # V-shaped chevron polygon pointing along +theta at r_mid
    pts = [
        (r_in * math.cos(a_c - da), r_in * math.sin(a_c - da)),
        (r_mid * math.cos(a_c + sk - da), r_mid * math.sin(a_c + sk - da)),
        (r_out * math.cos(a_c - da), r_out * math.sin(a_c - da)),
        (r_out * math.cos(a_c + da), r_out * math.sin(a_c + da)),
        (r_mid * math.cos(a_c + sk + da), r_mid * math.sin(a_c + sk + da)),
        (r_in * math.cos(a_c + da), r_in * math.sin(a_c + da)),
    ]
    return _extrude_2d_pts(pts, z_min, z_max)


def build_peripheral_rotor_parts() -> Dict[str, Solid]:
    """Build the rotating `peripheral_rotor` assembly (coaxial at (0, 0, 0))."""
    zm0, zm1 = FULL_AXIAL.rotor_mass_z    # -0.950 .. +0.050 mm
    zr0, zr1 = FULL_AXIAL.rotor_ring_z    # +0.050 .. +0.350 mm
    r_in = ROTOR.inner_radius_mm          # 13.800 mm
    r_out = 15.320                        # 0.280 mm radial clearance to Ø31.20 mm case cavity!

    # 1. Steel annular carrier ring (full 360 deg, Z = +0.052..+0.350 mm)
    ring_outer = Cylinder(radius=r_out - 0.06, height=zr1 - zr0 - 0.002).move(
        Location((0, 0, zr0 + 0.002 + 0.5 * (zr1 - zr0 - 0.002)))
    )
    ring_inner = Cylinder(radius=r_in, height=(zr1 - zr0) + 0.2).move(
        Location((0, 0, 0.5 * (zr0 + zr1)))
    )
    carrier_ring = ring_outer - ring_inner

    # 2. Iconic 155-degree sculpted 22K Gold Oscillating Weight Crescent (Z = -0.95..+0.05 mm)
    a_mid = ROTOR.mass_center_angle_deg   # 210 deg
    half_arc = 0.5 * ROTOR.mass_arc_deg   # 77.5 deg
    a_start = a_mid - half_arc
    a_end = a_mid + half_arc

    # Base heavy gold crescent body with subtle outer & inner stepped bevels
    gold_main = _annular_sector_solid(
        r_in=r_in + 0.04,
        r_out=r_out,
        ang_start_deg=a_start,
        ang_end_deg=a_end,
        z_min=zm0 + 0.16,
        z_max=zm1,
        steps=80,
    )
    # Raised polished outer & inner border frame rails on caseback (-Z) face
    gold_rim_out = _annular_sector_solid(
        r_in=r_out - 0.24,
        r_out=r_out - 0.04,
        ang_start_deg=a_start + 1.0,
        ang_end_deg=a_end - 1.0,
        z_min=zm0,
        z_max=zm0 + 0.17,
        steps=72,
    )
    gold_rim_in = _annular_sector_solid(
        r_in=r_in + 0.08,
        r_out=r_in + 0.28,
        ang_start_deg=a_start + 1.0,
        ang_end_deg=a_end - 1.0,
        z_min=zm0,
        z_max=zm0 + 0.17,
        steps=72,
    )
    # Smooth brushed central nameplate tablet (75 deg center arc, raised flush with border rails!)
    tablet_half = 37.5
    gold_tablet = _annular_sector_solid(
        r_in=r_in + 0.26,
        r_out=r_out - 0.22,
        ang_start_deg=a_mid - tablet_half,
        ang_end_deg=a_mid + tablet_half,
        z_min=zm0 + 0.02,
        z_max=zm0 + 0.17,
        steps=48,
    )

    gold_mass = gold_main + gold_rim_out + gold_rim_in + gold_tablet

    # Twin chevron guilloché outer wings (matching 03_2160_caseback.png!)
    wing_ranges = [
        (a_start + 3.0, a_mid - tablet_half - 2.5, +2.0),   # Wing 1
        (a_mid + tablet_half + 2.5, a_end - 3.0, -2.0),     # Wing 2 (mirrored chevron)
    ]
    n_chevrons = 10
    for w_lo, w_hi, skew in wing_ranges:
        for k in range(n_chevrons):
            ang = w_lo + (w_hi - w_lo) * (k / (n_chevrons - 1))
            rib = _chevron_rib_solid(
                r_in=r_in + 0.26,
                r_out=r_out - 0.22,
                ang_center_deg=ang,
                half_width_deg=0.85,
                chevron_skew_deg=skew,
                z_min=zm0,
                z_max=zm0 + 0.17,
            )
            gold_mass = gold_mass + rib

    return {
        "rotor_gold_mass": gold_mass,
        "rotor_carrier_ring": carrier_ring,
    }


def build_rotor_support_parts() -> Dict[str, Solid]:
    """Build captive peripheral ruby guide rollers (seated cleanly in mainplate perimeter pockets)
    & automatic winding reduction pinion (ZERO dangling pins in open air!).
    """
    zr0, zr1 = FULL_AXIAL.rotor_ring_z    # +0.050 .. +0.350 mm

    rubies: List[Solid] = []
    studs: List[Solid] = []
    for ang_deg in ROTOR.guide_roller_angles_deg:
        a = math.radians(ang_deg)
        rx = ROTOR.guide_roller_orbit_radius_mm * math.cos(a)
        ry = ROTOR.guide_roller_orbit_radius_mm * math.sin(a)
        # Compact ruby guide roller riding at Z = +0.06..+0.34 mm inside mainplate U-pocket
        r_out = Cylinder(radius=ROTOR.guide_roller_radius_mm - 0.01, height=zr1 - zr0 - 0.02).move(
            Location((rx, ry, 0.5 * (zr0 + zr1)))
        )
        r_in = Cylinder(radius=0.140, height=(zr1 - zr0) + 0.1).move(
            Location((rx, ry, 0.5 * (zr0 + zr1)))
        )
        rubies.append(r_out - r_in)

        # Short captive steel axle pin seated cleanly inside the mainplate pocket collar (Z=+0.04..+0.44)
        stud = Cylinder(radius=0.125, height=0.400).move(Location((rx, ry, 0.240)))
        studs.append(stud)

    ruby_rollers = rubies[0] + rubies[1] + rubies[2]
    steel_studs = studs[0] + studs[1] + studs[2]

    # Automatic winding reduction pinion seated cleanly inside upper-left mainplate boss (125 deg)
    ang_aw = math.radians(125.0)
    aw_x, aw_y = 12.85 * math.cos(ang_aw), 12.85 * math.sin(ang_aw)
    aw_pinion = build_horological_pinion(
        z=ROTOR.auto_winding_pinion_teeth,
        module_mm=ROTOR.auto_winding_pinion_module_mm,
        z_min=zr0,
        z_max=zr1,
        backlash_mm=0.012,
    ).moved(Location((aw_x, aw_y, 0.0)))
    aw_stud = Cylinder(radius=0.14, height=0.42).move(Location((aw_x, aw_y, 0.24)))

    return {
        "ruby_rotor_rollers": ruby_rollers,
        "rotor_support_steel": steel_studs + aw_pinion + aw_stud,
    }
