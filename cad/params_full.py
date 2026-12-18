"""Single-source-of-truth 1:1 mm parametric specification for the COMPLETE
Vacheron Constantin Traditionnelle Tourbillon Ref. 6000T/000R-B346 (Calibre 2160).

Shared Global Datum (1.0 CAD unit = 1.0 mm):
- Origin (0, 0, 0): Watch & hands center axis; Z=0.000 is the Fixed 4th Wheel bottom plane.
- +Y = 12 o'clock, +X = 3 o'clock, +Z = toward dial / front sapphire, -Z = toward caseback.
- Tourbillon Core Center (6 o'clock): O_tourb = (0.000, -8.380, 0.000).
- Movement Envelope: Ø31.000 mm (R <= 15.500 mm) x 5.650 mm (Z in [-1.100, +4.550 mm]).
  (Center hands pipes extend up to Z=+6.15 mm at r<=0.65 mm; 3 o'clock winding stem exits
   along +X to X=+20.20 mm at Y=0.00, Z=+1.850 mm.)

Rotation Sign Convention (viewed from dial +Z looking toward -Z):
- Clockwise (CW) = NEGATIVE around +Z (-1).
- Counter-Clockwise (CCW) = POSITIVE around +Z (+1).

Exact Going Train Closure (60.000000:1 from Center Wheel to 60-second Tourbillon Cage):
  Barrel (Z1=96, CCW 1 rev/8h) -> Center Pinion (Z2p=12, CW 1 rev/h)
  Center Wheel (Z2=80, CW 1 rev/h) -> 3rd Pinion (Z3p=10, CCW 8 rev/h)
  3rd Wheel (Z3=75, CCW 8 rev/h) -> 4th Pinion (Z4p=10, CW 60 rev/h = 1.000 rpm)
  4th Transfer Wheel (Z4w=60, CW 1 rpm) -> 5th Pinion (Z5p=10, CCW 6.000 rpm)
  5th Cage-Drive Wheel (Z5w=20, CCW 6 rpm) -> Tourbillon Peripheral Ring (Z_cage=120, CW 1.000 rpm!)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Tuple

from cad.params import AXIAL as P1_AXIAL
from cad.params import CAGE as P1_CAGE
from cad.params import CALIBER


def _circle_circle_intersection(
    p0: Tuple[float, float],
    r0: float,
    p1: Tuple[float, float],
    r1: float,
    pick_right: bool = True,
) -> Tuple[float, float]:
    """Exact intersection of circles (p0, r0) and (p1, r1)."""
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    d = math.hypot(dx, dy)
    if d > r0 + r1 + 1e-9 or d < abs(r0 - r1) - 1e-9 or d < 1e-12:
        raise ValueError(f"Circles do not intersect: d={d:.6f}, r0={r0:.6f}, r1={r1:.6f}")
    a = (r0 * r0 - r1 * r1 + d * d) / (2.0 * d)
    h = math.sqrt(max(0.0, r0 * r0 - a * a))
    mx = p0[0] + a * dx / d
    my = p0[1] + a * dy / d
    # Perpendicular vector (-dy/d, dx/d)
    rx = -dy * (h / d)
    ry = dx * (h / d)
    cand_a = (mx + rx, my + ry)
    cand_b = (mx - rx, my - ry)
    if pick_right:
        return cand_a if cand_a[0] >= cand_b[0] else cand_b
    return cand_a if cand_a[0] < cand_b[0] else cand_b


# ---------------------------------------------------------------------------
# 1. Global Movement Envelope & Tourbillon Placement
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class MovementEnvelope:
    diameter_mm: float = 31.000
    radius_mm: float = 15.500
    z_min_mm: float = -1.100
    z_max_mm: float = 4.550
    tourbillon_center_xy: Tuple[float, float] = (0.000, -8.380)
    tourbillon_aperture_diameter_mm: float = 12.000

    # Phase 2 upgraded tourbillon peripheral drive ring (same Ø11.400 pitch circle, exact 60:1 closure!)
    cage_drive_teeth: int = 120
    cage_drive_module_mm: float = 0.095        # 120 * 0.095 / 2 = 5.700 mm exact!


# ---------------------------------------------------------------------------
# 2. Exact Calibre 2160 Going Train Specification
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GoingTrainSpec:
    # Stage 1: Mainspring Barrel <-> Center Pinion (8:1 -> 80h PR at 10 barrel turns)
    z_barrel: int = 96
    z_center_pinion: int = 12
    m_barrel: float = 0.130                    # R1=6.240, R2p=0.780 -> a=7.020 mm

    # Stage 2: Center Wheel <-> 3rd Pinion (8:1)
    z_center: int = 80
    z_third_pinion: int = 10
    m_center: float = 0.095                    # R2=3.800, R3p=0.475 -> a=4.275 mm

    # Stage 3: 3rd Wheel <-> 4th Transfer Pinion (7.5:1)
    z_third: int = 75
    z_fourth_pinion: int = 10
    m_third: float = 0.090                     # R3=3.375, R4p=0.450 -> a=3.825 mm

    # Stage 4: 4th Transfer Wheel <-> 5th Cage-Drive Pinion (6:1)
    z_fourth: int = 60
    z_fifth_pinion: int = 10
    m_fourth: float = 0.095                    # R4w=2.850, R5p=0.475 -> a=3.325 mm

    # Stage 5: 5th Cage-Drive Wheel <-> Tourbillon Peripheral Ring (1:6)
    z_fifth: int = 20
    z_cage: int = 120
    m_fifth: float = 0.095                     # R5w=0.950, R_cage=5.700 -> a=6.650 mm

    # Barrel Ratchet Wheel (caseback visible under sculpted barrel bridge)
    z_ratchet: int = 60
    m_ratchet: float = 0.120                   # R_ratchet = 3.600 mm

    # Reconstruction of the spoked winding wheel exposed at the right rear.
    z_winding: int = 46

    @property
    def o_winding_xy(self) -> Tuple[float,float]:
        d = (self.z_ratchet + self.z_winding)*self.m_ratchet/2
        a = math.radians(203)
        return (d*math.cos(a), self.a_barrel_center+d*math.sin(a))

    @property
    def ratio_winding_to_cage(self) -> float:
        return -self.ratio_barrel_to_cage*self.z_ratchet/self.z_winding

    # Angular placement choices along right-hand showcase arc (deg)
    # The open train is to the right in the rear view (crown on the left).
    third_angle_from_center_deg: float = 164.0
    fifth_angle_from_tourb_deg: float = 146.0

    @property
    def r_barrel(self) -> float:
        return 0.5 * self.m_barrel * self.z_barrel  # 6.240

    @property
    def r_center_pinion(self) -> float:
        return 0.5 * self.m_barrel * self.z_center_pinion  # 0.780

    @property
    def a_barrel_center(self) -> float:
        return self.r_barrel + self.r_center_pinion  # 7.020

    @property
    def r_center(self) -> float:
        return 0.5 * self.m_center * self.z_center  # 3.800

    @property
    def r_third_pinion(self) -> float:
        return 0.5 * self.m_center * self.z_third_pinion  # 0.475

    @property
    def a_center_third(self) -> float:
        return self.r_center + self.r_third_pinion  # 4.275

    @property
    def r_third(self) -> float:
        return 0.5 * self.m_third * self.z_third  # 3.375

    @property
    def r_fourth_pinion(self) -> float:
        return 0.5 * self.m_third * self.z_fourth_pinion  # 0.450

    @property
    def a_third_fourth(self) -> float:
        return self.r_third + self.r_fourth_pinion  # 3.825

    @property
    def r_fourth(self) -> float:
        return 0.5 * self.m_fourth * self.z_fourth  # 2.850

    @property
    def r_fifth_pinion(self) -> float:
        return 0.5 * self.m_fourth * self.z_fifth_pinion  # 0.475

    @property
    def a_fourth_fifth(self) -> float:
        return self.r_fourth + self.r_fifth_pinion  # 3.325

    @property
    def r_fifth(self) -> float:
        return 0.5 * self.m_fifth * self.z_fifth  # 0.950

    @property
    def r_cage(self) -> float:
        return 0.5 * self.m_fifth * self.z_cage  # 5.700

    @property
    def a_fifth_cage(self) -> float:
        return self.r_fifth + self.r_cage  # 6.650

    # Exact solved XY pivot coordinates
    @property
    def o_barrel_xy(self) -> Tuple[float, float]:
        return (0.000, self.a_barrel_center)  # (0.000, +7.020)

    @property
    def o_center_xy(self) -> Tuple[float, float]:
        return (0.000, 0.000)

    @property
    def o_third_xy(self) -> Tuple[float, float]:
        ang = math.radians(self.third_angle_from_center_deg)
        return (self.a_center_third * math.cos(ang), self.a_center_third * math.sin(ang))

    @property
    def o_fifth_xy(self) -> Tuple[float, float]:
        tx, ty = ENVELOPE.tourbillon_center_xy
        ang = math.radians(self.fifth_angle_from_tourb_deg)
        return (tx + self.a_fifth_cage * math.cos(ang), ty + self.a_fifth_cage * math.sin(ang))

    @property
    def o_fourth_xy(self) -> Tuple[float, float]:
        return _circle_circle_intersection(
            self.o_third_xy, self.a_third_fourth,
            self.o_fifth_xy, self.a_fourth_fifth,
            pick_right=False,
        )

    # Exact kinematic ratios relative to tourbillon cage (cage = +1.0, CW=-Z)
    # Signed so omega_part = ratio_to_cage * omega_cage (positive = same CW dir, negative = CCW)
    @property
    def ratio_fifth_to_cage(self) -> float:
        return -(self.z_cage / self.z_fifth)  # -6.0 (CCW)

    @property
    def ratio_fourth_to_cage(self) -> float:
        return -self.ratio_fifth_to_cage * (self.z_fifth_pinion / self.z_fourth)  # +1.0 (CW)

    @property
    def ratio_third_to_cage(self) -> float:
        return -self.ratio_fourth_to_cage * (self.z_fourth_pinion / self.z_third)  # -2/15 = -1/7.5 (CCW)

    @property
    def ratio_center_to_cage(self) -> float:
        return -self.ratio_third_to_cage * (self.z_third_pinion / self.z_center)  # +1/60 (CW = 1 rev/hr!)

    @property
    def ratio_barrel_to_cage(self) -> float:
        return -self.ratio_center_to_cage * (self.z_center_pinion / self.z_barrel)  # -1/480 (CCW = 1 rev/8hr!)


# ---------------------------------------------------------------------------
# 3. Motion Works (Exact 12:1 Hour / Minute Reduction on Dial Side)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class MotionWorksSpec:
    # Stage A: Cannon Pinion (CW 1 rev/hr) -> Minute Wheel (CCW 1/3 rev/hr)
    z_cannon_pinion: int = 12
    z_minute_wheel: int = 36
    m_stage_a: float = 0.120                   # R_cp=0.720, R_mw=2.160 -> a=2.880 mm

    # Stage B: Minute Pinion (coaxial) -> Hour Wheel (CW 1 rev/12 hr)
    # Exact module m_stage_b = 2 * 2.880 / (10 + 40) = 0.1152 mm -> same a = 2.880 mm!
    z_minute_pinion: int = 10
    z_hour_wheel: int = 40
    m_stage_b: float = 0.1152                  # R_mp=0.576, R_hw=2.304 -> a=2.880 mm

    # Place Minute Wheel at 10 o'clock (150 deg) so it has massive clearance from 6 o'clock tourbillon!
    minute_wheel_angle_deg: float = 150.0

    @property
    def center_distance_mm(self) -> float:
        return 0.5 * self.m_stage_a * (self.z_cannon_pinion + self.z_minute_wheel)  # 2.880

    @property
    def o_minute_wheel_xy(self) -> Tuple[float, float]:
        ang = math.radians(self.minute_wheel_angle_deg)
        return (self.center_distance_mm * math.cos(ang), self.center_distance_mm * math.sin(ang))

    @property
    def ratio_minute_wheel_to_cage(self) -> float:
        return -(1.0 / 60.0) * (self.z_cannon_pinion / self.z_minute_wheel)  # -1/180 (CCW 1/3 rev/hr)

    @property
    def ratio_hour_wheel_to_cage(self) -> float:
        return (1.0 / 60.0) * (self.z_cannon_pinion / self.z_minute_wheel) * (self.z_minute_pinion / self.z_hour_wheel)  # +1/720 (CW 1 rev/12 hr)


# ---------------------------------------------------------------------------
# 4. 3 o'clock Keyless Works & 22K Gold Peripheral Rotor
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class KeylessSpec:
    stem_z_mm: float = 1.850
    stem_x_start_mm: float = 10.350
    stem_x_end_mm: float = 20.200              # engages crown at X=+21.40 mm
    stem_radius_mm: float = 0.420
    crown_wheel_teeth: int = 30
    crown_wheel_module_mm: float = 0.120       # R_cw = 1.800 mm, meshes barrel ratchet (R=3.600) at a=5.400 mm

    @property
    def o_crown_wheel_xy(self) -> Tuple[float, float]:
        # Placed on upper-right edge of barrel ratchet (a = 3.600 + 1.800 = 5.400 mm from O_barrel)
        bx, by = TRAIN.o_barrel_xy
        ang = math.radians(-18.0)              # right-below barrel center -> (~5.13, +5.35)
        a = 0.5 * TRAIN.m_ratchet * TRAIN.z_ratchet + 0.5 * self.crown_wheel_module_mm * self.crown_wheel_teeth
        return (bx + a * math.cos(ang), by + a * math.sin(ang))


@dataclass(frozen=True)
class PeripheralRotorSpec:
    outer_radius_mm: float = 15.400            # Ø30.80 mm (0.10 mm inside Ø31.00 movement)
    inner_radius_mm: float = 13.800            # Ø27.60 mm (0.30 mm outside Ø27.00 bridges)
    mass_arc_deg: float = 170.0
    mass_center_angle_deg: float = 275.0       # resting pose inferred from rear photograph
    guide_roller_count: int = 3
    guide_roller_angles_deg: Tuple[float, float, float] = (60.0, 180.0, 300.0)
    guide_roller_orbit_radius_mm: float = 13.420
    guide_roller_radius_mm: float = 0.360      # rolls cleanly against R_in=13.80 (0.02 mm clearance)
    auto_winding_pinion_teeth: int = 14
    auto_winding_pinion_module_mm: float = 0.100  # R = 0.700 mm


# ---------------------------------------------------------------------------
# 5. Master Phase 2 Axial Stack-Up Table (ALL layers >= 0.06 mm clearance!)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class FullAxialStack:
    # Caseback bridges & peripheral rotor
    bridges_z: Tuple[float, float] = (-1.050, -0.520)
    ratchet_and_crown_z: Tuple[float, float] = (-0.420, -0.140)
    rotor_mass_z: Tuple[float, float] = (-0.950, +0.050)
    rotor_ring_z: Tuple[float, float] = (+0.050, +0.350)

    # Going train non-overlapping Z planes
    center_wheel_mesh_z: Tuple[float, float] = (+0.050, +0.350)      # Z2 (80T) <-> Z3p (10T); BELOW tourb cage (0.55)!
    third_wheel_mesh_z: Tuple[float, float] = (+0.550, +0.850)       # Z3 (75T) <-> Z4p (10T); outside tourb aperture!
    fifth_cage_mesh_z: Tuple[float, float] = (+0.550, +0.900)        # Z5w (20T) <-> Z_cage (120T) exact plane!
    fourth_wheel_mesh_z: Tuple[float, float] = (+1.050, +1.350)      # Z4w (60T) <-> Z5p (10T)
    barrel_drum_z: Tuple[float, float] = (+1.050, +2.350)            # Mainspring barrel drum at (0, +7.02), clear of center/3rd!
    barrel_teeth_mesh_z: Tuple[float, float] = (+1.950, +2.350)      # Z1 (96T) <-> Z2p (12T)

    # Mainplate chassis (dial-side structural plate with Ø12.00 tourbillon aperture)
    mainplate_z: Tuple[float, float] = (+2.550, +3.450)

    # Motion works on dial side of mainplate (below Dial Z=+4.720)
    motion_stage_a_z: Tuple[float, float] = (+3.650, +3.950)         # Cannon Pinion <-> Minute Wheel
    motion_stage_b_z: Tuple[float, float] = (+4.100, +4.400)         # Minute Pinion <-> Hour Wheel

    # Hands mounting pipes (pass cleanly through Dial Ø2.00 bore at Z=+4.72..+5.12)
    hour_pipe_z: Tuple[float, float] = (+4.100, +5.800)              # outer Ø1.26 mm (fits Ø1.30 hour hand bore)
    cannon_pipe_z: Tuple[float, float] = (+0.050, +6.180)            # outer Ø0.76 mm (fits Ø0.80 minute hand bore)


# Exploded view Z-vectors (mm) for full watch layers
FULL_EXPLODE_VECTORS_MM: Dict[str, Tuple[float, float, float]] = {
    "crystal_back":        (0.0, 0.0, -18.0),
    "case_caseback":       (0.0, 0.0, -14.5),
    "peripheral_rotor":    (0.0, 0.0, -10.5),
    "bridges":             (0.0, 0.0,  -7.2),
    "barrel_ratchet":      (0.0, 0.0,  -4.2),
    "going_train":         (0.0, 0.0,  -2.2),
    "fixed_fourth_wheel":  (0.0, 0.0,  -3.2),
    "tourbillon_cage":     (0.0, 0.0,   0.0),
    "escape_wheel":        (0.0, 0.0,  -1.4),
    "pallet_fork":         (0.0, 0.0,   0.8),
    "balance_wheel":       (0.0, 0.0,   2.4),
    "hairspring":          (0.0, 0.0,   3.6),
    "upper_bridge":        (0.0, 0.0,   5.2),
    "mainplate":           (0.0, 0.0,   2.2),
    "motion_works":        (0.0, 0.0,   5.8),
    "keyless_works":       (4.5, 0.0,   1.2),
    "case_midcase":        (0.0, 0.0,   0.0),
    "case_crown":          (6.5, 0.0,   0.0),
    "dial":                (0.0, 0.0,   9.2),
    "hour_hand":           (0.0, 0.0,  11.6),
    "minute_hand":         (0.0, 0.0,  13.4),
    "case_bezel":          (0.0, 0.0,  15.6),
    "crystal_front":       (0.0, 0.0,  18.8),
}


ENVELOPE = MovementEnvelope()
TRAIN = GoingTrainSpec()
MOTION = MotionWorksSpec()
KEYLESS = KeylessSpec()
ROTOR = PeripheralRotorSpec()
FULL_AXIAL = FullAxialStack()


def assert_full_movement_invariants() -> None:
    """Validate all Phase 2 closed-form gear center distances, ratios, and envelope clearances."""
    # 1. Exact 60.000000:1 going train closure & 12.000000:1 motion works
    assert math.isclose(TRAIN.ratio_center_to_cage, 1.0 / 60.0, rel_tol=1e-12)
    assert math.isclose(TRAIN.ratio_barrel_to_cage, -1.0 / 480.0, rel_tol=1e-12)
    assert math.isclose(TRAIN.ratio_fourth_to_cage, 1.0, rel_tol=1e-12)
    assert math.isclose(TRAIN.ratio_fifth_to_cage, -6.0, rel_tol=1e-12)
    assert math.isclose(MOTION.ratio_hour_wheel_to_cage, 1.0 / 720.0, rel_tol=1e-12)

    # 2. Exact center distances for every gear mesh pair
    ob = TRAIN.o_barrel_xy
    oc = TRAIN.o_center_xy
    o3 = TRAIN.o_third_xy
    o4 = TRAIN.o_fourth_xy
    o5 = TRAIN.o_fifth_xy
    ot = ENVELOPE.tourbillon_center_xy
    om = MOTION.o_minute_wheel_xy

    assert math.isclose(math.hypot(ob[0] - oc[0], ob[1] - oc[1]), TRAIN.a_barrel_center, abs_tol=1e-9)
    assert math.isclose(math.hypot(o3[0] - oc[0], o3[1] - oc[1]), TRAIN.a_center_third, abs_tol=1e-9)
    assert math.isclose(math.hypot(o4[0] - o3[0], o4[1] - o3[1]), TRAIN.a_third_fourth, abs_tol=1e-9)
    assert math.isclose(math.hypot(o5[0] - o4[0], o5[1] - o4[1]), TRAIN.a_fourth_fifth, abs_tol=1e-9)
    assert math.isclose(math.hypot(o5[0] - ot[0], o5[1] - ot[1]), TRAIN.a_fifth_cage, abs_tol=1e-9)
    assert math.isclose(math.hypot(om[0], om[1]), MOTION.center_distance_mm, abs_tol=1e-9)
    assert math.isclose(
        0.5 * MOTION.m_stage_b * (MOTION.z_minute_pinion + MOTION.z_hour_wheel),
        MOTION.center_distance_mm,
        abs_tol=1e-9,
    )

    # 3. Radial envelope clearance inside Peripheral Rotor inner track (R_in = 13.800 mm)
    wheels_r = [
        ("barrel", ob, TRAIN.r_barrel + 1.1 * TRAIN.m_barrel),
        ("center", oc, TRAIN.r_center + 1.1 * TRAIN.m_center),
        ("third", o3, TRAIN.r_third + 1.1 * TRAIN.m_third),
        ("fourth", o4, TRAIN.r_fourth + 1.1 * TRAIN.m_fourth),
        ("fifth", o5, TRAIN.r_fifth + 1.1 * TRAIN.m_fifth),
        ("winding", TRAIN.o_winding_xy, TRAIN.m_ratchet * (TRAIN.z_winding/2+1.1)),
        ("minute_wheel", om, 0.5 * MOTION.m_stage_a * MOTION.z_minute_wheel + 0.14),
    ]
    for name, (wx, wy), r_out in wheels_r:
        max_r = math.hypot(wx, wy) + r_out
        assert max_r < ROTOR.inner_radius_mm - 0.10, (
            f"Wheel {name} reaches R={max_r:.3f} mm (exceeds rotor clearance {ROTOR.inner_radius_mm - 0.10:.3f} mm)"
        )

    # The drive ring overhangs the rear rotor in XY, on a higher axial plane.
    assert FULL_AXIAL.fifth_cage_mesh_z[0] - FULL_AXIAL.rotor_ring_z[1] >= 0.10
    assert math.hypot(*ot) + TRAIN.r_cage + 1.1 * TRAIN.m_fifth < ENVELOPE.radius_mm - 0.10
    # 4. Critical non-mating radial clearances
    # Barrel drum vs 3rd pinion shaft
    d_b_3 = math.hypot(o3[0] - ob[0], o3[1] - ob[1])
    assert d_b_3 > (TRAIN.r_barrel + 0.15) + (TRAIN.r_third_pinion + 0.10), f"Barrel <-> 3rd pinion too close: {d_b_3:.3f}"
    # 3rd wheel & 4th wheel strictly outside Ø12.00 tourbillon aperture
    d_3_t = math.hypot(o3[0] - ot[0], o3[1] - ot[1])
    d_4_t = math.hypot(o4[0] - ot[0], o4[1] - ot[1])
    assert d_3_t > (TRAIN.r_third + 0.10) + 6.000, f"3rd wheel invades tourbillon aperture: d={d_3_t:.3f}"
    assert d_4_t > (TRAIN.r_fourth + 0.10) + 6.000, f"4th wheel invades tourbillon aperture: d={d_4_t:.3f}"
    # 3rd wheel vs 5th wheel (both near Z=0.55..0.90)
    d_3_5 = math.hypot(o3[0] - o5[0], o3[1] - o5[1])
    assert d_3_5 > (TRAIN.r_third + 0.10) + (TRAIN.r_fifth + 0.10) + 0.20, f"3rd <-> 5th wheel too close: {d_3_5:.3f}"


if __name__ == "__main__":
    assert_full_movement_invariants()
    print(f"[OK] {CALIBER.brand} {CALIBER.caliber} Phase 2 FULL movement invariants verified!")
    print(f"  O_barrel = {tuple(round(v, 4) for v in TRAIN.o_barrel_xy)}")
    print(f"  O_center = {tuple(round(v, 4) for v in TRAIN.o_center_xy)}")
    print(f"  O_third  = {tuple(round(v, 4) for v in TRAIN.o_third_xy)}")
    print(f"  O_fourth = {tuple(round(v, 4) for v in TRAIN.o_fourth_xy)}")
    print(f"  O_fifth  = {tuple(round(v, 4) for v in TRAIN.o_fifth_xy)}")
    print(f"  O_tourb  = {ENVELOPE.tourbillon_center_xy}")
    print(f"  O_minute = {tuple(round(v, 4) for v in MOTION.o_minute_wheel_xy)}")
    print(f"  O_crown  = {tuple(round(v, 4) for v in KEYLESS.o_crown_wheel_xy)}")
