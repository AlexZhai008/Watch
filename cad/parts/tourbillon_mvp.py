"""Phase 1 Core 5-Piece Tourbillon MVP CAD Parts (Vacheron Constantin Calibre 2160).

Every rotating sub-assembly is built in its own local pivot coordinate frame
(rotation axis = local +Z at (0, 0, 0)) so Web3D rotation has zero wobble.
All dimensions come strictly from `cad.params`.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from build123d import (
    Axis,
    Compound,
    Cone,
    Cylinder,
    Edge,
    Face,
    Location,
    Plane,
    Rectangle,
    Solid,
    Vector,
    Wire,
    chamfer,
    extrude,
    sweep,
)

from cad.horology.gears import (
    _extrude_2d_pts,
    build_peripheral_drive_ring,
    build_spoked_fixed_fourth_wheel,
)
from cad.params import AXIAL, BALANCE, CAGE, ESCAPEMENT, GEAR, HAIRSPRING


def _rot2d(x: float, y: float, angle_rad: float) -> Tuple[float, float]:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return (x * c - y * s, x * s + y * c)


def _oriented_bar(
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    width: float,
    z_min: float,
    z_max: float,
) -> Solid:
    """Create a rectangular bar connecting 2D points p0 -> p1 between z_min and z_max."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    ang = math.atan2(dy, dx)
    cx, cy = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
    hl, hw = 0.5 * length, 0.5 * width
    local = [(-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw)]
    pts = [(cx + rx, cy + ry) for rx, ry in (_rot2d(x, y, ang) for x, y in local)]
    return _extrude_2d_pts(pts, z_min, z_max)


def _slotted_screw(
    cx: float,
    cy: float,
    z_min: float,
    z_max: float,
    head_diameter_mm: float,
    slot_angle_deg: float = 0.0,
    rear: bool = False,
) -> Solid:
    """Create a watchmaking slotted screw head with beveled crown and screwdriver slot."""
    h = z_max - z_min
    r = 0.5 * head_diameter_mm
    head = Cylinder(radius=r, height=h).move(Location((cx, cy, z_min + 0.5 * h)))
    face = head.faces().sort_by(Axis.Z)[0 if rear else -1]
    head = chamfer(face.edges(), length=min(0.04, h * 0.25))
    # Cut precision screwdriver slot across top 55% of screw head
    slot_w = head_diameter_mm * 0.18
    slot_d = h * 0.55
    slot = _oriented_bar(
        (cx - r * 1.15 * math.cos(math.radians(slot_angle_deg)), cy - r * 1.15 * math.sin(math.radians(slot_angle_deg))),
        (cx + r * 1.15 * math.cos(math.radians(slot_angle_deg)), cy + r * 1.15 * math.sin(math.radians(slot_angle_deg))),
        slot_w,
        z_min - 0.05 if rear else z_max - slot_d,
        z_min + slot_d if rear else z_max + 0.05,
    )
    return head - slot


def _ruby_ring_jewel(
    cx: float,
    cy: float,
    z_min: float,
    z_max: float,
    r_outer: float,
    r_inner: float,
) -> Solid:
    h = z_max - z_min
    z_mid = 0.5 * (z_min + z_max)
    outer = Cylinder(radius=r_outer, height=h).move(Location((cx, cy, z_mid)))
    inner = Cylinder(radius=r_inner, height=h + 0.1).move(Location((cx, cy, z_mid)))
    return outer - inner


# ---------------------------------------------------------------------------
# 1. Fixed 4th Wheel (Stationary Sun Wheel)
# ---------------------------------------------------------------------------
def build_fixed_fourth_wheel_parts() -> Dict[str, Solid]:
    z0, z1 = AXIAL.fixed_fourth_wheel
    wheel = build_spoked_fixed_fourth_wheel(
        z=GEAR.z_fourth,
        module_mm=GEAR.module_mm,
        z_min=z0,
        z_max=z1,
        bore_diameter_mm=GEAR.fourth_bore_diameter_mm,
        hub_outer_diameter_mm=GEAR.fourth_hub_outer_diameter_mm,
        rim_inner_radius_mm=GEAR.fourth_rim_inner_radius_mm,
        spokes=GEAR.fourth_spokes,
        spoke_width_mm=GEAR.fourth_spoke_width_mm,
        backlash_mm=GEAR.backlash_mm,
    )
    return {"fixed_fourth_wheel_body": wheel}


# ---------------------------------------------------------------------------
# 2. Maltese Cross Tourbillon Cage (Calibre 2160 Signature)
# ---------------------------------------------------------------------------
def _build_maltese_cross_upper(z_min: float, z_max: float) -> Solid:
    """Build iconic Vacheron Constantin slender openworked 4-arm Maltese Cross upper carriage.

    Refined per `docs/reference_photos/02_6000t_tourbillon_macro.png`:
    - Ultra-slender outer carrier rim (R=4.74..5.16 mm, Z=3.45..3.64) seating all 3 pillars
    - Razor-crisp, slender openworked 4-arm Maltese Cross (Z=3.48..3.84 mm) with generous
      triangular arm cutouts revealing the golden spoked balance wheel & Breguet hairspring,
      stepped upper anglage bevel, and delicate central jewel ring (bore Ø1.40 mm).
    """
    z_ring_hi = z_min + 0.190
    z_mid_ring = 0.5 * (z_min + z_ring_hi)
    # Slender outer carrier ring connecting the 3 pillars at r = 4.95 mm
    carrier_outer = Cylinder(radius=5.160, height=z_ring_hi - z_min).move(Location((0, 0, z_mid_ring)))
    carrier_inner = Cylinder(radius=4.740, height=(z_ring_hi - z_min) + 0.2).move(Location((0, 0, z_mid_ring)))
    carrier_ring = carrier_outer - carrier_inner

    # Build the 4 slender openworked Maltese Cross arms (0, 90, 180, 270 deg)
    cross_arms: List[Solid] = []
    z_arm_lo = z_min + 0.030
    z_arm_hi = z_max - 0.010
    for k in range(CAGE.maltese_arms):
        ang = math.radians(k * 90.0)
        # Sleeker, sharper Vacheron Constantin Maltese Cross silhouette matching 02_6000t_tourbillon_macro.png
        arm_local = [
            (0.86, -0.26),
            (1.90, -0.24),
            (3.15, -0.48),
            (4.35, -0.94),
            (5.46, -1.52),   # crisp outer swallowtail corner
            (5.56, -1.36),   # outer corner bevel
            (4.68,  0.00),   # deep classic Maltese V-notch inward apex
            (5.56,  1.36),
            (5.46,  1.52),
            (4.35,  0.94),
            (3.15,  0.48),
            (1.90,  0.24),
            (0.86,  0.26),
        ]
        arm_pts = [_rot2d(x, y, ang) for x, y in arm_local]
        arm_solid = _extrude_2d_pts(arm_pts, z_arm_lo, z_arm_hi)

        # Generous openworked triangular window inside each arm so balance wheel & hairspring shine through!
        cut_local = [
            (1.42, -0.09),
            (3.75, -0.52),
            (4.34,  0.00),
            (3.75,  0.52),
            (1.42,  0.09),
        ]
        cut_pts = [_rot2d(x, y, ang) for x, y in cut_local]
        arm_cut = _extrude_2d_pts(cut_pts, z_min - 0.05, z_max + 0.05)
        arm = arm_solid - arm_cut
        cross_arms.append(chamfer(arm.faces().sort_by(Axis.Z)[-1].edges(), length=0.025))

    # Central slender sculpted ring boss
    z_mid = 0.5 * (z_arm_lo + z_arm_hi)
    center_boss = Cylinder(radius=1.080, height=z_arm_hi - z_arm_lo).move(Location((0, 0, z_mid)))

    # Petite boss pad on the 12 o'clock (90 deg) arm at r=4.95 for the iconic blued small-seconds screw
    screw_pad = Cylinder(radius=0.440, height=z_arm_hi - z_arm_lo).move(
        Location((0.0, CAGE.blued_screw_orbit_radius_mm, z_mid))
    )

    upper = carrier_ring + center_boss + screw_pad
    for arm in cross_arms:
        upper = upper + arm

    # Clear central bore (Ø1.400 mm) so balance staff passes through with generous clearance
    center_bore = Cylinder(
        radius=0.5 * CAGE.maltese_center_bore_diameter_mm,
        height=(z_max - z_min) + 0.2,
    ).move(Location((0, 0, z_mid)))
    return upper - center_bore


def build_tourbillon_cage_parts() -> Dict[str, Solid]:
    """Build all components of the `tourbillon_cage` kinematic node (local origin = (0,0,0))."""
    z_lo0, z_lo1 = AXIAL.lower_carriage
    z_lo_mid = 0.5 * (z_lo0 + z_lo1)
    xe, ye = ESCAPEMENT.o_escape_xy
    xp, yp = ESCAPEMENT.o_pallet_xy
    pillars_xy = CAGE.pillar_positions_xy

    # --- A. Lower Carriage Plate + Central Pivot Hub + Banking Pins ---
    # Outer ring R=4.68..5.22 mm (meets peripheral drive ring at 5.225 with 0.005 mm clean seam)
    lo_outer = Cylinder(radius=5.220, height=z_lo1 - z_lo0).move(Location((0, 0, z_lo_mid)))
    lo_inner = Cylinder(radius=4.680, height=(z_lo1 - z_lo0) + 0.2).move(Location((0, 0, z_lo_mid)))
    lo_ring = lo_outer - lo_inner

    # Central hub + downward pivot tube (Ø1.100 mm, Z=0.000..0.550 mm clearing Fixed 4th Ø1.60 bore)
    lo_hub = Cylinder(radius=0.880, height=z_lo1 - z_lo0).move(Location((0, 0, z_lo_mid)))
    pivot_tube = Cylinder(
        radius=0.5 * CAGE.lower_pivot_hub_diameter_mm,
        height=z_lo0,
    ).move(Location((0, 0, 0.5 * z_lo0)))

    # 3 primary radial arms connecting center hub to pillars (60, 180, 300 deg)
    lo_body = lo_ring + lo_hub + pivot_tube
    for px, py in pillars_xy:
        lo_body = lo_body + _oriented_bar((0.0, 0.0), (px, py), 0.720, z_lo0, z_lo1)

    # Jewel bosses & connecting arms for O_escape and O_pallet
    esc_boss = Cylinder(radius=0.580, height=z_lo1 - z_lo0).move(Location((xe, ye, z_lo_mid)))
    pal_boss = Cylinder(radius=0.520, height=z_lo1 - z_lo0).move(Location((xp, yp, z_lo_mid)))
    lo_body = (
        lo_body
        + esc_boss
        + pal_boss
        + _oriented_bar((0.0, 0.0), (xe, ye), 0.620, z_lo0, z_lo1)
        + _oriented_bar((xe, ye), (xp, yp), 0.500, z_lo0, z_lo1)
        + _oriented_bar((xp, yp), pillars_xy[0], 0.500, z_lo0, z_lo1)
        + _oriented_bar((xe, ye), pillars_xy[2], 0.500, z_lo0, z_lo1)
    )

    # Drill jewel seat bores cleanly through lower carriage at (0,0), O_escape, O_pallet
    for jx, jy in ((0.0, 0.0), (xe, ye), (xp, yp)):
        jbore = Cylinder(radius=0.320, height=z_lo1 + 0.2).move(Location((jx, jy, 0.5 * z_lo1)))
        lo_body = lo_body - jbore

    # --- B. Lower Peripheral Drive Gear Ring (Z=114, m=0.100 mm, Ø11.40 pitch) ---
    periph_ring = build_peripheral_drive_ring(
        z=CAGE.peripheral_gear_teeth,
        module_mm=CAGE.peripheral_gear_module_mm,
        inner_radius_mm=5.225,
        z_min=z_lo0,
        z_max=z_lo1,
        backlash_mm=0.010,
    )

    # --- C. 3 Turned Steel Pillars (r = 4.950 mm, 60 / 180 / 300 deg) ---
    z_p0, z_p1 = z_lo1 + 0.002, AXIAL.upper_maltese_carriage[0] - 0.002
    r_shaft = 0.5 * CAGE.pillar_shaft_diameter_mm - 0.010  # 0.250 mm (0.100 mm radial clear to balance!)
    r_collar = 0.305
    pillars_list: List[Solid] = []
    for px, py in pillars_xy:
        shaft = Cylinder(radius=r_shaft, height=z_p1 - z_p0).move(Location((px, py, 0.5 * (z_p0 + z_p1))))
        c_bot = Cylinder(radius=r_collar, height=0.140).move(Location((px, py, z_p0 + 0.070)))
        c_top = Cylinder(radius=r_collar, height=0.140).move(Location((px, py, z_p1 - 0.070)))
        pillars_list.append(shaft + c_bot + c_top)
    cage_pillars = pillars_list[0] + pillars_list[1] + pillars_list[2]

    # --- D. Escapement Sub-Bridge (Z = 2.150..2.240 mm, below balance wheel!) ---
    # Anchored to pillars at 60 deg & 300 deg, carrying upper ruby jewels for O_escape and O_pallet,
    # plus two hanging banking pins (Z = 1.680..2.150 mm, strictly 0.170 mm ABOVE escape wheel!).
    z_sb0, z_sb1 = AXIAL.escapement_sub_bridge
    z_sb_mid = 0.5 * (z_sb0 + z_sb1)
    p60, _, p300 = pillars_xy
    sb_body = (
        Cylinder(radius=0.440, height=z_sb1 - z_sb0).move(Location((p60[0], p60[1], z_sb_mid)))
        + Cylinder(radius=0.440, height=z_sb1 - z_sb0).move(Location((p300[0], p300[1], z_sb_mid)))
        + Cylinder(radius=0.440, height=z_sb1 - z_sb0).move(Location((xp, yp, z_sb_mid)))
        + Cylinder(radius=0.460, height=z_sb1 - z_sb0).move(Location((xe, ye, z_sb_mid)))
        + _oriented_bar(p60, (xp, yp), 0.440, z_sb0, z_sb1)
        + _oriented_bar((xp, yp), (xe, ye), 0.420, z_sb0, z_sb1)
        + _oriented_bar((xe, ye), p300, 0.440, z_sb0, z_sb1)
    )
    # Add banking pin mounting ears & hanging banking pins flanking pallet fork shaft at Z=1.68..2.15
    ang_bal = math.radians(ESCAPEMENT.pallet_to_balance_angle_deg)
    bank_r = 0.850
    for sign in (-1.0, 1.0):
        ba = ang_bal + sign * math.radians(22.0)
        bx = xp + bank_r * math.cos(ba)
        by = yp + bank_r * math.sin(ba)
        ear = _oriented_bar((xp, yp), (bx, by), 0.220, z_sb0, z_sb1)
        pin = Cylinder(radius=0.075, height=z_sb0 - 1.680).move(
            Location((bx, by, 1.680 + 0.5 * (z_sb0 - 1.680)))
        )
        sb_body = sb_body + ear + pin
    # Subtract pillar holes (clean non-overlapping fit) and upper jewel bores at O_escape & O_pallet
    for px, py in (p60, p300):
        sb_body = sb_body - Cylinder(radius=r_shaft + 0.005, height=0.3).move(Location((px, py, z_sb_mid)))
    for jx, jy in ((xe, ye), (xp, yp)):
        sb_body = sb_body - Cylinder(radius=0.280, height=0.3).move(Location((jx, jy, z_sb_mid)))

    # --- E. Upper Maltese Cross Carriage (Z = 3.450..3.850 mm) ---
    z_up0, z_up1 = AXIAL.upper_maltese_carriage
    upper_maltese = _build_maltese_cross_upper(z_up0, z_up1)

    # --- F. Thermally Blued Small-Seconds Indicator Screw (12 o'clock / 90 deg) ---
    z_sc0, z_sc1 = AXIAL.blued_screw_head
    blued_screw = _slotted_screw(
        cx=0.0,
        cy=CAGE.blued_screw_orbit_radius_mm,
        z_min=z_sc0 + 0.002,
        z_max=z_sc1,
        head_diameter_mm=CAGE.blued_screw_head_diameter_mm,
        slot_angle_deg=0.0,
    )

    # --- G. Synthetic Ruby Ring Jewels (5 bearings, strictly clear of bores & arbors) ---
    rubies = [
        # Lower carriage: balance, escape, pallet
        _ruby_ring_jewel(0.0, 0.0, z_lo0 + 0.02, z_lo1 - 0.02, r_outer=0.310, r_inner=0.115),
        _ruby_ring_jewel(xe, ye, z_lo0 + 0.02, z_lo1 - 0.02, r_outer=0.310, r_inner=0.105),
        _ruby_ring_jewel(xp, yp, z_lo0 + 0.02, z_lo1 - 0.02, r_outer=0.310, r_inner=0.100),
        # Escapement sub-bridge: escape, pallet
        _ruby_ring_jewel(xe, ye, z_sb0 - 0.005, z_sb1 + 0.005, r_outer=0.270, r_inner=0.105),
        _ruby_ring_jewel(xp, yp, z_sb0 - 0.005, z_sb1 + 0.005, r_outer=0.270, r_inner=0.100),
    ]
    ruby_cage_jewels = rubies[0]
    for rj in rubies[1:]:
        ruby_cage_jewels = ruby_cage_jewels + rj

    return {
        "cage_lower_carriage": lo_body,
        "cage_peripheral_ring": periph_ring,
        "cage_pillars": cage_pillars,
        "cage_sub_bridge": sb_body,
        "cage_upper_maltese": upper_maltese,
        "blued_screw": blued_screw,
        "ruby_cage_jewels": ruby_cage_jewels,
    }


# ---------------------------------------------------------------------------
# 3. Balance Wheel, Double Roller & Ruby Impulse Jewel
# ---------------------------------------------------------------------------
def build_balance_wheel_parts() -> Dict[str, Solid]:
    """Build coaxial Balance Wheel, variable-inertia weights, double rollers & ruby impulse pin."""
    z_b0, z_b1 = AXIAL.balance_wheel
    z_b_mid = 0.5 * (z_b0 + z_b1)
    r_out = BALANCE.outer_radius_mm      # 4.600 mm
    r_in = BALANCE.inner_radius_mm       # 4.020 mm

    # Outer rim + 3 slender tapered spokes + central hub
    rim = Cylinder(radius=r_out, height=z_b1 - z_b0).move(Location((0, 0, z_b_mid)))
    rim = rim - Cylinder(radius=r_in, height=(z_b1 - z_b0) + 0.2).move(Location((0, 0, z_b_mid)))
    hub = Cylinder(radius=0.5 * BALANCE.hub_diameter_mm, height=z_b1 - z_b0).move(Location((0, 0, z_b_mid)))

    bw_rim = rim + hub
    for k in range(BALANCE.spokes):
        a = math.radians(k * 120.0 + 30.0)
        bw_rim = bw_rim + _oriented_bar(
            (0.0, 0.0),
            ((r_in + 0.08) * math.cos(a), (r_in + 0.08) * math.sin(a)),
            BALANCE.spoke_width_mm,
            z_b0 + 0.05,
            z_b1 - 0.05,
        )

    # 4 recessed variable-inertia cylindrical gold timing weights tucked inside R_out = 4.600 mm
    for k in range(BALANCE.inertia_weights_count):
        a = math.radians(k * 90.0 + 45.0)
        wx, wy = (r_in + 0.06) * math.cos(a), (r_in + 0.06) * math.sin(a)
        wt = Cylinder(radius=BALANCE.inertia_weight_radius_mm, height=(z_b1 - z_b0) - 0.08).move(
            Location((wx, wy, z_b_mid))
        )
        bw_rim = bw_rim + wt

    # Clear staff bore in rim hub so rim and steel staff don't overlap
    bw_rim = bw_rim - Cylinder(radius=0.135, height=(z_b1 - z_b0) + 0.2).move(Location((0, 0, z_b_mid)))

    # --- Steel Balance Staff, Double Rollers & Hairspring Collet ---
    # Lower pivot (Z=0.60..0.95), mid shaft (0.95..3.30), upper shaft (3.30..4.02), upper pivot (4.02..4.18)
    s_lo = Cylinder(radius=0.080, height=0.360).move(Location((0, 0, 0.600 + 0.180)))
    s_mid = Cylinder(radius=0.130, height=2.360).move(Location((0, 0, 0.950 + 1.180)))
    s_hi = Cylinder(radius=0.100, height=0.730).move(Location((0, 0, 3.300 + 0.365)))
    s_piv = Cylinder(radius=0.075, height=0.170).move(Location((0, 0, 4.020 + 0.085)))

    # Impulse roller (Z=1.815..1.900 mm, sits cleanly above fork horns Z=1.700..1.800!)
    imp_roller = Cylinder(radius=BALANCE.impulse_roller_radius_mm, height=0.085).move(
        Location((0, 0, 1.815 + 0.0425))
    )

    # Safety roller (Z=1.940..2.080 mm) with crescent passing hollow facing O_pallet (+49.333 deg)
    xp, yp = ESCAPEMENT.o_pallet_xy
    ang_to_pallet = math.atan2(yp, xp)  # +49.333 deg
    saf_roller = Cylinder(radius=BALANCE.safety_roller_radius_mm, height=0.140).move(
        Location((0, 0, 1.940 + 0.070))
    )
    hollow = Cylinder(radius=BALANCE.passing_hollow_radius_mm, height=0.220).move(
        Location((
            BALANCE.safety_roller_radius_mm * math.cos(ang_to_pallet),
            BALANCE.safety_roller_radius_mm * math.sin(ang_to_pallet),
            1.940 + 0.070,
        ))
    )
    saf_roller = saf_roller - hollow

    # Hairspring collet (Z=2.950..3.070 mm, outer R=0.510 mm clearing hairspring inner R=0.550)
    collet = Cylinder(radius=0.510, height=0.120).move(Location((0, 0, 2.950 + 0.060)))

    # Ruby impulse pin hanging downward from impulse roller into fork slot (Z=1.705..1.860)
    pin_x = BALANCE.impulse_pin_orbit_radius_mm * math.cos(ang_to_pallet)
    pin_y = BALANCE.impulse_pin_orbit_radius_mm * math.sin(ang_to_pallet)
    ruby_impulse = Cylinder(radius=0.5 * BALANCE.impulse_pin_diameter_mm - 0.002, height=0.155).move(
        Location((pin_x, pin_y, 1.705 + 0.0775))
    )

    # Cut impulse pin pocket from impulse roller so steel & ruby don't overlap
    staff_rollers = (s_lo + s_mid + s_hi + s_piv + imp_roller + saf_roller + collet) - ruby_impulse

    return {
        "balance_wheel_rim": bw_rim,
        "balance_staff_rollers": staff_rollers,
        "ruby_impulse_jewel": ruby_impulse,
    }


# ---------------------------------------------------------------------------
# 4. Static Breguet Overcoil Hairspring (B-Rep Solid for STEP completeness)
# ---------------------------------------------------------------------------
def build_hairspring_parts() -> Dict[str, Solid]:
    """Build 11-turn Archimedean hairspring with raised Breguet terminal overcoil.

    Included in STEP for 1:1 CAD completeness; Web3D replaces this node with a
    live dynamic breathing procedural ribbon.
    """
    r_in = HAIRSPRING.inner_radius_mm       # 0.550 mm
    r_out = HAIRSPRING.outer_radius_mm      # 2.350 mm
    turns = HAIRSPRING.turns                # 11
    w_rad = HAIRSPRING.wire_radial_thickness_mm  # 0.035 mm
    h_ax = HAIRSPRING.wire_axial_height_mm       # 0.120 mm
    z_flat_mid = 0.5 * (AXIAL.hairspring_flat_coils[0] + AXIAL.hairspring_flat_coils[1])     # 3.010
    z_over_mid = 0.5 * (AXIAL.hairspring_overcoil_plane[0] + AXIAL.hairspring_overcoil_plane[1])  # 3.190

    # Build flat Archimedean spiral (turns - overcoil_rise_turns) as a single clean 2D ribbon extrusion
    flat_turns = turns - HAIRSPRING.overcoil_rise_turns  # 10.35 turns
    n_pts = int(flat_turns * 36)
    outer_pts: List[Tuple[float, float]] = []
    inner_pts: List[Tuple[float, float]] = []
    hw = 0.5 * w_rad
    for i in range(n_pts + 1):
        u = i / n_pts
        theta = u * flat_turns * 2.0 * math.pi
        r = r_in + (r_out - r_in) * u
        c, s = math.cos(theta), math.sin(theta)
        outer_pts.append(((r + hw) * c, (r + hw) * s))
        inner_pts.append(((r - hw) * c, (r - hw) * s))

    ribbon_poly = outer_pts + list(reversed(inner_pts))
    flat_spiral = _extrude_2d_pts(
        ribbon_poly,
        AXIAL.hairspring_flat_coils[0],
        AXIAL.hairspring_flat_coils[1],
    )

    # Build smooth Breguet overcoil knee rising from z_flat_mid to z_over_mid and curving inward
    n_over = 24
    over_path_pts: List[Tuple[float, float, float]] = []
    theta0 = flat_turns * 2.0 * math.pi
    theta1 = turns * 2.0 * math.pi + math.radians(HAIRSPRING.stud_angle_deg)
    for i in range(n_over + 1):
        u = i / n_over
        # Smooth S-curve rise (3u^2 - 2u^3)
        s_rise = u * u * (3.0 - 2.0 * u)
        theta = theta0 + u * (theta1 - theta0)
        r = r_out + (HAIRSPRING.overcoil_terminal_radius_mm - r_out) * s_rise
        z = z_flat_mid + (z_over_mid - z_flat_mid) * s_rise
        over_path_pts.append((r * math.cos(theta), r * math.sin(theta), z))

    path_edge = Edge.make_spline([Vector(*p) for p in over_path_pts])
    path_wire = Wire([path_edge])
    p0 = Vector(*over_path_pts[0])
    t0 = path_edge.tangent_at(0)
    # Local profile plane perpendicular to tangent at start of overcoil
    prof_plane = Plane(origin=p0, z_dir=t0, x_dir=Vector(0, 0, 1))
    prof_face = Face(Wire.make_rect(h_ax, w_rad, plane=prof_plane))
    overcoil = sweep(prof_face, path=path_wire)

    hairspring_solid = flat_spiral + overcoil
    return {"hairspring_coil": hairspring_solid}


# ---------------------------------------------------------------------------
# 5. Static Upper Tourbillon Bar Bridge (Cal. 2160 Black-Polished Rounded Bar)
# ---------------------------------------------------------------------------
def build_upper_bridge_parts() -> Dict[str, Solid]:
    """Build the iconic Vacheron Constantin Cal. 2160 hand-rounded tapered black-polished bar bridge.

    Matches `docs/reference_photos/02_6000t_tourbillon_macro.png`:
    - Tapered arms with elliptical sections radiating from the central
      beveled jewel boss out to petite rounded end feet across the Ø12.00 mm aperture
    - Recessed mirror-polished steel micro-screws on the feet
    - Central 18K gold chaton + crimson synthetic ruby cap jewel.
    """
    z0, z1 = AXIAL.upper_bar_bridge  # 4.050 .. 4.550 mm
    h = z1 - z0                      # 0.500 mm
    z_mid = 0.5 * (z0 + z1)

    foot_x = 5.750                   # span = 13.260 mm across Ø12.00 aperture
    r_foot = 0.880                   # petite sleek rounded mounting feet
    r_boss = 1.240                   # sculpted central shock-setting boss

    # Loft on the local YZ plane. The elliptical sections stay strictly inside
    # the axial envelope without a tangent clipping boolean at the feet.
    def section(x, ry, rz):
        plane = Plane(origin=(x, 0, z_mid), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
        return Wire.make_ellipse(ry, rz, plane=plane)

    right = Solid.make_loft([section(0.90, 0.435, 0.238),
                             section(5.38, 0.245, 0.158)], ruled=True)
    left = right.mirror(Plane.YZ)

    # Sculpted chamfered central boss (stepped upper bevel catching studio light!)
    boss_lo = Cylinder(radius=r_boss, height=h - 0.12).move(Location((0, 0, z0 + 0.5 * (h - 0.12))))
    boss_hi = Cone(bottom_radius=r_boss, top_radius=r_boss - 0.16, height=0.14).move(
        Location((0, 0, z1 - 0.07))
    )
    center_boss = boss_lo + boss_hi

    # Petite rounded beveled mounting feet at x = ±foot_x
    foot_l = (
        Cylinder(radius=r_foot, height=h - 0.14).move(Location((-foot_x, 0, z0 + 0.5 * (h - 0.14))))
        + Cone(bottom_radius=r_foot, top_radius=r_foot - 0.10, height=0.08).move(Location((-foot_x, 0, z0 + h - 0.10)))
    )
    foot_r = (
        Cylinder(radius=r_foot, height=h - 0.14).move(Location((foot_x, 0, z0 + 0.5 * (h - 0.14))))
        + Cone(bottom_radius=r_foot, top_radius=r_foot - 0.10, height=0.08).move(Location((foot_x, 0, z0 + h - 0.10)))
    )

    bridge = center_boss.fuse(left, right, foot_l, foot_r)

    # Central shock-setting bore (Ø1.48 mm top recess, Ø0.44 mm lower pivot clearance)
    top_recess = Cylinder(radius=0.740, height=0.260).move(Location((0, 0, z1 - 0.110)))
    thru_bore = Cylinder(radius=0.220, height=h + 0.3).move(Location((0, 0, z_mid)))
    bridge = bridge - top_recess - thru_bore

    # Subtle micro-screw counterbores on both petite feet
    for sx in (-foot_x, foot_x):
        cb = Cylinder(radius=0.380, height=0.220).move(Location((sx, 0, 4.525)))
        bridge = bridge - cb

    bounds = bridge.bounding_box()
    assert len(bridge.solids()) == 1 and bounds.min.X < -6.6 and bounds.max.X > 6.6, "Incomplete upper bridge"

    # 18K 5N Gold Jewel Chaton ring seated in central recess
    chaton = _ruby_ring_jewel(0.0, 0.0, 4.380, 4.550, r_outer=0.730, r_inner=0.560)

    # Synthetic Ruby Cap & Ring Jewel (Z=4.340..4.580 mm, clears balance upper pivot r=0.075 at Z<=4.19!)
    ruby_cap = Cylinder(radius=0.550, height=0.240).move(Location((0, 0, 4.340 + 0.120)))

    # 2 petite mirror-polished slotted steel mounting micro-screws matching 02_6000t_tourbillon_macro.png
    sc_l = _slotted_screw(-foot_x, 0.0, 4.415, 4.510, head_diameter_mm=0.700, slot_angle_deg=25.0)
    sc_r = _slotted_screw(foot_x, 0.0, 4.415, 4.510, head_diameter_mm=0.700, slot_angle_deg=-25.0)
    bridge_screws = sc_l + sc_r

    return {
        "upper_bridge_bar": bridge,
        "upper_bridge_chaton": chaton,
        "ruby_upper_cap_jewel": ruby_cap,
        "upper_bridge_screws": bridge_screws,
    }
