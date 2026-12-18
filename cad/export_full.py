"""Phase 2 Master Assembler, Zero-Interference Verifier & Exporter for the COMPLETE 1:1
Vacheron Constantin Traditionnelle Tourbillon Ref. 6000T/000R-B346 (Calibre 2160).

Assembles:
- Phase 1 Verified Core 5-Piece Tourbillon positioned at (0.000, -8.380, 0.000)
  (with peripheral drive ring upgraded to Z_cage=120, m=0.095 -> exact 60.000000:1 closure!)
- Full Calibre 2160 Going Train, Mainspring Barrel, 12:1 Motion Works & Keyless Works
- 22K Gold Peripheral Oscillating Weight + 3 Ruby Guide Rollers
- Perlage Mainplate + 4 Sculpted Côtes de Genève Bridges + Rubies + Chatons + Blued Screws
- Exterior Silvered Opaline Dial, Applied 18K Indices/Maltese Cross, Faceted Dauphine Hands
- 18K 5N Pink Gold Stepped Case (Ø41.00 x 10.40 mm), Fluted Caseback, Crown & AR Sapphires

Exports:
- out/phase2/vc6000t_full.step
- out/phase2/vc6000t_full.glb  (synced -> web/public/assets/phase2/vc6000t_full.glb)
- out/phase2/kinematics.json   (synced -> web/public/assets/phase2/kinematics.json)
"""

from __future__ import annotations

import copy
import json
import math
import shutil
import time
from pathlib import Path
from typing import Dict, List, Tuple

import trimesh
from build123d import Axis, Color, Compound, Location, Solid, Unit, export_gltf, export_step

from cad.export import ESCAPE_INITIAL_PHASE_DEG, merge_glb_primitives
from cad.exterior import (
    build_case_parts,
    build_crystal_parts,
    build_dial_parts,
    build_hands_parts,
)
from cad.horology.escapement import build_escape_wheel_parts, build_pallet_fork_parts
from cad.horology.gears import build_peripheral_drive_ring
from cad.movement.going_train import build_going_train_groups
from cad.movement.peripheral_rotor import (
    build_peripheral_rotor_parts,
    build_rotor_support_parts,
)
from cad.movement.plates_bridges import (
    build_bridges_and_jewels_parts,
    build_mainplate_parts,
)
from cad.params import (
    AXIAL,
    BALANCE,
    CALIBER,
    ESCAPEMENT,
    GEAR,
    HAIRSPRING,
    MAX_INTERSECTION_VOLUME_MM3,
    assert_parametric_invariants,
)
from cad.params_full import (
    ENVELOPE,
    FULL_AXIAL,
    FULL_EXPLODE_VECTORS_MM,
    KEYLESS,
    MOTION,
    ROTOR,
    TRAIN,
    assert_full_movement_invariants,
)
from cad.parts.tourbillon_mvp import (
    build_balance_wheel_parts,
    build_fixed_fourth_wheel_parts,
    build_hairspring_parts,
    build_tourbillon_cage_parts,
    build_upper_bridge_parts,
)

# Authentic haute horlogerie RGB colors for STEP & GLB
FULL_MATERIAL_COLORS: Dict[str, Color] = {
    "pink_gold_5n_polished": Color(0.90, 0.67, 0.54),
    "satin_gold_5n": Color(0.88, 0.66, 0.48),
    "gold_22k_rotor": Color(0.90, 0.73, 0.42),
    "satin_brass": Color(0.86, 0.74, 0.46),
    "silver_opaline_dial": Color(0.92, 0.91, 0.89),
    "cotes_de_geneve": Color(0.79, 0.81, 0.84),
    "perlage": Color(0.73, 0.75, 0.78),
    "black_polished_steel": Color(0.89, 0.91, 0.94),
    "brushed_rhodium_steel": Color(0.83, 0.85, 0.88),
    "escapement_steel": Color(0.78, 0.80, 0.84),
    "synthetic_ruby": Color(0.64, 0.04, 0.18),
    "blued_steel": Color(0.09, 0.23, 0.48),
    "hairspring_alloy": Color(0.24, 0.39, 0.66),
    "sapphire_crystal": Color(0.88, 0.93, 0.98, 0.22),
}

FULL_MATERIAL_PREFIX_RULES: Dict[str, str] = {
    "ruby_": "synthetic_ruby",
    "blued_": "blued_steel",
    "upper_bridge_chaton": "satin_gold_5n",
    "upper_bridge_screws": "black_polished_steel",
    "upper_bridge_": "black_polished_steel",
    "bridge_gold_chatons": "satin_gold_5n",
    "bridge_steel_screws": "black_polished_steel",
    "bridge_": "cotes_de_geneve",
    "mainplate": "perlage",
    "cage_peripheral_": "brushed_rhodium_steel",
    "cage_": "brushed_rhodium_steel",
    "fixed_fourth_": "satin_gold_5n",
    "balance_wheel_": "satin_gold_5n",
    "balance_staff_": "escapement_steel",
    "escape_": "escapement_steel",
    "pallet_": "escapement_steel",
    "hairspring_": "hairspring_alloy",
    "rotor_gold_": "gold_22k_rotor",
    "rotor_carrier_": "brushed_rhodium_steel",
    "rotor_support_": "escapement_steel",
    "winding_wheel_body": "satin_brass",
    "barrel_drum": "satin_brass",
    "barrel_ratchet_": "brushed_rhodium_steel",
    "center_wheel_": "satin_brass",
    "center_pinion_": "escapement_steel",
    "third_wheel_": "satin_brass",
    "third_pinion_": "escapement_steel",
    "fourth_wheel_": "satin_brass",
    "fourth_pinion_": "escapement_steel",
    "fifth_wheel_": "satin_brass",
    "fifth_pinion_": "escapement_steel",
    "cannon_pinion_": "escapement_steel",
    "minute_wheel_": "satin_brass",
    "hour_wheel_": "satin_brass",
    "keyless_": "escapement_steel",
    "dial_plate": "silver_opaline_dial",
    "dial_tourbillon_ring": "brushed_rhodium_steel",
    "dial_indices": "pink_gold_5n_polished",
    "hour_hand": "pink_gold_5n_polished",
    "minute_hand": "pink_gold_5n_polished",
    "case_": "pink_gold_5n_polished",
    "crystal_": "sapphire_crystal",
}


def _resolve_material_id(part_name: str) -> str:
    # Longest matching prefix wins
    best_mat = "brushed_rhodium_steel"
    best_len = -1
    for prefix, mat_id in FULL_MATERIAL_PREFIX_RULES.items():
        if part_name.startswith(prefix) and len(prefix) > best_len:
            best_mat = mat_id
            best_len = len(prefix)
    return best_mat


def _tag_parts(parts_dict: Dict[str, Solid]) -> List[Solid]:
    tagged: List[Solid] = []
    for name, solid in parts_dict.items():
        s = copy.copy(solid)
        s.label = name
        s.color = FULL_MATERIAL_COLORS[_resolve_material_id(name)]
        tagged.append(s)
    return tagged


def build_phase2_tourbillon_cage_parts() -> Dict[str, Solid]:
    """Reuse verified Phase 1 cage with peripheral drive ring upgraded to Z=120, m=0.095 mm."""
    cage_parts = build_tourbillon_cage_parts()
    z_lo0, z_lo1 = AXIAL.lower_carriage
    cage_parts["cage_peripheral_ring"] = build_peripheral_drive_ring(
        z=ENVELOPE.cage_drive_teeth,       # 120 teeth (exact 60.000000:1 going train closure!)
        module_mm=ENVELOPE.cage_drive_module_mm,  # 0.095 mm -> pitch Ø11.400 mm exact!
        inner_radius_mm=5.225,
        z_min=z_lo0,
        z_max=z_lo1,
        backlash_mm=0.012,
    )
    return cage_parts


def build_full_watch_groups(
    step_showcase_pose: bool = False,
) -> Tuple[Compound, Dict[str, Dict[str, Solid]], Dict[str, Tuple[float, float]]]:
    """Build the complete Phase 2 Ref. 6000T Watch assembly.

    Returns (root_compound, raw_groups_by_node, node_world_xy_pivots).
    When `step_showcase_pose=True`:
      - Tourbillon pallet_fork (+5.25 deg) & balance_wheel (-25.0 deg) in physical locked rest
      - Hands posed at iconic haute horlogerie 10:10 (hour=-305 deg, minute=-60 deg CW)
    When `step_showcase_pose=False` (GLB export):
      - All kinematic nodes exported in exact 0.0 deg reference orientation for Web3D runtime.
    """
    assert_parametric_invariants()
    assert_full_movement_invariants()

    tx, ty = ENVELOPE.tourbillon_center_xy  # (0.0, -8.380)
    xe, ye = ESCAPEMENT.o_escape_xy
    xp, yp = ESCAPEMENT.o_pallet_xy

    # --- A. 6 o'clock Tourbillon Core (all placed relative to (0, -8.380)) ---
    fourth_parts = build_fixed_fourth_wheel_parts()
    cage_parts = build_phase2_tourbillon_cage_parts()
    escape_parts = build_escape_wheel_parts(escape_phase_deg=ESCAPE_INITIAL_PHASE_DEG)
    pallet_parts = build_pallet_fork_parts()
    balance_parts = build_balance_wheel_parts()
    hairspring_parts = build_hairspring_parts()
    upper_bridge_parts = build_upper_bridge_parts()

    n_fourth = Compound(label="fixed_fourth_wheel", children=_tag_parts(fourth_parts)).moved(Location((tx, ty, 0.0)))
    n_escape = Compound(label="escape_wheel", children=_tag_parts(escape_parts)).moved(Location((xe, ye, 0.0)))

    n_pallet_raw = Compound(label="pallet_fork", children=_tag_parts(pallet_parts))
    n_balance_raw = Compound(label="balance_wheel", children=_tag_parts(balance_parts))
    if step_showcase_pose:
        n_pallet_raw = n_pallet_raw.rotate(Axis.Z, +0.5 * ESCAPEMENT.pallet_lift_deg)
        n_balance_raw = n_balance_raw.rotate(Axis.Z, -0.5 * ESCAPEMENT.balance_lift_deg)
    n_pallet = n_pallet_raw.moved(Location((xp, yp, 0.0)))
    n_balance = n_balance_raw
    n_hairspring = Compound(label="hairspring", children=_tag_parts(hairspring_parts))

    n_cage = Compound(
        label="tourbillon_cage",
        children=[*_tag_parts(cage_parts), n_escape, n_pallet, n_balance, n_hairspring],
    ).moved(Location((tx, ty, 0.0)))
    n_upper_bridge = Compound(label="upper_bridge", children=_tag_parts(upper_bridge_parts)).moved(Location((tx, ty, 0.0)))

    # --- B. Calibre 2160 Going Train, Barrel, Motion Works & Keyless Works ---
    train_groups = build_going_train_groups()
    ob = TRAIN.o_barrel_xy
    oc = TRAIN.o_center_xy
    o3 = TRAIN.o_third_xy
    o4 = TRAIN.o_fourth_xy
    o5 = TRAIN.o_fifth_xy
    om = MOTION.o_minute_wheel_xy

    n_winding = Compound(label="winding_wheel", children=_tag_parts(train_groups["winding_wheel"])).moved(Location((*TRAIN.o_winding_xy,0)))
    n_barrel = Compound(label="mainspring_barrel", children=_tag_parts(train_groups["mainspring_barrel"])).moved(Location((ob[0], ob[1], 0.0)))
    n_center = Compound(label="center_wheel", children=_tag_parts(train_groups["center_wheel"]))
    n_third = Compound(label="third_wheel", children=_tag_parts(train_groups["third_wheel"])).moved(Location((o3[0], o3[1], 0.0)))
    n_fourth_tr = Compound(label="fourth_transfer_wheel", children=_tag_parts(train_groups["fourth_transfer_wheel"])).moved(Location((o4[0], o4[1], 0.0)))
    n_fifth = Compound(label="fifth_wheel", children=_tag_parts(train_groups["fifth_wheel"])).moved(Location((o5[0], o5[1], 0.0)))
    n_cannon = Compound(label="cannon_pinion", children=_tag_parts(train_groups["cannon_pinion"]))
    n_min_w = Compound(label="minute_wheel", children=_tag_parts(train_groups["minute_wheel"])).moved(Location((om[0], om[1], 0.0)))
    n_hour_w = Compound(label="hour_wheel", children=_tag_parts(train_groups["hour_wheel"]))
    n_keyless = Compound(label="keyless_works", children=_tag_parts(train_groups["keyless_works"]))

    # --- C. 22K Peripheral Rotor & Support Rollers ---
    rotor_parts = build_peripheral_rotor_parts()
    rotor_support = build_rotor_support_parts()
    n_rotor = Compound(label="peripheral_rotor", children=_tag_parts(rotor_parts))
    n_rotor_support = Compound(label="rotor_support", children=_tag_parts(rotor_support))

    # --- D. Perlage Mainplate & Sculpted Côtes de Genève Bridges ---
    mainplate_parts = build_mainplate_parts()
    bridges_parts = build_bridges_and_jewels_parts()
    n_mainplate = Compound(label="mainplate", children=_tag_parts(mainplate_parts))
    n_bridges = Compound(label="bridges", children=_tag_parts(bridges_parts))

    # --- E. Exterior: Dial, Faceted Dauphine Hands, 18K Pink Gold Case & Sapphires ---
    dial_parts = build_dial_parts()
    hands_parts = build_hands_parts()
    case_parts = build_case_parts()
    crystal_parts = build_crystal_parts()

    n_dial = Compound(label="dial", children=_tag_parts(dial_parts))
    n_hour_hand = Compound(label="hour_hand", children=_tag_parts(hands_parts["hour_hand"]))
    n_minute_hand = Compound(label="minute_hand", children=_tag_parts(hands_parts["minute_hand"]))
    if step_showcase_pose:
        # Classic 10:10 haute horlogerie hands pose (CW = negative around +Z)
        n_hour_hand = n_hour_hand.rotate(Axis.Z, -305.0)
        n_minute_hand = n_minute_hand.rotate(Axis.Z, -60.0)

    n_case_mid = Compound(label="case_midcase", children=_tag_parts({"case_midcase": case_parts["case_midcase"]}))
    n_case_bezel = Compound(label="case_bezel", children=_tag_parts({"case_bezel": case_parts["case_bezel"]}))
    n_case_back = Compound(label="case_caseback", children=_tag_parts({"case_caseback": case_parts["case_caseback"]}))
    n_case_crown = Compound(label="case_crown", children=_tag_parts({"case_crown": case_parts["case_crown"]}))
    n_crystal_front = Compound(label="crystal_front", children=_tag_parts({"crystal_front": crystal_parts["crystal_front"]}))
    n_crystal_back = Compound(label="crystal_back", children=_tag_parts({"crystal_back": crystal_parts["crystal_back"]}))

    root = Compound(
        label="vc6000t_full",
        children=[
            n_fixed := n_fourth,
            n_cage,
            n_upper_bridge,
            n_barrel,
            n_winding,
            n_center,
            n_third,
            n_fourth_tr,
            n_fifth,
            n_cannon,
            n_min_w,
            n_hour_w,
            n_keyless,
            n_rotor,
            n_rotor_support,
            n_mainplate,
            n_bridges,
            n_dial,
            n_hour_hand,
            n_minute_hand,
            n_case_mid,
            n_case_bezel,
            n_case_back,
            n_case_crown,
            n_crystal_front,
            n_crystal_back,
        ],
    )
    _ = n_fixed

    raw_groups: Dict[str, Dict[str, Solid]] = {
        "fixed_fourth_wheel": fourth_parts,
        "tourbillon_cage": cage_parts,
        "escape_wheel": escape_parts,
        "pallet_fork": pallet_parts,
        "balance_wheel": balance_parts,
        "hairspring": hairspring_parts,
        "upper_bridge": upper_bridge_parts,
        **train_groups,
        "peripheral_rotor": rotor_parts,
        "rotor_support": rotor_support,
        "mainplate": mainplate_parts,
        "bridges": bridges_parts,
        "dial": dial_parts,
        "hour_hand": hands_parts["hour_hand"],
        "minute_hand": hands_parts["minute_hand"],
        "case_midcase": {"case_midcase": case_parts["case_midcase"]},
        "case_bezel": {"case_bezel": case_parts["case_bezel"]},
        "case_caseback": {"case_caseback": case_parts["case_caseback"]},
        "case_crown": {"case_crown": case_parts["case_crown"]},
        "crystal_front": {"crystal_front": crystal_parts["crystal_front"]},
        "crystal_back": {"crystal_back": crystal_parts["crystal_back"]},
    }

    world_pivots: Dict[str, Tuple[float, float]] = {
        "fixed_fourth_wheel": (tx, ty),
        "tourbillon_cage": (tx, ty),
        "escape_wheel": (tx + xe, ty + ye),
        "pallet_fork": (tx + xp, ty + yp),
        "balance_wheel": (tx, ty),
        "hairspring": (tx, ty),
        "upper_bridge": (tx, ty),
        "mainspring_barrel": ob,
        "winding_wheel": TRAIN.o_winding_xy,
        "center_wheel": oc,
        "third_wheel": o3,
        "fourth_transfer_wheel": o4,
        "fifth_wheel": o5,
        "cannon_pinion": oc,
        "minute_wheel": om,
        "hour_wheel": oc,
        "keyless_works": (0.0, 0.0),
        "peripheral_rotor": (0.0, 0.0),
        "rotor_support": (0.0, 0.0),
        "mainplate": (0.0, 0.0),
        "bridges": (0.0, 0.0),
        "dial": (0.0, 0.0),
        "hour_hand": (0.0, 0.0),
        "minute_hand": (0.0, 0.0),
        "case_midcase": (0.0, 0.0),
        "case_bezel": (0.0, 0.0),
        "case_caseback": (0.0, 0.0),
        "case_crown": (0.0, 0.0),
        "crystal_front": (0.0, 0.0),
        "crystal_back": (0.0, 0.0),
    }
    return root, raw_groups, world_pivots


def verify_full_watch_assembly(
    raw_groups: Dict[str, Dict[str, Solid]],
    world_pivots: Dict[str, Tuple[float, float]],
) -> None:
    """Validate every solid's B-Rep integrity and pairwise zero-interference across the ENTIRE watch."""
    total_solids = 0
    for gname, parts in raw_groups.items():
        for pname, solid in parts.items():
            total_solids += 1
            assert solid.is_valid, f"Invalid B-Rep solid: {gname}.{pname}"
            assert solid.volume > 0.0, f"Zero-volume solid: {gname}.{pname}"
    print(f"[CHECK] All {total_solids} B-Rep solids verified valid (is_valid=True, volume>0).")

    # Check pairwise intersection in physical locked-rest pose (bal=-25, pal=+5.25, esc=0, cage=0)
    world_groups: Dict[str, List[Tuple[str, Solid]]] = {}
    for gname, parts in raw_groups.items():
        px, py = world_pivots[gname]
        wlist: List[Tuple[str, Solid]] = []
        for pname, solid in parts.items():
            s = solid
            if gname == "pallet_fork":
                s = s.rotate(Axis.Z, +0.5 * ESCAPEMENT.pallet_lift_deg)
            elif gname == "balance_wheel":
                s = s.rotate(Axis.Z, -0.5 * ESCAPEMENT.balance_lift_deg)
            if abs(px) > 1e-12 or abs(py) > 1e-12:
                s = s.moved(Location((px, py, 0.0)))
            wlist.append((pname, s))
        world_groups[gname] = wlist

    gnames = list(world_groups.keys())
    checked = 0
    max_vol = 0.0
    failures: List[str] = []

    for i in range(len(gnames)):
        for j in range(i + 1, len(gnames)):
            ga, gb = gnames[i], gnames[j]
            for na, sa in world_groups[ga]:
                bba = sa.bounding_box()
                for nb, sb in world_groups[gb]:
                    bbb = sb.bounding_box()
                    if (
                        bba.max.X < bbb.min.X - 1e-6 or bbb.max.X < bba.min.X - 1e-6
                        or bba.max.Y < bbb.min.Y - 1e-6 or bbb.max.Y < bba.min.Y - 1e-6
                        or bba.max.Z < bbb.min.Z - 1e-6 or bbb.max.Z < bba.min.Z - 1e-6
                    ):
                        continue
                    checked += 1
                    inter = sa & sb
                    vol = inter.volume if inter else 0.0
                    if vol > max_vol:
                        max_vol = vol
                    if vol > MAX_INTERSECTION_VOLUME_MM3:
                        failures.append(f"  OVERLAP {ga}.{na} <-> {gb}.{nb}: {vol:.7f} mm^3")

    if failures:
        raise AssertionError("Phase 2 Full Watch interference detected:\n" + "\n".join(failures))
    print(
        f"[CHECK] Full Watch Zero-Interference PASSED across {checked} broadphase-overlapping "
        f"inter-group solid pairs (max_vol = {max_vol:.9f} mm^3 < {MAX_INTERSECTION_VOLUME_MM3})."
    )


def build_phase2_kinematics_manifest() -> dict:
    """Emit the complete Phase 2 runtime kinematics.json aligned 1:1 with web/src/engine/kinematics.ts."""
    tx, ty = ENVELOPE.tourbillon_center_xy
    xe, ye = ESCAPEMENT.o_escape_xy
    xp, yp = ESCAPEMENT.o_pallet_xy
    ob = TRAIN.o_barrel_xy
    oc = TRAIN.o_center_xy
    o3 = TRAIN.o_third_xy
    o4 = TRAIN.o_fourth_xy
    o5 = TRAIN.o_fifth_xy
    om = MOTION.o_minute_wheel_xy

    def _node(
        nid: str,
        parent: str | None,
        role: str,
        layer_group: str,
        pivot_xy: Tuple[float, float],
        z_range: Tuple[float, float],
        explode_key: str,
        mat_hint: str,
        ratio: float | None = None,
    ) -> dict:
        d = {
            "id": nid,
            "parent": parent,
            "kinematic_role": role,
            "layer": layer_group,
            "layer_group": layer_group,
            "pivot_mm": [pivot_xy[0], pivot_xy[1], 0.0],
            "axis": [0, 0, 1],
            "rotation_axis": [0, 0, 1],
            "z_range_mm": list(z_range),
            "explode_vector_mm": list(FULL_EXPLODE_VECTORS_MM[explode_key]),
            "default_material_id": mat_hint,
            "material_hint": mat_hint,
        }
        if ratio is not None:
            d["ratio_to_cage"] = ratio
        return d

    return {
        "schema_version": "2.0.0",
        "phase": "phase2",
        "asset_paths": {
            "glb": "/assets/phase2/vc6000t_full.glb",
            "kinematics_json": "/assets/phase2/kinematics.json",
            "step_deliverable": "out/phase2/vc6000t_full.step",
        },
        "coordinate_convention": {
            "cad_units": "mm",
            "glb_units": "mm",
            "glb_root_node": "vc6000t_full",
            "glb_root_rotation_xyzw": [-0.7071067811865475, 0.0, 0.0, 0.7071067811865475],
            "rotation_axis": [0, 0, 1],
            "cw_sign": -1,
        },
        "tourbillon_center_mm": [tx, ty, 0.0],
        "caliber": {
            "brand": CALIBER.brand,
            "model": CALIBER.model,
            "reference": CALIBER.reference,
            "caliber": CALIBER.caliber,
            "movement_diameter_mm": ENVELOPE.diameter_mm,
            "movement_thickness_mm": CALIBER.movement_thickness_mm,
            "case_diameter_mm": CALIBER.case_diameter_mm,
            "case_thickness_mm": CALIBER.case_thickness_mm,
            "aperture_diameter_mm": ENVELOPE.tourbillon_aperture_diameter_mm,
            "frequency_hz": CALIBER.frequency_hz,
            "vph": CALIBER.vph,
            "beats_per_second": CALIBER.beats_per_second,
            "tourbillon_period_s": CALIBER.tourbillon_period_s,
            "cage_direction": CALIBER.cage_direction,
        },
        "gear_ratios": {
            "fixed_fourth_wheel": 0.0,
            "tourbillon_cage": 1.0,
            "escape_wheel": GEAR.ratio_escape_to_cage,
            "fifth_wheel": TRAIN.ratio_fifth_to_cage,
            "fourth_transfer_wheel": TRAIN.ratio_fourth_to_cage,
            "third_wheel": TRAIN.ratio_third_to_cage,
            "center_wheel": TRAIN.ratio_center_to_cage,
            "mainspring_barrel": TRAIN.ratio_barrel_to_cage,
            "cannon_pinion": TRAIN.ratio_center_to_cage,
            "minute_hand": TRAIN.ratio_center_to_cage,
            "minute_wheel": MOTION.ratio_minute_wheel_to_cage,
            "hour_wheel": MOTION.ratio_hour_wheel_to_cage,
            "hour_hand": MOTION.ratio_hour_wheel_to_cage,
        },
        "escapement": {
            "escape_teeth": ESCAPEMENT.escape_teeth,
            "escape_outside_radius_mm": ESCAPEMENT.escape_outside_radius_mm,
            "escape_initial_phase_deg": ESCAPE_INITIAL_PHASE_DEG,
            "center_distance_fourth_escape_mm": GEAR.center_distance_mm,
            "center_distance_escape_pallet_mm": ESCAPEMENT.l_escape_to_pallet_mm,
            "center_distance_balance_pallet_mm": ESCAPEMENT.l_balance_to_pallet_mm,
            "o_balance_xy_mm": [0.0, 0.0],
            "o_escape_xy_mm": [xe, ye],
            "o_pallet_xy_mm": [xp, yp],
            "escape_step_deg_per_beat": ESCAPEMENT.escape_step_deg_per_beat,
            "cage_step_deg_per_beat": ESCAPEMENT.escape_step_deg_per_beat / GEAR.ratio_escape_to_cage,
            "balance_amplitude_deg": BALANCE.amplitude_deg,
            "balance_lift_deg": ESCAPEMENT.balance_lift_deg,
            "pallet_lift_deg": ESCAPEMENT.pallet_lift_deg,
            "pallet_rest_angles_deg": list(ESCAPEMENT.pallet_rest_angles_deg),
            "lock_ratio": ESCAPEMENT.lock_ratio,
            "impulse_ratio": ESCAPEMENT.impulse_ratio,
            "drop_ratio": ESCAPEMENT.drop_ratio,
        },
        "hairspring": {
            "id": "hairspring",
            "parent": "tourbillon_cage",
            "procedural_in_web3d": True,
            "pivot_mm": [0.0, 0.0, AXIAL.hairspring_flat_coils[0]],
            "inner_radius_mm": HAIRSPRING.inner_radius_mm,
            "outer_radius_mm": HAIRSPRING.outer_radius_mm,
            "turns": HAIRSPRING.turns,
            "wire_radial_thickness_mm": HAIRSPRING.wire_radial_thickness_mm,
            "wire_axial_height_mm": HAIRSPRING.wire_axial_height_mm,
            "flat_z_range_mm": list(AXIAL.hairspring_flat_coils),
            "overcoil_z_range_mm": list(AXIAL.hairspring_overcoil_plane),
            "overcoil_rise_turns": HAIRSPRING.overcoil_rise_turns,
            "overcoil_terminal_radius_mm": HAIRSPRING.overcoil_terminal_radius_mm,
            "stud_angle_deg": HAIRSPRING.stud_angle_deg,
            "max_radial_strain": HAIRSPRING.max_radial_strain,
            "material_id": "hairspring_alloy",
        },
        "nodes": [
            # Tourbillon core at (0, -8.380)
            _node("fixed_fourth_wheel", "vc6000t_full", "static", "tourbillon", (tx, ty), AXIAL.fixed_fourth_wheel, "fixed_fourth_wheel", "satin_gold_5n", 0.0),
            _node("tourbillon_cage", "vc6000t_full", "cage", "tourbillon", (tx, ty), (0.0, AXIAL.blued_screw_head[1]), "tourbillon_cage", "brushed_rhodium_steel", 1.0),
            _node("escape_wheel", "tourbillon_cage", "escape_wheel", "tourbillon", (xe, ye), (0.02, 2.22), "escape_wheel", "escapement_steel", 10.0),
            _node("pallet_fork", "tourbillon_cage", "pallet_fork", "tourbillon", (xp, yp), (0.60, 2.22), "pallet_fork", "escapement_steel"),
            _node("balance_wheel", "tourbillon_cage", "balance_wheel", "tourbillon", (0.0, 0.0), (0.60, 4.18), "balance_wheel", "satin_gold_5n"),
            _node("hairspring", "tourbillon_cage", "hairspring_procedural", "tourbillon", (0.0, 0.0), AXIAL.hairspring_envelope, "hairspring", "hairspring_alloy"),
            _node("upper_bridge", "vc6000t_full", "static", "tourbillon", (tx, ty), (AXIAL.upper_bar_bridge[0], AXIAL.upper_cap_jewel[1]), "upper_bridge", "black_polished_steel"),
            # Going train & barrel
            _node("winding_wheel","vc6000t_full","gear","gear_train",TRAIN.o_winding_xy,(-0.86,-0.09),"barrel_ratchet","satin_brass",TRAIN.ratio_winding_to_cage),
            _node("mainspring_barrel", "vc6000t_full", "gear", "gear_train", ob, (-0.42, 2.35), "barrel_ratchet", "satin_brass", TRAIN.ratio_barrel_to_cage),
            _node("center_wheel", "vc6000t_full", "gear", "gear_train", oc, (-0.86, 3.58), "going_train", "satin_brass", TRAIN.ratio_center_to_cage),
            _node("third_wheel", "vc6000t_full", "gear", "gear_train", o3, (-0.84, 2.88), "going_train", "satin_brass", TRAIN.ratio_third_to_cage),
            _node("fourth_transfer_wheel", "vc6000t_full", "gear", "gear_train", o4, (-0.84, 2.88), "going_train", "satin_brass", TRAIN.ratio_fourth_to_cage),
            _node("fifth_wheel", "vc6000t_full", "gear", "gear_train", o5, (-0.84, 2.88), "going_train", "satin_brass", TRAIN.ratio_fifth_to_cage),
            # Motion works & keyless
            _node("cannon_pinion", "vc6000t_full", "gear", "gear_train", oc, (3.65, 6.18), "motion_works", "escapement_steel", TRAIN.ratio_center_to_cage),
            _node("minute_wheel", "vc6000t_full", "gear", "gear_train", om, (3.65, 4.40), "motion_works", "satin_brass", MOTION.ratio_minute_wheel_to_cage),
            _node("hour_wheel", "vc6000t_full", "gear", "gear_train", oc, (4.10, 5.80), "motion_works", "satin_brass", MOTION.ratio_hour_wheel_to_cage),
            _node("keyless_works", "vc6000t_full", "static", "gear_train", (0.0, 0.0), (-0.42, 2.75), "keyless_works", "escapement_steel"),
            # Peripheral rotor
            _node("peripheral_rotor", "vc6000t_full", "peripheral_rotor", "peripheral_rotor", (0.0, 0.0), (-0.95, 0.35), "peripheral_rotor", "gold_22k_rotor"),
            _node("rotor_support", "vc6000t_full", "static", "peripheral_rotor", (0.0, 0.0), (0.04, 2.55), "mainplate", "synthetic_ruby"),
            # Mainplate & Côtes de Genève bridges
            _node("mainplate", "vc6000t_full", "static", "plates_bridges", (0.0, 0.0), (-0.52, 4.05), "mainplate", "perlage"),
            _node("bridges", "vc6000t_full", "static", "plates_bridges", (0.0, 0.0), (-1.10, 3.40), "bridges", "cotes_de_geneve"),
            # Dial & Hands
            _node("dial", "vc6000t_full", "static", "dial_hands", (0.0, 0.0), (4.72, 5.46), "dial", "silver_opaline_dial"),
            _node("hour_hand", "vc6000t_full", "hour_hand", "dial_hands", (0.0, 0.0), (5.58, 5.86), "hour_hand", "pink_gold_5n_polished", MOTION.ratio_hour_wheel_to_cage),
            _node("minute_hand", "vc6000t_full", "minute_hand", "dial_hands", (0.0, 0.0), (6.00, 6.28), "minute_hand", "pink_gold_5n_polished", TRAIN.ratio_center_to_cage),
            # Case & Sapphire Crystals
            _node("case_midcase", "vc6000t_full", "static", "case_crystal", (0.0, 0.0), (-2.24, 5.15), "case_midcase", "pink_gold_5n_polished"),
            _node("case_bezel", "vc6000t_full", "static", "case_crystal", (0.0, 0.0), (5.15, 7.05), "case_bezel", "pink_gold_5n_polished"),
            _node("case_caseback", "vc6000t_full", "static", "case_crystal", (0.0, 0.0), (-2.85, -0.95), "case_caseback", "pink_gold_5n_polished"),
            _node("case_crown", "vc6000t_full", "static", "case_crystal", (0.0, 0.0), (-1.05, 4.75), "case_crown", "pink_gold_5n_polished"),
            _node("crystal_front", "vc6000t_full", "static", "case_crystal", (0.0, 0.0), (6.25, 7.55), "crystal_front", "sapphire_crystal"),
            _node("crystal_back", "vc6000t_full", "static", "case_crystal", (0.0, 0.0), (-2.65, -1.85), "crystal_back", "sapphire_crystal"),
        ],
        "material_prefix_rules": dict(FULL_MATERIAL_PREFIX_RULES),
    }


def export_phase2() -> None:
    t0 = time.perf_counter()
    repo_root = Path(__file__).resolve().parent.parent
    out_dir = repo_root / "out" / "phase2"
    web_dir = repo_root / "web" / "public" / "assets" / "phase2"
    out_dir.mkdir(parents=True, exist_ok=True)
    web_dir.mkdir(parents=True, exist_ok=True)

    print("[BUILD] Constructing COMPLETE Phase 2 Ref. 6000T / Calibre 2160 Watch B-Rep assembly...")
    root_glb, raw_groups, world_pivots = build_full_watch_groups(step_showcase_pose=False)
    print(f"[BUILD] Full watch built in {time.perf_counter() - t0:.2f} s.")

    verify_full_watch_assembly(raw_groups, world_pivots)

    root_step, _, _ = build_full_watch_groups(step_showcase_pose=True)

    step_path = out_dir / "vc6000t_full.step"
    glb_path = out_dir / "vc6000t_full.glb"
    json_path = out_dir / "kinematics.json"

    print(f"[EXPORT] Writing FULL STEP (locked rest + 10:10 hands) -> {step_path}")
    export_step(root_step, str(step_path))

    print(f"[EXPORT] Writing FULL GLB  (neutral 0-deg reference, fine tessellation) -> {glb_path}")
    export_gltf(
        root_glb,
        str(glb_path),
        unit=Unit.M,            # 1.0 GLB unit == 1.0 mm directly in Three.js
        binary=True,
        linear_deflection=0.005,
        angular_deflection=0.10,
    )
    old_p, new_p = merge_glb_primitives(glb_path)
    print(f"[OPTIMIZE] Merged GLB primitives: {old_p:,} -> {new_p} (1 draw call per named part)")

    manifest = build_phase2_kinematics_manifest()
    json_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Sync GLB + kinematics.json -> web/public/assets/phase2/
    shutil.copy2(glb_path, web_dir / "vc6000t_full.glb")
    shutil.copy2(json_path, web_dir / "kinematics.json")

    scene = trimesh.load(str(glb_path))
    tri_count = sum(len(g.faces) for g in scene.geometry.values())
    vert_count = sum(len(g.vertices) for g in scene.geometry.values())

    print("\n=== PHASE 2 COMPLETE WATCH EXPORT SUMMARY ===")
    print(f"  STEP: {step_path} ({step_path.stat().st_size / 1024:.1f} KB)")
    print(f"  GLB : {glb_path} ({glb_path.stat().st_size / 1024:.1f} KB)")
    print(f"  JSON: {json_path} ({json_path.stat().st_size / 1024:.1f} KB)")
    print(f"  Synced to: {web_dir}")
    print(f"  Parts: {sum(len(v) for v in raw_groups.values())} solids across {len(raw_groups)} kinematic nodes")
    print(f"  GLB Mesh: {tri_count:,} triangles, {vert_count:,} vertices ({new_p} draw calls)")
    print(f"  Total time: {time.perf_counter() - t0:.2f} s")


if __name__ == "__main__":
    export_phase2()
