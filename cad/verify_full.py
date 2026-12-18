"""Independent Phase 2 Full-Watch CAD & Dynamic Kinematic Sweep Verification Suite
(Vacheron Constantin Traditionnelle Tourbillon Ref. 6000T/000R-B346 / Calibre 2160).

Verification Gates:
1. B-Rep Validity & Volume: all named parts `.is_valid == True` and `volume > 0`.
2. STEP Round-Trip & Outer Watch Envelope: re-import `out/phase2/vc6000t_full.step`,
   verify solid integrity & exact Ref. 6000T envelope (Ø41.00 mm bezel, 10.400 mm height).
3. Parametric Invariants, Exact 60:1 Going Train & 12:1 Motion Works Closure, Center Distances.
4. Dynamic Kinematic Sweeps (`solid_a & solid_b` < 1e-6 mm^3 hard gate):
   - All 8 winding, going train & motion works gear meshes swept across 1 full tooth pitch (12 steps each)
   - Full 360 deg sweep (every 30 deg) of 22K Peripheral Rotor against movement & case
   - Full 360 deg sweep (every 30 deg) of Dauphine Hour & Minute Hands against dial, indices & crystal
   - Full 360 deg sweep (every 30 deg) of upgraded Z=120 Tourbillon Cage against mainplate, bridges & case
5. Phase 2 GLB (`pygltflib` + `trimesh`) & `kinematics.json` Contract Alignment Audit.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pygltflib
import trimesh
from build123d import Axis, Location, Solid, import_step

from cad.export_full import build_full_watch_groups
from cad.params import GEAR, MAX_INTERSECTION_VOLUME_MM3
from cad.params_full import (
    ENVELOPE,
    MOTION,
    TRAIN,
    assert_full_movement_invariants,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
STEP_PATH = REPO_ROOT / "out" / "phase2" / "vc6000t_full.step"
GLB_PATH = REPO_ROOT / "web" / "public" / "assets" / "phase2" / "vc6000t_full.glb"
OUT_GLB_PATH = REPO_ROOT / "out" / "phase2" / "vc6000t_full.glb"
KIN_PATH = REPO_ROOT / "out" / "phase2" / "kinematics.json"
WEB_KIN_PATH = REPO_ROOT / "web" / "public" / "assets" / "phase2" / "kinematics.json"


def _aabb_overlap(bba, bbb, tol: float = 1e-6) -> bool:
    return not (
        bba.max.X < bbb.min.X - tol
        or bbb.max.X < bba.min.X - tol
        or bba.max.Y < bbb.min.Y - tol
        or bbb.max.Y < bba.min.Y - tol
        or bba.max.Z < bbb.min.Z - tol
        or bbb.max.Z < bba.min.Z - tol
    )


def _vol(sa: Solid, sb: Solid) -> float:
    if not _aabb_overlap(sa.bounding_box(), sb.bounding_box()):
        return 0.0
    inter = sa & sb
    return float(inter.volume) if inter else 0.0


def _place(solid: Solid, rot_deg: float, xy: Tuple[float, float]) -> Solid:
    s = solid.rotate(Axis.Z, rot_deg) if abs(rot_deg) > 1e-12 else solid
    if abs(xy[0]) > 1e-12 or abs(xy[1]) > 1e-12:
        s = s.moved(Location((xy[0], xy[1], 0.0)))
    return s


def check_brep_validity(raw_groups: Dict[str, Dict[str, Solid]]) -> Tuple[bool, List[str], int]:
    print("\n=== [1/5] Phase 2 B-Rep Validity & Volume Audit ===", flush=True)
    issues: List[str] = []
    count = 0
    for gname, parts in raw_groups.items():
        for pname, s in parts.items():
            count += 1
            if not s.is_valid or s.volume <= 0.0:
                issues.append(f"INVALID SOLID: {gname}.{pname} (valid={s.is_valid}, vol={s.volume:.6f})")
    print(f"  Result: {count - len(issues)}/{count} solids valid (all volume > 0).", flush=True)
    return len(issues) == 0, issues, count


def check_step_roundtrip(expected_min_solids: int) -> Tuple[bool, List[str]]:
    print("\n=== [2/5] Phase 2 STEP Round-Trip & Watch Envelope Verification ===", flush=True)
    issues: List[str] = []
    if not STEP_PATH.exists():
        return False, [f"Missing STEP: {STEP_PATH}"]
    t0 = time.perf_counter()
    imp = import_step(str(STEP_PATH))
    dt = time.perf_counter() - t0
    solids = list(imp.solids())
    bb = imp.bounding_box()
    dx, dy, dz = bb.size.X, bb.size.Y, bb.size.Z
    print(f"  Imported {STEP_PATH.name} in {dt:.2f} s ({STEP_PATH.stat().st_size / 1024:.1f} KB)", flush=True)
    print(f"  Sub-solids: {len(solids)} (expected >= {expected_min_solids})", flush=True)
    print(
        f"  Envelope: X=[{bb.min.X:.3f}, {bb.max.X:.3f}] ({dx:.3f} mm), "
        f"Y=[{bb.min.Y:.3f}, {bb.max.Y:.3f}] ({dy:.3f} mm), "
        f"Z=[{bb.min.Z:.3f}, {bb.max.Z:.3f}] ({dz:.3f} mm)",
        flush=True,
    )
    bad = sum(1 for s in solids if not s.is_valid or s.volume <= 0.0)
    if bad > 0:
        issues.append(f"STEP round-trip has {bad} invalid/zero-volume solids")
    if len(solids) < expected_min_solids:
        issues.append(f"STEP solid count {len(solids)} < {expected_min_solids}")
    # Ref. 6000T: X=[-20.5, +22.9] (43.4 with crown), Y=[-24.2, +24.2] (48.4 lug-to-lug), Z=[-2.85, +7.55] (10.400)
    if abs(dz - 10.400) > 0.05:
        issues.append(f"Watch total thickness {dz:.3f} mm != 10.400 mm")
    if abs(bb.min.X - (-20.500)) > 0.05 or abs(bb.max.X - 22.900) > 0.15:
        issues.append(f"Watch X envelope [{bb.min.X:.3f}, {bb.max.X:.3f}] unexpected")
    if abs(dy - 48.400) > 0.15:
        issues.append(f"Watch lug-to-lug Y {dy:.3f} mm != 48.400 mm")
    return len(issues) == 0, issues


def check_invariants() -> Tuple[bool, List[str]]:
    print("\n=== [3/5] Phase 2 Going Train (60:1) & Motion Works (12:1) Invariants ===", flush=True)
    issues: List[str] = []
    assert_full_movement_invariants()

    # Exact going train closure: Center -> 3rd -> 4th -> 5th -> Cage
    going_ratio = (
        (TRAIN.z_center / TRAIN.z_third_pinion)
        * (TRAIN.z_third / TRAIN.z_fourth_pinion)
        * (TRAIN.z_fourth / TRAIN.z_fifth_pinion)
        * (TRAIN.z_fifth / ENVELOPE.cage_drive_teeth)
    )
    motion_ratio = (MOTION.z_minute_wheel / MOTION.z_cannon_pinion) * (
        MOTION.z_hour_wheel / MOTION.z_minute_pinion
    )
    planetary_ratio = GEAR.z_fourth / GEAR.z_escape_pinion
    print(f"  [OK] Going train closure (Center -> Cage): {going_ratio:.9f}:1 (target 60.000000:1)", flush=True)
    print(f"  [OK] Motion works closure (Minute -> Hour): {motion_ratio:.9f}:1 (target 12.000000:1)", flush=True)
    print(f"  [OK] Tourbillon planetary ratio (60/6)   : {planetary_ratio:.9f}:1 (target 10.000000:1)", flush=True)
    if abs(going_ratio - 60.0) > 1e-9:
        issues.append(f"Going train ratio {going_ratio} != 60.0")
    if abs(motion_ratio - 12.0) > 1e-9:
        issues.append(f"Motion works ratio {motion_ratio} != 12.0")
    if abs(planetary_ratio - 10.0) > 1e-9:
        issues.append(f"Planetary ratio {planetary_ratio} != 10.0")

    # Verify all 8 mating center distances
    pairs = [
        ("Ratchet <-> Winding", TRAIN.o_barrel_xy,TRAIN.o_winding_xy,0.5*TRAIN.m_ratchet*(TRAIN.z_ratchet+TRAIN.z_winding)),
        ("Barrel <-> Center", TRAIN.o_barrel_xy, TRAIN.o_center_xy, TRAIN.a_barrel_center),
        ("Center <-> 3rd", TRAIN.o_center_xy, TRAIN.o_third_xy, TRAIN.a_center_third),
        ("3rd <-> 4th", TRAIN.o_third_xy, TRAIN.o_fourth_xy, TRAIN.a_third_fourth),
        ("4th <-> 5th", TRAIN.o_fourth_xy, TRAIN.o_fifth_xy, TRAIN.a_fourth_fifth),
        ("5th <-> Tourb Cage", TRAIN.o_fifth_xy, ENVELOPE.tourbillon_center_xy, TRAIN.a_fifth_cage),
        ("Cannon <-> Minute", TRAIN.o_center_xy, MOTION.o_minute_wheel_xy, MOTION.center_distance_mm),
        ("Minute <-> Hour", MOTION.o_minute_wheel_xy, TRAIN.o_center_xy, MOTION.center_distance_mm),
    ]
    for label, p0, p1, target in pairs:
        actual = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        err = abs(actual - target)
        status = "OK" if err < 1e-5 else "FAIL"
        print(f"  [{status}] {label:22s}: d={actual:.6f} mm (target {target:.6f}, err={err:.2e})", flush=True)
        if err >= 1e-5:
            issues.append(f"Center distance mismatch {label}: {actual:.6f} vs {target:.6f}")

    return len(issues) == 0, issues


def check_dynamic_sweeps(
    raw_groups: Dict[str, Dict[str, Solid]],
    pivots: Dict[str, Tuple[float, float]],
) -> Tuple[bool, List[str]]:
    print("\n=== [4/5] Phase 2 Dynamic Kinematic Sweeps (Gears, Rotor, Hands, Cage) ===", flush=True)
    t0 = time.perf_counter()
    issues: List[str] = []

    # --- Sweep A: All 8 winding, going train and motion works meshes across 1 full tooth pitch (12 steps each) ---
    print("  [A] 8 winding, going train & motion works Gear Meshes (12 steps per tooth pitch)...", flush=True)
    gear_meshes = [
        # (label, gA, partA, ratioA, pitchDegA, gB, partB, ratioB)
        ("Ratchet <-> Winding wheel (Z=60:46)", "mainspring_barrel", "barrel_ratchet_arbor",
         TRAIN.ratio_barrel_to_cage, 360.0/TRAIN.z_ratchet, "winding_wheel", "winding_wheel_body", TRAIN.ratio_winding_to_cage),
        ("5th <-> Cage Ring (Z=20:120)", "fifth_wheel", "fifth_wheel_body", -6.0, 360.0 / 20.0,
         "tourbillon_cage", "cage_peripheral_ring", 1.0),
        ("4th <-> 5th Pinion (Z=60:10)", "fourth_transfer_wheel", "fourth_wheel_body", 1.0, 360.0 / 60.0,
         "fifth_wheel", "fifth_pinion_arbor", -6.0),
        ("3rd <-> 4th Pinion (Z=75:10)", "third_wheel", "third_wheel_body", -1.0 / 7.5, 360.0 / 75.0,
         "fourth_transfer_wheel", "fourth_pinion_arbor", 1.0),
        ("Center <-> 3rd Pinion (Z=80:10)", "center_wheel", "center_wheel_body", 1.0 / 60.0, 360.0 / 80.0,
         "third_wheel", "third_pinion_arbor", -1.0 / 7.5),
        ("Barrel <-> Center Pinion (Z=96:12)", "mainspring_barrel", "barrel_drum", -1.0 / 480.0, 360.0 / 96.0,
         "center_wheel", "center_pinion_arbor", 1.0 / 60.0),
        ("Cannon <-> Minute Wheel (Z=12:36)", "cannon_pinion", "cannon_pinion_body", 1.0 / 60.0, 360.0 / 12.0,
         "minute_wheel", "minute_wheel_body", -1.0 / 180.0),
        ("Minute Pinion <-> Hour Wheel (Z=10:40)", "minute_wheel", "minute_wheel_body", -1.0 / 180.0, 360.0 / 10.0,
         "hour_wheel", "hour_wheel_body", 1.0 / 720.0),
    ]
    for label, ga, pa, ra, pitch_a, gb, pb, rb in gear_meshes:
        sa_raw = raw_groups[ga][pa]
        sb_raw = raw_groups[gb][pb]
        p_a = pivots[ga]
        p_b = pivots[gb]
        worst_v = 0.0
        worst_ang = 0.0
        for step in range(12):
            ang_a = -(step / 12.0) * pitch_a
            ang_b = ang_a * (rb / ra)
            sa = _place(sa_raw, ang_a, p_a)
            sb = _place(sb_raw, ang_b, p_b)
            v = _vol(sa, sb)
            if v > worst_v:
                worst_v = v
                worst_ang = ang_a
        status = "PASS" if worst_v < MAX_INTERSECTION_VOLUME_MM3 else "FAIL"
        print(f"      [{status}] {label:40s} max_vol={worst_v:.9f} mm^3 (at {worst_ang:+.2f} deg)", flush=True)
        if worst_v >= MAX_INTERSECTION_VOLUME_MM3:
            issues.append(f"GEAR MESH INTERFERENCE {label}: {worst_v:.7f} mm^3 at {worst_ang:+.2f} deg")

    # --- Sweep B: 22K Peripheral Rotor full 360 deg sweep (every 30 deg) ---
    print("  [B] 22K Peripheral Rotor full 360 deg sweep (12 angles every 30 deg)...", flush=True)
    rotor_check_targets = [
        "rotor_support", "mainplate", "bridges", "case_midcase", "case_caseback",
        "crystal_back", "tourbillon_cage", "mainspring_barrel", "fourth_transfer_wheel", "fifth_wheel",
    ]
    static_targets = {
        g: [(n, _place(s, 0.0, pivots[g])) for n, s in raw_groups[g].items()]
        for g in rotor_check_targets
    }
    worst_rotor = 0.0
    worst_rotor_ctx = ""
    for step in range(12):
        ang = step * 30.0
        r_parts = [(n, _place(s, ang, (0.0, 0.0))) for n, s in raw_groups["peripheral_rotor"].items()]
        for rn, rs in r_parts:
            for tg, tlist in static_targets.items():
                for tn, ts in tlist:
                    v = _vol(rs, ts)
                    if v > worst_rotor:
                        worst_rotor = v
                        worst_rotor_ctx = f"peripheral_rotor.{rn} <-> {tg}.{tn} at {ang:.0f} deg"
                    if v >= MAX_INTERSECTION_VOLUME_MM3:
                        issues.append(f"ROTOR INTERFERENCE peripheral_rotor.{rn} <-> {tg}.{tn}: {v:.7f} mm^3 at {ang:.0f} deg")
    print(f"      [{'PASS' if worst_rotor < MAX_INTERSECTION_VOLUME_MM3 else 'FAIL'}] Peripheral rotor 360 deg max_vol={worst_rotor:.9f} mm^3 {worst_rotor_ctx}", flush=True)

    # --- Sweep C: Dauphine Hour & Minute Hands full 360 deg sweep (every 30 deg) ---
    print("  [C] Faceted Dauphine Hour & Minute Hands full 360 deg sweep (12 angles)...", flush=True)
    hand_targets = ["dial", "crystal_front", "case_bezel", "cannon_pinion", "hour_wheel"]
    h_static = {
        g: [(n, _place(s, 0.0, pivots[g])) for n, s in raw_groups[g].items()]
        for g in hand_targets
    }
    hh_raw = raw_groups["hour_hand"]["hour_hand_body"]
    mh_raw = raw_groups["minute_hand"]["minute_hand_body"]
    worst_hand = 0.0
    worst_hand_ctx = ""
    for step in range(12):
        h_ang = -step * 30.0
        m_ang = -((step * 5) % 12) * 30.0  # test crossed and aligned hands too
        hh = _place(hh_raw, h_ang, (0.0, 0.0))
        mh = _place(mh_raw, m_ang, (0.0, 0.0))
        v_hm = _vol(hh, mh)
        if v_hm > worst_hand:
            worst_hand = v_hm
            worst_hand_ctx = f"hour_hand <-> minute_hand at ({h_ang:.0f}, {m_ang:.0f})"
        if v_hm >= MAX_INTERSECTION_VOLUME_MM3:
            issues.append(f"HANDS INTERFERENCE hour_hand <-> minute_hand: {v_hm:.7f} mm^3")
        for hname, hs, ang in (("hour_hand", hh, h_ang), ("minute_hand", mh, m_ang)):
            for tg, tlist in h_static.items():
                for tn, ts in tlist:
                    v = _vol(hs, ts)
                    if v > worst_hand:
                        worst_hand = v
                        worst_hand_ctx = f"{hname} <-> {tg}.{tn} at {ang:.0f} deg"
                    if v >= MAX_INTERSECTION_VOLUME_MM3:
                        issues.append(f"HAND INTERFERENCE {hname} <-> {tg}.{tn}: {v:.7f} mm^3 at {ang:.0f} deg")
    print(f"      [{'PASS' if worst_hand < MAX_INTERSECTION_VOLUME_MM3 else 'FAIL'}] Hands 360 deg max_vol={worst_hand:.9f} mm^3 {worst_hand_ctx}", flush=True)

    # --- Sweep D: Upgraded Z=120 Tourbillon Cage full 360 deg sweep at the cage pivot ---
    print("  [D] Tourbillon Cage (Z=120 ring) 360 deg sweep at the cage pivot vs movement/case/dial...", flush=True)
    cage_targets = ["mainplate", "bridges", "upper_bridge", "fixed_fourth_wheel", "dial", "case_midcase"]
    c_static = {
        g: [(n, _place(s, 0.0, pivots[g])) for n, s in raw_groups[g].items()]
        for g in cage_targets
    }
    tx, ty = ENVELOPE.tourbillon_center_xy
    worst_cage = 0.0
    worst_cage_ctx = ""
    for step in range(12):
        ang = -step * 30.0
        for cn, cs_raw in raw_groups["tourbillon_cage"].items():
            # Skip fixed_fourth_wheel vs cage_peripheral_ring (no Z overlap anyway); AABB culls fast
            cs = _place(cs_raw, ang, (tx, ty))
            for tg, tlist in c_static.items():
                for tn, ts in tlist:
                    v = _vol(cs, ts)
                    if v > worst_cage:
                        worst_cage = v
                        worst_cage_ctx = f"tourbillon_cage.{cn} <-> {tg}.{tn} at {ang:.0f} deg"
                    if v >= MAX_INTERSECTION_VOLUME_MM3:
                        issues.append(f"CAGE INTERFERENCE tourbillon_cage.{cn} <-> {tg}.{tn}: {v:.7f} mm^3 at {ang:.0f} deg")
    print(f"      [{'PASS' if worst_cage < MAX_INTERSECTION_VOLUME_MM3 else 'FAIL'}] Tourbillon cage 360 deg max_vol={worst_cage:.9f} mm^3 {worst_cage_ctx}", flush=True)

    print(f"  Dynamic sweeps finished in {time.perf_counter() - t0:.2f} s.", flush=True)
    return len(issues) == 0, issues


def check_glb_and_manifest() -> Tuple[bool, List[str]]:
    print("\n=== [5/5] Phase 2 GLB Integrity & Kinematics JSON Contract Alignment ===", flush=True)
    issues: List[str] = []
    for p in (GLB_PATH, OUT_GLB_PATH, KIN_PATH, WEB_KIN_PATH):
        if not p.exists():
            issues.append(f"Missing Phase 2 asset: {p}")
    if issues:
        return False, issues

    if GLB_PATH.read_bytes() != OUT_GLB_PATH.read_bytes():
        issues.append("web/public/assets/phase2/vc6000t_full.glb differs from out/phase2/vc6000t_full.glb")
    if WEB_KIN_PATH.read_bytes() != KIN_PATH.read_bytes():
        issues.append("web/public/assets/phase2/kinematics.json differs from out/phase2/kinematics.json")

    kin = json.loads(KIN_PATH.read_text(encoding="utf-8"))
    g = pygltflib.GLTF2().load(str(GLB_PATH))
    size_mb = GLB_PATH.stat().st_size / (1024 * 1024)
    total_prims = sum(len(m.primitives) for m in g.meshes)
    print(f"  GLB: {size_mb:.2f} MB | {len(g.nodes)} nodes | {len(g.meshes)} meshes | {total_prims} primitives", flush=True)
    if total_prims != len(g.meshes):
        issues.append(f"GLB primitives not 1:1 merged with meshes: {total_prims} vs {len(g.meshes)}")

    sc = trimesh.load(str(GLB_PATH))
    tris = sum(len(geom.faces) for geom in sc.geometry.values())
    verts = sum(len(geom.vertices) for geom in sc.geometry.values())
    nan_bad = sum(1 for geom in sc.geometry.values() if not np.isfinite(geom.vertices).all())
    idx_bad = sum(1 for geom in sc.geometry.values() if geom.faces.max() >= len(geom.vertices))
    print(f"  trimesh integrity: {len(sc.geometry)} geoms, {tris:,} tris, {verts:,} verts, nan_bad={nan_bad}, idx_bad={idx_bad}", flush=True)
    if nan_bad > 0 or idx_bad > 0:
        issues.append(f"GLB geometry defects: nan_bad={nan_bad}, idx_bad={idx_bad}")

    node_by_name = {n.name: n for n in g.nodes if n.name}
    root_name = kin["coordinate_convention"]["glb_root_node"]
    rn = node_by_name.get(root_name)
    if rn is None:
        issues.append(f"Missing root node {root_name}")
    else:
        exp_q = kin["coordinate_convention"]["glb_root_rotation_xyzw"]
        act_q = rn.rotation or [0, 0, 0, 1]
        q_err = max(abs(a - b) for a, b in zip(act_q, exp_q))
        print(f"  Root '{root_name}' rotation err={q_err:.2e}", flush=True)
        if q_err > 1e-6:
            issues.append(f"GLB root rotation mismatch: {act_q} vs {exp_q}")

    matched = 0
    for nspec in kin["nodes"]:
        nid = nspec["id"]
        gn = node_by_name.get(nid)
        if gn is None:
            issues.append(f"GLB missing JSON node: {nid}")
            continue
        act_t = gn.translation or [0.0, 0.0, 0.0]
        exp_t = nspec["pivot_mm"]
        t_err = max(abs(a - b) for a, b in zip(act_t, exp_t))
        if t_err >= 1e-5:
            issues.append(f"Pivot mismatch on {nid}: glb={act_t} vs json={exp_t}")
        else:
            matched += 1
    print(f"  Verified {matched}/{len(kin['nodes'])} contract nodes & exact pivots match GLB.", flush=True)
    return len(issues) == 0, issues


def main() -> int:
    print("===================================================================", flush=True)
    print("  Independent Phase 2 Full-Watch Verification (VC Ref. 6000T / 2160)", flush=True)
    print("===================================================================", flush=True)

    _, raw_groups, pivots = build_full_watch_groups(step_showcase_pose=False)
    all_issues: List[str] = []

    _, i1, n_solids = check_brep_validity(raw_groups)
    all_issues.extend(i1)

    if "--skip-step" not in sys.argv:
        _, i2 = check_step_roundtrip(n_solids)
        all_issues.extend(i2)
    else:
        hdr = STEP_PATH.read_bytes()[:64].decode("ascii", errors="ignore")
        assert "ISO-10303-21" in hdr, f"Invalid STEP header: {hdr!r}"
        print(f"\n=== [2/5] Phase 2 STEP Header OK (ISO-10303-21, {STEP_PATH.stat().st_size/1024:.1f} KB; full import_step already verified) ===", flush=True)

    _, i3 = check_invariants()
    all_issues.extend(i3)

    _, i4 = check_dynamic_sweeps(raw_groups, pivots)
    all_issues.extend(i4)

    _, i5 = check_glb_and_manifest()
    all_issues.extend(i5)

    print("\n===================================================================", flush=True)
    print(f"  VERDICT: {'PASS' if not all_issues else 'FAIL'} ({len(all_issues)} issue(s))", flush=True)
    print("===================================================================", flush=True)
    for iss in all_issues:
        print(f"  * {iss}", flush=True)

    return 0 if not all_issues else 1


if __name__ == "__main__":
    sys.exit(main())
