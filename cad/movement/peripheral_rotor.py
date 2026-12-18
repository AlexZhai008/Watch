"""Calibre 2160 peripheral weight and guide rollers, reconstructed from the rear photo."""

from __future__ import annotations

import math
from typing import Dict, List

from build123d import Axis, Compound, Cylinder, Face, Location, Solid, Vertex, Wire, revolve

from cad.exterior.engraving import rear_inscription
from cad.horology.gears import build_horological_pinion
from cad.params_full import FULL_AXIAL, ROTOR
from cad.parts.tourbillon_mvp import _slotted_screw


def _sector(inner, outer, start, end, bottom, top):
    profile = Wire.make_polygon([(inner,0,bottom), (outer,0,bottom),
                                 (outer,0,top), (inner,0,top)], close=True)
    return revolve(Face(profile), axis=Axis.Z, revolution_arc=end-start).rotate(Axis.Z, start)


def build_peripheral_rotor_parts() -> Dict[str, Solid]:
    z, top = FULL_AXIAL.rotor_mass_z
    lo, hi = FULL_AXIAL.rotor_ring_z
    inner, outer = ROTOR.inner_radius_mm, 15.32
    carrier = _sector(inner, outer-0.06, 0, 360, lo+0.002, hi)
    mid, half = ROTOR.mass_center_angle_deg, ROTOR.mass_arc_deg/2
    a, b = mid-half, mid+half
    mass = _sector(inner+0.04, outer, a,b, z+0.13,top)
    mass += _sector(13.89,14.025,a,b,z,z+0.14)
    mass += _sector(15.135,15.27,a,b,z,z+0.14)
    for start,end in [(a,a+5), (mid-41,mid+41), (b-5,b)]:
        mass += _sector(13.99,15.17,start,end,z+0.012,z+0.14)

    # Two rows of individually cut, four-sided clous de Paris on each wing.
    motifs = []
    for r in (14.305, 14.855):
        foot = Wire.make_polygon([(r+x,y,z+0.135) for x,y in
                                  [(-0.26,-0.26),(0.26,-0.26),(0.26,0.26),(-0.26,0.26)]])
        stud = Solid.make_loft([foot, Vertex(r,0,z+0.005)], ruled=True)
        for side in (-1,1):
            for i in range(18):
                motifs.append(stud.rotate(Axis.Z, mid + side*(42.2 + i*36.55/17)))
    mass = mass.fuse(*motifs)
    mass -= rear_inscription("VACHERON   CONSTANTIN", 14.58, mid, z+0.012, 0.98, inward=True)
    screws = []
    for offset in [-82.5,-37,37,82.5]:
        angle = math.radians(mid+offset)
        x,y = 14.58*math.cos(angle), 14.58*math.sin(angle)
        mass -= Cylinder(0.425,0.25).move(Location((x,y,z+0.085)))
        screws.append(_slotted_screw(x,y,z+0.028,z+0.21,0.76,offset*1.6,rear=True))
    return {"rotor_gold_mass": mass, "rotor_carrier_ring": carrier,
            "rotor_carrier_screws": Compound(children=screws)}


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
