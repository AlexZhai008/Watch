"""Calibre 2160 Going Train, Mainspring Barrel, Motion Works & Keyless Works B-Rep builders.

Every rotating wheel/pinion sub-assembly is authored strictly in its OWN local
pivot coordinate frame (rotation axis = local +Z at (0, 0, 0)) with analytically
computed mesh phase offsets so every meshing gear pair achieves 0.000 mm^3 overlap
at t=0 and zero tooth slip in real-time Web3D animation.
"""

from __future__ import annotations

import math
from typing import Dict, Tuple

from build123d import Axis, Cylinder, Edge, Face, Location, Solid, Wire, chamfer, extrude, fillet

from cad.horology.gears import (
    build_epicycloidal_wheel,
    build_horological_pinion,
)
from cad.params_full import (
    ENVELOPE,
    FULL_AXIAL,
    KEYLESS,
    MOTION,
    TRAIN,
)


def compute_mesh_phase_rad(
    p_driver: Tuple[float, float],
    p_driven: Tuple[float, float],
    z_driver: int,
    z_driven: int,
    driver_phase_rad: float = 0.0,
) -> float:
    """Compute exact rotation offset (rad) for driven gear so a valley meets driver tooth."""
    alpha = math.atan2(p_driven[1] - p_driver[1], p_driven[0] - p_driver[0])
    pitch_a = 2.0 * math.pi / z_driver
    pitch_b = 2.0 * math.pi / z_driven
    frac_a = (alpha - driver_phase_rad) / pitch_a
    # At contact line (alpha on A, alpha+pi on B), align valley of B to tip of A
    phi_b = (alpha + math.pi) - pitch_b * (0.5 - frac_a)
    # Normalize to [0, pitch_b)
    return phi_b % pitch_b


def _spoked_wheel(
    z: int,
    module_mm: float,
    z_min: float,
    z_max: float,
    rim_inner_r: float,
    hub_r: float,
    bore_r: float,
    spokes: int = 5,
    spoke_w: float = 0.28,
    phase_rad: float = 0.0,
    backlash_mm: float = 0.010,
) -> Solid:
    """Build a classic horological spoked epicycloidal watch wheel around (0, 0)."""
    wheel = build_epicycloidal_wheel(
        z=z,
        module_mm=module_mm,
        z_min=z_min,
        z_max=z_max,
        backlash_mm=backlash_mm,
        addendum_factor=1.02,
        dedendum_factor=1.28,
        ogive_steps=3,
    )
    h = z_max - z_min
    z_mid = 0.5 * (z_min + z_max)

    if rim_inner_r > hub_r + 0.25 and spokes > 0:
        sector = 2.0 * math.pi / spokes
        for i in range(spokes):
            a0 = i * sector
            a1 = (i + 1) * sector
            m_in = math.asin(min(0.92, 0.5 * spoke_w / max(hub_r, 0.2))) + 0.04
            m_out = math.asin(min(0.92, 0.5 * spoke_w / max(rim_inner_r, 0.2))) + 0.02
            ai0, ai1 = a0 + m_in, a1 - m_in
            ao0, ao1 = a0 + m_out, a1 - m_out
            if ai1 <= ai0 + 0.05 or ao1 <= ao0 + 0.05:
                continue
            def point(r, a):
                return (r * math.cos(a), r * math.sin(a), z_min - 0.05)

            mid = (a0 + a1) / 2
            u, v = point(hub_r, ai0), point(hub_r, ai1)
            w, t = point(rim_inner_r, ao1), point(rim_inner_r, ao0)
            window = Face(Wire([
                Edge.make_three_point_arc(u, point(hub_r, mid), v), Edge.make_line(v, w),
                Edge.make_three_point_arc(w, point(rim_inner_r, mid), t), Edge.make_line(t, u),
            ]))
            tool = extrude(window, dir=(0, 0, 1), amount=h + 0.10)
            tool = fillet(tool.edges().filter_by(Axis.Z), radius=0.065)
            wheel = wheel - tool

        # A narrow polished bevel on both sides, strictly inside the dedendum.
        lips = [e for e in wheel.edges() if e.bounding_box().size.Z < 1e-6
                and all(math.hypot(v.X, v.Y) <= rim_inner_r + 1e-6 for v in e.vertices())]
        wheel = chamfer(lips, length=min(0.024, 0.12 * h))

    if bore_r > 0.01:
        wheel = wheel - Cylinder(radius=bore_r, height=h + 0.2).move(Location((0, 0, z_mid)))
    if abs(phase_rad) > 1e-12:
        wheel = wheel.rotate(Axis.Z, math.degrees(phase_rad))
    return wheel


def _pinion_solid(
    z: int,
    module_mm: float,
    z_min: float,
    z_max: float,
    phase_rad: float = 0.0,
    backlash_mm: float = 0.010,
) -> Solid:
    """Build a horological pinion (10-12 leaves) around (0, 0)."""
    return build_horological_pinion(
        z=z,
        module_mm=module_mm,
        z_min=z_min,
        z_max=z_max,
        backlash_mm=backlash_mm,
        phase_offset_rad=phase_rad,
    )


def _stepped_arbor(
    z_bot: float,
    z_top: float,
    r_main: float = 0.16,
    r_pivot: float = 0.095,
    pivot_len: float = 0.28,
) -> Solid:
    """Create a coaxial watch arbor with reduced pivots at top/bottom for ruby jewel seats."""
    z_m0 = z_bot + pivot_len
    z_m1 = z_top - pivot_len
    p_bot = Cylinder(radius=r_pivot, height=pivot_len + 0.02).move(Location((0, 0, z_bot + 0.5 * pivot_len)))
    p_top = Cylinder(radius=r_pivot, height=pivot_len + 0.02).move(Location((0, 0, z_top - 0.5 * pivot_len)))
    mid = Cylinder(radius=r_main, height=max(0.1, z_m1 - z_m0)).move(Location((0, 0, 0.5 * (z_m0 + z_m1))))
    return p_bot + mid + p_top


def build_going_train_groups() -> Dict[str, Dict[str, Solid]]:
    """Build all Going Train, Barrel, Motion Works & Keyless Works sub-assemblies.

    Chain phase offsets backward from Tourbillon Peripheral Ring (phase = 0.0)
    so every single gear mesh in the watch is tooth-into-valley at t = 0!
    """
    ob = TRAIN.o_barrel_xy
    oc = TRAIN.o_center_xy
    o3 = TRAIN.o_third_xy
    o4 = TRAIN.o_fourth_xy
    o5 = TRAIN.o_fifth_xy
    ot = ENVELOPE.tourbillon_center_xy
    om = MOTION.o_minute_wheel_xy
    ok = KEYLESS.o_crown_wheel_xy

    # Compute exact tooth-into-valley phases along the entire chain!
    # Tourbillon peripheral drive ring (Z_cage=120) has phase 0.0 at t=0
    phi_5w = compute_mesh_phase_rad(ot, o5, TRAIN.z_cage, TRAIN.z_fifth, 0.0)
    # On 5th wheel, pinion Z_5p=10 shares arbor with Z_5w=20; align 4th wheel to 5th pinion
    phi_5p = 0.0
    phi_4w = compute_mesh_phase_rad(o5, o4, TRAIN.z_fifth_pinion, TRAIN.z_fourth, phi_5p)
    phi_4p = 0.0
    phi_3w = compute_mesh_phase_rad(o4, o3, TRAIN.z_fourth_pinion, TRAIN.z_third, phi_4p)
    phi_3p = 0.0
    phi_2w = compute_mesh_phase_rad(o3, oc, TRAIN.z_third_pinion, TRAIN.z_center, phi_3p)
    phi_2p = 0.0
    phi_1_barrel = compute_mesh_phase_rad(oc, ob, TRAIN.z_center_pinion, TRAIN.z_barrel, phi_2p)
    # Ratchet (Z=60 at O_barrel) <-> Crown Wheel (Z=30 at O_crown)
    phi_crown = compute_mesh_phase_rad(ob, ok, TRAIN.z_ratchet, KEYLESS.crown_wheel_teeth, 0.0)
    # Motion works: Cannon Pinion (phase 0) -> Minute Wheel -> Minute Pinion (phase 0) -> Hour Wheel
    phi_mw = compute_mesh_phase_rad(oc, om, MOTION.z_cannon_pinion, MOTION.z_minute_wheel, 0.0)
    phi_hw = compute_mesh_phase_rad(om, oc, MOTION.z_minute_pinion, MOTION.z_hour_wheel, 0.0)

    # ------------------------------------------------------------------
    # 1. Mainspring Barrel (at O_barrel = (0, +7.020))
    # ------------------------------------------------------------------
    zb0, zb1 = FULL_AXIAL.barrel_drum_z        # +0.15 .. +2.35
    zt0, zt1 = FULL_AXIAL.barrel_teeth_mesh_z  # +1.95 .. +2.35
    zr0, zr1 = FULL_AXIAL.ratchet_and_crown_z  # -0.42 .. -0.14

    barrel_teeth = build_epicycloidal_wheel(
        z=TRAIN.z_barrel,
        module_mm=TRAIN.m_barrel,
        z_min=zt0,
        z_max=zt1,
        backlash_mm=0.012,
        addendum_factor=0.98,
        dedendum_factor=1.25,
        ogive_steps=3,
    )
    if abs(phi_1_barrel) > 1e-12:
        barrel_teeth = barrel_teeth.rotate(Axis.Z, math.degrees(phi_1_barrel))

    # Smooth cylindrical barrel drum housing below toothed rim (R = 5.95 < R_root=6.07)
    drum_body = Cylinder(radius=5.950, height=zt0 - zb0 + 0.02).move(Location((0, 0, zb0 + 0.5 * (zt0 - zb0))))
    # Subtle decorative sunburst recess on caseback-facing barrel floor
    floor_recess = Cylinder(radius=4.800, height=0.140).move(Location((0, 0, zb0 + 0.05)))
    drum = (barrel_teeth + drum_body) - floor_recess
    drum = drum - Cylinder(radius=0.520, height=(zb1 - zb0) + 0.2).move(Location((0, 0, 0.5 * (zb0 + zb1))))

    # Barrel arbor + caseback-visible steel Ratchet Wheel (Z=60, R=3.60 mm)
    ratchet = _spoked_wheel(
        z=TRAIN.z_ratchet,
        module_mm=TRAIN.m_ratchet,
        z_min=zr0,
        z_max=zr1,
        rim_inner_r=2.85,
        hub_r=1.05,
        bore_r=0.45,
        spokes=0,  # solid sunburst ratchet wheel (authentic Cal. 2160!)
        phase_rad=0.0,
        backlash_mm=0.012,
    )
    # The exposed six-spoke wheel is on the ratchet plane, not on the
    # train bridge. Use the actual centre distance and mesh phase.
    winding = _spoked_wheel(
        TRAIN.z_winding, TRAIN.m_ratchet, zr0, zr1, 2.36, 0.65, 0.19,
        spokes=6, spoke_w=0.145, backlash_mm=0.013,
        phase_rad=compute_mesh_phase_rad(ob, TRAIN.o_winding_xy, TRAIN.z_ratchet, TRAIN.z_winding),
    )
    winding_arbor = Cylinder(0.189,0.40).move(Location((0,0,-0.29)))
    winding_arbor += Cylinder(0.132,0.60).move(Location((0,0,-0.56)))
    # Decorative recessed center cap on ratchet wheel
    ratchet = ratchet - Cylinder(radius=2.60, height=0.06).move(Location((0, 0, zr0 + 0.02)))
    barrel_arbor = (
        Cylinder(radius=0.480, height=zb1 - zr0 + 0.20).move(Location((0, 0, 0.5 * (zr0 + zb1 + 0.20))))
        + Cylinder(radius=0.300, height=0.65).move(Location((0, 0, zr0 - 0.30)))
        + Cylinder(radius=0.300, height=0.60).move(Location((0, 0, zb1 + 0.30)))
    )
    barrel_ratchet_arbor = ratchet + barrel_arbor

    # ------------------------------------------------------------------
    # 2. Center Wheel (at O_center = (0, 0))
    # ------------------------------------------------------------------
    zc0, zc1 = FULL_AXIAL.center_wheel_mesh_z  # +0.05 .. +0.35
    cw_body = _spoked_wheel(
        z=TRAIN.z_center,
        module_mm=TRAIN.m_center,
        z_min=zc0,
        z_max=zc1,
        rim_inner_r=3.20,
        hub_r=0.95,
        bore_r=0.44,
        spokes=5,
        spoke_w=0.32,
        phase_rad=phi_2w,
    )
    cw_pinion = _pinion_solid(
        z=TRAIN.z_center_pinion,
        module_mm=TRAIN.m_barrel,
        z_min=zt0,
        z_max=zt1,
        phase_rad=phi_2p,
        backlash_mm=0.014,
    )
    cw_arbor = _stepped_arbor(z_bot=-0.86, z_top=3.58, r_main=0.42, r_pivot=0.22, pivot_len=0.36)
    cw_pinion_arbor = cw_pinion + cw_arbor

    # ------------------------------------------------------------------
    # 3. 3rd Wheel (at O_third)
    # ------------------------------------------------------------------
    z30, z31 = FULL_AXIAL.third_wheel_mesh_z   # +0.55 .. +0.85
    w3_body = _spoked_wheel(
        z=TRAIN.z_third,
        module_mm=TRAIN.m_third,
        z_min=z30,
        z_max=z31,
        rim_inner_r=2.82,
        hub_r=0.72,
        bore_r=0.22,
        spokes=5,
        spoke_w=0.26,
        phase_rad=phi_3w,
    )
    w3_pinion = _pinion_solid(
        z=TRAIN.z_third_pinion,
        module_mm=TRAIN.m_center,
        z_min=zc0,
        z_max=zc1,
        phase_rad=phi_3p,
        backlash_mm=0.012,
    )
    w3_arbor = _stepped_arbor(z_bot=-0.84, z_top=2.88, r_main=0.20, r_pivot=0.11, pivot_len=0.32)
    w3_pinion_arbor = w3_pinion + w3_arbor

    # ------------------------------------------------------------------
    # 4. 4th Transfer Wheel (at O_fourth)
    # ------------------------------------------------------------------
    z40, z41 = FULL_AXIAL.fourth_wheel_mesh_z  # +1.05 .. +1.35
    w4_body = _spoked_wheel(
        z=TRAIN.z_fourth,
        module_mm=TRAIN.m_fourth,
        z_min=z40,
        z_max=z41,
        rim_inner_r=2.34,
        hub_r=0.68,
        bore_r=0.22,
        spokes=5,
        spoke_w=0.24,
        phase_rad=phi_4w,
    )
    w4_pinion = _pinion_solid(
        z=TRAIN.z_fourth_pinion,
        module_mm=TRAIN.m_third,
        z_min=z30,
        z_max=z31,
        phase_rad=phi_4p,
        backlash_mm=0.012,
    )
    w4_arbor = _stepped_arbor(z_bot=-0.84, z_top=2.88, r_main=0.20, r_pivot=0.11, pivot_len=0.32)
    w4_pinion_arbor = w4_pinion + w4_arbor

    # ------------------------------------------------------------------
    # 5. 5th Cage-Drive Wheel (at O_fifth, meshes Tourbillon Z_cage=120!)
    # ------------------------------------------------------------------
    z50, z51 = FULL_AXIAL.fifth_cage_mesh_z    # +0.55 .. +0.90
    w5_body = _spoked_wheel(
        z=TRAIN.z_fifth,
        module_mm=TRAIN.m_fifth,
        z_min=z50,
        z_max=z51,
        rim_inner_r=0.55,
        hub_r=0.45,
        bore_r=0.22,
        spokes=0,  # compact 20T drive wheel (R=0.95 mm)
        phase_rad=phi_5w,
        backlash_mm=0.012,
    )
    w5_pinion = _pinion_solid(
        z=TRAIN.z_fifth_pinion,
        module_mm=TRAIN.m_fourth,
        z_min=z40,
        z_max=z41,
        phase_rad=phi_5p,
        backlash_mm=0.012,
    )
    w5_arbor = _stepped_arbor(z_bot=-0.84, z_top=2.88, r_main=0.20, r_pivot=0.11, pivot_len=0.32)
    w5_pinion_arbor = w5_pinion + w5_arbor

    # ------------------------------------------------------------------
    # 6. Dial-Side Motion Works (12:1 Exact Reduction)
    # ------------------------------------------------------------------
    za0, za1 = FULL_AXIAL.motion_stage_a_z     # +3.65 .. +3.95
    zb_m0, zb_m1 = FULL_AXIAL.motion_stage_b_z # +4.10 .. +4.40

    # Cannon Pinion (Z=12 at (0,0), plus central minute hand pipe up to Z=+6.18!)
    cp_teeth = _pinion_solid(
        z=MOTION.z_cannon_pinion,
        module_mm=MOTION.m_stage_a,
        z_min=za0,
        z_max=za1,
        phase_rad=0.0,
        backlash_mm=0.012,
    )
    # Minute pipe outer Ø0.76 mm (r=0.38) clears hour pipe inner Ø0.88 mm (r=0.44) by 0.06 mm!
    cp_pipe = Cylinder(radius=0.380, height=FULL_AXIAL.cannon_pipe_z[1] - za0).move(
        Location((0, 0, za0 + 0.5 * (FULL_AXIAL.cannon_pipe_z[1] - za0)))
    )
    cannon_pinion_solid = cp_teeth + cp_pipe

    # Minute Wheel (Z=36, Z=3.65..3.95) + coaxial Minute Pinion (Z=10, Z=4.10..4.40) at O_minute
    mw_gear = _spoked_wheel(
        z=MOTION.z_minute_wheel,
        module_mm=MOTION.m_stage_a,
        z_min=za0,
        z_max=za1,
        rim_inner_r=1.65,
        hub_r=0.65,
        bore_r=0.20,
        spokes=4,
        spoke_w=0.22,
        phase_rad=phi_mw,
        backlash_mm=0.012,
    )
    mp_gear = _pinion_solid(
        z=MOTION.z_minute_pinion,
        module_mm=MOTION.m_stage_b,
        z_min=zb_m0,
        z_max=zb_m1,
        phase_rad=0.0,
        backlash_mm=0.012,
    )
    mw_hub = Cylinder(radius=0.220, height=zb_m1 - za0 + 0.25).move(Location((0, 0, za0 - 0.15 + 0.5 * (zb_m1 - za0 + 0.25))))
    minute_wheel_solid = mw_gear + mp_gear + mw_hub

    # Hour Wheel (Z=40, Z=4.10..4.40) + hollow hour hand pipe (outer Ø1.26, inner Ø0.88, Z=4.10..5.80!)
    hw_gear = _spoked_wheel(
        z=MOTION.z_hour_wheel,
        module_mm=MOTION.m_stage_b,
        z_min=zb_m0,
        z_max=zb_m1,
        rim_inner_r=1.78,
        hub_r=0.80,
        bore_r=0.45,
        spokes=4,
        spoke_w=0.24,
        phase_rad=phi_hw,
        backlash_mm=0.012,
    )
    hp_outer = Cylinder(radius=0.630, height=FULL_AXIAL.hour_pipe_z[1] - zb_m0).move(
        Location((0, 0, zb_m0 + 0.5 * (FULL_AXIAL.hour_pipe_z[1] - zb_m0)))
    )
    hp_inner = Cylinder(radius=0.440, height=(FULL_AXIAL.hour_pipe_z[1] - zb_m0) + 0.3).move(
        Location((0, 0, zb_m0 + 0.5 * (FULL_AXIAL.hour_pipe_z[1] - zb_m0)))
    )
    hour_wheel_solid = (hw_gear + hp_outer) - hp_inner

    # ------------------------------------------------------------------
    # 7. 3 o'clock Keyless Works (Winding Stem, Clutch, Pinion & Crown Wheel)
    # ------------------------------------------------------------------
    sx0, sx1 = KEYLESS.stem_x_start_mm, KEYLESS.stem_x_end_mm
    sz = KEYLESS.stem_z_mm
    stem = (
        Cylinder(radius=KEYLESS.stem_radius_mm, height=sx1 - sx0)
        .rotate(Axis.Y, 90.0)
        .move(Location((0.5 * (sx0 + sx1), 0.0, sz)))
    )
    # Sliding clutch & winding pinion collars along stem (X=10.8..13.4, R<=0.62 clears mainplate Z=2.55 & 4th wheel!)
    sliding_pinion = (
        Cylinder(radius=0.580, height=1.100)
        .rotate(Axis.Y, 90.0)
        .move(Location((11.20, 0.0, sz)))
    )
    winding_pinion = (
        Cylinder(radius=0.620, height=1.050)
        .rotate(Axis.Y, 90.0)
        .move(Location((12.75, 0.0, sz)))
    )
    # Crown wheel (Z=30, R=1.80 mm) at O_crown meshing barrel ratchet at Z=-0.42..-0.14!
    crown_wheel = _spoked_wheel(
        z=KEYLESS.crown_wheel_teeth,
        module_mm=KEYLESS.crown_wheel_module_mm,
        z_min=zr0,
        z_max=zr1,
        rim_inner_r=1.20,
        hub_r=0.55,
        bore_r=0.25,
        spokes=0,
        phase_rad=phi_crown,
        backlash_mm=0.012,
    ).moved(Location((ok[0], ok[1], 0.0)))
    # Barrel Click poised cleanly beside ratchet at upper-left of barrel
    click = Cylinder(radius=0.45, height=zr1 - zr0).move(Location((-3.55, 10.10, 0.5 * (zr0 + zr1))))
    keyless_steel = stem + sliding_pinion + winding_pinion + crown_wheel + click

    return {
        "winding_wheel": {"winding_wheel_body": winding, "winding_arbor": winding_arbor},
        "mainspring_barrel": {
            "barrel_drum": drum,
            "barrel_ratchet_arbor": barrel_ratchet_arbor,
        },
        "center_wheel": {
            "center_wheel_body": cw_body,
            "center_pinion_arbor": cw_pinion_arbor,
        },
        "third_wheel": {
            "third_wheel_body": w3_body,
            "third_pinion_arbor": w3_pinion_arbor,
        },
        "fourth_transfer_wheel": {
            "fourth_wheel_body": w4_body,
            "fourth_pinion_arbor": w4_pinion_arbor,
        },
        "fifth_wheel": {
            "fifth_wheel_body": w5_body,
            "fifth_pinion_arbor": w5_pinion_arbor,
        },
        "cannon_pinion": {
            "cannon_pinion_body": cannon_pinion_solid,
        },
        "minute_wheel": {
            "minute_wheel_body": minute_wheel_solid,
        },
        "hour_wheel": {
            "hour_wheel_body": hour_wheel_solid,
        },
        "keyless_works": {
            "keyless_works_steel": keyless_steel,
        },
    }
