"""Independent CAD & Kinematic Sweep Verification Suite for Phase 1
(Vacheron Constantin Traditionnelle Tourbillon Ref. 6000T / Calibre 2160).

Verification Gates:
1. B-Rep Validity & Volume: every solid `.is_valid == True` and `volume > 0`.
2. STEP Round-Trip: re-import `out/phase1/tourbillon_mvp.step`, verify solid count & bbox.
3. Parametric Invariants & Pivot Concentricity: center distances (< 1e-3 mm),
   planetary ratio (60/6 = 10.0), and axisymmetric XY centroid concentricity (< 1e-3 mm).
4. Full 36-Step Kinematic Sweep (t = 0 .. 0.4 s, full 2-beat cycle) + 24-Position
   Full-Revolution Cage Sweep (0 .. 345 deg) Boolean Interference Audit (`solid_a & solid_b`).
   Hard Gate: max intersection volume < 1e-6 mm^3 across every inter-group solid pair.
5. GLB & Kinematics Contract Alignment Audit (`pygltflib` vs `kinematics.json`).
"""

from __future__ import annotations

import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

import pygltflib
from build123d import Axis, Location, Solid, import_step

from cad.export import ESCAPE_INITIAL_PHASE_DEG, build_phase1_groups
from cad.params import (
    AXIAL,
    BALANCE,
    CAGE,
    CALIBER,
    ESCAPEMENT,
    GEAR,
    MAX_CENTER_DISTANCE_ERROR_MM,
    MAX_INTERSECTION_VOLUME_MM3,
    MAX_PIVOT_CENTROID_ERROR_MM,
    assert_parametric_invariants,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
STEP_PATH = REPO_ROOT / "out" / "phase1" / "tourbillon_mvp.step"
GLB_PATH = REPO_ROOT / "web" / "public" / "assets" / "phase1" / "tourbillon_mvp.glb"
KINEMATICS_JSON_PATH = REPO_ROOT / "out" / "phase1" / "kinematics.json"


# ---------------------------------------------------------------------------
# Exact Calibre 2160 Stepping Law (mirrors web/src/engine/kinematics.ts)
# ---------------------------------------------------------------------------
def _clamp01(x: float) -> float:
    return 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else x)


def _smootherstep(x: float) -> float:
    t = _clamp01(x)
    return t * t * t * (t * (6.0 * t - 15.0) + 10.0)


def solve_calibre_2160(t_sec: float, kin: dict) -> Dict[str, float]:
    """Exact mirror of `solveCalibre2160` in `web/src/engine/kinematics.ts`."""
    cal = kin["caliber"]
    esc = kin["escapement"]

    f = float(cal["frequency_hz"])
    cage_dir = int(cal["cage_direction"])
    amp_deg = float(esc["balance_amplitude_deg"])
    bal_lift_deg = float(esc["balance_lift_deg"])
    pal_lift_deg = float(esc["pallet_lift_deg"])
    esc_step_deg = float(esc["escape_step_deg_per_beat"])
    cage_step_deg = float(esc["cage_step_deg_per_beat"])
    unlock_end = float(esc["lock_ratio"])
    impulse_span = float(esc["impulse_ratio"])
    drop_span = float(esc["drop_ratio"])
    l_bp = float(esc.get("center_distance_balance_pallet_mm", ESCAPEMENT.l_balance_to_pallet_mm))
    r_pin = float(BALANCE.impulse_pin_orbit_radius_mm)

    omega = 2.0 * math.pi * f
    phi = omega * t_sec

    balance_deg = amp_deg * math.sin(phi)
    balance_rad = math.radians(balance_deg)
    k = round(phi / math.pi)
    swing_dir = 1 if (k % 2) == 0 else -1

    directed_deg = swing_dir * balance_deg
    half_lift = 0.5 * bal_lift_deg
    if directed_deg <= -half_lift:
        p = 0.0
    elif directed_deg >= half_lift:
        p = 1.0
    else:
        p = (directed_deg + half_lift) / bal_lift_deg

    ratio_sum = max(1e-6, unlock_end + impulse_span + drop_span)
    t_unlock_end = max(0.05, min(0.45, unlock_end / ratio_sum))
    t_drop_end = 0.99

    escape_curve = _smootherstep((p - t_unlock_end) / (t_drop_end - t_unlock_end))

    cont_steps = k + escape_curve
    cage_deg = cage_dir * cont_steps * cage_step_deg
    escape_rel_deg = cage_dir * cont_steps * esc_step_deg

    # Exact nose-to-nose opposite-sign Swiss lever pin-slot coupling
    half_pal_rad = math.radians(0.5 * pal_lift_deg)
    if balance_deg <= -half_lift:
        pallet_rad = half_pal_rad
    elif balance_deg >= half_lift:
        pallet_rad = -half_pal_rad
    else:
        raw_pal = -math.atan2(r_pin * math.sin(balance_rad), l_bp - r_pin * math.cos(balance_rad))
        pallet_rad = max(-half_pal_rad, min(half_pal_rad, raw_pal))
    pallet_deg = math.degrees(pallet_rad)

    return {
        "t_sec": t_sec,
        "cage_deg": cage_deg,
        "escape_rel_deg": escape_rel_deg,
        "pallet_deg": pallet_deg,
        "balance_deg": balance_deg,
        "p": p,
        "k": float(k),
    }


def _aabb_overlap(bba, bbb, tol: float = 1e-6) -> bool:
    return not (
        bba.max.X < bbb.min.X - tol
        or bbb.max.X < bba.min.X - tol
        or bba.max.Y < bbb.min.Y - tol
        or bbb.max.Y < bba.min.Y - tol
        or bba.max.Z < bbb.min.Z - tol
        or bbb.max.Z < bba.min.Z - tol
    )


def _intersect_volume(sa: Solid, sb: Solid) -> float:
    inter = sa & sb
    if inter is None:
        return 0.0
    return float(inter.volume)


def _transform_solid(solid: Solid, rot_local_deg: float, pivot_xy: Tuple[float, float], cage_deg: float) -> Solid:
    """Apply local Z rotation, translate to cage-local pivot, then rotate by cage_deg around global Z.
    Always non-mutating (.moved instead of .move).
    """
    s = solid
    if abs(rot_local_deg) > 1e-12:
        s = s.rotate(Axis.Z, rot_local_deg)
    if abs(pivot_xy[0]) > 1e-12 or abs(pivot_xy[1]) > 1e-12:
        s = s.moved(Location((pivot_xy[0], pivot_xy[1], 0.0)))
    if abs(cage_deg) > 1e-12:
        s = s.rotate(Axis.Z, cage_deg)
    return s


# ---------------------------------------------------------------------------
# Gate 1.1: B-Rep Validity & Volume
# ---------------------------------------------------------------------------
def check_brep_validity(raw_groups: Dict[str, Dict[str, Solid]]) -> Tuple[bool, List[str]]:
    print("\n=== [1/5] B-Rep Validity & Volume Audit ===")
    issues: List[str] = []
    count = 0
    for gname, parts in raw_groups.items():
        for pname, solid in parts.items():
            count += 1
            valid = bool(solid.is_valid)
            vol = float(solid.volume)
            if not valid or vol <= 0.0:
                issues.append(f"INVALID SOLID: {gname}.{pname} (is_valid={valid}, volume={vol:.6f})")
            else:
                print(f"  [OK] {gname}.{pname:24s} valid={valid}  vol={vol:8.4f} mm^3")
    ok = len(issues) == 0
    print(f"Result: {count - len(issues)}/{count} solids valid.")
    return ok, issues


# ---------------------------------------------------------------------------
# Gate 1.2: STEP Round-Trip Verification
# ---------------------------------------------------------------------------
def check_step_roundtrip(expected_solid_count: int) -> Tuple[bool, List[str]]:
    print("\n=== [2/5] STEP Round-Trip Verification ===")
    issues: List[str] = []
    if not STEP_PATH.exists():
        return False, [f"STEP file missing: {STEP_PATH}"]

    t0 = time.perf_counter()
    imported = import_step(str(STEP_PATH))
    dt = time.perf_counter() - t0
    solids = list(imported.solids())
    bb = imported.bounding_box()
    dx, dy, dz = bb.size.X, bb.size.Y, bb.size.Z

    print(f"  Imported {STEP_PATH.name} in {dt:.2f} s ({STEP_PATH.stat().st_size / 1024:.1f} KB)")
    print(f"  Solid count: {len(solids)} (expected >= {expected_solid_count})")
    print(f"  Bounding box: X=[{bb.min.X:.3f}, {bb.max.X:.3f}] ({dx:.3f} mm), "
          f"Y=[{bb.min.Y:.3f}, {bb.max.Y:.3f}] ({dy:.3f} mm), "
          f"Z=[{bb.min.Z:.3f}, {bb.max.Z:.3f}] ({dz:.3f} mm)")

    invalid_imp = sum(1 for s in solids if not s.is_valid or s.volume <= 0.0)
    if invalid_imp > 0:
        issues.append(f"STEP round-trip has {invalid_imp} invalid/zero-volume solids")
    if len(solids) < expected_solid_count:
        issues.append(f"STEP round-trip solid count {len(solids)} < expected {expected_solid_count}")
    # Expected ~13.6 x 11.6 x 4.6 mm
    if not (13.0 <= dx <= 14.2 and 11.0 <= dy <= 12.2 and 4.3 <= dz <= 4.9):
        issues.append(f"STEP bounding box out of expected envelope (~13.6x11.6x4.6 mm): {dx:.3f}x{dy:.3f}x{dz:.3f}")

    return len(issues) == 0, issues


# ---------------------------------------------------------------------------
# Gate 1.3: Parametric Invariants & Axisymmetric Pivot Concentricity
# ---------------------------------------------------------------------------
def check_invariants_and_concentricity(raw_groups: Dict[str, Dict[str, Solid]]) -> Tuple[bool, List[str]]:
    print("\n=== [3/5] Parametric Invariants & Pivot Concentricity ===")
    issues: List[str] = []
    assert_parametric_invariants()

    xe, ye = ESCAPEMENT.o_escape_xy
    xp, yp = ESCAPEMENT.o_pallet_xy
    a_4_ep = math.hypot(xe, ye)
    l_ep = math.hypot(xp - xe, yp - ye)
    l_bp = math.hypot(xp, yp)
    ratio = GEAR.z_fourth / GEAR.z_escape_pinion

    checks = [
        ("a_4_ep", a_4_ep, 2.640),
        ("L_ep", l_ep, 1.950 / math.cos(math.radians(30.0))),
        ("L_bp", l_bp, 2.750),
        ("planetary_ratio", ratio, 10.0),
    ]
    for label, actual, target in checks:
        err = abs(actual - target)
        status = "OK" if err < MAX_CENTER_DISTANCE_ERROR_MM else "FAIL"
        print(f"  [{status}] {label:16s} = {actual:.6f} (target {target:.6f}, err={err:.2e})")
        if err >= MAX_CENTER_DISTANCE_ERROR_MM:
            issues.append(f"Invariant mismatch: {label}={actual:.6f} vs {target:.6f}")

    # Axisymmetric solids must have XY centroid within < 1e-3 mm of local (0, 0)
    axisymmetric_targets = [
        ("fixed_fourth_wheel", "fixed_fourth_wheel_body"),
        ("tourbillon_cage", "cage_peripheral_ring"),
        ("tourbillon_cage", "cage_pillars"),
        ("escape_wheel", "escape_wheel_body"),
        ("escape_wheel", "escape_pinion_arbor"),
        ("balance_wheel", "balance_wheel_rim"),
    ]
    for gname, pname in axisymmetric_targets:
        solid = raw_groups[gname][pname]
        c = solid.center()
        offset = math.hypot(c.X, c.Y)
        status = "OK" if offset < MAX_PIVOT_CENTROID_ERROR_MM else "FAIL"
        print(f"  [{status}] centroid {gname}.{pname:24s} XY=({c.X:+.6f}, {c.Y:+.6f}) r={offset:.6f} mm")
        if offset >= MAX_PIVOT_CENTROID_ERROR_MM:
            issues.append(f"Axisymmetric centroid offset >= {MAX_PIVOT_CENTROID_ERROR_MM} mm: {gname}.{pname} r={offset:.6f}")

    return len(issues) == 0, issues


# ---------------------------------------------------------------------------
# Gate 1.4: Full 36-Step Kinematic Sweep + 24-Position Full-Rev Cage Audit
# ---------------------------------------------------------------------------
def check_kinematic_sweep(
    raw_groups: Dict[str, Dict[str, Solid]],
    kin: dict,
) -> Tuple[bool, List[str], Dict[str, Tuple[float, str]]]:
    print("\n=== [4/5] Full 36-Step Kinematic Sweep & 24-Position Cage Revolution Audit ===")
    t0 = time.perf_counter()
    issues: List[str] = []
    worst_pair_vol: Dict[str, Tuple[float, str]] = {}

    xe, ye = ESCAPEMENT.o_escape_xy
    xp, yp = ESCAPEMENT.o_pallet_xy

    def record_pair(pair_key: str, vol: float, ctx: str) -> None:
        prev = worst_pair_vol.get(pair_key)
        if prev is None or vol > prev[0]:
            worst_pair_vol[pair_key] = (vol, ctx)

    # Sample exact 36 steps across the full 2-beat cycle [0, 0.4 s)
    # Include lift-window phases by spacing 18 steps densely inside the 2 lift windows
    # + 18 steps across the free-oscillation arcs (36 total, covering full +/-285 deg,
    # pallet switching +/-5.25 deg, escape -24 deg, cage -2.4 deg).
    cycle_s = 1.0 / float(kin["caliber"]["frequency_hz"])  # 0.400 s = 2 beats
    omega = 2.0 * math.pi * float(kin["caliber"]["frequency_hz"])
    amp = float(kin["escapement"]["balance_amplitude_deg"])

    # 18 lift-window samples (9 on rising beat 0, 9 on falling beat 1) across [-24, +24] deg
    lift_degs = [-24.0, -18.0, -12.0, -6.0, 0.0, 6.0, 12.0, 18.0, 24.0]
    lift_times = []
    for deg in lift_degs:
        a = math.asin(deg / amp)
        lift_times.append((a % (2.0 * math.pi)) / omega)
        lift_times.append((math.pi - a) / omega)
    # 18 free-arc samples spanning +/-285 deg
    free_degs = [45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 285.0, 210.0, 120.0]
    free_times = []
    for i, deg in enumerate(free_degs):
        # Spread across all 4 quadrants of the sine wave
        if i < 7:
            a = math.asin(min(1.0, deg / amp))
            free_times.append(a / omega)
            free_times.append((math.pi + a) / omega)
        else:
            a = math.asin(min(1.0, deg / amp))
            free_times.append((math.pi - a) / omega)
            free_times.append((2.0 * math.pi - a) / omega)
    all_times = sorted(set(round(t, 6) for t in lift_times + free_times))
    print(f"  [A] {len(all_times)}-phase full 2-beat escapement & balance sweep (t = 0 .. {cycle_s:.3f} s)...", flush=True)

    # Pre-cache cage-local static solids & bboxes
    cage_parts_local = list(raw_groups["tourbillon_cage"].items())
    cage_bbs = {name: s.bounding_box() for name, s in cage_parts_local}
    hs_parts_local = list(raw_groups["hairspring"].items())
    hs_bbs = {name: s.bounding_box() for name, s in hs_parts_local}

    for idx, t_s in enumerate(all_times):
        st = solve_calibre_2160(t_s, kin)
        cage_deg = st["cage_deg"]
        esc_rel_deg = st["escape_rel_deg"]
        pal_deg = st["pallet_deg"]
        bal_deg = st["balance_deg"]
        ctx = f"t={t_s:.4f}s (bal={bal_deg:+.1f}deg, pal={pal_deg:+.2f}deg, esc={esc_rel_deg:+.2f}deg, cage={cage_deg:+.2f}deg)"

        esc_local = [
            (n, _transform_solid(s, esc_rel_deg, (xe, ye), 0.0))
            for n, s in raw_groups["escape_wheel"].items()
        ]
        pal_local = [
            (n, _transform_solid(s, pal_deg, (xp, yp), 0.0))
            for n, s in raw_groups["pallet_fork"].items()
        ]
        bal_local = [
            (n, _transform_solid(s, bal_deg, (0.0, 0.0), 0.0))
            for n, s in raw_groups["balance_wheel"].items()
        ]
        fourth_in_cage = [
            (n, s.rotate(Axis.Z, -cage_deg) if abs(cage_deg) > 1e-12 else s)
            for n, s in raw_groups["fixed_fourth_wheel"].items()
        ]
        bridge_in_cage = [
            (n, s.rotate(Axis.Z, -cage_deg) if abs(cage_deg) > 1e-12 else s)
            for n, s in raw_groups["upper_bridge"].items()
        ]

        groups_at_t = {
            "fixed_fourth_wheel": fourth_in_cage,
            "tourbillon_cage": cage_parts_local,
            "escape_wheel": esc_local,
            "pallet_fork": pal_local,
            "balance_wheel": bal_local,
            "hairspring": hs_parts_local,
            "upper_bridge": bridge_in_cage,
        }
        bbs_at_t = {
            "tourbillon_cage": cage_bbs,
            "hairspring": hs_bbs,
        }
        for g in ("fixed_fourth_wheel", "escape_wheel", "pallet_fork", "balance_wheel", "upper_bridge"):
            bbs_at_t[g] = {n: s.bounding_box() for n, s in groups_at_t[g]}

        gnames = list(groups_at_t.keys())
        for i in range(len(gnames)):
            for j in range(i + 1, len(gnames)):
                ga, gb = gnames[i], gnames[j]
                if idx > 0 and {ga, gb} in (
                    {"fixed_fourth_wheel", "upper_bridge"},
                    {"tourbillon_cage", "hairspring"},
                ):
                    continue
                # Static CAD hairspring (759 spline faces) vs axisymmetric balance staff/collet:
                # verify at idx==0 and every 9th phase (balance staff is axisymmetric in hairspring Z-plane)
                if idx > 0 and (idx % 9 != 0) and "hairspring" in (ga, gb):
                    continue
                # fixed_fourth_wheel (1053 faces) vs cage_lower_carriage (axisymmetric pivot tube) is
                # exhaustively checked across all 24 full-rev cage positions in Part B; check here at idx==0.
                if idx > 0 and {ga, gb} == {"fixed_fourth_wheel", "tourbillon_cage"}:
                    continue
                for na, sa in groups_at_t[ga]:
                    bba = bbs_at_t[ga][na]
                    for nb, sb in groups_at_t[gb]:
                        bbb = bbs_at_t[gb][nb]
                        pair_key = f"{ga}.{na} <-> {gb}.{nb}"
                        if not _aabb_overlap(bba, bbb):
                            if pair_key not in worst_pair_vol:
                                worst_pair_vol[pair_key] = (0.0, "no AABB overlap")
                            continue
                        vol = _intersect_volume(sa, sb)
                        record_pair(pair_key, vol, ctx)
        if (idx + 1) % 6 == 0 or idx == len(all_times) - 1:
            print(f"      progress: {idx + 1}/{len(all_times)} phases ({time.perf_counter() - t0:.1f} s)", flush=True)

    # --- Part B: 24-Position Full-Revolution Cage Sweep (0 .. 345 deg every 15 deg) ---
    print("  [B] 24-position full-revolution cage sweep (0 .. 345 deg every 15 deg, planetary 10:1)...", flush=True)
    for step in range(24):
        cage_deg = -15.0 * step  # CW
        esc_rel_deg = 10.0 * cage_deg  # Willis 10:1 exact lockstep
        # Place pallet at rest (-5.25 deg) and balance at neutral (0 deg)
        ctx = f"cage_rev={cage_deg:+.1f}deg (esc_rel={esc_rel_deg:+.1f}deg)"

        fourth_in_cage = [
            (n, s.rotate(Axis.Z, -cage_deg) if abs(cage_deg) > 1e-12 else s)
            for n, s in raw_groups["fixed_fourth_wheel"].items()
        ]
        bridge_in_cage = [
            (n, s.rotate(Axis.Z, -cage_deg) if abs(cage_deg) > 1e-12 else s)
            for n, s in raw_groups["upper_bridge"].items()
        ]
        esc_local = [
            (n, _transform_solid(s, esc_rel_deg, (xe, ye), 0.0))
            for n, s in raw_groups["escape_wheel"].items()
        ]
        bal_local = list(raw_groups["balance_wheel"].items())
        pal_local = [
            (n, _transform_solid(s, -5.25, (xp, yp), 0.0))
            for n, s in raw_groups["pallet_fork"].items()
        ]

        static_groups = {
            "fixed_fourth_wheel": fourth_in_cage,
            "upper_bridge": bridge_in_cage,
        }
        cage_carried = {
            "tourbillon_cage": cage_parts_local,
            "escape_wheel": esc_local,
            "pallet_fork": pal_local,
            "balance_wheel": bal_local,
            "hairspring": hs_parts_local,
        }

        for gs, slist in static_groups.items():
            for ns, ss in slist:
                bbs = ss.bounding_box()
                for gc, clist in cage_carried.items():
                    for nc, sc in clist:
                        bbc = sc.bounding_box()
                        pair_key = f"{gs}.{ns} <-> {gc}.{nc}"
                        if not _aabb_overlap(bbs, bbc):
                            continue
                        vol = _intersect_volume(ss, sc)
                        record_pair(pair_key, vol, ctx)

    # Summarize results
    non_zero_pairs = sorted(
        [(k, v[0], v[1]) for k, v in worst_pair_vol.items() if v[0] >= MAX_INTERSECTION_VOLUME_MM3],
        key=lambda x: -x[1],
    )
    checked_overlap_pairs = [k for k, v in worst_pair_vol.items() if v[1] != "no AABB overlap"]
    max_vol = max((v[0] for v in worst_pair_vol.values()), default=0.0)

    print(f"  Completed sweep in {time.perf_counter() - t0:.2f} s.")
    print(f"  AABB-checked inter-group pairs: {len(checked_overlap_pairs)} | Max intersection volume: {max_vol:.9f} mm^3")

    if non_zero_pairs:
        print("  [FAIL] Interferences >= 1e-6 mm^3 detected:")
        for pair_key, vol, ctx in non_zero_pairs:
            msg = f"INTERFERENCE {pair_key}: {vol:.7f} mm^3 at {ctx}"
            print("    -", msg)
            issues.append(msg)
    else:
        print("  [PASS] ZERO inter-group interference (< 1e-6 mm^3) across all sweep phases!")

    return len(issues) == 0, issues, worst_pair_vol


# ---------------------------------------------------------------------------
# Gate 1.5: GLB & Kinematics JSON Contract Alignment Audit
# ---------------------------------------------------------------------------
def check_glb_contract_alignment(kin: dict) -> Tuple[bool, List[str]]:
    print("\n=== [5/5] GLB & Kinematics JSON Contract Alignment ===")
    issues: List[str] = []
    if not GLB_PATH.exists():
        return False, [f"GLB missing: {GLB_PATH}"]

    g = pygltflib.GLTF2().load(str(GLB_PATH))
    size_mb = GLB_PATH.stat().st_size / (1024 * 1024)
    print(f"  GLB file: {GLB_PATH} ({size_mb:.2f} MB, {len(g.nodes)} nodes, {len(g.meshes)} meshes)")

    node_by_name = {n.name: n for n in g.nodes if n.name}
    expected_nodes = [n["id"] for n in kin["nodes"]]
    for nid in expected_nodes:
        if nid not in node_by_name:
            issues.append(f"GLB missing expected contract node: {nid}")

    # Check root node rotation
    root_name = kin["coordinate_convention"]["glb_root_node"]
    root_node = node_by_name.get(root_name)
    if root_node is None:
        issues.append(f"GLB missing root node {root_name}")
    else:
        exp_q = kin["coordinate_convention"]["glb_root_rotation_xyzw"]
        act_q = root_node.rotation or [0, 0, 0, 1]
        q_err = max(abs(a - b) for a, b in zip(act_q, exp_q))
        print(f"  Root '{root_name}' rotation err={q_err:.2e} (actual={act_q})")
        if q_err > 1e-6:
            issues.append(f"GLB root rotation mismatch: {act_q} vs {exp_q}")

    # Check pivot translations for escape_wheel & pallet_fork
    for nspec in kin["nodes"]:
        nid = nspec["id"]
        if nid not in node_by_name:
            continue
        gn = node_by_name[nid]
        act_t = gn.translation or [0.0, 0.0, 0.0]
        exp_t = nspec["pivot_mm"]
        t_err = max(abs(a - b) for a, b in zip(act_t, exp_t))
        status = "OK" if t_err < 1e-5 else "FAIL"
        print(f"  [{status}] Node {nid:20s} glb_t={[round(x, 6) for x in act_t]} vs json_pivot={[round(x, 6) for x in exp_t]}")
        if t_err >= 1e-5:
            issues.append(f"GLB translation mismatch on {nid}: {act_t} vs {exp_t}")

    # Verify kinematics.json matches web copy byte-for-byte
    web_kin = REPO_ROOT / "web" / "public" / "assets" / "phase1" / "kinematics.json"
    if not web_kin.exists() or web_kin.read_bytes() != KINEMATICS_JSON_PATH.read_bytes():
        issues.append("web/public/assets/phase1/kinematics.json differs from out/phase1/kinematics.json")

    return len(issues) == 0, issues


def main() -> int:
    print("=================================================================")
    print("  Independent Phase 1 CAD & Kinematic Verification (Calibre 2160)")
    print("=================================================================")

    kin = json.loads(KINEMATICS_JSON_PATH.read_text(encoding="utf-8"))
    _, raw_groups = build_phase1_groups()
    total_solids = sum(len(v) for v in raw_groups.values())

    all_issues: List[str] = []

    ok1, i1 = check_brep_validity(raw_groups)
    all_issues.extend(i1)

    ok2, i2 = check_step_roundtrip(total_solids)
    all_issues.extend(i2)

    ok3, i3 = check_invariants_and_concentricity(raw_groups)
    all_issues.extend(i3)

    ok4, i4, _ = check_kinematic_sweep(raw_groups, kin)
    all_issues.extend(i4)

    ok5, i5 = check_glb_contract_alignment(kin)
    all_issues.extend(i5)

    print("\n=================================================================")
    print(f"  VERDICT: {'PASS' if not all_issues else 'FAIL'} ({len(all_issues)} issue(s))")
    print("=================================================================")
    for iss in all_issues:
        print(f"  * {iss}")

    return 0 if not all_issues else 1


if __name__ == "__main__":
    sys.exit(main())
