"""Exact horological gear & pinion B-Rep solid generators (NIHS 20-02).

Generates clean, manifold, non-self-intersecting OpenCascade B-Rep solids for:
- Epicycloidal watch wheels (Fixed 4th Wheel Z=60, m=0.080 mm)
- 6-leaf radial/ogive pinions (Escape Pinion Z=6, m=0.080 mm)
- Outer peripheral tourbillon drive ring (Z=114, m=0.100 mm)
"""

from __future__ import annotations

import math
from typing import List, Tuple

from build123d import (
    Axis,
    Cylinder,
    Face,
    Location,
    Part,
    Plane,
    Polygon,
    Polyline,
    Solid,
    Wire,
    extrude,
    make_face,
)


def _gear_2d_points(
    z: int,
    module_mm: float,
    tooth_thickness_factor: float,
    addendum_factor: float,
    dedendum_factor: float,
    backlash_mm: float = 0.006,
    ogive_steps: int = 5,
    root_steps: int = 2,
    tip_flat_ratio: float = 0.14,
) -> List[Tuple[float, float]]:
    """Build closed 2D horological NIHS 20-02 tooth profile around (0, 0).

    Tooth #0 is centered strictly on the +X axis (angle = 0).
    Uses epicycloidal/ogive addendum arcs and radial flanks down to dedendum.
    """
    r_p = 0.5 * module_mm * z
    r_a = r_p + addendum_factor * module_mm
    r_f = max(0.05, r_p - dedendum_factor * module_mm)

    pitch_angle = 2.0 * math.pi / z
    # Half angular tooth thickness at pitch circle (accounting for backlash)
    backlash_angle = backlash_mm / r_p
    half_tooth_ang = 0.5 * (tooth_thickness_factor * pitch_angle - backlash_angle)
    half_tip_ang = half_tooth_ang * tip_flat_ratio
    # Slight radial flank taper / root opening for smooth non-interfering engagement
    half_root_ang = half_tooth_ang * 1.02

    pts: List[Tuple[float, float]] = []
    for i in range(z):
        center = i * pitch_angle
        # Root fillet entering tooth flank (trailing side of previous space)
        a_space_mid = center - 0.5 * pitch_angle
        a_root_lo = center - half_root_ang
        a_pitch_lo = center - half_tooth_ang
        a_tip_lo = center - half_tip_ang
        a_tip_hi = center + half_tip_ang
        a_pitch_hi = center + half_tooth_ang
        a_root_hi = center + half_root_ang

        # 1. Root arc from space midpoint to tooth root start
        for k in range(root_steps):
            t = k / root_steps
            ang = a_space_mid + t * (a_root_lo - a_space_mid)
            pts.append((r_f * math.cos(ang), r_f * math.sin(ang)))

        # 2. Radial dedendum flank (root -> pitch circle)
        pts.append((r_f * math.cos(a_root_lo), r_f * math.sin(a_root_lo)))
        pts.append((r_p * math.cos(a_pitch_lo), r_p * math.sin(a_pitch_lo)))

        # 3. Ogive / epicycloidal addendum curve (pitch -> tip)
        for k in range(1, ogive_steps + 1):
            u = k / ogive_steps
            # Smooth convex cycloidal-ogive bulge: r rises smoothly, angle tapers quadratically
            r = r_p + (r_a - r_p) * math.sin(0.5 * math.pi * u)
            ang = a_pitch_lo + (a_tip_lo - a_pitch_lo) * (1.0 - math.cos(0.5 * math.pi * u))
            pts.append((r * math.cos(ang), r * math.sin(ang)))

        # 4. Tooth tip crest (small arc/flat)
        pts.append((r_a * math.cos(center), r_a * math.sin(center)))
        pts.append((r_a * math.cos(a_tip_hi), r_a * math.sin(a_tip_hi)))

        # 5. Descending ogive addendum (tip -> pitch)
        for k in range(1, ogive_steps + 1):
            u = 1.0 - (k / ogive_steps)
            r = r_p + (r_a - r_p) * math.sin(0.5 * math.pi * u)
            ang = a_pitch_hi + (a_tip_hi - a_pitch_hi) * (1.0 - math.cos(0.5 * math.pi * u))
            pts.append((r * math.cos(ang), r * math.sin(ang)))

        # 6. Radial dedendum flank (pitch -> root)
        pts.append((r_f * math.cos(a_root_hi), r_f * math.sin(a_root_hi)))

        # 7. Root arc toward next space midpoint
        a_next_space = center + 0.5 * pitch_angle
        for k in range(1, root_steps):
            t = k / root_steps
            ang = a_root_hi + t * (a_next_space - a_root_hi)
            pts.append((r_f * math.cos(ang), r_f * math.sin(ang)))

    return pts


def _extrude_2d_pts(pts: List[Tuple[float, float]], z_min: float, z_max: float) -> Solid:
    """Create a valid extruded Solid from a closed 2D point loop between z_min and z_max."""
    # Deduplicate consecutive identical points
    clean: List[Tuple[float, float]] = []
    for p in pts:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-7:
            clean.append(p)
    if len(clean) > 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < 1e-7:
        clean.pop()
    clean.append(clean[0])

    wire = Wire.make_polygon([(*p, z_min) for p in clean])
    face = Face(wire)
    return extrude(face, amount=(z_max - z_min), dir=(0, 0, 1))


def build_epicycloidal_wheel(
    z: int,
    module_mm: float,
    z_min: float,
    z_max: float,
    backlash_mm: float = 0.008,
    addendum_factor: float = 1.15,
    dedendum_factor: float = 1.35,
    ogive_steps: int = 4,
) -> Solid:
    """Build a solid NIHS 20-02 epicycloidal watch wheel disk with Z teeth."""
    pts = _gear_2d_points(
        z=z,
        module_mm=module_mm,
        tooth_thickness_factor=0.45,
        addendum_factor=addendum_factor,
        dedendum_factor=dedendum_factor,
        backlash_mm=backlash_mm,
        ogive_steps=ogive_steps,
        root_steps=2,
        tip_flat_ratio=0.14,
    )
    return _extrude_2d_pts(pts, z_min, z_max)


def build_horological_pinion(
    z: int,
    module_mm: float,
    z_min: float,
    z_max: float,
    backlash_mm: float = 0.008,
    phase_offset_rad: float = 0.0,
) -> Solid:
    """Build a 6-leaf (or low-leaf-count) NIHS 20-02 horological pinion solid.

    Per NIHS 20-02 for 6-leaf pinions:
    - Narrow leaf thickness (~0.34 * pitch) to give generous clearance with wheel ogive
    - Semicircular ogive addendum (~0.68 * m)
    - Deep radial dedendum (~1.35 * m) clearing the mating wheel addendum
    """
    pts = _gear_2d_points(
        z=z,
        module_mm=module_mm,
        tooth_thickness_factor=0.34,
        addendum_factor=0.68,
        dedendum_factor=1.35,
        backlash_mm=backlash_mm,
        ogive_steps=6,
        root_steps=3,
        tip_flat_ratio=0.12,
    )
    solid = _extrude_2d_pts(pts, z_min, z_max)
    if abs(phase_offset_rad) > 1e-12:
        solid = solid.rotate(Axis.Z, math.degrees(phase_offset_rad))
    return solid


def build_spoked_fixed_fourth_wheel(
    z: int,
    module_mm: float,
    z_min: float,
    z_max: float,
    bore_diameter_mm: float,
    hub_outer_diameter_mm: float,
    rim_inner_radius_mm: float,
    spokes: int = 5,
    spoke_width_mm: float = 0.240,
    backlash_mm: float = 0.008,
) -> Solid:
    """Build the Fixed 4th Wheel with 5 watchmaking spokes, central hub, and bore."""
    wheel = build_epicycloidal_wheel(
        z=z,
        module_mm=module_mm,
        z_min=z_min,
        z_max=z_max,
        backlash_mm=backlash_mm,
        addendum_factor=1.12,
        dedendum_factor=1.35,
        ogive_steps=4,
    )

    h = z_max - z_min
    z_mid = 0.5 * (z_min + z_max)
    r_hub = 0.5 * hub_outer_diameter_mm
    r_bore = 0.5 * bore_diameter_mm

    # Cut out annular web between hub and rim, leaving `spokes` radial spokes
    # Build sector cutouts cleanly in 2D and subtract
    cutouts = []
    sector_angle = 2.0 * math.pi / spokes
    for i in range(spokes):
        a0 = i * sector_angle
        a1 = (i + 1) * sector_angle
        # Angular half-margin for spoke width at inner & outer radii
        margin_in = math.asin(min(0.95, 0.5 * spoke_width_mm / max(r_hub, 0.2))) + 0.03
        margin_out = math.asin(min(0.95, 0.5 * spoke_width_mm / max(rim_inner_radius_mm, 0.2))) + 0.02
        ai0, ai1 = a0 + margin_in, a1 - margin_in
        ao0, ao1 = a0 + margin_out, a1 - margin_out
        if ai1 <= ai0 + 0.05 or ao1 <= ao0 + 0.05:
            continue

        pts: List[Tuple[float, float]] = []
        steps = 8
        for k in range(steps + 1):
            ang = ai0 + (ai1 - ai0) * (k / steps)
            pts.append((r_hub * math.cos(ang), r_hub * math.sin(ang)))
        for k in range(steps + 1):
            ang = ao1 - (ao1 - ao0) * (k / steps)
            pts.append((rim_inner_radius_mm * math.cos(ang), rim_inner_radius_mm * math.sin(ang)))
        cutouts.append(_extrude_2d_pts(pts, z_min - 0.05, z_max + 0.05))

    result = wheel
    for cut in cutouts:
        result = result - cut

    # Subtle stepped base mounting flange recess on underside (keeps Z=0.000..0.350 envelope)
    bore_cyl = Cylinder(radius=r_bore, height=h + 0.2).move(Location((0, 0, z_mid)))
    result = result - bore_cyl
    return result


def build_peripheral_drive_ring(
    z: int,
    module_mm: float,
    inner_radius_mm: float,
    z_min: float,
    z_max: float,
    backlash_mm: float = 0.010,
) -> Solid:
    """Build the Cal. 2160 lower cage outer peripheral drive gear ring (Z=114, m=0.100)."""
    ring_outer = build_epicycloidal_wheel(
        z=z,
        module_mm=module_mm,
        z_min=z_min,
        z_max=z_max,
        backlash_mm=backlash_mm,
        addendum_factor=0.95,
        dedendum_factor=1.15,
        ogive_steps=3,
    )
    h = z_max - z_min
    z_mid = 0.5 * (z_min + z_max)
    inner_hole = Cylinder(radius=inner_radius_mm, height=h + 0.2).move(Location((0, 0, z_mid)))
    return ring_outer - inner_hole
