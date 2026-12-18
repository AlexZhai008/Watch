"""Headless Blender Cycles Photorealism, Weighted-Normal & AO Baking Pipeline.

Phase 3: Museum-Grade 1:1 Vacheron Constantin Traditionnelle Tourbillon
(Ref. 6000T/000R-B346 / Calibre 2160).

Usage:
    blender.exe --background --python blender/polish_and_bake.py -- \
        --input out/phase2/vc6000t_full.glb \
        --output out/phase3/vc6000t_master.glb \
        --samples 32
"""

from __future__ import annotations

import argparse
import math
import json
import struct
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterable

import bmesh
import bpy
import numpy as np


# ---------------------------------------------------------------------------
# Horology part classification
# ---------------------------------------------------------------------------

def _base_name(name: str) -> str:
    """Strip Blender duplicate suffixes like '.001' while preserving base id."""
    if "." in name:
        head, tail = name.rsplit(".", 1)
        if tail.isdigit():
            return head.lower()
    return name.lower()


def is_skip_bake(name: str) -> bool:
    n = _base_name(name)
    if n.startswith("crystal_") or "crystal" in n:
        return True
    if "hairspring" in n or "balance_spring" in n:
        return True
    if n.startswith("ruby_") or "_ruby" in n or "jewel" in n:
        return True
    return False


def is_hero_res(name: str) -> bool:
    n = _base_name(name)
    hero_exact_or_prefix = (
        "case_midcase",
        "case_bezel",
        "case_caseback",
        "dial_plate",
        "mainplate",
        "bridge_barrel",
        "bridge_train",
        "bridge_tourbillon",
        "upper_bridge_bar",
        "rotor_gold_mass",
        "cage_upper_maltese",
        "cage_lower_carriage",
        "barrel_drum",
    )
    return any(n == p or n.startswith(p) for p in hero_exact_or_prefix)


def smooth_angle_deg_for(name: str) -> float:
    """Return angle threshold (degrees) for crisp-vs-smooth shading."""
    n = _base_name(name)
    # Diamond-faceted Dauphine hands & baton indices: keep central ridge razor-sharp
    if any(k in n for k in ("hour_hand", "minute_hand", "dial_indices")):
        return 8.0
    # Gear teeth, pinions, escapement, ratchets: crisp tooth flanks, smooth hubs/rims
    if any(
        k in n
        for k in (
            "_wheel_body",
            "_pinion",
            "escape_",
            "pallet_",
            "fixed_fourth_wheel",
            "cage_peripheral_ring",
            "barrel_ratchet",
            "keyless_works",
        )
    ):
        return 24.0
    # Curved / chamfered haute horlogerie exterior, bridges, cages, rotor, crystals, rubies
    return 35.0


def planar_uv_scale_mm(name: str) -> float:
    """Return planar CAD-XY UV diameter/tile size in mm matching Web3D horologyMaterials.ts."""
    n = _base_name(name)
    if n.startswith("dial_plate"):
        return 35.2
    if n.startswith("case_caseback"):
        return 41.0
    if n.startswith("bridge_barrel") or n.startswith("bridge_train") or n.startswith("bridge_tourbillon"):
        return 31.0
    if n.startswith("rotor_gold_mass") or n.startswith("rotor_carrier_ring"):
        return 31.0
    return 16.0


def occlusion_group_for(name: str) -> tuple[str, float, float, float]:
    """Return (group_name, ao_distance_mm, ao_min, ao_gamma).

    Grouping prevents moving parts (hands, rotor, wheels, cage) from baking
    frozen ghost shadows onto static parts or picking up static shadows that
    would rotate unnaturally with the part.
    """
    n = _base_name(name)

    # Static watch body & dial & bridges
    static_tokens = (
        "case_",
        "dial_",
        "mainplate",
        "bridge_",
        "upper_bridge",
        "fixed_fourth_wheel",
        "keyless_works",
        "rotor_support",
        "blued_bridge_screws",
        "blued_movement_screws",
    )
    if any(n.startswith(t) for t in static_tokens):
        if n.startswith("dial_plate"):
            # Keep silver opaline dial luminous while indices/bezel cast delicate contact shadow
            return ("static", 2.8, 0.48, 1.05)
        if n.startswith("case_"):
            return ("static", 2.8, 0.24, 1.18)
        return ("static", 2.8, 0.22, 1.20)

    # Rigidly co-rotating tourbillon carriage sub-assembly
    cage_rigid_tokens = (
        "cage_lower_carriage",
        "cage_peripheral_ring",
        "cage_pillars",
        "cage_sub_bridge",
        "cage_upper_maltese",
        "blued_screw",
    )
    if any(n == t or n.startswith(t) for t in cage_rigid_tokens):
        return ("cage_rigid", 2.8, 0.24, 1.18)

    # Rigidly co-rotating peripheral rotor assembly
    if n.startswith("rotor_gold_mass") or n.startswith("rotor_carrier_ring"):
        return ("rotor_rigid", 2.8, 0.24, 1.20)

    # Individually rotating parts (wheels, balance, escapement, hands, barrel) -> self-AO only
    return ("self", 2.8, 0.25, 1.15)


# ---------------------------------------------------------------------------
# Blender scene helpers
# ---------------------------------------------------------------------------

def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_active_single(obj: bpy.types.Object) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def polish_mesh_normals_and_uvs(obj: bpy.types.Object, needs_ao: bool) -> None:
    """Weld B-Rep seam doubles, set angle-based sharp edges, WeightedNormal, and UVs.

    NEVER touches obj.location / obj.rotation_* / obj.scale so kinematic pivots
    stay identical to < 1e-6 mm.
    """
    mesh: bpy.types.Mesh = obj.data
    n = _base_name(obj.name)
    angle_rad = math.radians(smooth_angle_deg_for(obj.name))
    scale_mm = planar_uv_scale_mm(obj.name)
    inv_scale = 1.0 / scale_mm

    # 1. Edit mesh cleanly via BMesh: weld CAD B-Rep face seams (10 nm) & mark sharp edges
    bm = bmesh.new()
    bm.from_mesh(mesh)

    if "hairspring" not in n:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)

    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    for f in bm.faces:
        f.smooth = True

    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            e.smooth = ang <= angle_rad
            # Isolate the planar engraving land from the shallow outer cone.
            # Blender local Y is -CAD Z. Weighted normals must never interpolate
            # the shoulder across the long triangles between spanner recesses.
            if n.startswith("case_caseback") and all(abs(v.co.y - 2.85) < 1e-4 for v in e.verts):
                if ang > 1e-4:
                    e.smooth = False
        else:
            e.smooth = False

    # 2. Create/populate slot 0 planar UVMap matching Web3D TEXCOORD_0 convention
    # Local Blender (x, -z, y) corresponds to CAD (x, y, z).
    # Blender glTF exporter outputs v_gltf = 1.0 - v_bl, so set v_bl = 0.5 - y / D
    # so exported TEXCOORD_0 has (u, v) = (0.5 + x / D, 0.5 + y / D).
    uv_layer = bm.loops.layers.uv.get("UVMap")
    if uv_layer is None:
        uv_layer = bm.loops.layers.uv.new("UVMap")

    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (0.5 + co.x * inv_scale, 0.5 - co.z * inv_scale)

    bm.to_mesh(mesh)
    bm.free()

    # Handle legacy Blender < 4.1 auto-smooth gracefully if present
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.pi

    mesh.update()

    # 3. Apply WeightedNormal modifier (face-area weighted, preserving sharp edges)
    # Only touches vertex split normals; zero effect on object transform or vertices.
    if "hairspring" not in n and len(mesh.polygons) > 0:
        set_active_single(obj)
        mod = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
        mod.mode = "FACE_AREA"
        mod.weight = 50
        mod.keep_sharp = True
        mod.thresh = 0.01
        bpy.ops.object.modifier_apply(modifier=mod.name)

    # 4. Generate non-overlapping slot 1 UVMap_AO (TEXCOORD_1) via Smart UV Project
    if needs_ao and len(mesh.polygons) > 0:
        # Ensure UVMap is slot 0 and UVMap_AO is slot 1
        while len(mesh.uv_layers) > 1:
            mesh.uv_layers.remove(mesh.uv_layers[-1])
        uv_ao = mesh.uv_layers.new(name="UVMap_AO")
        mesh.uv_layers.active = uv_ao
        mesh.uv_layers.active_index = 1

        set_active_single(obj)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(66.0),
            island_margin=0.008,
            area_weight=0.0,
            correct_aspect=True,
            scale_to_bounds=True,
        )
        bpy.ops.object.mode_set(mode="OBJECT")

        # Keep UVMap_AO active for baking, UVMap active_render as slot 0
        mesh.uv_layers[0].active_render = True
        mesh.uv_layers.active = mesh.uv_layers[1]


# ---------------------------------------------------------------------------
# Cycles AO baking + glTF Material Output wiring
# ---------------------------------------------------------------------------

def get_or_create_gltf_output_group() -> bpy.types.NodeTree:
    """Create the official Blender glTF 2.0 'glTF Material Output' node group."""
    name = "glTF Material Output"
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]

    ng = bpy.data.node_groups.new(name=name, type="ShaderNodeTree")
    if hasattr(ng, "interface"):
        ng.interface.new_socket(
            name="Occlusion",
            in_out="INPUT",
            socket_type="NodeSocketFloat",
        )
    else:
        ng.inputs.new("NodeSocketFloat", "Occlusion")
    return ng


def setup_cycles_cpu(samples: int) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = False  # Clean sharp micro-crevices without blurry smear
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 0
    scene.cycles.transmission_bounces = 0
    scene.cycles.transparent_max_bounces = 0
    scene.render.bake.margin = 8
    if hasattr(scene.render.bake, "margin_type"):
        scene.render.bake.margin_type = "EXTEND"
    scene.render.bake.use_clear = True
    scene.render.bake.use_selected_to_active = False

    # Pure white world fallback (we bake via ShaderNodeAmbientOcclusion -> Emit for exact mm distance)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs[1].default_value = 1.0


def build_bake_material(
    obj_name: str,
    ao_img: bpy.types.Image,
    ao_distance: float,
    only_local: bool,
) -> bpy.types.Material:
    """Temporary Cycles emit material outputting exact-distance ShaderNodeAmbientOcclusion."""
    mat = bpy.data.materials.new(name=f"__bake_{obj_name}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    # Each of the 32 Cycles samples evaluates four short AO rays.
    ao.samples = 4
    ao.inside = False
    ao.only_local = only_local
    ao.inputs["Distance"].default_value = ao_distance
    ao.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

    nt.links.new(ao.outputs["AO"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    # Unconnected target Image Texture node (selected & active for Cycles bake target)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = ao_img
    tex.select = True
    nt.nodes.active = tex

    return mat


def shape_ao_image_contrast(img: bpy.types.Image, ao_min: float, gamma: float) -> tuple[float, float, float]:
    """Apply gentle museum-grade contrast curve so crevices pop without muddying parts."""
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    rgba = buf.reshape((-1, 4))

    raw = np.clip(rgba[:, 0], 0.0, 1.0)
    shaped = np.clip(ao_min + (1.0 - ao_min) * np.power(raw, gamma), 0.0, 1.0)

    rgba[:, 0] = shaped
    rgba[:, 1] = shaped
    rgba[:, 2] = shaped
    rgba[:, 3] = 1.0

    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return float(shaped.min()), float(shaped.mean()), float(shaped.max())


def attach_export_material_with_ao(
    obj: bpy.types.Object,
    orig_mat: bpy.types.Material | None,
    ao_img: bpy.types.Image,
) -> None:
    """Create a per-mesh PBR material wired with UVMap_AO -> glTF Material Output (Occlusion)."""
    mat_name = f"mat_{obj.name}"
    if orig_mat is not None:
        mat = orig_mat.copy()
        mat.name = mat_name
    else:
        mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    nt = mat.node_tree

    # Ensure Principled BSDF exists
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Remove any old glTF Material Output / AO texture nodes if re-running
    for node in list(nt.nodes):
        if node.type == "GROUP" and node.node_tree and node.node_tree.name == "glTF Material Output":
            nt.nodes.remove(node)

    # Add UVMap_AO -> Image Texture (Non-Color) -> glTF Material Output (Occlusion)
    uv_node = nt.nodes.new("ShaderNodeUVMap")
    uv_node.uv_map = "UVMap_AO"
    uv_node.location = (-600, -350)

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = ao_img
    tex_node.location = (-350, -350)

    gltf_out = nt.nodes.new("ShaderNodeGroup")
    gltf_out.node_tree = get_or_create_gltf_output_group()
    gltf_out.location = (0, -350)

    nt.links.new(uv_node.outputs["UV"], tex_node.inputs["Vector"])
    nt.links.new(tex_node.outputs["Color"], gltf_out.inputs["Occlusion"])

    obj.data.materials.clear()
    obj.data.materials.append(mat)


def set_render_visibility(all_meshes: Iterable[bpy.types.Object], visible_set: set[bpy.types.Object]) -> None:
    for m in all_meshes:
        hide = m not in visible_set
        m.hide_render = hide
        m.hide_viewport = hide


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def restore_node_names(path: Path) -> None:
    """glTF permits a mesh and its container to share a name. Blender objects cannot."""
    data = path.read_bytes()
    length, kind = struct.unpack_from("<II", data, 12)
    doc = json.loads(data[20:20+length])
    for node in doc["nodes"]:
        if "mesh" in node:
            mesh_name = doc["meshes"][node["mesh"]]["name"]
            if _base_name(node["name"]) != mesh_name.lower():
                raise ValueError(f"Ambiguous part name {node['name']} / {mesh_name}")
            node["name"] = mesh_name
    chunk = json.dumps(doc, separators=(",", ":")).encode()
    chunk += b" " * (-len(chunk) % 4)
    tail = data[20+length:]
    path.write_bytes(data[:8] + struct.pack("<III", 20+len(chunk)+len(tail), len(chunk), kind)
                     + chunk + tail)


def publish(source: Path, master: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads(source.with_name("kinematics.json").read_text(encoding="utf8"))
    manifest["phase"] = "phase3"
    manifest["asset_paths"].update(glb="/assets/phase3/" + master.name,
                                   kinematics_json="/assets/phase3/kinematics.json")
    target = master.with_name("kinematics.json")
    target.write_text(json.dumps(manifest, indent=2), encoding="utf8")
    subprocess.run([str(root / ".venv/Scripts/python.exe"), str(root / "blender/audit_glb.py"),
                    "--glb", str(master), "--source", str(source), "--kinematics", str(target)],
                   check=True)
    public = root / "web/public/assets/phase3"
    public.mkdir(parents=True, exist_ok=True)
    for path in [master, target]:
        shutil.copy2(path, public / path.name)


def run_pipeline(
    input_glb: Path,
    output_glb: Path,
    samples: int = 32,
    hero_res: int = 1024,
    small_res: int = 512,
    skip_bake: bool = False,
) -> None:
    t0 = time.perf_counter()
    print(f"[polish_and_bake] Blender {bpy.app.version_string}")
    print(f"[polish_and_bake] Input : {input_glb}")
    print(f"[polish_and_bake] Output: {output_glb}")
    print(f"[polish_and_bake] Cycles samples={samples}, hero={hero_res}, small={small_res}")

    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(input_glb))

    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    print(f"[polish_and_bake] Imported {len(bpy.data.objects)} objects ({len(mesh_objs)} meshes)")

    # Record original material per mesh before baking
    orig_mats: dict[bpy.types.Object, bpy.types.Material | None] = {}
    bake_targets: list[bpy.types.Object] = []
    for obj in mesh_objs:
        orig_mats[obj] = obj.data.materials[0] if len(obj.data.materials) > 0 else None
        needs_ao = (not skip_bake) and (not is_skip_bake(obj.name))
        polish_mesh_normals_and_uvs(obj, needs_ao=needs_ao)
        if needs_ao:
            bake_targets.append(obj)

    print(
        f"[polish_and_bake] Polished normals & UVs for {len(mesh_objs)} meshes "
        f"({len(bake_targets)} queued for Cycles AO bake) in {time.perf_counter() - t0:.1f}s"
    )

    if not skip_bake:
        setup_cycles_cpu(samples=samples)

        # Build visibility sets per occlusion group (exclude crystals & hairspring everywhere)
        static_occluders: set[bpy.types.Object] = set()
        cage_occluders: set[bpy.types.Object] = set()
        rotor_occluders: set[bpy.types.Object] = set()

        for obj in mesh_objs:
            n = _base_name(obj.name)
            if "crystal" in n or "hairspring" in n:
                continue
            grp, _, _, _ = occlusion_group_for(obj.name)
            if grp == "static" or n in ("ruby_upper_cap_jewel", "ruby_movement_jewels", "ruby_rotor_rollers"):
                static_occluders.add(obj)
            if grp == "cage_rigid" or n == "ruby_cage_jewels":
                cage_occluders.add(obj)
            if grp == "rotor_rigid":
                rotor_occluders.add(obj)

        baked_images: dict[bpy.types.Object, bpy.types.Image] = {}

        for idx, obj in enumerate(bake_targets, start=1):
            tb = time.perf_counter()
            res = hero_res if is_hero_res(obj.name) else small_res
            grp, ao_dist, ao_min, ao_gamma = occlusion_group_for(obj.name)

            if grp == "static":
                vis = static_occluders | {obj}
                only_local = False
            elif grp == "cage_rigid":
                vis = cage_occluders | {obj}
                only_local = False
            elif grp == "rotor_rigid":
                vis = rotor_occluders | {obj}
                only_local = False
            else:
                vis = {obj}
                only_local = True

            set_render_visibility(mesh_objs, vis)

            img_name = f"ao_{obj.name}"
            ao_img = bpy.data.images.new(name=img_name, width=res, height=res, alpha=False, float_buffer=False)
            ao_img.colorspace_settings.name = "Non-Color"
            ao_img.file_format = "PNG"

            bake_mat = build_bake_material(obj.name, ao_img, ao_distance=ao_dist, only_local=only_local)
            obj.data.materials.clear()
            obj.data.materials.append(bake_mat)

            # Ensure UVMap_AO is active during bake
            if "UVMap_AO" in obj.data.uv_layers:
                obj.data.uv_layers.active = obj.data.uv_layers["UVMap_AO"]

            set_active_single(obj)
            bpy.ops.object.bake(type="EMIT", uv_layer="UVMap_AO")
            obj.data.uv_layers.active_index = 0

            mn, mean, mx = shape_ao_image_contrast(ao_img, ao_min=ao_min, gamma=ao_gamma)
            baked_images[obj] = ao_img

            # Clean up temporary bake material
            obj.data.materials.clear()
            bpy.data.materials.remove(bake_mat)

            print(
                f"  [{idx:2d}/{len(bake_targets)}] {obj.name:30s} {res:4d}px "
                f"grp={grp:11s} dist={ao_dist:.1f}mm AO=[{mn:.2f}, {mean:.2f}, {mx:.2f}] "
                f"({time.perf_counter() - tb:.1f}s)"
            )

        # Restore visibility on all objects before export
        set_render_visibility(mesh_objs, set(mesh_objs))

        # Bind per-mesh PBR + glTF Material Output (Occlusion) materials
        for obj in bake_targets:
            attach_export_material_with_ao(obj, orig_mats[obj], baked_images[obj])

    # Export final master GLB
    output_glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")

    export_kwargs = dict(
        filepath=str(output_glb),
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_jpeg_quality=92,
        export_unused_images=False,
        export_unused_textures=False,
    )
    # Filter kwargs for Blender version compatibility (4.2 / 4.3 / 5.x)
    op_props = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    filtered_kwargs = {k: v for k, v in export_kwargs.items() if k in op_props}

    bpy.ops.export_scene.gltf(**filtered_kwargs)
    restore_node_names(output_glb)
    size_mb = output_glb.stat().st_size / (1024 * 1024)
    print(f"[polish_and_bake] Exported {output_glb} ({size_mb:.2f} MB) in {time.perf_counter() - t0:.1f}s")


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    p = argparse.ArgumentParser(description="Blender Cycles AO bake & polish pipeline for VC Ref. 6000T")
    p.add_argument("--input", default="out/phase2/vc6000t_full.glb", help="Input CAD GLB path")
    p.add_argument("--output", default="out/phase3/vc6000t_master.glb", help="Output polished & AO-baked GLB path")
    p.add_argument("--samples", type=int, default=32, help="Cycles CPU bake samples (default: 32)")
    p.add_argument("--hero-res", type=int, default=1024, help="AO resolution for hero parts (default: 1024)")
    p.add_argument("--small-res", type=int, default=512, help="AO resolution for small parts (default: 512)")
    p.add_argument("--skip-bake", action="store_true", help="Skip Cycles AO baking (fast geometry/UV dry run)")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = parse_args()
    if args.skip_bake and Path(args.output).resolve() == Path(__file__).resolve().parents[1] / "out/phase3/vc6000t_master.glb":
        raise ValueError("Choose a separate --output for an unbaked preview")
    run_pipeline(
        input_glb=Path(args.input).resolve(),
        output_glb=Path(args.output).resolve(),
        samples=args.samples,
        hero_res=args.hero_res,
        small_res=args.small_res,
        skip_bake=args.skip_bake,
    )

    if not args.skip_bake and Path(args.output).resolve() == Path(__file__).resolve().parents[1] / "out/phase3/vc6000t_master.glb":
        publish(Path(args.input).resolve(), Path(args.output).resolve())
