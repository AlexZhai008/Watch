"""Phase 2 Dial & Faceted Dauphine Hands CAD Builder (Ref. 6000T/000R-B346).

Global Datum (`1.0 unit = 1.0 mm`, `+Y = 12 o'clock`, `+X = 3 o'clock`, `+Z = dial`):
- Dial plate: Ø35.200 mm, Z = +4.720 .. +5.120 mm (clears upper tourbillon bridge Z_max = +4.580 by 0.140 mm)
- Tourbillon aperture: centered at (0.000, -8.380), Ø12.940 mm clear opening framed by rhodium seconds track
- Applied 18K 5N pink gold faceted baton indices (11 positions, double at 12, omitted at 6) + applied Maltese Cross at (0, +10.20)
- Diamond-faceted 18K 5N pink gold Dauphine hour & minute hands, each built in its own (0, 0) local pivot frame
  pointing toward 12 o'clock (+Y) at angle = 0 deg so Three.js rotates around +Z with zero wobble.
"""

from __future__ import annotations

import math
from typing import Dict, List, Sequence, Tuple
from cad.params_full import ENVELOPE

from build123d import (
    Axis,
    Cylinder,
    Edge,
    Face,
    Location,
    Shell,
    Solid,
    Vector,
    Wire,
    extrude,
    revolve,
)


# ---------------------------------------------------------------------------
# Shared Exterior Dial & Hands Constants (mm)
# ---------------------------------------------------------------------------
DIAL_DIAMETER_MM: float = 35.200
DIAL_RADIUS_MM: float = 0.5 * DIAL_DIAMETER_MM       # 17.600 mm
DIAL_Z_MIN_MM: float = 4.720
DIAL_Z_MAX_MM: float = 5.120
DIAL_CENTER_BORE_DIAMETER_MM: float = 2.000          # Ø2.000 mm center hands bore

TOURBILLON_CENTER_XY: Tuple[float, float] = ENVELOPE.tourbillon_center_xy
TOURBILLON_APERTURE_RADIUS_MM: float = 6.470         # measured against dial diameter

# Hands bores clear Ø1.30 mm hour pipe & Ø0.80 mm cannon pinion with zero overlap
HOUR_HAND_BORE_DIAMETER_MM: float = 1.320
MINUTE_HAND_BORE_DIAMETER_MM: float = 0.820


# ---------------------------------------------------------------------------
# Low-Level Exact B-Rep Geometry Helpers
# ---------------------------------------------------------------------------
def _rot2d(x: float, y: float, angle_rad: float) -> Tuple[float, float]:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return (x * c - y * s, x * s + y * c)


def _extrude_2d_poly(pts: Sequence[Tuple[float, float]], z_min: float, z_max: float) -> Solid:
    """Extrude a closed 2D polygon cleanly along +Z from z_min to z_max."""
    vecs = [Vector(x, y, z_min) for x, y in pts]
    edges = [Edge.make_line(vecs[i], vecs[(i + 1) % len(vecs)]) for i in range(len(vecs))]
    face = Face(Wire(edges))
    return extrude(face, amount=z_max - z_min)


def _planar_face(pts3d: Sequence[Tuple[float, float, float]]) -> Face:
    """Create a guaranteed-planar B-Rep Face from 3+ coplanar 3D vertices."""
    vecs = [Vector(*p) for p in pts3d]
    edges = [Edge.make_line(vecs[i], vecs[(i + 1) % len(vecs)]) for i in range(len(vecs))]
    return Face(Wire(edges))


def _build_faceted_baton(
    r_inner: float,
    r_outer: float,
    w_inner: float,
    w_outer: float,
    z_min: float,
    z_max: float,
    skirt_h: float = 0.055,
    ridge_inset: float = 0.240,
) -> Solid:
    """Build a 5-faceted haute-horlogerie baton index aligned along local +Y (12 o'clock).

    Geometry:
    - Flat rectangular/trapezoidal base at z_min with crisp vertical micro-skirt to z_edge.
    - Four sloped mirror-polished planar facets (two long flanks + inner/outer beveled end
      facets) meeting at a sharp central longitudinal ridge along X = 0 at z_max.
    """
    z_edge = z_min + skirt_h
    hi = 0.5 * w_inner
    ho = 0.5 * w_outer

    # Base and skirt corner vertices
    b0 = (-hi, r_inner, z_min)
    b1 = (+hi, r_inner, z_min)
    b2 = (+ho, r_outer, z_min)
    b3 = (-ho, r_outer, z_min)

    e0 = (-hi, r_inner, z_edge)
    e1 = (+hi, r_inner, z_edge)
    e2 = (+ho, r_outer, z_edge)
    e3 = (-ho, r_outer, z_edge)

    # Top central ridge endpoints (inset from inner & outer ends for crisp end facets)
    r_top_in = r_inner + ridge_inset
    r_top_out = r_outer - ridge_inset
    t_in = (0.0, r_top_in, z_max)
    t_out = (0.0, r_top_out, z_max)

    # Note: because the baton tapers slightly (hi != ho), triangulate the two long flank facets
    # cleanly along the diagonal OR keep uniform-slope planar triangles so OCCT never sees
    # a slightly non-planar quad!
    faces = [
        # Flat base (outward normal -Z)
        _planar_face([b0, b3, b2, b1]),
        # 4 vertical skirt quads
        _planar_face([b0, b1, e1, e0]),
        _planar_face([b1, b2, e2, e1]),
        _planar_face([b2, b3, e3, e2]),
        _planar_face([b3, b0, e0, e3]),
        # Inner and outer beveled triangular end facets
        _planar_face([e0, e1, t_in]),
        _planar_face([e2, e3, t_out]),
    ]

    if abs(hi - ho) < 1e-9:
        # Parallel baton: exact planar trapezoid flank facets
        faces.append(_planar_face([e1, e2, t_out, t_in]))
        faces.append(_planar_face([e3, e0, t_in, t_out]))
    else:
        # Tapered baton: exact planar triangulated flank facets
        faces.append(_planar_face([e1, e2, t_out]))
        faces.append(_planar_face([e1, t_out, t_in]))
        faces.append(_planar_face([e3, e0, t_in]))
        faces.append(_planar_face([e3, t_in, t_out]))

    solid = Solid(Shell(faces))
    if solid.volume < 0.0:
        solid = Solid(Shell([f.reversed() for f in faces]))
    return solid


def _build_applied_maltese_cross(
    cx: float,
    cy: float,
    z_min: float,
    z_max: float,
    scale_radius: float = 1.180,
) -> Solid:
    """Build the iconic applied 18K 5N pink gold Vacheron Constantin Maltese Cross emblem.

    Constructed with two stepped beveled tiers (full silhouette base + proud chamfered upper
    crown) so the emblem catches crisp specular highlights at 12 o'clock on the dial.
    """
    z_step = z_min + 0.55 * (z_max - z_min)

    def _cross_tier(s: float, z0: float, z1: float) -> Solid:
        # Authentic Vacheron Constantin 4-arm flared swallowtail Maltese Cross (arms along N/E/S/W)
        arm_local = [
            (0.14 * s, -0.14 * s),
            (0.46 * s, -0.19 * s),
            (0.84 * s, -0.44 * s),
            (1.00 * s, -0.48 * s),
            (0.96 * s, -0.34 * s),
            (0.74 * s,  0.00),
            (0.96 * s,  0.34 * s),
            (1.00 * s,  0.48 * s),
            (0.84 * s,  0.44 * s),
            (0.46 * s,  0.19 * s),
            (0.14 * s,  0.14 * s),
        ]
        hub = Cylinder(radius=0.26 * s, height=z1 - z0).move(Location((cx, cy, 0.5 * (z0 + z1))))
        res: Solid = hub
        for k in range(4):
            ang = math.radians(k * 90.0)
            pts = [(cx + rx, cy + ry) for rx, ry in (_rot2d(x, y, ang) for x, y in arm_local)]
            res = res + _extrude_2d_poly(pts, z0, z1)
        return res

    base_tier = _cross_tier(scale_radius, z_min, z_step)
    crown_tier = _cross_tier(scale_radius * 0.87, z_step - 0.010, z_max)
    return base_tier + crown_tier


def _build_dauphine_hand(
    length_front: float,
    length_tail: float,
    max_width: float,
    shoulder_y: float,
    z_min: float,
    z_max: float,
    hub_radius: float,
    bore_diameter: float,
    skirt_h: float = 0.040,
) -> Solid:
    """Build a crisp diamond-faceted Dauphine hand in local (0, 0) pivot frame pointing +Y.

    Every upper facet is an exact 3D planar triangle meeting along the razor-sharp central
    ridge (X = 0) from tail tip to front pointer tip, fused cleanly with a turned cylindrical
    central hub boss and concentric pipe bore.
    """
    z_edge = z_min + skirt_h
    hw = 0.5 * max_width

    # Diamond plan-view vertices (flat bottom at z_min, crisp vertical micro-skirt at z_edge)
    b_tail = (0.0, -length_tail, z_min)
    b_r = (+hw, shoulder_y, z_min)
    b_tip = (0.0, +length_front, z_min)
    b_l = (-hw, shoulder_y, z_min)

    e_tail = (0.0, -length_tail, z_edge)
    e_r = (+hw, shoulder_y, z_edge)
    e_tip = (0.0, +length_front, z_edge)
    e_l = (-hw, shoulder_y, z_edge)

    # Central diamond facet apex directly over the hub shoulder at z_max
    peak = (0.0, shoulder_y, z_max)

    faces = [
        # Flat underside (normal -Z)
        _planar_face([b_tail, b_l, b_tip, b_r]),
        # 4 vertical micro-skirt quads (eliminates zero-thickness knife edges for rock-solid B-Rep)
        _planar_face([b_tail, b_r, e_r, e_tail]),
        _planar_face([b_r, b_tip, e_tip, e_r]),
        _planar_face([b_tip, b_l, e_l, e_tip]),
        _planar_face([b_l, b_tail, e_tail, e_l]),
        # 4 exact planar triangular diamond Dauphine roof facets!
        _planar_face([peak, e_r, e_tip]),
        _planar_face([peak, e_tip, e_l]),
        _planar_face([peak, e_tail, e_r]),
        _planar_face([peak, e_l, e_tail]),
    ]
    blade = Solid(Shell(faces))
    if blade.volume < 0.0:
        blade = Solid(Shell([f.reversed() for f in faces]))

    # Turned cylindrical central hub / cap boss with subtle upper bevel
    h_total = z_max - z_min
    z_chamf = z_max - 0.045
    r_top = hub_radius - 0.055
    hub_prof = [
        Vector(0.0, 0.0, z_min),
        Vector(hub_radius, 0.0, z_min),
        Vector(hub_radius, 0.0, z_chamf),
        Vector(r_top, 0.0, z_max),
        Vector(0.0, 0.0, z_max),
    ]
    hub_edges = [Edge.make_line(hub_prof[i], hub_prof[(i + 1) % len(hub_prof)]) for i in range(len(hub_prof))]
    hub_solid = revolve(Face(Wire(hub_edges)), axis=Axis.Z, revolution_arc=360.0)

    hand = blade + hub_solid

    # Clean concentric mounting bore for hour wheel pipe / cannon pinion
    bore = Cylinder(radius=0.5 * bore_diameter, height=h_total + 0.30).move(
        Location((0.0, 0.0, 0.5 * (z_min + z_max)))
    )
    return hand - bore


# ---------------------------------------------------------------------------
# Public Phase 2 Builders
# ---------------------------------------------------------------------------
def build_dial_parts() -> Dict[str, Solid]:
    """Build Ref. 6000T Silvered Opaline Dial, Rose-Gold Tourbillon Bezel Ring & Applied Indices.

    Returns:
        Dict[str, Solid]:
            - "dial_plate": Ø35.200 mm opaline dial (Z = +4.720 .. +5.120 mm) with Ø2.00 mm
              center hands bore, Ø12.940 mm tourbillon aperture at (0, -8.380), and machined
              upper rabbet seat for the rose-gold tourbillon ring.
            - "dial_tourbillon_ring": rhodium seconds track framing the
              Ø12.940 mm tourbillon aperture (Z = +5.080 .. +5.160 mm, 0.005 mm clearance).
            - "dial_indices": 11 faceted 18K 5N pink gold baton hour indices (double baton at
              12 o'clock, omitted at 6 o'clock) + applied 18K 5N pink gold Maltese Cross
              emblem at 12 o'clock (Y = +10.20 mm, Z = +5.125 .. +5.460 mm).
    """
    tx, ty = TOURBILLON_CENTER_XY
    z0, z1 = DIAL_Z_MIN_MM, DIAL_Z_MAX_MM
    h = z1 - z0
    z_mid = 0.5 * (z0 + z1)

    # 1. Silvered Opaline Dial Plate (Ø35.200 mm, Z = +4.720 .. +5.120 mm)
    dial_disk = Cylinder(radius=DIAL_RADIUS_MM, height=h).move(Location((0.0, 0.0, z_mid)))

    # Center hands bore (Ø2.000 mm at (0, 0))
    center_bore = Cylinder(radius=0.5 * DIAL_CENTER_BORE_DIAMETER_MM, height=h + 0.40).move(
        Location((0.0, 0.0, z_mid))
    )

    # Ø12.940 mm tourbillon aperture at (0.000, -8.380) with crisp chamfered lower lip
    # plus upper rabbet seat (Z = +5.075 .. +5.120 mm, R = 6.945 mm) so dial_tourbillon_ring
    # sits flush with exact 0.005 mm axial & radial clearance (0.000 mm^3 overlap!)
    ap_thru = Cylinder(radius=TOURBILLON_APERTURE_RADIUS_MM, height=h + 0.40).move(
        Location((tx, ty, z_mid))
    )
    rabbet_z0 = 5.075
    rabbet_h = (z1 + 0.10) - rabbet_z0
    ap_rabbet = Cylinder(radius=6.945, height=rabbet_h).move(
        Location((tx, ty, rabbet_z0 + 0.5 * rabbet_h))
    )
    dial_plate = dial_disk - center_bore - ap_thru - ap_rabbet

    # 2. Chamfered rhodium tourbillon seconds track (Z = +5.080 .. +5.160 mm)
    ring_prof = [
        Vector(6.470, 0.0, 5.080),
        Vector(6.940, 0.0, 5.080),
        Vector(6.940, 0.0, 5.130),
        Vector(6.885, 0.0, 5.160),
        Vector(6.535, 0.0, 5.160),
        Vector(6.470, 0.0, 5.110),
    ]
    ring_edges = [Edge.make_line(ring_prof[i], ring_prof[(i + 1) % len(ring_prof)]) for i in range(len(ring_prof))]
    tourbillon_ring = revolve(Face(Wire(ring_edges)), axis=Axis.Z, revolution_arc=360.0).move(
        Location((tx, ty, 0.0))
    )

    # 3. Applied Faceted 18K 5N Pink Gold Hour Indices + 12 o'clock Maltese Cross Emblem
    # Starts at Z = +5.125 mm (0.005 mm above dial_plate Z_max = +5.120 mm -> 0.000 mm^3 overlap)
    idx_z0 = 5.125
    index_solids: List[Solid] = []

    # 12 o'clock: Classic Traditionnelle twin parallel faceted batons
    twin_proto = _build_faceted_baton(
        r_inner=13.000,
        r_outer=16.350,
        w_inner=0.540,
        w_outer=0.580,
        z_min=idx_z0,
        z_max=5.460,
    )
    index_solids.append(twin_proto.moved(Location((-0.350, 0.0, 0.0))))
    index_solids.append(twin_proto.moved(Location((+0.350, 0.0, 0.0))))

    # Hours 1..5 and 7..11 (6 o'clock omitted for the tourbillon aperture)
    cardinal_proto = _build_faceted_baton(
        r_inner=12.950,
        r_outer=16.350,
        w_inner=0.640,
        w_outer=0.760,
        z_min=idx_z0,
        z_max=5.460,
    )
    std_proto = _build_faceted_baton(
        r_inner=13.200,
        r_outer=16.350,
        w_inner=0.540,
        w_outer=0.660,
        z_min=idx_z0,
        z_max=5.450,
    )
    for hour in (1, 2, 3, 4, 5, 7, 8, 9, 10, 11):
        # Hour 12 = 0 deg (+Y); CW around +Z is negative angle
        angle_deg = -30.0 * hour
        proto = cardinal_proto if hour in (3, 9) else std_proto
        index_solids.append(proto.rotate(Axis.Z, angle_deg))

    # Applied 18K 5N Pink Gold Maltese Cross Emblem at 12 o'clock (Y = +10.20 mm, Z = +5.125 .. +5.440 mm)
    maltese_emblem = _build_applied_maltese_cross(
        cx=0.0,
        cy=10.200,
        z_min=idx_z0,
        z_max=5.440,
        scale_radius=0.98,
    )
    index_solids.append(maltese_emblem)

    dial_indices: Solid = index_solids[0]
    for s in index_solids[1:]:
        dial_indices = dial_indices + s

    return {
        "dial_plate": dial_plate,
        "dial_tourbillon_ring": tourbillon_ring,
        "dial_indices": dial_indices,
    }


def build_hands_parts() -> Dict[str, Dict[str, Solid]]:
    """Build Ref. 6000T Faceted 18K 5N Pink Gold Dauphine Hour & Minute Hands.

    Each hand is authored in its own (0, 0) local pivot frame pointing toward 12 o'clock (+Y)
    at angle = 0 deg for zero-wobble Three.js rotation around +Z.

    Returns:
        Dict[str, Dict[str, Solid]]:
            - "hour_hand": {"hour_hand_body": Solid} (Z = +5.580 .. +5.860 mm, Ø1.32 mm bore)
            - "minute_hand": {"minute_hand_body": Solid} (Z = +6.000 .. +6.280 mm, Ø0.82 mm bore)
    """
    hour_solid = _build_dauphine_hand(
        length_front=11.200,
        length_tail=2.200,
        max_width=1.550,
        shoulder_y=0.000,
        z_min=5.580,
        z_max=5.860,
        hub_radius=0.980,
        bore_diameter=HOUR_HAND_BORE_DIAMETER_MM,
        skirt_h=0.040,
    )

    minute_solid = _build_dauphine_hand(
        length_front=16.200,
        length_tail=2.600,
        max_width=1.250,
        shoulder_y=0.000,
        z_min=6.000,
        z_max=6.280,
        hub_radius=0.740,
        bore_diameter=MINUTE_HAND_BORE_DIAMETER_MM,
        skirt_h=0.040,
    )

    return {
        "hour_hand": {"hour_hand_body": hour_solid},
        "minute_hand": {"minute_hand_body": minute_solid},
    }
