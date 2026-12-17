"""Post-export glTF 2.0 audit for Phase 3 Cycles-baked master GLB.

Verifies:
1. All kinematic containers in kinematics.json exist with exact parent hierarchy.
2. All kinematic container pivot translations match kinematics.json to < 1e-5 mm.
3. Root Z-up -> Y-up orientation is preserved identically.
4. Baked meshes carry TEXCOORD_0, TEXCOORD_1, and valid occlusionTexture (texCoord=1).
5. Planar TEXCOORD_0 on dial_plate / case_caseback / bridges / rotor_gold_mass matches
   Three.js (0.5 + x/D, 0.5 + y/D) convention.
"""

from __future__ import annotations

import argparse
import json
from io import BytesIO
from PIL import Image
import sys
from pathlib import Path

import numpy as np
import pygltflib


def _read_accessor_vec(gltf: pygltflib.GLTF2, acc_idx: int) -> np.ndarray:
    acc = gltf.accessors[acc_idx]
    bv = gltf.bufferViews[acc.bufferView]
    blob = gltf.binary_blob()
    comp_count = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc.type]
    dtype = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}[acc.componentType]
    offset = (bv.byteOffset or 0) + (acc.byteOffset or 0)
    stride = bv.byteStride or (comp_count * np.dtype(dtype).itemsize)
    if stride == comp_count * np.dtype(dtype).itemsize:
        arr = np.frombuffer(blob, dtype=dtype, count=acc.count * comp_count, offset=offset)
        return arr.reshape((acc.count, comp_count))
    out = np.empty((acc.count, comp_count), dtype=dtype)
    for i in range(acc.count):
        base = offset + i * stride
        out[i] = np.frombuffer(blob, dtype=dtype, count=comp_count, offset=base)
    return out


def audit_glb(glb_path: Path, kinematics_path: Path, expect_ao: bool = True, source: Path | None = None) -> int:
    gltf = pygltflib.GLTF2().load(str(glb_path))
    kin = json.loads(kinematics_path.read_text(encoding="utf-8"))

    size_mb = glb_path.stat().st_size / (1024 * 1024)
    print(f"[audit] File: {glb_path} ({size_mb:.2f} MB)")
    print(
        f"[audit] Nodes={len(gltf.nodes)} Meshes={len(gltf.meshes)} "
        f"Materials={len(gltf.materials)} Textures={len(gltf.textures)} Images={len(gltf.images)}"
    )

    errors: list[str] = []

    if source:
        original = pygltflib.GLTF2().load(str(source))
        def paths(doc):
            parents = {child: i for i, node in enumerate(doc.nodes) for child in node.children or []}
            def path(i):
                return (path(parents[i]) if i in parents else ()) + (doc.nodes[i].name,)
            return {path(i): n for i, n in enumerate(doc.nodes)}

        before, after = paths(original), paths(gltf)
        if len(gltf.nodes) != 87 or len(gltf.meshes) != 57 or before.keys() != after.keys() or len(after) != 87:
            errors.append(f"CAD node path mismatch: {before.keys() ^ after.keys()}")
        for key in before.keys() & after.keys():
            a, b = before[key], after[key]
            if (a.mesh is None) != (b.mesh is None) or a.matrix != b.matrix:
                errors.append(f"Wrong attachment or matrix at {key}")
            for field, default in [("translation", [0]*3), ("rotation", [0,0,0,1]), ("scale", [1]*3)]:
                x, y = (np.array(getattr(n, field) or default) for n in (a, b))
                if not np.allclose(x, y, atol=1e-6, rtol=0):
                    errors.append(f"Changed {field} at {key}")
            if a.mesh is not None and b.mesh is not None:
                def bounds(doc, idx):
                    attr = doc.meshes[idx].primitives[0].attributes
                    pos = _read_accessor_vec(doc, attr.POSITION)
                    return np.stack([pos.min(0), pos.max(0)])
                if not np.allclose(bounds(original, a.mesh), bounds(gltf, b.mesh), atol=1e-5, rtol=0):
                    errors.append(f"Changed local bounds at {key}")
        print(f"[audit] Compared {len(after)} full node paths, transforms and part bounds to CAD")

    # Build parent lookup & name lookup (prefer container nodes without mesh when duplicate names exist)
    parent_of: dict[int, int] = {}
    for idx, node in enumerate(gltf.nodes):
        for ch in node.children or []:
            parent_of[ch] = idx

    nodes_by_name: dict[str, list[int]] = {}
    for idx, node in enumerate(gltf.nodes):
        if node.name:
            nodes_by_name.setdefault(node.name, []).append(idx)

    # 1. Check root node
    root_name = kin["coordinate_convention"]["glb_root_node"]
    if root_name not in nodes_by_name:
        errors.append(f"Missing root node '{root_name}'")
    else:
        r_idx = nodes_by_name[root_name][0]
        r_node = gltf.nodes[r_idx]
        expected_q = np.array(kin["coordinate_convention"]["glb_root_rotation_xyzw"], dtype=np.float64)
        actual_q = np.array(r_node.rotation or [0.0, 0.0, 0.0, 1.0], dtype=np.float64)
        # Quaternion q and -q represent the same rotation
        q_err = min(np.linalg.norm(actual_q - expected_q), np.linalg.norm(actual_q + expected_q))
        print(f"[audit] Root '{root_name}' rotation={actual_q.round(6).tolist()} (err={q_err:.2e})")
        if q_err > 1e-4:
            errors.append(f"Root '{root_name}' quaternion mismatch: actual={actual_q.tolist()}, expected={expected_q.tolist()}")

    # 2. Check all kinematic containers from kinematics.json
    max_pivot_err = 0.0
    checked_containers = 0
    for knode in kin["nodes"]:
        nid = knode["id"]
        exp_parent = knode["parent"]
        exp_pivot = np.array(knode["pivot_mm"], dtype=np.float64)

        cand = nodes_by_name.get(nid, [])
        if not cand:
            errors.append(f"Missing kinematic container node '{nid}'")
            continue

        # Pick container node whose parent matches expected parent (or non-mesh node)
        chosen = cand[0]
        for idx in cand:
            p_idx = parent_of.get(idx)
            p_name = gltf.nodes[p_idx].name if p_idx is not None else None
            if p_name == exp_parent and gltf.nodes[idx].mesh is None:
                chosen = idx
                break
            if p_name == exp_parent:
                chosen = idx

        n = gltf.nodes[chosen]
        p_idx = parent_of.get(chosen)
        act_parent = gltf.nodes[p_idx].name if p_idx is not None else None
        if act_parent != exp_parent:
            errors.append(f"Node '{nid}' parent mismatch: actual='{act_parent}', expected='{exp_parent}'")

        act_pivot = np.array(n.translation or [0.0, 0.0, 0.0], dtype=np.float64)
        err = float(np.linalg.norm(act_pivot - exp_pivot))
        max_pivot_err = max(max_pivot_err, err)
        if err > 1e-5:
            errors.append(f"Node '{nid}' pivot drift {err:.6f} mm (actual={act_pivot.tolist()}, expected={exp_pivot.tolist()})")
        checked_containers += 1

    print(f"[audit] Checked {checked_containers}/{len(kin['nodes'])} kinematic containers; max pivot drift = {max_pivot_err:.2e} mm")

    # 3. Check meshes, primitives, UV channels, occlusionTexture
    ao_bound_count = 0
    ao_texcoord1_count = 0
    multi_prim_meshes = 0
    uv_checks = {
        "dial_plate": 35.2,
        "case_caseback": 41.0,
        "bridge_barrel": 31.0,
        "bridge_train": 31.0,
        "bridge_tourbillon_lower": 31.0,
        "rotor_gold_mass": 31.0,
    }

    checked_uv = set()
    ao_sizes = {}
    for m in gltf.meshes:
        if len(m.primitives) != 1:
            multi_prim_meshes += 1
        prim = m.primitives[0]
        has_uv0 = prim.attributes.TEXCOORD_0 is not None
        has_uv1 = prim.attributes.TEXCOORD_1 is not None
        if not has_uv0:
            errors.append(f"Mesh '{m.name}' missing TEXCOORD_0")

        # Verify planar UV convention on hero engraved/textured meshes
        m_low = m.name.lower().split(".")[0]
        if m_low in uv_checks and has_uv0:
            checked_uv.add(m_low)
            d_mm = uv_checks[m_low]
            pos = _read_accessor_vec(gltf, prim.attributes.POSITION)
            uv0 = _read_accessor_vec(gltf, prim.attributes.TEXCOORD_0)
            exp_u = 0.5 + pos[:, 0] / d_mm
            exp_v = 0.5 + pos[:, 1] / d_mm
            uv_err = float(max(np.max(np.abs(uv0[:, 0] - exp_u)), np.max(np.abs(uv0[:, 1] - exp_v))))
            print(f"[audit] Planar TEXCOORD_0 check '{m.name}' (D={d_mm}mm): max_err={uv_err:.2e}")
            if uv_err > 1e-4:
                errors.append(f"Mesh '{m.name}' TEXCOORD_0 planar UV mismatch: max_err={uv_err:.4e}")

        normals = _read_accessor_vec(gltf, prim.attributes.NORMAL)
        if not np.isfinite(normals).all() or np.max(abs(np.linalg.norm(normals,axis=1)-1)) > 0.001:
            errors.append(f"Invalid normals on {m.name}")
        if has_uv1:
            uv1 = _read_accessor_vec(gltf, prim.attributes.TEXCOORD_1)
            if not np.isfinite(uv1).all() or uv1.min() < -1e-5 or uv1.max() > 1.00001:
                errors.append(f"Invalid UV1 on {m.name}")
        if prim.material is not None:
            mat = gltf.materials[prim.material]
            if mat.occlusionTexture is not None:
                ao_bound_count += 1
                image = gltf.images[gltf.textures[mat.occlusionTexture.index].source]
                if image.bufferView is None or gltf.bufferViews[image.bufferView].byteLength < 64:
                    errors.append(f"Missing embedded AO on {m.name}")
                else:
                    view = gltf.bufferViews[image.bufferView]
                    start = view.byteOffset or 0
                    with Image.open(BytesIO(gltf.binary_blob()[start:start+view.byteLength])) as img:
                        img.load()
                        ao_sizes[img.size] = ao_sizes.get(img.size, 0) + 1
                        lo, hi = img.getchannel("R").getextrema()
                        if hi == lo or hi < 100:
                            errors.append(f"Empty AO texture on {m.name}")
                tc = mat.occlusionTexture.texCoord or 0
                if tc == 1 and has_uv1:
                    ao_texcoord1_count += 1
                else:
                    errors.append(f"Mesh '{m.name}' occlusionTexture texCoord={tc} (has_uv1={has_uv1}), expected texCoord=1 with TEXCOORD_1")

    print(
        f"[audit] Meshes with occlusionTexture={ao_bound_count}/{len(gltf.meshes)} "
        f"(texCoord=1 verified={ao_texcoord1_count}, multi_prim_meshes={multi_prim_meshes})"
    )
    print(f"[audit] Decoded AO image sizes: {ao_sizes}")
    if multi_prim_meshes or checked_uv != uv_checks.keys():
        errors.append("Incomplete artwork UV checks or split primitives")
    if expect_ao and ao_texcoord1_count != 47:
        errors.append(f"Expected 47 meshes with Cycles AO occlusionTexture (texCoord=1), got {ao_texcoord1_count}")

    if errors:
        print(f"[audit] FAILED with {len(errors)} error(s):")
        for e in errors:
            print(f"  - {e}")
        return 1

    print("[audit] PASS - hierarchy, transforms, normals and requested UV channels verified")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Audit Phase 3 Cycles-baked GLB")
    p.add_argument("--glb", required=True)
    p.add_argument("--kinematics", required=True)
    p.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1] / "out/phase2/vc6000t_full.glb")
    p.add_argument("--no-ao", action="store_true")
    args = p.parse_args()
    return audit_glb(Path(args.glb), Path(args.kinematics), expect_ao=not args.no_ao, source=args.source)


if __name__ == "__main__":
    sys.exit(main())
