"""Phase 2 18K 5N Pink Gold Stepped Case & Sapphire Crystals CAD Builder (Ref. 6000T/000R-B346).

Global Datum (`1.0 unit = 1.0 mm`, `+Y = 12 o'clock`, `+X = 3 o'clock`, `+Z = dial`):
- Outer Case Envelope: Ø41.000 mm × 10.400 mm total thickness (Z = -2.850 .. +7.550 mm)
- Inner Movement Cavity: Ø31.200 mm (clears Ø31.000 mm Calibre 2160 by 0.100 mm radially)
- Dial Shelf: Z = +4.715 mm, Ø35.220 mm bore (clears Ø35.200 mm dial at Z = +4.720 mm)
- Winding Stem / Crown Tube Axis: 3 o'clock, Y = 0.000 mm, Z = +1.850 mm (Ø2.200 mm bore)
- Front Domed Sapphire Crystal: Ø35.600 mm, seated at Z = +6.250 mm, inner apex +6.650 mm, outer apex +7.550 mm
- Rear Flat Exhibition Sapphire Crystal: Ø33.000 mm, Z = -2.650 .. -1.850 mm (clears movement Z_min = -1.100 by 0.750 mm)
"""

from __future__ import annotations

import math
from typing import Dict, List, Sequence, Tuple

from build123d import (
    Axis,
    chamfer,
    Compound,
    Cylinder,
    Edge,
    Face,
    Location,
    Plane,
    Solid,
    Vector,
    Wire,
    extrude,
    fillet,
    revolve,
)


# ---------------------------------------------------------------------------
# Shared Ref. 6000T Case & Crystal Constants (mm)
# ---------------------------------------------------------------------------
CASE_OUTER_RADIUS_MM: float = 20.500             # Ø41.000 mm exact
CASE_MIDBAND_RADIUS_MM: float = 20.100           # Ø40.200 mm midcase flank
CASE_CASEBACK_RADIUS_MM: float = 20.300          # Ø40.600 mm fluted coin-edge caseback
MOVEMENT_CAVITY_RADIUS_MM: float = 15.600        # Ø31.200 mm (0.100 mm clear to Ø31.00 mm movement)
DIAL_CAVITY_RADIUS_MM: float = 17.610            # Ø35.220 mm (0.010 mm clear to Ø35.20 mm dial)
DIAL_SHELF_Z_MM: float = 4.715                   # 0.005 mm below dial Z_min = +4.720 mm

CROWN_CENTER_X_MM: float = 21.400
CROWN_CENTER_Z_MM: float = 1.850
CROWN_RADIUS_MM: float = 2.900                   # Ø5.800 mm
CROWN_LENGTH_MM: float = 3.000                   # X = +19.900 .. +22.900 mm
CROWN_TUBE_BORE_RADIUS_MM: float = 1.100         # Ø2.200 mm stem bore

LUG_INNER_HALF_WIDTH_MM: float = 10.500          # 21.000 mm strap / lug width exact
LUG_HALF_SPAN_Y_MM: float = 24.200               # 48.400 mm lug-to-lug

CRYSTAL_FRONT_RADIUS_MM: float = 17.800          # Ø35.600 mm
CRYSTAL_BACK_RADIUS_MM: float = 16.500           # Ø33.000 mm


# ---------------------------------------------------------------------------
# Low-Level Exact B-Rep Geometry Helpers
# ---------------------------------------------------------------------------
def _rot2d(x: float, y: float, angle_rad: float) -> Tuple[float, float]:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return (x * c - y * s, x * s + y * c)


def _revolve_rz(rz_pts: Sequence[Tuple[float, float]]) -> Solid:
    """Revolve a closed (R, Z) profile in the XZ plane 360 deg around Axis.Z."""
    vecs = [Vector(r, 0.0, z) for r, z in rz_pts]
    edges = [Edge.make_line(vecs[i], vecs[(i + 1) % len(vecs)]) for i in range(len(vecs))]
    return revolve(Face(Wire(edges)), axis=Axis.Z, revolution_arc=360.0)


def _extrude_2d_poly(pts: Sequence[Tuple[float, float]], z_min: float, z_max: float) -> Solid:
    vecs = [Vector(x, y, z_min) for x, y in pts]
    edges = [Edge.make_line(vecs[i], vecs[(i + 1) % len(vecs)]) for i in range(len(vecs))]
    return extrude(Face(Wire(edges)), amount=z_max - z_min)


def _fluted_cylinder_z(
    n_flutes: int,
    r_valley: float,
    r_peak: float,
    z_min: float,
    z_max: float,
    samples_per_flute: int = 6,
) -> Solid:
    """Build a crisp coin-edge / fluted cylinder via a single 2D scalloped polygon extrusion."""
    n_pts = n_flutes * samples_per_flute
    pts: List[Tuple[float, float]] = []
    for i in range(n_pts):
        theta = (2.0 * math.pi * i) / n_pts
        # Sharp ridge / smooth trough cosine profile
        wave = 0.5 * (1.0 + math.cos(n_flutes * theta))
        r = r_valley + (r_peak - r_valley) * (wave ** 0.85)
        pts.append((r * math.cos(theta), r * math.sin(theta)))
    return _extrude_2d_poly(pts, z_min, z_max)


def _build_single_lug_pos_xy() -> Solid:
    """Build one authentic Traditionnelle curved stepped lug in the (+X, +Y) quadrant.

    Features:
    - Exact 21.000 mm strap width (inner face strictly at X = +10.500 mm)
    - ~48.400 mm lug-to-lug (Y extends to +24.200 mm)
    - Graceful downward wrist curve (Z = +4.22..-0.86 mm at root -> +0.62..-2.22 mm at tip,
      staying strictly above caseback bottom Z = -2.850 mm so total watch height = 10.400 mm)
    - Subtle Traditionnelle outer taper & upper stepped bevel + spring-bar blind hole.
    """
    # 1. Side-view curved lug profile in the YZ plane, extruded along X (X = 10.50 .. 14.00)
    side_yz: List[Tuple[float, float]] = [
        (16.20,  4.24),
        (18.00,  4.10),
        (19.80,  3.70),
        (21.40,  3.04),
        (22.75,  2.18),
        (23.70,  1.32),
        (24.16,  0.66),
        (24.20,  0.22),
        (24.08, -0.58),
        (23.78, -1.55),
        (23.22, -2.14),
        (22.45, -2.24),
        (21.40, -1.96),
        (19.90, -1.36),
        (18.10, -0.96),
        (16.20, -0.84),
    ]
    side_vecs = [Vector(LUG_INNER_HALF_WIDTH_MM, y, z) for y, z in side_yz]
    side_edges = [
        Edge.make_spline(side_vecs[:8], tangents=[(0,1,0),(0,0,-1)]),
        Edge.make_spline(side_vecs[7:], tangents=[(0,0,-1),(0,-1,0)]),
        Edge.make_line(side_vecs[-1], side_vecs[0]),
    ]
    side_face = Face(Wire(side_edges))
    # Ensure extrusion goes toward +X
    side_solid = extrude(side_face, dir=Vector(1.0, 0.0, 0.0), amount=3.60)

    # 2. Plan-view tapered lug profile in XY, extruded cleanly across full Z height
    plan_xy: List[Tuple[float, float]] = [
        (10.500, 16.000),
        (13.550, 16.000),
        (13.280, 18.800),
        (12.920, 21.600),
        (12.640, 23.650),
        (12.420, 24.180),
        (12.050, 24.300),
        (10.780, 24.300),
        (10.500, 24.080),
    ]
    plan_solid = _extrude_2d_poly(plan_xy, z_min=-3.000, z_max=5.000)

    # Round the long inner silhouette but keep the spring-bar bearing face planar.
    lug = side_solid & plan_solid
    inner = [e for e in lug.edges() if abs(e.center().X-LUG_INNER_HALF_WIDTH_MM)<1e-6
             and e.length > 5.0 and e.center().Z > 2.0]
    lug = fillet(inner, radius=0.095)

    # 3. Crisp Traditionnelle upper-outer stepped chamfer bevel along outer lug flank
    # Cut a sleek diagonal bevel box tilted along the outer top edge
    bevel_yz: List[Tuple[float, float]] = [
        (16.00, 3.65),
        (18.20, 3.50),
        (20.00, 3.12),
        (21.55, 2.48),
        (22.90, 1.65),
        (24.35, 0.25),
        (24.35, 5.00),
        (16.00, 5.00),
    ]
    b_vecs = [Vector(12.38, y, z) for y, z in bevel_yz]
    b_edges = [Edge.make_line(b_vecs[i], b_vecs[(i + 1) % len(b_vecs)]) for i in range(len(b_vecs))]
    bevel_cut = extrude(Face(Wire(b_edges)), dir=Vector(1.0, 0.0, 0.0), amount=2.00)
    # Tilt bevel prism slightly by rotating around Y? Even simpler: keep clean stepped Traditionnelle ledge!
    lug = lug - bevel_cut

    # 4. Precision spring-bar blind bore on the inner lug face (X = 10.500 mm, depth 1.15 mm)
    sb_hole = (
        Cylinder(radius=0.450, height=1.250)
        .rotate(Axis.Y, 90.0)
        .move(Location((LUG_INNER_HALF_WIDTH_MM + 0.550, 22.150, -0.620)))
    )
    return lug - sb_hole


def _build_crown_maltese_relief(x_base: float, x_top: float, z_center: float, scale_r: float = 1.550) -> Solid:
    """Build raised Vacheron Constantin Maltese Cross emblem on the +X face of the crown."""
    arm_local = [
        (0.14 * scale_r, -0.14 * scale_r),
        (0.46 * scale_r, -0.19 * scale_r),
        (0.84 * scale_r, -0.44 * scale_r),
        (1.00 * scale_r, -0.48 * scale_r),
        (0.96 * scale_r, -0.34 * scale_r),
        (0.74 * scale_r,  0.00),
        (0.96 * scale_r,  0.34 * scale_r),
        (1.00 * scale_r,  0.48 * scale_r),
        (0.84 * scale_r,  0.44 * scale_r),
        (0.46 * scale_r,  0.19 * scale_r),
        (0.14 * scale_r,  0.14 * scale_r),
    ]
    h = x_top - x_base
    hub = (
        Cylinder(radius=0.27 * scale_r, height=h)
        .rotate(Axis.Y, 90.0)
        .move(Location((x_base + 0.5 * h, 0.0, z_center)))
    )
    relief: Solid = hub
    for k in range(4):
        ang = math.radians(k * 90.0)
        pts_yz = [_rot2d(u, v, ang) for u, v in arm_local]
        vecs = [Vector(x_base, py, z_center + pz) for py, pz in pts_yz]
        edges = [Edge.make_line(vecs[i], vecs[(i + 1) % len(vecs)]) for i in range(len(vecs))]
        arm_solid = extrude(Face(Wire(edges)), dir=Vector(1.0, 0.0, 0.0), amount=h)
        relief = relief + arm_solid
    return relief


# ---------------------------------------------------------------------------
# Public Phase 2 Builders
# ---------------------------------------------------------------------------
def build_case_parts() -> Dict[str, Solid]:
    """Build the 18K 5N Pink Gold Stepped Case of Ref. 6000T/000R-B346 (Ø41.00 × 10.40 mm).

    Returns:
        Dict[str, Solid]:
            - "case_midcase": Stepped midcase (Ø40.20 mm flank, Ø41.00 mm upper flange,
              Ø31.20 mm movement cavity, Z = +4.715 mm dial shelf, Ø2.20 mm crown tube bore
              at 3 o'clock) fused with 4 curved stepped Traditionnelle lugs (21 mm strap width,
              48.4 mm lug-to-lug).
            - "case_bezel": Slim polished Traditionnelle stepped bezel (Ø41.00 mm outer,
              Ø35.00 mm dial viewing opening, Z = +5.150 .. +7.050 mm, crystal seat step).
            - "case_caseback": Authentic fluted coin-edge exhibition caseback ring (Ø40.60 mm
              outer with 176 perimeter coin flutes, Ø32.40 mm exhibition sapphire aperture,
              7 recessed spanner tool notches, Z = -2.850 .. -0.950 mm).
            - "case_crown": Fluted 18K 5N pink gold winding crown at (+21.40, 0.00, +1.85 mm)
              (Ø5.80 × 3.00 mm, 24 crisp flutes + raised Maltese Cross relief on +X face).
    """
    # -----------------------------------------------------------------------
    # 1. Stepped Midcase + 4 Curved Stepped Traditionnelle Lugs (smooth filleted RZ profile!)
    # -----------------------------------------------------------------------
    midcase_rz: List[Tuple[float, float]] = [
        (MOVEMENT_CAVITY_RADIUS_MM, -0.945),
        (CASE_CASEBACK_RADIUS_MM,   -0.945),
        (CASE_CASEBACK_RADIUS_MM,   -0.140),
        (20.260,                    -0.020),
        (20.160,                     0.070),
        (CASE_MIDBAND_RADIUS_MM,     0.180),
        (CASE_MIDBAND_RADIUS_MM,     4.240),
        (20.170,                     4.350),
        (20.340,                     4.440),
        (CASE_OUTER_RADIUS_MM,       4.540),
        (CASE_OUTER_RADIUS_MM,       5.090),
        (20.440,                     5.145),
        (DIAL_CAVITY_RADIUS_MM,      5.145),
        (DIAL_CAVITY_RADIUS_MM,      DIAL_SHELF_Z_MM),
        (MOVEMENT_CAVITY_RADIUS_MM,  DIAL_SHELF_Z_MM),
    ]
    midcase_ring = _revolve_rz(midcase_rz)
    def round_shoulders(part, levels, radius):
        edges = [e for e in part.edges() if e.length > 100
                 and any(abs(e.center().Z-z) < 1e-6 for z in levels)]
        return fillet(edges, radius=radius)

    midcase_ring = round_shoulders(midcase_ring, [-0.14, 0.18, 4.24, 4.54], 0.13)

    # Build 1 lug in (+X, +Y) and mirror cleanly to all 4 quadrants
    lug_pp = _build_single_lug_pos_xy()
    lug_np = lug_pp.mirror(Plane.YZ)
    lug_pn = lug_pp.mirror(Plane.XZ)
    lug_nn = lug_np.mirror(Plane.XZ)

    case_midcase = midcase_ring + lug_pp + lug_np + lug_pn + lug_nn

    # Trim inner movement cavity, dial cavity, and crown seating pocket cleanly
    mov_cut = Cylinder(radius=MOVEMENT_CAVITY_RADIUS_MM, height=6.000).move(Location((0.0, 0.0, 1.715)))
    dial_cut = Cylinder(radius=DIAL_CAVITY_RADIUS_MM, height=1.200).move(Location((0.0, 0.0, DIAL_SHELF_Z_MM + 0.600)))
    # Shallow crown neck recess at 3 o'clock (R = 2.15 mm, X >= 19.85 mm) strictly inside mid-band
    crown_pocket = (
        Cylinder(radius=2.150, height=2.500)
        .rotate(Axis.Y, 90.0)
        .move(Location((19.850 + 1.250, 0.0, CROWN_CENTER_Z_MM)))
    )
    # Ø2.200 mm through-bore for the winding stem & crown tube at (+19.0, 0, +1.85)
    stem_bore = (
        Cylinder(radius=CROWN_TUBE_BORE_RADIUS_MM, height=7.000)
        .rotate(Axis.Y, 90.0)
        .move(Location((18.500, 0.0, CROWN_CENTER_Z_MM)))
    )
    case_midcase = case_midcase - mov_cut - dial_cut - crown_pocket - stem_bore

    # -----------------------------------------------------------------------
    # 2. Slim Polished Traditionnelle Stepped Bezel (smooth domed arc matching 04_6000t_case_profile.png!)
    # -----------------------------------------------------------------------
    bezel_rz: List[Tuple[float, float]] = [
        (17.500, 5.150),
        (20.440, 5.150),
        (20.500, 5.230),
        (20.500, 5.840),
        (20.420, 6.060),
        (20.240, 6.250),
        (20.020, 6.320),
        (19.860, 6.380),
        (19.560, 6.660),
        (19.180, 6.920),
        (18.740, 7.050),
        (17.810, 7.050),
        (17.810, 6.245),
        (17.500, 6.245),
    ]
    case_bezel = round_shoulders(_revolve_rz(bezel_rz), [5.84, 6.06, 6.25, 6.38, 6.66, 6.92], 0.22)

    # -----------------------------------------------------------------------
    # 3. Authentic Deep Fluted Coin-Edge Exhibition Caseback Ring (Ø40.60 outer, Ø32.40 aperture)
    # -----------------------------------------------------------------------
    caseback_rz: List[Tuple[float, float]] = [
        (16.200, -1.845),
        (16.200, -0.950),
        (20.300, -0.950),
        (20.300, -2.060),
        (20.140, -2.320),
        (19.840, -2.620),
        (19.420, -2.850),
        (16.710, -2.850),
        (16.510, -2.650),
        (16.510, -1.845),
    ]
    cb_base = _revolve_rz(caseback_rz)

    # Thin reeded band with polished lands on both sides, as in the profile.
    fluted_keep = _fluted_cylinder_z(176, 20.115, CASE_CASEBACK_RADIUS_MM,
                                     -1.805, -1.145, samples_per_flute=4)
    envelope = Cylinder(20.8, 0.66).move(Location((0, 0, -1.475)))
    case_caseback = cb_base - (envelope - fluted_keep)

    # Seven widening key slots, registered to the crown and strap axes.
    notch = _extrude_2d_poly([(17.14,-0.86), (19.66,-1.22), (19.66,1.22),
                              (17.14,0.86)], -2.94, -2.46)
    notch = fillet(notch.edges().filter_by(Axis.Z), radius=0.145)
    notch = chamfer(notch.faces().sort_by(Axis.Z)[-1].edges(), length=0.055)
    pitch = 360 / 7
    case_caseback -= Compound(children=[notch.rotate(Axis.Z, 45 + pitch*k) for k in range(7)])

    from cad.exterior.engraving import rear_inscription
    # The number on this illustrative model belongs to the photographed example.
    legends = ["VACHERON", "CONSTANTIN", "Au750", "1387360", "SWISS MADE", "6000T"]
    cuts = [rear_inscription(t, 18.14, 45 + (k+0.5)*pitch, -2.85,
                             1.20 if k != 2 else 1.06, inward=k in (2,3,4))
            for k,t in enumerate(legends)]
    star = _build_crown_maltese_relief(0, 0.075, 0, 0.53).rotate(Axis.Y,-90)
    cuts.append(star.move(Location((18.14, 0, -2.87))).rotate(Axis.Z,45-pitch/2))
    case_caseback -= Compound(children=cuts)

    # -----------------------------------------------------------------------
    # 4. Fluted 18K 5N Pink Gold Winding Crown (+21.40, 0.00, +1.85 mm, Ø5.80 × 3.00 mm)
    # -----------------------------------------------------------------------
    # Revolved crown blank around +Z (mapped to +X after +90 deg Y rotation):
    #   local z = 0.000 -> world X = +19.900 mm (inner neck inside midcase pocket)
    #   local z = 3.000 -> world X = +22.900 mm (outer Maltese Cross relief apex)
    crown_rz: List[Tuple[float, float]] = [
        (0.000, 0.650),      # inner stem recess ceiling (leaves Ø2.30 mm bore from 0.00..0.65)
        (1.150, 0.650),
        (1.150, 0.000),
        (1.980, 0.000),      # inner neck clears R = 2.15 mm midcase pocket
        (1.980, 0.450),      # X = +20.350 mm
        (2.900, 0.720),      # X = +20.620 mm (strictly clears Ø41.00 flange & Ø40.60 caseback!)
        (2.900, 2.660),      # fluted barrel (X = +20.620 .. +22.560 mm)
        (2.680, 2.760),      # crisp outer cap chamfer
        (0.000, 2.760),      # flat polished outer cap face at X = +22.660 mm
    ]
    crown_blank = _revolve_rz(crown_rz)

    # 24 crisp perimeter crown flutes along the barrel (local z = 0.68 .. 2.78 mm)
    crown_flutes_keep = _fluted_cylinder_z(
        n_flutes=24,
        r_valley=2.660,
        r_peak=CROWN_RADIUS_MM,
        z_min=0.680,
        z_max=2.780,
        samples_per_flute=6,
    )
    crown_flute_env = Cylinder(radius=3.200, height=2.100).move(Location((0.0, 0.0, 1.730)))
    crown_fluted_z = crown_blank - (crown_flute_env - crown_flutes_keep)

    # Orient along +X and place at X_min = +19.900 mm (center X = +21.400 mm), Z = +1.850 mm
    crown_body = crown_fluted_z.rotate(Axis.Y, 90.0).move(
        Location((CROWN_CENTER_X_MM - 0.5 * CROWN_LENGTH_MM, 0.0, CROWN_CENTER_Z_MM))
    )

    # Raised Vacheron Constantin Maltese Cross relief on +X outer face (X = +22.655 .. +22.900 mm)
    crown_relief = _build_crown_maltese_relief(
        x_base=CROWN_CENTER_X_MM + 0.5 * CROWN_LENGTH_MM - 0.245,
        x_top=CROWN_CENTER_X_MM + 0.5 * CROWN_LENGTH_MM,
        z_center=CROWN_CENTER_Z_MM,
        scale_r=1.550,
    )
    case_crown = crown_body + crown_relief

    return {
        "case_midcase": case_midcase,
        "case_bezel": case_bezel,
        "case_caseback": case_caseback,
        "case_crown": case_crown,
    }


def build_crystal_parts() -> Dict[str, Solid]:
    """Build Front Domed & Rear Exhibition AR-Coated Sapphire Crystals.

    Returns:
        Dict[str, Solid]:
            - "crystal_front": Ø35.600 mm slightly domed sapphire crystal seated in bezel
              at Z = +6.250 mm, inner dome apex Z = +6.650 mm (clears minute hand Z_max = +6.280
              by 0.370 mm), outer dome apex Z = +7.550 mm (exact 10.400 mm watch height!).
            - "crystal_back": Ø33.000 mm flat exhibition sapphire crystal at Z = -2.650 .. -1.850 mm
              (clears lowest movement bridge Z_min = -1.100 mm by 0.750 mm).
    """
    # 1. Front Slightly Domed Sapphire Crystal (exact spherical arcs revolved around +Z)
    r_f = CRYSTAL_FRONT_RADIUS_MM  # 17.800 mm
    z_seat = 6.250
    z_edge_top = 7.050
    z_in_apex = 6.650
    z_out_apex = 7.550

    # Spherical arc midpoints at r = r_f * 0.5 for exact three-point circular arcs
    # For a circular arc of chord half-width R and sagitta s, height at r = R/2 is:
    #   z(r) = z_edge + s - (R_c - sqrt(R_c^2 - r^2)), where R_c = (R^2 + s^2) / (2*s)
    def _arc_z(r: float, r_max: float, z_edge: float, sag: float) -> float:
        rc = (r_max * r_max + sag * sag) / (2.0 * sag)
        return z_edge + sag - (rc - math.sqrt(max(0.0, rc * rc - r * r)))

    r_mid = 0.5 * r_f
    p_in_apex = Vector(0.0, 0.0, z_in_apex)
    p_in_mid = Vector(r_mid, 0.0, _arc_z(r_mid, r_f, z_seat, z_in_apex - z_seat))
    p_in_edge = Vector(r_f, 0.0, z_seat)

    p_out_edge = Vector(r_f, 0.0, z_edge_top)
    p_out_mid = Vector(r_mid, 0.0, _arc_z(r_mid, r_f, z_edge_top, z_out_apex - z_edge_top))
    p_out_apex = Vector(0.0, 0.0, z_out_apex)

    e_axis = Edge.make_line(p_out_apex, p_in_apex)
    e_inner = Edge.make_three_point_arc(p_in_apex, p_in_mid, p_in_edge)
    e_rim = Edge.make_line(p_in_edge, p_out_edge)
    e_outer = Edge.make_three_point_arc(p_out_edge, p_out_mid, p_out_apex)

    crystal_front = revolve(Face(Wire([e_axis, e_inner, e_rim, e_outer])), axis=Axis.Z, revolution_arc=360.0)

    # 2. Rear Flat Exhibition Sapphire Crystal (Ø33.000 mm, Z = -2.650 .. -1.850 mm)
    r_b = CRYSTAL_BACK_RADIUS_MM  # 16.500 mm
    back_rz: List[Tuple[float, float]] = [
        (0.000, -2.650),
        (r_b - 0.080, -2.650),
        (r_b, -2.570),
        (r_b, -1.850),
        (0.000, -1.850),
    ]
    crystal_back = _revolve_rz(back_rz)

    return {
        "crystal_front": crystal_front,
        "crystal_back": crystal_back,
    }
