"""Single-source-of-truth 1:1 mm parametric specification for the
Vacheron Constantin Traditionnelle Tourbillon Ref. 6000T/000R-B346 (Calibre 2160).

All linear dimensions are in millimeters (1.0 CAD unit = 1.0 mm).
All angles are explicitly suffixed `_deg` or `_rad`.

Coordinate Convention:
- Origin (0, 0, 0): Coaxial tourbillon cage & balance axis on the bottom plane
  of the Fixed 4th Wheel (Phase 1 local datum).
- +Z: Toward dial / sapphire crystal.
- -Z: Toward caseback.
- Rotation sign: Viewed from the dial side (+Z looking toward -Z), clockwise
  (CW) rotation is NEGATIVE around +Z.

Planetary Lockstep Sign Convention (Willis Equation):
- Fixed 4th Wheel is stationary (omega_4 = 0).
- Escape Pinion (Z_ep = 6) rolls around the exterior of Fixed 4th Wheel (Z_4 = 60).
- Therefore, relative to the tourbillon cage:
      omega_escape_rel = +(Z_4 / Z_ep) * omega_cage = +10.0 * omega_cage
  Both the cage and the escape wheel (in cage-local coordinates) rotate CW
  (negative around +Z) in exact 10:1 phase lock.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Tuple


# ---------------------------------------------------------------------------
# 1. Caliber Reference & Horological Timing (Calibre 2160)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CaliberSpec:
    brand: str = "Vacheron Constantin"
    model: str = "Traditionnelle Tourbillon"
    reference: str = "6000T/000R-B346"
    caliber: str = "Calibre 2160"
    unit: str = "mm"

    # Full watch reference envelope (Phase 2)
    movement_diameter_mm: float = 31.000
    movement_thickness_mm: float = 5.650
    case_diameter_mm: float = 41.000
    case_thickness_mm: float = 10.400
    aperture_diameter_mm: float = 12.000

    # Timing & beat rate
    frequency_hz: float = 2.5                 # 18,000 vph
    vph: int = 18000
    beats_per_second: float = 5.0             # 2 * frequency_hz
    beat_period_s: float = 0.200              # 1 / beats_per_second
    tourbillon_period_s: float = 60.000       # 1.000 rpm (60-second small seconds)
    cage_direction: int = -1                  # -1 = CW viewed from dial (+Z)


# ---------------------------------------------------------------------------
# 2. Planetary Gear Train (Fixed 4th Wheel <-> Escape Pinion)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PlanetaryGearSpec:
    # Fixed 4th Wheel (stationary sun wheel)
    z_fourth: int = 60
    # Escape Pinion (planet pinion coaxial with escape wheel)
    z_escape_pinion: int = 6
    module_mm: float = 0.080
    pressure_angle_deg: float = 20.0          # fallback for involute helpers
    backlash_mm: float = 0.006                # circumferential tooth clearance

    # Fixed 4th Wheel geometry
    fourth_bore_diameter_mm: float = 1.600    # clears lower cage pivot hub (Ø1.10 mm)
    fourth_hub_outer_diameter_mm: float = 2.600
    fourth_rim_inner_radius_mm: float = 1.950
    fourth_spokes: int = 5
    fourth_spoke_width_mm: float = 0.240

    # Escape Pinion geometry
    pinion_bore_diameter_mm: float = 0.240    # press-fit onto escape arbor (Ø0.24 mm)

    @property
    def ratio_escape_to_cage(self) -> float:
        return self.z_fourth / self.z_escape_pinion  # 10.0 exact

    @property
    def r_pitch_fourth_mm(self) -> float:
        return 0.5 * self.module_mm * self.z_fourth  # 2.400 mm

    @property
    def r_pitch_pinion_mm(self) -> float:
        return 0.5 * self.module_mm * self.z_escape_pinion  # 0.240 mm

    @property
    def center_distance_mm(self) -> float:
        return self.r_pitch_fourth_mm + self.r_pitch_pinion_mm  # 2.640 mm

    @property
    def pinion_phase_offset_rad(self) -> float:
        # At t=0, Fixed 4th Wheel has a tooth centered on +X (0 rad).
        # Pinion faces -X (pi rad); half-pitch shift aligns a valley to +X tooth.
        return math.pi / self.z_escape_pinion  # 30 deg = pi/6 rad


# ---------------------------------------------------------------------------
# 3. Swiss Lever Escapement Triangle (Cage Local Frame, Origin = Balance Axis)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class EscapementSpec:
    escape_teeth: int = 15
    escape_outside_radius_mm: float = 1.950        # Ø3.900 mm
    escape_root_radius_mm: float = 1.480
    escape_hub_radius_mm: float = 0.420
    escape_spokes: int = 3
    escape_spoke_width_mm: float = 0.160
    escape_arbor_diameter_mm: float = 0.240

    # George Daniels club-tooth angles
    club_tooth_impulse_face_deg: float = 24.0
    club_tooth_draw_angle_deg: float = 12.0
    club_tooth_tip_width_deg: float = 2.8

    # Exact center distances in cage local XY frame
    # O_balance = (0.0, 0.0)
    # O_escape  = (2.640, 0.0)
    # L_ep      = R_e / cos(30 deg) = 2.2516660498... mm (3-tooth / 60 deg span)
    # L_bp      = 2.750 mm
    pallet_span_angle_deg: float = 60.0            # 2.5 tooth pitches on 15-tooth wheel
    l_balance_to_pallet_mm: float = 2.750

    # Pallet fork & ruby stones
    pallet_stone_width_mm: float = 0.160
    pallet_stone_length_mm: float = 0.520
    pallet_lift_deg: float = 10.5                  # total pallet swing (+/- 5.25 deg)
    pallet_staff_diameter_mm: float = 0.200
    pallet_hub_radius_mm: float = 0.300
    banking_pin_radius_mm: float = 0.090

    # Stepping law ratios within the balance lift window
    balance_lift_deg: float = 50.0                 # +/- 25.0 deg around zero crossing
    lock_ratio: float = 0.12                       # unlock fraction of lift window
    impulse_ratio: float = 0.72                    # impulse transfer fraction
    drop_ratio: float = 0.16                       # drop onto opposite stone fraction

    @property
    def o_balance_xy(self) -> Tuple[float, float]:
        return (0.0, 0.0)

    @property
    def o_escape_xy(self) -> Tuple[float, float]:
        return (GEAR.center_distance_mm, 0.0)  # (2.640, 0.0)

    @property
    def l_escape_to_pallet_mm(self) -> float:
        return self.escape_outside_radius_mm / math.cos(math.radians(self.pallet_span_angle_deg / 2.0))

    @property
    def o_pallet_xy(self) -> Tuple[float, float]:
        """Exact circle-circle intersection (upper-right quadrant, y > 0)."""
        a = GEAR.center_distance_mm
        l_bp = self.l_balance_to_pallet_mm
        l_ep = self.l_escape_to_pallet_mm
        x_p = (a * a + l_bp * l_bp - l_ep * l_ep) / (2.0 * a)
        y_p = math.sqrt(max(0.0, l_bp * l_bp - x_p * x_p))
        return (x_p, y_p)

    @property
    def pallet_locking_radius_mm(self) -> float:
        return self.escape_outside_radius_mm * math.tan(math.radians(self.pallet_span_angle_deg / 2.0))

    @property
    def escape_step_deg_per_beat(self) -> float:
        return 360.0 / (2.0 * self.escape_teeth)   # 12.000 deg

    @property
    def pallet_rest_angles_deg(self) -> Tuple[float, float]:
        half = 0.5 * self.pallet_lift_deg
        return (-half, +half)                      # (-5.25, +5.25)

    @property
    def pallet_to_balance_angle_deg(self) -> float:
        xp, yp = self.o_pallet_xy
        return math.degrees(math.atan2(-yp, -xp))

    @property
    def pallet_to_escape_angle_deg(self) -> float:
        xp, yp = self.o_pallet_xy
        xe, ye = self.o_escape_xy
        return math.degrees(math.atan2(ye - yp, xe - xp))


# ---------------------------------------------------------------------------
# 4. Balance Wheel, Double Roller & Dynamic Breathing Hairspring
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class BalanceSpec:
    outer_diameter_mm: float = 7.840               # balance diameter estimated from dial view
    rim_width_mm: float = 0.285                    # thin balance rim
    spokes: int = 3
    spoke_width_mm: float = 0.210
    hub_diameter_mm: float = 1.100
    staff_diameter_mm: float = 0.280

    # Radial timing screws, spaced evenly on the balance rim.
    inertia_weights_count: int = 12
    inertia_weight_radius_mm: float = 0.157

    # Double roller
    impulse_roller_radius_mm: float = 0.600
    impulse_pin_orbit_radius_mm: float = 0.500
    impulse_pin_diameter_mm: float = 0.140
    safety_roller_radius_mm: float = 0.420
    passing_hollow_radius_mm: float = 0.140

    # Oscillation kinematics
    amplitude_deg: float = 285.0                   # classic 2.5 Hz high-amplitude swing

    @property
    def outer_radius_mm(self) -> float:
        return 0.5 * self.outer_diameter_mm        # 3.920 mm

    @property
    def inner_radius_mm(self) -> float:
        return self.outer_radius_mm - self.rim_width_mm  # 3.635 mm


@dataclass(frozen=True)
class HairspringSpec:
    inner_radius_mm: float = 0.550
    outer_radius_mm: float = 2.350
    turns: int = 11
    wire_radial_thickness_mm: float = 0.035
    wire_axial_height_mm: float = 0.120
    collet_outer_radius_mm: float = 0.540
    collet_bore_radius_mm: float = 0.140
    stud_angle_deg: float = 90.0                   # pinned under upper carriage / bridge
    overcoil_rise_turns: float = 0.65              # final 0.65 turn rises to Breguet plane
    overcoil_terminal_radius_mm: float = 1.650     # Philips terminal curve radius
    max_radial_strain: float = 0.055               # concentric breathing fraction at peak amplitude


# ---------------------------------------------------------------------------
# 5. Maltese Cross Tourbillon Cage & Static Upper Bar Bridge
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CageSpec:
    outer_diameter_mm: float = 11.200              # R_out = 5.600 mm
    inner_clear_radius_mm: float = 4.680           # >= 0.08 mm radial clearance to balance (4.600)

    # Lower peripheral drive gear ring (ready for Phase 2 3rd-wheel meshing)
    peripheral_gear_pitch_diameter_mm: float = 11.400
    peripheral_gear_module_mm: float = 0.100
    peripheral_gear_teeth: int = 114               # 11.400 / 0.100 = 114 exact

    # Lower carriage central pivot hub (passes through Fixed 4th Wheel Ø1.60 bore)
    lower_pivot_hub_diameter_mm: float = 1.100     # 0.250 mm radial clearance to Ø1.600 bore

    # 3 turned pillars (120 deg apart, azimuths chosen to maximize escape & pallet clearance)
    pillar_count: int = 3
    pillar_orbit_radius_mm: float = 4.950
    pillar_angles_deg: Tuple[float, float, float] = (60.0, 180.0, 300.0)
    pillar_shaft_diameter_mm: float = 0.520        # r = 0.260 -> inner edge at 4.690 (> 4.600 balance by 0.090 mm)
    pillar_collar_diameter_mm: float = 0.660       # decorative turned collars inside carriage Z planes only

    # Upper Maltese Cross carriage
    maltese_arms: int = 4
    maltese_center_bore_diameter_mm: float = 1.400 # generous clearance around balance staff
    blued_screw_arm_angle_deg: float = 90.0        # 12 o'clock at t=0 -> small-seconds pointer
    blued_screw_orbit_radius_mm: float = 5.080
    blued_screw_head_diameter_mm: float = 0.810

    # Escapement sub-bridge (part of cage, supports upper pivots of escape & pallet below balance wheel)
    sub_bridge_central_bore_diameter_mm: float = 2.200  # clears balance rollers (R=0.60) with large margin

    # Static Upper Bar Bridge (hand-rounded, black-polished Cal. 2160 signature bar)
    upper_bridge_span_length_mm: float = 13.956    # spans Ø12.00 mm aperture onto mainplate feet
    upper_bridge_bar_width_mm: float = 1.350
    upper_bridge_center_boss_diameter_mm: float = 2.250
    upper_bridge_foot_diameter_mm: float = 1.316
    upper_bridge_cap_jewel_diameter_mm: float = 1.100
    upper_bridge_angle_deg: float = 0.0            # horizontal 9-to-3 o'clock traditional orientation

    @property
    def pillar_positions_xy(self) -> Tuple[Tuple[float, float], ...]:
        return tuple(
            (
                self.pillar_orbit_radius_mm * math.cos(math.radians(a)),
                self.pillar_orbit_radius_mm * math.sin(math.radians(a)),
            )
            for a in self.pillar_angles_deg
        )


# ---------------------------------------------------------------------------
# 6. Master Axial Stack-Up Table (+Z toward dial, all clearances >= 0.050 mm)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AxialStackSpec:
    # (z_min, z_max) in mm
    fixed_fourth_wheel: Tuple[float, float] = (0.000, 0.350)
    escape_pinion: Tuple[float, float] = (0.020, 0.330)
    lower_cage_pivot_hub: Tuple[float, float] = (0.000, 0.550)   # inside Fixed 4th bore (Ø1.10 vs Ø1.60)
    lower_carriage: Tuple[float, float] = (0.550, 0.900)
    escape_wheel_and_stones: Tuple[float, float] = (1.250, 1.550)
    pallet_fork_horn: Tuple[float, float] = (1.700, 2.060)
    impulse_roller: Tuple[float, float] = (1.720, 1.900)
    safety_roller: Tuple[float, float] = (1.940, 2.080)
    roller_plane_envelope: Tuple[float, float] = (1.700, 2.100)
    escapement_sub_bridge: Tuple[float, float] = (2.150, 2.240)  # 0.05 mm above 2.100, 0.06 mm below 2.300
    balance_wheel: Tuple[float, float] = (2.300, 2.750)
    hairspring_flat_coils: Tuple[float, float] = (2.950, 3.070)
    hairspring_overcoil_plane: Tuple[float, float] = (3.130, 3.250)
    hairspring_envelope: Tuple[float, float] = (2.950, 3.250)
    upper_maltese_carriage: Tuple[float, float] = (3.450, 3.850)
    blued_screw_head: Tuple[float, float] = (3.850, 3.960)       # 0.09 mm clearance below static bridge (4.050)
    upper_bar_bridge: Tuple[float, float] = (4.050, 4.550)
    upper_cap_jewel: Tuple[float, float] = (4.350, 4.580)

    # Minimum required axial clearance between adjacent non-contacting layers
    min_axial_clearance_mm: float = 0.050
    min_radial_clearance_mm: float = 0.050

    @property
    def non_contacting_axial_pairs(self) -> Tuple[Tuple[str, Tuple[float, float], str, Tuple[float, float]], ...]:
        """Ordered adjacent layer pairs that MUST maintain >= min_axial_clearance_mm."""
        return (
            ("fixed_fourth_wheel", self.fixed_fourth_wheel, "lower_carriage", self.lower_carriage),
            ("lower_carriage", self.lower_carriage, "escape_wheel_and_stones", self.escape_wheel_and_stones),
            ("escape_wheel_and_stones", self.escape_wheel_and_stones, "roller_plane_envelope", self.roller_plane_envelope),
            ("roller_plane_envelope", self.roller_plane_envelope, "escapement_sub_bridge", self.escapement_sub_bridge),
            ("escapement_sub_bridge", self.escapement_sub_bridge, "balance_wheel", self.balance_wheel),
            ("balance_wheel", self.balance_wheel, "hairspring_envelope", self.hairspring_envelope),
            ("hairspring_envelope", self.hairspring_envelope, "upper_maltese_carriage", self.upper_maltese_carriage),
            ("blued_screw_head", self.blued_screw_head, "upper_bar_bridge", self.upper_bar_bridge),
            ("upper_maltese_carriage", self.upper_maltese_carriage, "upper_bar_bridge", self.upper_bar_bridge),
        )


# ---------------------------------------------------------------------------
# 7. Exploded View Vectors & Verification Tolerances
# ---------------------------------------------------------------------------
EXPLODE_VECTORS_MM: Dict[str, Tuple[float, float, float]] = {
    "fixed_fourth_wheel": (0.0, 0.0, -4.500),
    "tourbillon_cage":    (0.0, 0.0,  0.000),
    "escape_wheel":       (0.0, 0.0, -1.800),
    "pallet_fork":        (0.0, 0.0,  0.900),
    "balance_wheel":      (0.0, 0.0,  3.200),
    "hairspring":         (0.0, 0.0,  5.200),
    "upper_bridge":       (0.0, 0.0,  7.800),
}

# Automated QA thresholds (cad/verify.py)
MAX_INTERSECTION_VOLUME_MM3: float = 1e-6
MAX_CENTER_DISTANCE_ERROR_MM: float = 1e-3
MAX_PIVOT_CENTROID_ERROR_MM: float = 1e-3

# Instantiate canonical immutable singletons
CALIBER = CaliberSpec()
GEAR = PlanetaryGearSpec()
ESCAPEMENT = EscapementSpec()
BALANCE = BalanceSpec()
HAIRSPRING = HairspringSpec()
CAGE = CageSpec()
AXIAL = AxialStackSpec()


def assert_parametric_invariants() -> None:
    """Validate all closed-form geometric & kinematic invariants."""
    # 1. Exact 60-second tourbillon timing lock
    beats_per_min = CALIBER.beats_per_second * 60.0
    escape_revs_per_min = beats_per_min / (2.0 * ESCAPEMENT.escape_teeth)
    cage_rpm = escape_revs_per_min / GEAR.ratio_escape_to_cage
    assert math.isclose(cage_rpm, 1.0, rel_tol=1e-9), f"Expected 1.0 rpm cage, got {cage_rpm}"

    # 2. Planetary center distance
    a = GEAR.center_distance_mm
    assert math.isclose(a, 2.640, abs_tol=1e-9), f"Expected a=2.640 mm, got {a}"

    # 3. Escapement triangle exact distances
    xp, yp = ESCAPEMENT.o_pallet_xy
    xe, ye = ESCAPEMENT.o_escape_xy
    d_bp = math.hypot(xp, yp)
    d_ep = math.hypot(xp - xe, yp - ye)
    assert math.isclose(d_bp, ESCAPEMENT.l_balance_to_pallet_mm, abs_tol=1e-6)
    assert math.isclose(d_ep, ESCAPEMENT.l_escape_to_pallet_mm, abs_tol=1e-6)

    # 4. Pillar radial clearance to Balance Wheel and Escape Wheel
    r_pillar = 0.5 * CAGE.pillar_shaft_diameter_mm
    for px, py in CAGE.pillar_positions_xy:
        d_bal = math.hypot(px, py) - r_pillar - BALANCE.outer_radius_mm
        d_esc = math.hypot(px - xe, py - ye) - r_pillar - ESCAPEMENT.escape_outside_radius_mm
        assert d_bal >= AXIAL.min_radial_clearance_mm, f"Pillar clears balance by only {d_bal:.4f} mm"
        assert d_esc >= AXIAL.min_radial_clearance_mm, f"Pillar clears escape wheel by only {d_esc:.4f} mm"

    # 5. Lower carriage pivot hub radial clearance inside Fixed 4th Wheel bore
    hub_clear = 0.5 * (GEAR.fourth_bore_diameter_mm - CAGE.lower_pivot_hub_diameter_mm)
    assert hub_clear >= 0.200, f"Lower hub clearance {hub_clear:.4f} mm < 0.200 mm"

    # 6. Axial clearances across all non-contacting stack layers
    for name_lo, (_, z_lo_max), name_hi, (z_hi_min, _) in AXIAL.non_contacting_axial_pairs:
        gap = z_hi_min - z_lo_max
        assert gap >= AXIAL.min_axial_clearance_mm - 1e-9, (
            f"Axial gap {name_lo} -> {name_hi} is {gap:.4f} mm (< {AXIAL.min_axial_clearance_mm} mm)"
        )

    # 7. Peripheral gear ring exact pitch diameter
    assert math.isclose(
        CAGE.peripheral_gear_teeth * CAGE.peripheral_gear_module_mm,
        CAGE.peripheral_gear_pitch_diameter_mm,
        abs_tol=1e-9,
    )


if __name__ == "__main__":
    assert_parametric_invariants()
    xp, yp = ESCAPEMENT.o_pallet_xy
    print(f"[OK] {CALIBER.brand} {CALIBER.caliber} ({CALIBER.reference}) invariants verified.")
    print(f"  O_balance = {ESCAPEMENT.o_balance_xy}")
    print(f"  O_escape  = {ESCAPEMENT.o_escape_xy}")
    print(f"  O_pallet  = ({xp:.6f}, {yp:.6f})  L_ep={ESCAPEMENT.l_escape_to_pallet_mm:.6f}  L_bp={ESCAPEMENT.l_balance_to_pallet_mm:.6f}")
    print(f"  Pillars   = {[(round(x, 4), round(y, 4)) for x, y in CAGE.pillar_positions_xy]}")
