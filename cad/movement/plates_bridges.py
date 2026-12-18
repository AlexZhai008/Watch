"""Calibre 2160 Perlage Mainplate & Broad Organically Curved Côtes de Genève Bridges (Phase 3).

Approximate reconstruction from the Vacheron Constantin Ref. 6000T / Calibre 2160 caseback
(`docs/reference_photos/03_2160_caseback.png`):
- Perlage mainplate (Ø31.00 mm, Z=+2.55..+3.45 mm) with Ø12.00 mm 6 o'clock aperture +
  integral recessed outer-shelf brackets housing all 3 peripheral rotor guide rollers
  cleanly (eliminating any floating pins!).
- 4 separately machined caseback Côtes de Genève bridges (Z=-1.05..-0.52 mm,
  R < 13.80 mm) with:
  * Authentic chamfered/stepped `anglage` bevels along caseback edges
  * Conical 45-degree countersunk jewel sinks framing every crimson synthetic ruby bearing
  * Mirror-polished countersunk steel slotted bridge screws (`bridge_steel_screws`)
  * Scenic curved cutouts revealing the golden 5-spoke going train wheels & 6 o'clock tourbillon!
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from build123d.topology.shape_core import SkipClean
from build123d import Axis, Box, chamfer, Cone, Cylinder, Edge, Face, Location, Plane, Solid, Text, Vector, Wire, extrude
from cad.exterior.engraving import rear_inscription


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

    # Cut crisp Ø12.000 mm full-through tourbillon aperture at the cage axis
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

    # Two stepped mounting pads at (±6.32, -8.38, Z=+3.45..+4.046 mm) supporting Upper Tourbillon Bar Bridge
    for sx in (-6.32, 6.32):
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
    # Trace the bridges in rear-view coordinates, then convert the complete
    # set (including all bores, jewels and screw slots) to dial coordinates.
    def rear(point):
        return (-point[0], point[1])
    o3 = rear(TRAIN.o_third_xy)
    o4 = rear(TRAIN.o_fourth_xy)
    o5 = rear(TRAIN.o_fifth_xy)
    ot = ENVELOPE.tourbillon_center_xy
    ok = rear(KEYLESS.o_crown_wheel_xy)

    ow = rear(TRAIN.o_winding_xy)
    def disk(x,y,r,lo=z0,hi=z1):
        return Cylinder(r,hi-lo).move(Location((x,y,(hi+lo)/2)))

    def rim_plate(a,b,pts):
        # Keep the true circular perimeter. The return is a single continuous
        # interpolating curve through landmarks in the rectified rear photo.
        def polar(deg):
            ang = math.radians(deg)
            return Vector(13.55*math.cos(ang),13.55*math.sin(ang),z0)
        arc = Edge.make_three_point_arc(polar(a),polar((a+b)/2),polar(b))
        path = Edge.make_spline([polar(b),*[Vector(x,y,z0) for x,y in pts],polar(a)])
        blank = extrude(Face(Wire([arc,path])),dir=(0,0,1),amount=h)
        return chamfer(blank.faces().sort_by(Axis.Z)[0].edges(),length=0.102)

    # The seam runs from twelve o'clock towards the top of the carriage arch.
    # The two upper pieces end in opposed concave arcs over the winding train.
    b_barrel = rim_plate(82,203,[
        (-11.7,-5.03),(-10.1,-3.89),(-8.6,-2.25),(-6.40,-0.14),
        (-4.43,1.29),(-2.04,2.26),(0.26,2.70),(0.83,3.42),
        (0.92,5.21),(1.15,7.35),(1.02,9.20),(1.32,11.68)])
    b_wind = rim_plate(35,81,[
        (1.58,11.70),(1.28,9.28),(1.39,7.3),(1.46,5.49),(1.40,3.39),
        (1.87,2.79),(2.64,3.21),(2.82,4.85),(3.54,6.69),
        (5.51,7.81),(7.68,7.37),(8.74,6.59),(9.87,6.94)])
    # Separate fork on the right carries the bearing of the exposed gold
    # winding gear. The cut below its free end shows the smaller train.
    b_train = rim_plate(-35.0,33.6,[
        (10.51,6.79),(9.51,6.02),(8.41,5.09),(7.12,4.96),
        (5.84,5.48),(4.98,4.89),(5.26,3.69),(6.92,3.29),
        (8.63,2.26),(9.06,0.41),(8.87,-1.56),(9.61,-4.20),(10.38,-6.56)])
    # The third and fourth wheel bearings are carried by the crescent itself.
    # Its inner edge is concentric with the cage, with an open sector at six.
    b_tourb = rim_plate(204.5,225.0,[
        (-8.31,-10.29),(-6.52,-10.81),(-6.14,-9.28),(-6.09,-7.01),
        (-5.22,-4.95),(-3.36,-3.12),(-1.18,-2.24),(1.18,-2.24),
        (3.36,-3.12),(5.22,-4.95),(6.09,-7.01),(6.14,-9.28),
        (6.59,-11.15),(8.22,-10.52),(9.63,-9.20),(10.27,-8.23),
        (9.63,-6.13),(8.64,-3.36),(7.74,-1.09),(6.33,0.94),
        (4.88,2.02),(3.04,2.44),(0.43,2.46),(-2.06,2.01),
        (-4.55,0.92),(-6.51,-0.48),(-8.75,-2.47),(-10.35,-4.34),(-11.73,-5.37)])
    # Three narrow webs instead of the former solid horizontal bar.
    hub = disk(*ot,1.32)
    hub = chamfer(hub.faces().sort_by(Axis.Z)[0].edges(),length=0.112)
    for side in (-1,1):
        pts = [(0.82,-8.07),(2.55,-8.52),(4.28,-9.21),(5.67,-9.62),
               (6.55,-9.31),(6.80,-10.24),(5.81,-10.07),(4.2,-9.64),
               (2.44,-8.99),(0.84,-8.76)]
        web = _spline_blank([(side*x,y) for x,y in pts],z0+0.012,z1)
        hub += chamfer(web.faces().sort_by(Axis.Z)[0].edges(),length=0.048)
    upright_wire = Wire.make_polygon([(x,y,z0+0.012) for x,y in (
        (-0.48,-7.66),(-0.22,-6.24),(-0.22,-3.31),(-0.41,-1.72),
        (0.41,-1.72),(0.22,-3.31),(0.22,-6.24),(0.48,-7.66))])
    upright = extrude(Face(upright_wire),dir=(0,0,1),amount=h-0.012)
    b_tourb = b_tourb.fuse(hub,chamfer(upright.faces().sort_by(Axis.Z)[0].edges(),length=0.045))
    # Small exposed crescent of the ratchet at the rim, and the release lever recess.
    b_barrel -= _spline_blank([(-3.52,9.88),(-2.56,10.84),(-1.38,11.18),
                               (-1.08,10.48),(-2.19,10.00),(-3.06,9.38)],z0-0.06,z1+0.1)
    b_wind -= _spline_blank([(3.34,10.58),(3.01,9.58),(3.85,8.47),
                             (4.52,9.15),(4.21,10.44)],z0-0.06,z1+0.1)
    # Jewel wells use the same solve as the train. No decorative bearings
    # displace a working pivot.
    def well(plate,xy,r):
        return plate - disk(*xy,r,z0-0.08,z1+0.08) - _conical_jewel_sink(*xy,z0,r,0.218)
    b_barrel = well(well(b_barrel,ob,0.58),ok,0.38)
    b_train = well(b_train,ow,0.46)
    for xy,r in [(oc,0.56),(o3,0.44),(o4,0.44),(o5,0.44)]:
        b_tourb = well(b_tourb,xy,r)

    lettering = rear_inscription("VACHERON  CONSTANTIN",7.15,83,z0,0.855,depth=0.033)
    b_tourb -= lettering.mirror(Plane.YZ).move(Location((*ot,0)))
    for label,x,y,size in [("THIRTY",-2.65,8.83,0.59),("30 JEWELS",-2.65,8.04,0.57),
                           ("ADJUSTED",-8.00,5.13,0.62),("FIVE POSITIONS",-8.00,4.28,0.54)]:
        cut = extrude(Text(label,size,font="Arial"),amount=0.06)
        b_barrel -= cut.move(Location((x,y,z0-0.02)))
    stamp = extrude(Text("2160",0.62,font="Arial"),amount=0.06)
    b_train -= stamp.rotate(Axis.Z,-78).move(Location((10.72,0.65,z0-0.02)))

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
    screw_specs = [
        ("barrel", -8.91,8.91,-28,1.18), ("barrel",-11.89,-1.89,58,1.20),
        ("barrel",-11.33,0.16,36,1.02), ("barrel",-3.92,11.87,-28,1.16),
        ("barrel",-6.78,7.32,27,0.72), ("barrel",-8.46,2.05,-42,0.74),
        ("barrel",-3.96,3.32,13,0.71), ("barrel",-1.79,3.80,-19,0.65),
        ("wind",8.91,8.91,40,1.18), ("wind",2.54,11.94,-20,1.01),
        ("wind",5.83,10.42,43,1.10), ("wind",2.03,4.49,24,0.91),
        ("train",10.39,4.84,-19,1.24), ("train",12.07,-1.00,37,1.37),
        ("tourb",-8.91,-8.91,58,1.19), ("tourb",8.91,-8.91,-32,1.13),
        ("tourb",-10.38,-6.24,28,1.21), ("tourb",-4.67,-0.54,-18,1.43),
        ("tourb",7.65,-6.35,-21,1.02),
    ]
    screws: List[Solid] = []
    for target_name, sx, sy, sang, sdia in screw_specs:
        # Cut neat countersunk pocket into target bridge so screw sits flush & authentic!
        seat = z0
        pocket = Cylinder(radius=0.5 * sdia + 0.05, height=0.22).move(Location((sx, sy, seat + 0.08)))
        pocket += _conical_jewel_sink(sx, sy, seat, 0.5 * sdia + 0.05, 0.105)
        if target_name == "barrel":
            b_barrel = b_barrel - pocket
        elif target_name == "wind":
            b_wind -= pocket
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
        (*ow, 0.44, 0.15),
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

    parts = {
        "bridge_winding": b_wind,
        "bridge_barrel": b_barrel,
        "bridge_train": b_train,
        "bridge_tourbillon_lower": b_tourb,
        "ruby_movement_jewels": ruby_all,
        "bridge_gold_chatons": chaton_all,
        "bridge_steel_screws": bridge_steel_screws,
    }
    # Coplanar splits define the lands of the Geneva finish. Cutting tools
    # terminate exactly at the rear plane, so there are no ribs or grooves.
    bands = [Box(1.125,31,0.1).move(Location((i*2.25+0.23,0,z0-0.05)))
             for i in range(-6,7)]
    with SkipClean():
        for name in ("bridge_barrel","bridge_winding","bridge_train","bridge_tourbillon_lower"):
            blank = parts[name]
            split = blank.cut(*bands)
            assert split.is_valid and len(split.solids())==1, name
            # Test the symmetric difference directly. Independent volume
            # integrals on these split spline faces introduce numerical drift.
            for delta in (blank.cut(split), split.cut(blank)):
                assert not delta.solids(), name
            extents = split.bounding_box()
            assert abs(extents.min.Z - z0) < 1e-5, name
            assert abs(extents.max.Z - blank.bounding_box().max.Z) < 1e-5, name
            parts[name] = split
    return {name: shape.mirror(Plane.YZ) for name, shape in parts.items()}
