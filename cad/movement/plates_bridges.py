"""Calibre 2160 Perlage Mainplate & Broad Organically Curved Côtes de Genève Bridges (Phase 3).

Faithfully matches the official Vacheron Constantin Ref. 6000T / Calibre 2160 caseback
(`docs/reference_photos/03_2160_caseback.png`):
- Perlage mainplate (Ø31.00 mm, Z=+2.55..+3.45 mm) with Ø12.00 mm 6 o'clock aperture +
  integral recessed outer-shelf brackets housing all 3 peripheral rotor guide rollers
  cleanly (eliminating any floating pins!).
- 3 broad, sweeping, organically curved caseback Côtes de Genève bridges (Z=-1.05..-0.52 mm,
  R <= 13.45 mm) with:
  * Authentic chamfered/stepped `anglage` bevels along caseback edges
  * Conical 45-degree countersunk jewel sinks framing every crimson synthetic ruby bearing
  * Mirror-polished countersunk steel slotted bridge screws (`bridge_steel_screws`)
  * Scenic curved cutouts revealing the golden 5-spoke going train wheels & 6 o'clock tourbillon!
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from build123d import Axis, chamfer, Cone, Cylinder, Edge, Face, Location, Solid, Vector, Wire, extrude


from cad.params_full import (
    ENVELOPE,
    FULL_AXIAL,
    KEYLESS,
    MOTION,
    ROTOR,
    TRAIN,
)
from cad.parts.tourbillon_mvp import _ruby_ring_jewel, _slotted_screw


# 4 outer perimeter bridge-mounting pillar coordinates (r = 12.60 mm, clear of all wheels & rotor!)
BRIDGE_POSTS_XY: Tuple[Tuple[float, float], ...] = (
    ( 8.910,  8.910),   # 45 deg  (upper-right: barrel + train bridge)
    (-8.910,  8.910),   # 135 deg (upper-left:  barrel bridge)
    (-8.910, -8.910),   # 225 deg (lower-left:  tourbillon lower bridge)
    ( 8.910, -8.910),   # 315 deg (lower-right: train + tourbillon lower bridge)
)


def _spline_blank(ctrl_pts, z0, z1):
    """Extrude a closed, periodic spline along the CAD Z axis."""
    edge = Edge.make_spline([Vector(x, y, z0) for x, y in ctrl_pts], periodic=True)
    return extrude(Face(Wire([edge])), dir=(0, 0, 1), amount=z1-z0)


def _anglage_bridge(ctrl_pts, z0, z1):
    """Cut a 45-degree bevel into the visible (-Z) bridge perimeter."""
    body = _spline_blank(ctrl_pts, z0, z1)
    return chamfer(body.faces().sort_by(Axis.Z)[0].edges(), length=0.115)


def _conical_jewel_sink(cx: float, cy: float, z_face: float, r_bore: float, sink_depth: float = 0.22) -> Solid:
    """Create a 45-degree conical countersink cutter on the -Z caseback face of a bridge."""
    r_top = r_bore + sink_depth + 0.04
    # Cone from z_face - 0.04 (wide, facing caseback -Z) tapering inward to z_face + sink_depth (r_bore)
    return Cone(
        bottom_radius=r_top,
        top_radius=r_bore,
        height=sink_depth + 0.04,
    ).move(Location((cx, cy, z_face - 0.04 + 0.5 * (sink_depth + 0.04))))


def build_mainplate_parts() -> Dict[str, Solid]:
    """Build the Ø31.00 mm Perlage Mainplate + captive rotor-roller shelf pockets + bridge posts."""
    z0, z1 = FULL_AXIAL.mainplate_z   # +2.550 .. +3.450 mm
    h = z1 - z0
    z_mid = 0.5 * (z0 + z1)
    ot = ENVELOPE.tourbillon_center_xy

    # Base Ø31.000 mm mainplate disk
    plate = Cylinder(radius=ENVELOPE.radius_mm, height=h).move(Location((0, 0, z_mid)))

    # Cut crisp Ø12.000 mm full-through tourbillon aperture at (0, -7.800)
    plate = plate - Cylinder(radius=0.5 * ENVELOPE.tourbillon_aperture_diameter_mm, height=h + 0.4).move(
        Location((ot[0], ot[1], z_mid))
    )

    # Cut center hands bore (Ø1.60 mm clearing hour pipe Ø1.26 mm & cannon pipe Ø0.76 mm)
    plate = plate - Cylinder(radius=0.800, height=h + 0.4).move(Location((0, 0, z_mid)))

    # Cut pivot/jewel bores for barrel, 3rd, 4th, 5th, and minute wheel stud
    for jx, jy, br in (
        (*TRAIN.o_barrel_xy, 0.520),
        (*TRAIN.o_third_xy, 0.340),
        (*TRAIN.o_fourth_xy, 0.340),
        (*TRAIN.o_fifth_xy, 0.340),
        (*MOTION.o_minute_wheel_xy, 0.280),
    ):
        plate = plate - Cylinder(radius=br, height=h + 0.4).move(Location((jx, jy, z_mid)))

    # Two stepped mounting pads at (±5.75, -7.80, Z=+3.45..+4.046 mm) supporting Upper Tourbillon Bar Bridge
    for sx in (-5.750, 5.750):
        plate = plate + Cylinder(radius=0.920, height=0.596).move(Location((sx, ot[1], z1 + 0.298)))
    plate = plate - Cylinder(radius=6.000, height=2.0).move(Location((ot[0], ot[1], z1 + 0.5)))

    # 4 perimeter structural bridge pillars connecting mainplate (Z=+2.55) to caseback bridges (Z=-0.52)
    zb_top = FULL_AXIAL.bridges_z[1]  # -0.520 mm
    post_h = z0 - zb_top
    for px, py in BRIDGE_POSTS_XY:
        plate = plate + Cylinder(radius=0.620, height=post_h).move(
            Location((px, py, zb_top + 0.5 * post_h))
        )

    # Integral recessed perimeter roller brackets housing the 3 peripheral rotor guide rollers cleanly!
    # Replaces dangling open-air pins with sculpted mainplate perimeter collars + U-pockets.
    zr0, zr1 = FULL_AXIAL.rotor_ring_z  # +0.050 .. +0.350 mm
    for ang_deg in ROTOR.guide_roller_angles_deg:
        a = math.radians(ang_deg)
        # Bracket sits slightly inward of roller orbit (r=13.12 mm) so outer edge <= 13.72 < 13.80 rotor!
        bx, by = 13.05 * math.cos(a), 13.05 * math.sin(a)
        rx, ry = ROTOR.guide_roller_orbit_radius_mm * math.cos(a), ROTOR.guide_roller_orbit_radius_mm * math.sin(a)
        # Sculpted vertical bracket column from Z=+0.00 to Z=+2.55 (mainplate)
        boss = Cylinder(radius=0.660, height=z0 + 0.02).move(Location((bx, by, 0.5 * (z0 + 0.02))))
        # Lower & upper roller clevis ears cradling the ruby roller cleanly
        ear_lo = Cylinder(radius=0.340, height=0.050).move(Location((rx, ry, zr0 - 0.025)))
        ear_hi = Cylinder(radius=0.360, height=z0 - zr1).move(Location((rx, ry, zr1 + 0.5 * (z0 - zr1))))
        plate = plate + boss + ear_lo + ear_hi
        # Cut crisp roller pocket & captive pin bore so ruby roller & stud have 0.000 mm^3 overlap!
        roller_pocket = Cylinder(radius=ROTOR.guide_roller_radius_mm + 0.025, height=(zr1 - zr0) + 0.01).move(
            Location((rx, ry, 0.5 * (zr0 + zr1)))
        )
        pin_bore = Cylinder(radius=0.145, height=0.60).move(Location((rx, ry, 0.24)))
        plate = plate - roller_pocket - pin_bore

    # Neat recessed boss housing the automatic winding pinion at 125 deg (Z=+0.36..+2.55)
    ang_aw = math.radians(125.0)
    aw_x, aw_y = 12.85 * math.cos(ang_aw), 12.85 * math.sin(ang_aw)
    aw_boss = Cylinder(radius=0.620, height=z0 - zr1 - 0.01).move(Location((aw_x, aw_y, zr1 + 0.01 + 0.5 * (z0 - zr1 - 0.01))))
    aw_bore = Cylinder(radius=0.160, height=0.60).move(Location((aw_x, aw_y, 0.24)))
    plate = (plate + aw_boss) - aw_bore

    # Final trim ensuring mainplate perimeter never protrudes beyond R = 15.500 mm
    plate = plate & Cylinder(radius=ENVELOPE.radius_mm, height=6.0).move(Location((0, 0, 1.5)))

    return {"mainplate_perlage": plate}


def build_bridges_and_jewels_parts() -> Dict[str, Solid]:
    """Build authentic broad curved Cal. 2160 Côtes de Genève bridges, conical jewel sinks,
    synthetic rubies, subtle gold chatons, and mirror-polished countersunk steel bridge screws.
    """
    z0, z1 = FULL_AXIAL.bridges_z  # -1.050 .. -0.520 mm
    h = z1 - z0                    # 0.530 mm
    z_mid = 0.5 * (z0 + z1)

    ob = TRAIN.o_barrel_xy
    oc = TRAIN.o_center_xy
    o3 = TRAIN.o_third_xy
    o4 = TRAIN.o_fourth_xy
    o5 = TRAIN.o_fifth_xy
    ot = ENVELOPE.tourbillon_center_xy
    ok = KEYLESS.o_crown_wheel_xy
    p_ur, p_ul, p_ll, p_lr = BRIDGE_POSTS_XY

    clip_cyl = Cylinder(radius=13.420, height=h + 0.6).move(Location((0, 0, z_mid)))

    # ------------------------------------------------------------------
    # 1. Broad Sweeping Cal. 2160 Barrel Bridge (12 o'clock / upper-left)
    #    Matches 03_2160_caseback.png: broad organic plate with graceful S-edge
    #    framing the going train and open crescent edge beside the 22K rotor!
    # ------------------------------------------------------------------
    # Reconstructed outer sweep. The return wraps around the centre wheel
    # and follows the lower bridge without changing any bearing coordinates.
    barrel_ctrl = [
        (-13.18, 0.35), (-12.38, 4.75), (-10.15, 8.53),
        (-7.00, 11.24), (-2.40, 13.03), (3.20, 12.85),
        (8.15, 10.46), (10.86, 7.32), (11.80, 4.85),
        (10.20, 3.22), (6.70, 3.46), (3.35, 3.18),
        (0.30, 2.56), (-2.80, 1.35), (-4.00, 0.15),
        (-4.68, -1.86), (-6.10, -4.48), (-8.48, -5.80),
        (-11.32, -6.70), (-12.62, -3.92),
    ]
    b_barrel = _anglage_bridge(barrel_ctrl, z0, z1) & clip_cyl
    # Stepped recess in the outside wing and a reveal over the ratchet.
    # Leave at least 0.39 mm of metal under the decorative relief.
    relief = [(-12.4, 0.4), (-11.6, 3.6), (-9.2, 5.8), (-7.35, 4.05),
              (-6.0, 1.55), (-6.1, -1.55), (-8.5, -4.7), (-10.9, -4.85)]
    recess = _spline_blank(relief, z0 - 0.04, z0 + 0.14)
    b_barrel = b_barrel - recess
    reveal = [(-5.18, 2.18), (-4.05, 3.72), (-3.30, 5.85),
              (-2.46, 6.24), (-1.57, 4.52), (-2.08, 2.96), (-3.92, 1.98)]
    b_barrel = b_barrel - _spline_blank(reveal, z0 - 0.01, z1 + 0.1)
    # Scenic circular showcase reveal around barrel ratchet center + conical jewel sink at O_barrel & O_crown
    b_barrel = (
        b_barrel
        - Cylinder(radius=0.580, height=h + 0.4).move(Location((ob[0], ob[1], z_mid)))
        - _conical_jewel_sink(ob[0], ob[1], z0, r_bore=0.580, sink_depth=0.22)
        - Cylinder(radius=0.380, height=h + 0.4).move(Location((ok[0], ok[1], z_mid)))
        - _conical_jewel_sink(ok[0], ok[1], z0, r_bore=0.380, sink_depth=0.18)
    )

    # ------------------------------------------------------------------
    # 2. Broad Organically Curved Going-Train Bridge (center + right arc)
    #    Matches 03_2160_caseback.png: sweeping organic bridge with scenic curved
    #    wheel cutouts exposing the golden 5-spoke 3rd/4th/5th wheels cleanly!
    # ------------------------------------------------------------------
    train_ctrl = [
        ( -2.20,  0.90),
        (  1.80,  2.10),
        (  5.60,  2.80),
        (  9.40,  2.20),
        ( 12.20, -0.40),
        ( 12.20, -4.60),
        ( 10.20, -8.80),
        (  7.60, -9.80),
        (  5.75, -6.50),
        (  4.22, -3.90),
        (  1.40, -1.80),
        ( -2.20, -1.20),
    ]
    b_train = _anglage_bridge(train_ctrl, z0, z1) & clip_cyl

    # Scenic curved showcase cutouts revealing the spoked golden 3rd & 4th wheels (matching 03_2160_caseback.png!)
    # Placed strictly between the jewel hubs so all 4 jewel bosses remain broad and sturdy!
    win_1 = Cylinder(radius=1.57, height=h + 0.4).move(Location((6.82, 1.52, z_mid)))
    win_2 = _spline_blank([(6.55,-2.22), (7.86,-2.14), (9.00,-2.62),
                             (9.58,-4.05), (8.30,-5.03), (7.15,-4.55)],
                            z0 - 0.01, z1 + 0.1)
    b_train = b_train - win_1 - win_2

    # Ensure generous rounded jewel bosses + crisp 45-deg conical jewel sinks at O_center, O_third, O_fourth, O_fifth
    for jx, jy, r_bore in (
        (*oc, 0.560),
        (*o3, 0.440),
        (*o4, 0.440),
        (*o5, 0.440),
    ):
        b_train = (
            b_train
            - Cylinder(radius=r_bore, height=h + 0.4).move(Location((jx, jy, z_mid)))
            - _conical_jewel_sink(jx, jy, z0, r_bore=r_bore, sink_depth=0.20)
        )

    # ------------------------------------------------------------------
    # 3. Graceful Sweeping Curved 6 o'clock Rear Tourbillon Bridge
    #    Matches 03_2160_caseback.png: elegant organic curved bridge cradling the
    #    lower tourbillon ruby & framing the open golden balance wheel rim!
    # ------------------------------------------------------------------
    tourb_ctrl = [
        (-10.02, -8.40),
        ( -8.80, -6.92),
        ( -4.20, -6.87),
        (  0.00, -6.18),
        (  3.65, -7.20),
        (  6.00, -9.80),
        (  4.80, -11.40),
        (  0.00, -9.38),
        ( -4.40, -8.82),
        ( -8.80, -10.40),
    ]
    b_tourb = _anglage_bridge(tourb_ctrl, z0, z1) & clip_cyl

    # Stepped Fixed 4th Wheel mounting collar rising from z1 (-0.52) to -0.002 mm (R=0.84..1.18 clears Ø1.10 cage hub!)
    collar_outer = Cylinder(radius=1.180, height=abs(z1) - 0.002).move(Location((ot[0], ot[1], 0.5 * (z1 - 0.002))))
    collar_inner = Cylinder(radius=0.840, height=abs(z1) + 0.3).move(Location((ot[0], ot[1], 0.5 * z1)))
    b_tourb = b_tourb + (collar_outer - collar_inner)
    # Lower tourbillon cage ruby bearing bore + generous conical jewel sink at O_tourb
    b_tourb = (
        b_tourb
        - Cylinder(radius=0.720, height=h + 0.4).move(Location((ot[0], ot[1], z_mid)))
        - _conical_jewel_sink(ot[0], ot[1], z0, r_bore=0.720, sink_depth=0.22)
    )

    # ------------------------------------------------------------------
    # 4. Countersunk Screw Pockets & Mirror-Polished Steel Bridge Screws
    #    (Authentic Cal. 2160 polished steel screws — NOT oversized blue circles!)
    # ------------------------------------------------------------------
    # Seats inside the recessed wing start 0.14 mm below the main land.
    screw_specs = [
        # (bridge_ref, x, y, slot_angle_deg, head_diam)
        ("barrel", p_ul[0], p_ul[1], -28.0, 1.05),
        ("barrel", p_ur[0], p_ur[1],  22.0, 1.05),
        ("barrel", -6.20,   4.80,     40.0, 0.92),
        ("barrel", -11.24,   5.25,    -24.0, 1.02),
        ("barrel", -10.80,  -2.25,     38.0, 1.00),
        ("barrel",  -7.44,   1.36,    -54.0, 0.94),
        ("barrel",   3.10,  11.79,     30.0, 0.91),
        ("train",   10.53,  -5.33,     48.0, 1.00),
        ("train",  p_lr[0], p_lr[1], -32.0, 1.05),
        ("train",   2.10,   1.05,     15.0, 0.88),
        ("train",   9.60,  -0.85,    -18.0, 0.92),
        ("tourb",  p_ll[0], p_ll[1],  36.0, 1.05),
        ("tourb",   5.10,  -9.75,    -20.0, 0.92),
    ]
    screws: List[Solid] = []
    for target_name, sx, sy, sang, sdia in screw_specs:
        # Cut neat countersunk pocket into target bridge so screw sits flush & authentic!
        seat = z0 + (0.14 if sx in (-10.80, -7.44) else 0.0)
        pocket = Cylinder(radius=0.5 * sdia + 0.05, height=0.22).move(Location((sx, sy, seat + 0.08)))
        pocket += _conical_jewel_sink(sx, sy, seat, 0.5 * sdia + 0.05, 0.105)
        if target_name == "barrel":
            b_barrel = b_barrel - pocket
        elif target_name == "train":
            b_train = b_train - pocket
        else:
            b_tourb = b_tourb - pocket
        # Keep each slotted head 0.02 mm below its local land.
        head = _slotted_screw(sx, sy, seat + 0.02, seat + 0.19, sdia, sang, rear=True)
        screws.append(head)

    bridge_steel_screws = screws[0]
    for sc in screws[1:]:
        bridge_steel_screws = bridge_steel_screws + sc

    # ------------------------------------------------------------------
    # 5. Deep-Seated Synthetic Ruby Movement Jewels & Subtle Gold Chaton Rings
    # ------------------------------------------------------------------
    rubies: List[Solid] = []
    chatons: List[Solid] = []

    bridge_jewel_specs = [
        (*ob, 0.56, 0.33),     # barrel arbor (r_piv=0.30)
        (*oc, 0.54, 0.25),     # center arbor (r_piv=0.22)
        (*o3, 0.42, 0.14),     # 3rd arbor (r_piv=0.11)
        (*o4, 0.42, 0.14),     # 4th arbor (r_piv=0.11)
        (*o5, 0.42, 0.14),     # 5th arbor (r_piv=0.11)
        (*ot, 0.70, 0.57),     # tourbillon lower cage hub (R=0.55)
    ]
    for jx, jy, r_out, r_in in bridge_jewel_specs:
        # Recessed ruby sitting smoothly inside the conical jewel sink
        rubies.append(_ruby_ring_jewel(jx, jy, z0 + 0.12, z1 - 0.04, r_outer=r_out - 0.06, r_inner=r_in))
        chatons.append(_ruby_ring_jewel(jx, jy, z0 + 0.10, z0 + 0.22, r_outer=r_out - 0.01, r_inner=r_out - 0.055))

    # Mainplate upper ruby jewels (dial side Z=+2.60..+3.35)
    zm0, zm1 = FULL_AXIAL.mainplate_z
    for jx, jy, r_out, r_in in (
        (*o3, 0.33, 0.14),
        (*o4, 0.33, 0.14),
        (*o5, 0.33, 0.14),
    ):
        rubies.append(_ruby_ring_jewel(jx, jy, zm0 + 0.05, zm1 - 0.05, r_outer=r_out, r_inner=r_in))

    ruby_all = rubies[0]
    for rj in rubies[1:]:
        ruby_all = ruby_all + rj

    chaton_all = chatons[0]
    for ch in chatons[1:]:
        chaton_all = chaton_all + ch

    return {
        "bridge_barrel": b_barrel,
        "bridge_train": b_train,
        "bridge_tourbillon_lower": b_tourb,
        "ruby_movement_jewels": ruby_all,
        "bridge_gold_chatons": chaton_all,
        "bridge_steel_screws": bridge_steel_screws,
    }
