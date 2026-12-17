"""George Daniels Swiss Lever Escapement B-Rep generators (Calibre 2160).

Both sub-assemblies are authored strictly in their OWN local pivot coordinate
frame (rotation axis = local +Z at (0, 0, 0)) for zero-wobble Web3D rotation:
- Escape Wheel + Escape Pinion + Stepped Arbor -> placed at O_escape (2.640, 0, 0)
- Angled Swiss Lever Pallet Fork + Entry/Exit Ruby Stones -> placed at O_pallet
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from build123d import (
    Axis,
    Box,
    Cylinder,
    Face,
    Location,
    Solid,
    Wire,
    extrude,
)

from cad.horology.gears import _extrude_2d_pts, build_horological_pinion
from cad.params import AXIAL, BALANCE, ESCAPEMENT, GEAR


def _rot2d(x: float, y: float, angle_rad: float) -> Tuple[float, float]:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return (x * c - y * s, x * s + y * c)


def _oriented_rect_solid(
    cx: float,
    cy: float,
    length: float,
    width: float,
    angle_rad: float,
    z_min: float,
    z_max: float,
) -> Solid:
    """Create a rectangular prism centered at (cx, cy) oriented along angle_rad."""
    hl, hw = 0.5 * length, 0.5 * width
    local = [(-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw)]
    pts = [(cx + rx, cy + ry) for rx, ry in (_rot2d(x, y, angle_rad) for x, y in local)]
    return _extrude_2d_pts(pts, z_min, z_max)


def build_escape_wheel_solid(
    z_min: float = 1.290,
    z_max: float = 1.510,
    initial_phase_deg: float = 0.0,
) -> Solid:
    """Build 15-tooth George Daniels club-tooth escape wheel around (0, 0).

    Wheel rotates CW (-Z). Each club tooth leans forward (CW) with:
    - Leading locking front face (~12 deg draw rake)
    - Sloped club impulse tip face (~3 deg width)
    - Concave undercut trailing back
    - 3 slender watchmaking spokes & central hub
    """
    z = ESCAPEMENT.escape_teeth
    r_e = ESCAPEMENT.escape_outside_radius_mm
    r_root = ESCAPEMENT.escape_root_radius_mm
    r_rim_in = 1.240
    r_hub = ESCAPEMENT.escape_hub_radius_mm
    pitch_deg = 360.0 / z  # 24.0 deg

    # Build closed CCW perimeter of the 15 club teeth
    pts: List[Tuple[float, float]] = []
    # Tooth local polar profile (angle_offset_deg, radius_mm), strictly non-self-intersecting
    tooth_template = [
        (-11.5, r_root),
        (-3.0, r_root),          # leading root
        (-4.2, 1.720),           # leading locking face mid
        (-5.5, r_e),             # leading club toe (lock/impulse corner)
        (-3.1, r_e - 0.036),     # club heel (2.4 deg slim horological impulse face)
        (-1.4, 1.690),           # undercut trailing back mid
        (2.4, r_root),           # trailing root
        (11.5, r_root),
    ]
    for i in range(z):
        base_deg = i * pitch_deg + initial_phase_deg
        for da_deg, rad in tooth_template:
            a = math.radians(base_deg + da_deg)
            pts.append((rad * math.cos(a), rad * math.sin(a)))

    wheel = _extrude_2d_pts(pts, z_min, z_max)

    # Subtract 3 sector cutouts between hub and rim leaving 3 slender curved-feel tapered spokes
    spokes = ESCAPEMENT.escape_spokes
    spoke_w = ESCAPEMENT.escape_spoke_width_mm
    sector = 2.0 * math.pi / spokes
    for i in range(spokes):
        a0 = i * sector + math.radians(initial_phase_deg)
        a1 = (i + 1) * sector + math.radians(initial_phase_deg)
        m_in = math.asin(min(0.9, 0.5 * spoke_w / r_hub)) + 0.04
        m_out = math.asin(min(0.9, 0.5 * spoke_w / r_rim_in)) + 0.02
        ai0, ai1 = a0 + m_in, a1 - m_in
        ao0, ao1 = a0 + m_out, a1 - m_out

        cpts: List[Tuple[float, float]] = []
        steps = 10
        for k in range(steps + 1):
            ang = ai0 + (ai1 - ai0) * (k / steps)
            cpts.append((r_hub * math.cos(ang), r_hub * math.sin(ang)))
        for k in range(steps + 1):
            ang = ao1 - (ao1 - ao0) * (k / steps)
            cpts.append((r_rim_in * math.cos(ang), r_rim_in * math.sin(ang)))
        wheel = wheel - _extrude_2d_pts(cpts, z_min - 0.05, z_max + 0.05)

    # Center bore for escape arbor
    bore = Cylinder(radius=0.5 * ESCAPEMENT.escape_arbor_diameter_mm - 0.002, height=(z_max - z_min) + 0.2)
    bore = bore.move(Location((0, 0, 0.5 * (z_min + z_max))))
    return wheel - bore


def build_escape_wheel_parts(escape_phase_deg: float = 4.0) -> Dict[str, Solid]:
    """Return local-frame parts for the `escape_wheel` kinematic node."""
    ew_body = build_escape_wheel_solid(z_min=1.290, z_max=1.510, initial_phase_deg=escape_phase_deg)

    # 6-leaf escape pinion at Z = 0.020..0.330 mm (meshes with Fixed 4th Wheel)
    pinion = build_horological_pinion(
        z=GEAR.z_escape_pinion,
        module_mm=GEAR.module_mm,
        z_min=AXIAL.escape_pinion[0],
        z_max=AXIAL.escape_pinion[1],
        backlash_mm=GEAR.backlash_mm,
        phase_offset_rad=GEAR.pinion_phase_offset_rad,
    )

    # Coaxial stepped steel escape arbor (Z = 0.020..2.220 mm, never reaches Balance at Z=2.30)
    r_arbor = 0.5 * ESCAPEMENT.escape_arbor_diameter_mm  # 0.120 mm
    r_pivot = 0.080
    # Lower shaft from pinion through lower carriage jewel
    lower_pivot = Cylinder(radius=r_pivot, height=0.880).move(Location((0, 0, 0.020 + 0.440)))
    # Mid arbor between lower carriage and sub-bridge
    mid_shaft = Cylinder(radius=r_arbor, height=1.240).move(Location((0, 0, 0.900 + 0.620)))
    # Wheel collet seat shoulder
    seat = Cylinder(radius=0.175, height=0.340).move(Location((0, 0, 1.230 + 0.170)))
    # Upper pivot entering escapement sub-bridge ruby jewel (Z=2.15..2.22)
    upper_pivot = Cylinder(radius=r_pivot, height=0.120).move(Location((0, 0, 2.100 + 0.060)))

    arbor_and_pinion = pinion + lower_pivot + mid_shaft + seat + upper_pivot
    return {
        "escape_wheel_body": ew_body,
        "escape_pinion_arbor": arbor_and_pinion,
    }


def build_pallet_fork_parts() -> Dict[str, Solid]:
    """Build Angled Swiss Lever Pallet Fork + Entry/Exit Synthetic Ruby Stones
    strictly in local pivot frame (0, 0, 0) corresponding to O_pallet.
    """
    ang_esc = math.radians(ESCAPEMENT.pallet_to_escape_angle_deg)
    ang_bal = math.radians(ESCAPEMENT.pallet_to_balance_angle_deg)

    z_anc_lo, z_anc_hi = 1.290, 1.510
    z_stone_lo, z_stone_hi = 1.270, 1.530
    z_fork_lo, z_fork_hi = 1.720, 1.900
    z_dart_lo, z_dart_hi = 1.950, 2.060

    r_lock = ESCAPEMENT.pallet_locking_radius_mm  # 1.1258 mm = L_ep * cos(60 deg)
    # Right triangle O_pallet - T - O_escape:
    # Span at O_escape is +/-30 deg (60 deg = 2.5 escape teeth), so at O_pallet the
    # tangent anchor arms lie at +/-60 deg around O_pallet -> O_escape!
    half_span = math.radians(90.0 - 0.5 * ESCAPEMENT.pallet_span_angle_deg)  # 60.0 deg
    ang_entry = ang_esc - half_span
    ang_exit = ang_esc + half_span

    # 1. Central hub & stepped riser connecting anchor plane to fork plane
    hub_anc = Cylinder(radius=0.280, height=z_anc_hi - z_anc_lo).move(
        Location((0, 0, 0.5 * (z_anc_lo + z_anc_hi)))
    )
    hub_riser = Cylinder(radius=0.220, height=z_dart_hi - z_anc_lo).move(
        Location((0, 0, 0.5 * (z_anc_lo + z_dart_hi)))
    )

    # 2. Entry & Exit anchor arms routed to the outer ruby seats (strictly outside R_e = 1.950 mm!)
    inward_entry_ang = ang_entry + math.radians(90.0)  # points straight toward O_escape
    inward_exit_ang = ang_exit - math.radians(90.0)    # points straight toward O_escape
    e_tx, e_ty = r_lock * math.cos(ang_entry), r_lock * math.sin(ang_entry)
    x_tx, x_ty = r_lock * math.cos(ang_exit), r_lock * math.sin(ang_exit)

    seat_out = -0.22  # 0.22 mm outside R_e=1.950 (R=2.17 mm from O_escape -> steel arm never hits teeth!)
    e_sx = e_tx + seat_out * math.cos(inward_entry_ang)
    e_sy = e_ty + seat_out * math.sin(inward_entry_ang)
    x_sx = x_tx + seat_out * math.cos(inward_exit_ang)
    x_sy = x_ty + seat_out * math.sin(inward_exit_ang)

    arm_w = 0.160
    entry_len = math.hypot(e_sx, e_sy)
    entry_ang_arm = math.atan2(e_sy, e_sx)
    exit_len = math.hypot(x_sx, x_sy)
    exit_ang_arm = math.atan2(x_sy, x_sx)

    entry_arm = _oriented_rect_solid(
        0.5 * e_sx, 0.5 * e_sy, entry_len, arm_w, entry_ang_arm, z_anc_lo, z_anc_hi
    )
    exit_arm = _oriented_rect_solid(
        0.5 * x_sx, 0.5 * x_sy, exit_len, arm_w, exit_ang_arm, z_anc_lo, z_anc_hi
    )

    entry_seat = Cylinder(radius=0.145, height=z_anc_hi - z_anc_lo).move(
        Location((e_sx, e_sy, 0.5 * (z_anc_lo + z_anc_hi)))
    )
    exit_seat = Cylinder(radius=0.145, height=z_anc_hi - z_anc_lo).move(
        Location((x_sx, x_sy, 0.5 * (z_anc_lo + z_anc_hi)))
    )

    # 3. Synthetic Ruby Entry & Exit Pallet Stones (true George Daniels engagement)
    # At tangent point (e_tx, e_ty), distance to O_escape is EXACTLY R_e = 1.950 mm.
    # Pallet swing +/-5.25 deg lifts/dips each stone radially by r_lock * sin(5.25 deg) = 0.103 mm.
    # Setting neutral tip radius to ~1.895 mm with authentic 0.095 mm wristwatch ruby stone width:
    #   - Engaged stone at +/-5.25 deg dips to ~1.795 mm (0.155 mm deep lock in tooth space!)
    #   - Disengaged stone lifts to ~1.998 mm (> R_e = 1.950 mm, completely clearing club tips!)
    stone_w = 0.095
    stone_l = 0.340
    stone_entry_ang = inward_entry_ang - math.radians(12.0)  # authentic 12 deg draw angle
    stone_exit_ang = inward_exit_ang + math.radians(12.0)
    shift_out = -0.125  # neutral dmin ~ 1.896 mm; locked ~ 1.795 mm; unlocked ~ 1.998 mm
    ruby_entry = _oriented_rect_solid(
        e_tx + shift_out * math.cos(inward_entry_ang),
        e_ty + shift_out * math.sin(inward_entry_ang),
        stone_l,
        stone_w,
        stone_entry_ang,
        z_stone_lo,
        z_stone_hi,
    )
    ruby_exit = _oriented_rect_solid(
        x_tx + shift_out * math.cos(inward_exit_ang),
        x_ty + shift_out * math.sin(inward_exit_ang),
        stone_l,
        stone_w,
        stone_exit_ang,
        z_stone_lo,
        z_stone_hi,
    )

    # 4. Fork Lever Shaft, Slot & Horns (Z = 1.720..1.900 mm, impulse roller plane)
    # Distance from O_pallet to O_balance is L_bp = 2.750 mm.
    # Impulse pin orbits at r_pin = 0.500 mm from O_balance -> center of slot is at r = 2.250 mm from O_pallet!
    # Impulse roller radius is R_imp = 0.600 mm -> roller edge is at r = 2.150 mm from O_pallet.
    # So fork shaft runs from 0 to 2.02 mm, then splits into two slender fork horns embracing the
    # impulse pin (Ø0.14 mm) with slot width 0.22 mm (0.04 mm clearance per side)!
    shaft_len = 2.020
    fork_shaft = _oriented_rect_solid(
        0.5 * shaft_len * math.cos(ang_bal),
        0.5 * shaft_len * math.sin(ang_bal),
        shaft_len,
        0.220,
        ang_bal,
        z_fork_lo,
        z_fork_hi,
    )

    # Fork head with open U-slot (built in local fork coordinates along +X, then rotated by ang_bal)
    # Slot starts at x = 2.00 mm, ends at x = 2.32 mm, half-width of slot = 0.11 mm (slot = 0.22 mm > 0.14 pin)
    # Outer horn width = 0.24 mm (extends to y = +/- 0.24 mm, cleanly outside R_imp=0.60 at x=2.25?
    # Wait: at distance d from O_balance: x_from_bal = 2.750 - 2.30 = 0.45 mm, y = 0.24 -> r_from_bal = 0.51 mm!
    # CAREFUL: Impulse roller is SOLID cylinder of R_imp = 0.60 mm at Z=1.72..1.90!
    # If impulse roller is solid at Z=1.72..1.90 and impulse pin protrudes BELOW it (or ABOVE it!),
    # wait: in a real Swiss lever, the impulse pin protrudes DOWNWARD from the impulse roller into the fork slot!
    # Let's place Impulse Roller disk at Z=1.82..1.90 mm, Impulse Pin extending DOWN to Z=1.70..1.86 mm,
    # and Fork Horns at Z=1.70..1.80 mm! That is 100% HOROLOGICALLY AUTHENTIC and guarantees
    # ZERO collision between the fork horns and the impulse roller disk at EVERY angle!!
    z_horn_lo, z_horn_hi = 1.700, 1.800
    fork_shaft = _oriented_rect_solid(
        0.5 * shaft_len * math.cos(ang_bal),
        0.5 * shaft_len * math.sin(ang_bal),
        shaft_len,
        0.220,
        ang_bal,
        z_horn_lo,
        z_horn_hi,
    )

    # Build left & right fork horns around the impulse pin slot (x = 1.98..2.34 mm, y = +/- 0.11..0.24 mm)
    left_horn_local = [(1.96, 0.08), (2.33, 0.115), (2.36, 0.22), (2.15, 0.26), (1.96, 0.14)]
    right_horn_local = [(1.96, -0.14), (2.15, -0.26), (2.36, -0.22), (2.33, -0.115), (1.96, -0.08)]
    left_horn = _extrude_2d_pts([_rot2d(x, y, ang_bal) for x, y in left_horn_local], z_horn_lo, z_horn_hi)
    right_horn = _extrude_2d_pts([_rot2d(x, y, ang_bal) for x, y in right_horn_local], z_horn_lo, z_horn_hi)

    # 5. Guard Pin / Dart (Z = 1.950..2.060 mm, safety-roller plane)
    # Rises from fork shaft at x=1.75 mm (well clear of impulse roller R=0.60 which ends at x=2.15 mm!)
    # and extends to x = 2.260 mm (stopping 0.070 mm outside safety roller R_saf = 0.420 mm -> 2.75 - 0.42 = 2.33 mm!)
    dart_riser = _oriented_rect_solid(
        1.78 * math.cos(ang_bal),
        1.78 * math.sin(ang_bal),
        0.24,
        0.16,
        ang_bal,
        z_horn_hi - 0.02,
        z_dart_hi,
    )
    dart_len = 0.56  # from x = 1.70 to x = 2.26
    dart_pin = _oriented_rect_solid(
        1.98 * math.cos(ang_bal),
        1.98 * math.sin(ang_bal),
        dart_len,
        0.090,
        ang_bal,
        z_dart_lo,
        z_dart_hi,
    )

    # 6. Pallet Staff (Z = 0.600..2.220 mm, lower pivot in carriage ruby, upper in sub-bridge ruby)
    staff = Cylinder(radius=0.075, height=1.620).move(Location((0, 0, 0.600 + 0.810)))

    # Fuse steel pallet body and cut out pockets for ruby stones so steel & ruby don't overlap!
    steel_body = (
        hub_anc
        + hub_riser
        + entry_arm
        + exit_arm
        + entry_seat
        + exit_seat
        + fork_shaft
        + left_horn
        + right_horn
        + dart_riser
        + dart_pin
        + staff
    )
    # Subtract stone volumes from steel anchor body for exact zero-interference B-Rep fit
    steel_body = steel_body - ruby_entry - ruby_exit

    return {
        "pallet_fork_body": steel_body,
        "ruby_pallet_entry": ruby_entry,
        "ruby_pallet_exit": ruby_exit,
    }
