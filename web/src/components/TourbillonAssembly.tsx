import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { parts } from '../engine/transmission';
import { createPortal, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import type {
  AssetStatus,
  KinematicsConfig,
  KinematicsState,
  LayerGroupKey,
  LayerVisibility,
  Vec3Tuple,
  WatchAssetMode,
} from '../types/horology';
import { getNodeRotationRad, resolveLayerGroup } from '../engine/kinematics';
import {
  createHorologyMaterialSet,
  ensurePlanarHorologyUVs,
  resolveMaterialKey,
  type HorologyMaterialKey,
} from '../materials/horologyMaterials';
import { Hairspring } from './Hairspring';
import {
  FallbackBalanceWheel,
  FallbackEscapeWheel,
  FallbackFixedFourthWheel,
  FallbackPalletFork,
  FallbackTourbillonCage,
  FallbackUpperBridge,
} from './ProceduralFallbackParts';

// Names describe individual surface finishes, including the recessed engraving floors.
const cadFinish: Record<string, HorologyMaterialKey> = {
  v3b_brass: 'satin_brass', v3b_champagne: 'satin_brass', v3b_gun: 'escapement_steel',
  v3b_steel: 'black_polished_steel', v3b_screw: 'screw', v3b_slate: 'brushed_rhodium',
  v3b_wine: 'synthetic_ruby', v3b_cap: 'cap_jewel', v3b_sapphire: 'sapphire_crystal',
  v3b_rose: 'pink_gold_5n_polished', v3b_gold: 'mass', v3b_perlage: 'perlage',
  v3b_geneva: 'cotes_de_geneve', v3b_letters: 'letters', v3b_inlay: 'inlay',
  v3b_ink: 'ink', v3b_enamel: 'enamel', v3b_saddle: 'leather', v3b_wax: 'thread',
};

// Tiny hidden springs & high-poly strap stitching keep full geometry in the beauty pass
// without paying ~1.13M triangles x 2 directional shadow passes on every frame.
const NO_CAST_SHADOW_NODES = new Set([
  'clutch_spring', 'barrel_spring', 'strap_12_coil', 'strap_6_coil',
]);

// Rotating wheels, pinions, and clutches must not use static Cycles occlusion
// baked with stationary bridges/neighbors (or overlapping bevel/face AO charts
// such as manual_41). Live dual-sided shadow maps provide stationary occlusion.
const DYNAMIC_GEAR_NO_STATIC_AO = new Set([
  'mainspring_barrel', 'center_wheel', 'third_wheel', 'fourth_transfer_wheel', 'fifth_wheel',
  'escape_wheel', 'cannon_pinion', 'minute_wheel', 'hour_wheel',
  'ratchet_wheel', 'crown_wheel', 'winding_wheel', 'winding_idler', 'reverser_wheel',
  'auto_pinion', 'reduction_48', 'cam_56',
  'manual_41', 'setting_14', 'setting_53', 'setting_52',
  'manual_bevel12', 'setting_bevel12', 'sliding_hub',
]);

interface TourbillonAssemblyProps {
  onInspect: (id: string) => void;
  proceduralFallback: boolean;
  config: KinematicsConfig;
  kinematicsRef: React.MutableRefObject<KinematicsState>;
  explodeAmount: number;
  strap: boolean;
  layerVisibility: LayerVisibility;
  transparentWatch: boolean;
  xrayMode: boolean;
  onAssetStatusChange: (status: AssetStatus) => void;
  kinematicsLoadedFromAsset: boolean;
}

interface BoundKinematicNode {
  id: string;
  object: THREE.Object3D;
  basePosition: THREE.Vector3;
  baseRotationZ: number;
  explodeVector: Vec3Tuple;
  rotateEnabled: boolean;
}

// On this surface of revolution the azimuthal component of the normal is zero.
// Keep Blender's profile slopes and split edges, including the sapphire seat.
function alignBezelNormals(geometry: THREE.BufferGeometry) {
  const pos = geometry.getAttribute('position');
  const normal = geometry.getAttribute('normal');
  if (!normal) return;
  const v = new THREE.Vector3();
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i);
    const scale = (x * normal.getX(i) + y * normal.getY(i)) / (x*x + y*y);
    v.set(x * scale, y * scale, normal.getZ(i)).normalize();
    normal.setXYZ(i, v.x, v.y, v.z);
  }
  normal.needsUpdate = true;
}

// Restore the analytic normals on the cylindrical lands only. Long, narrow
// triangles inherit slightly tilted normals from the adjoining edge fillets.
// The CAD dimensions below are in the local millimetre coordinates of V4.2.
function polishCaseNormals(geometry: THREE.BufferGeometry, part: string) {
  if (part === 'case_bezel') return alignBezelNormals(geometry);
  const p = geometry.getAttribute('position'), n = geometry.getAttribute('normal');
  if (!n) return;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    if (part === 'case_crown') {
      // Retain the bevels around the cross, the teeth and the crown neck.
      if (n.getX(i) > .99 && (Math.abs(x - 22.66) < .001 || Math.abs(x - 22.9) < .001)) {
        n.setXYZ(i, 1, 0, 0);
      }
      continue;
    }
    if (Math.abs(n.getZ(i)) > .06) continue;
    const r = Math.sqrt(x*x + y*y);
    if (part === 'case_midcase') {
      if (Math.abs(y) > 15.9 && Math.abs(x) > 10.45 && Math.abs(x) < 14.15) continue;
      const radius = z < -.13 ? 20.3 : z > 4.53 ? 20.5 : 20.1;
      if (Math.abs(r - radius) > .0005) continue;
    } else {
      // Leave all 202 flutes and their shoulders unchanged.
      if (Math.abs(r - 20.3) > .0005 || (z >= -1.806 && z <= -1.144)) continue;
    }
    if (x*n.getX(i) + y*n.getY(i) > .997*r) n.setXYZ(i, x/r, y/r, 0);
  }
  n.needsUpdate = true;
}

interface BoundMeshRecord {
  flex?: (angle: number) => void;
  nodeId: string;
  mesh: THREE.Mesh;
  materialKey: HorologyMaterialKey;
  layerGroup: LayerGroupKey;
  aoBoundMaterial: THREE.MeshPhysicalMaterial | null;
}

// Deform the STEP spring itself. Vertices on the same ribbon section share
// one turn index so the strip thickness is retained at high wind.
function elasticRibbon(geo: THREE.BufferGeometry, barrel: boolean) {
  const p=geo.getAttribute('position'), n=geo.getAttribute('normal');
  const rest=Float32Array.from(p.array), norm=Float32Array.from(n.array);
  const weight=new Float32Array(p.count);
  for (let i=0;i<p.count;i++) {
    const x=p.getX(i),y=p.getY(i),r=Math.hypot(x,y);
    const phase=(1-Math.atan2(y,x)/(2*Math.PI))%1;
    const section=Math.round((r-.94)*25/4.48-phase)+phase;
    weight[i]=THREE.MathUtils.clamp(barrel ? (r>5.445 ? 0 : r<.96 ? 1 : 1-section/25)
      : (2.29-r)/1.74*THREE.MathUtils.clamp((3.13-p.getZ(i))/.05,0,1),0,1);
  }
  let last=NaN;
  return (angle:number) => {
    if (Math.abs(angle-last)<.00001) return;
    last=angle;
    for (let i=0;i<p.count;i++) {
      const a=angle*weight[i], c=Math.cos(a), s=Math.sin(a), j=3*i;
      p.setXY(i,rest[j]*c-rest[j+1]*s,rest[j]*s+rest[j+1]*c);
      n.setXY(i,norm[j]*c-norm[j+1]*s,norm[j]*s+norm[j+1]*c);
    }
    p.needsUpdate=n.needsUpdate=true;
  };
}

interface LoadedWatchScene {
  mode: WatchAssetMode;
  sceneRoot: THREE.Object3D;
  needsRootZUpRotation: boolean;
  cageAnchor: THREE.Object3D | null;
  boundNodes: BoundKinematicNode[];
  boundMeshes: BoundMeshRecord[];
  clonedMaterials: THREE.Material[];
  meshCount: number;
}

/** Fallback explode vectors per layer group for Phase 2 parts without explicit JSON vectors */
const DEFAULT_GROUP_EXPLODE: Record<LayerGroupKey, Vec3Tuple> = {
  case_crystal: [0, 0, 12.0],
  dial_hands: [0, 0, 9.5],
  peripheral_rotor: [0, 0, -9.0],
  plates_bridges: [0, 0, -5.0],
  gear_train: [0, 0, -2.0],
  tourbillon: [0, 0, 0.0],
};

function isHairspringName(name: string): boolean {
  const n = name.toLowerCase();
  return n.includes('hairspring') || n.includes('balance_spring');
}

function defaultExplodeForNode(id: string, group: LayerGroupKey): Vec3Tuple {
  const n = id.toLowerCase();
  if (n.includes('crystal_front')) return [0, 0, 15.5];
  if (n.includes('case_bezel')) return [0, 0, 13.0];
  if (n.includes('minute_hand')) return [0, 0, 11.2];
  if (n.includes('hour_hand')) return [0, 0, 10.2];
  if (n.startsWith('dial')) return [0, 0, 8.6];
  if (n.includes('case_midcase') || n.includes('case_crown')) return [0, 0, 0.0];
  if (n.includes('crystal_back')) return [0, 0, -14.5];
  if (n.includes('case_caseback')) return [0, 0, -12.0];
  if (n.includes('peripheral_rotor') || n.includes('rotor')) return [0, 0, -9.0];
  if (n.includes('upper_bridge')) return [0, 0, 6.8];
  if (n.includes('lower_bridge') || n.includes('train_bridge') || n.includes('barrel_bridge')) {
    return [0, 0, -6.2];
  }
  if (n.includes('mainplate')) return [0, 0, 2.8];
  return DEFAULT_GROUP_EXPLODE[group];
}

export function TourbillonAssembly({
  onInspect,
  proceduralFallback,
  config,
  kinematicsRef,
  explodeAmount,
  strap,
  layerVisibility,
  transparentWatch,
  xrayMode,
  onAssetStatusChange,
  kinematicsLoadedFromAsset,
}: TourbillonAssemblyProps) {
  const materialSet = useMemo(() => createHorologyMaterialSet(), []);
  const [loadedScene, setLoadedScene] = useState<LoadedWatchScene | null>(null);

  const { camera, gl } = useThree();
  useEffect(() => {
    if (!loadedScene) return;
    const canvas = gl.domElement;
    const ray = new THREE.Raycaster();
    const selectable = new Map<THREE.Object3D, string>();
    for (const { mesh, nodeId } of loadedScene.boundMeshes) {
      const id = nodeId === 'winding_stem' ? 'case_crown' : nodeId;
      if (parts[id]) selectable.set(mesh, id);
    }
    let down: PointerEvent | undefined;
    const press = (e: PointerEvent) => { down = e.isPrimary && !e.button ? e : undefined; };
    const release = (e: PointerEvent) => {
      if (!down || e.pointerId !== down.pointerId ||
          Math.hypot(e.clientX - down.clientX, e.clientY - down.clientY) > 5) return;
      down = undefined;
      const box = canvas.getBoundingClientRect();
      ray.setFromCamera(new THREE.Vector2(
        (e.clientX - box.left) * 2 / box.width - 1,
        1 - (e.clientY - box.top) * 2 / box.height,
      ), camera);
      // Raycast only on a tap. Opaque dial and bridges occlude the train.
      const candidates = loadedScene.boundMeshes.filter(r => r.mesh.visible &&
        r.materialKey !== 'sapphire_crystal' &&
        (selectable.has(r.mesh) || (!transparentWatch && !xrayMode && !r.nodeId.startsWith('strap'))));
      const hit = ray.intersectObjects(candidates.map(r => r.mesh), false)[0];
      const id = hit && selectable.get(hit.object);
      if (id) onInspect(id);
    };
    canvas.addEventListener('pointerdown', press);
    canvas.addEventListener('pointerup', release);
    return () => {
      canvas.removeEventListener('pointerdown', press);
      canvas.removeEventListener('pointerup', release);
    };
  }, [camera, gl, loadedScene, onInspect, transparentWatch, xrayMode]);

  // Refs for root vertical re-centering + live breathing hairspring explode
  const stageRootRef = useRef<THREE.Group>(null);
  const hairspringPortalGroupRef = useRef<THREE.Group>(null);
  const smoothedExplodeRef = useRef(0);

  // Refs used only when falling back to procedural Phase 1 preview (no GLB)
  const fbFixed4thRef = useRef<THREE.Group>(null);
  const fbCageRootRef = useRef<THREE.Group>(null);
  const fbEscapeRef = useRef<THREE.Group>(null);
  const fbPalletRef = useRef<THREE.Group>(null);
  const fbBalanceRef = useRef<THREE.Group>(null);
  const fbHairspringRef = useRef<THREE.Group>(null);
  const fbBridgeRef = useRef<THREE.Group>(null);

  useEffect(() => {
    return () => {
      materialSet.dispose();
    };
  }, [materialSet]);

  // Dispose cloned Cycles-AO materials whenever loadedScene changes or unmounts
  useEffect(() => {
    return () => {
      if (loadedScene) {
        const disposedAo = new Set<THREE.Texture>();
        for (const m of loadedScene.clonedMaterials) {
          if (m instanceof THREE.MeshPhysicalMaterial && m.aoMap && !disposedAo.has(m.aoMap)) {
            disposedAo.add(m.aoMap);
            m.aoMap.dispose();
          }
          m.dispose();
        }
      }
    };
  }, [loadedScene]);

  // Load the V4.2 assembly first.
  useEffect(() => {
    let cancelled = false;

    async function loadWatchGlb() {
      const candidates: Array<{ url: string; mode: WatchAssetMode; label: string }> = [
        {
          url: './assets/phase3/v42/6000t.gltf?v=4.2.2',
          mode: 'phase3',
          label: 'Ref. 6000T · V4.2',
        },
        {
          url: './assets/phase2/vc6000t_full.glb?rev=rear-2',
          mode: 'phase2',
          label: 'Ref. 6000T Full CAD GLB (1:1 mm)',
        },
        {
          url: './assets/phase1/tourbillon_mvp.glb',
          mode: 'phase1',
          label: 'Cal. 2160 Tourbillon GLB (1:1 mm)',
        },
      ];

      const loader = new GLTFLoader();
      const dracoLoader = new DRACOLoader();
      dracoLoader.setDecoderPath('./draco/');
      loader.setDRACOLoader(dracoLoader);
      let lastPct = -1;
      try {
        for (const chosen of candidates) {
          if (cancelled) return;
          try {
            const gltf = await loader.loadAsync(chosen.url, (ev) => {
              if (cancelled || !ev.lengthComputable || ev.total <= 0) return;
              const pct = Math.min(100, Math.round((ev.loaded / ev.total) * 100));
              if (pct !== lastPct && (pct === 100 || pct - lastPct >= 2)) {
                lastPct = pct;
                onAssetStatusChange({
                  mode: 'loading',
                  glbLoaded: false,
                  kinematicsLoaded: kinematicsLoadedFromAsset,
                  sourceLabel: 'Loading Calibre 2160...',
                  meshCount: 0,
                  loadProgress: pct,
                });
              }
            });
          if (cancelled) return;
          const root = gltf.scene;
          root.updateMatrixWorld(true);

          // Check if GLB already carries the -90 deg X Z-up -> Y-up root quaternion
          const firstChild = root.children[0];
          const hasBakedZUp =
            firstChild !== undefined && Math.abs(Math.abs(firstChild.quaternion.x) - Math.SQRT1_2) < 0.05;

          const boundNodes: BoundKinematicNode[] = [];
          const boundMeshes: BoundMeshRecord[] = [];
          const clonedMaterials: THREE.Material[] = [];
          const boundNodeIds = new Set<string>();

          // Helper to find closest meaningful ancestor name (ignoring generic mesh_0 / root names)
          const rootNames = new Set([
            '',
            'scene',
            'cal2160_phase1',
            'vc6000t_full',
            'cal2160_full',
            'watch_root',
          ]);

          const findOwnerSpec = (obj: THREE.Object3D): { nodeId: string; layerGroup: LayerGroupKey } => {
            let cur: THREE.Object3D | null = obj;
            let fallbackName = obj.name;
            while (cur) {
              const nm = cur.name;
              if (nm && nm in config.nodes) {
                const spec = config.nodes[nm];
                return {
                  nodeId: nm,
                  layerGroup: spec.layer_group ?? resolveLayerGroup(nm, spec.layer),
                };
              }
              if (nm && !rootNames.has(nm.toLowerCase()) && !/^(mesh|primitive)(_\d+)?$/i.test(nm)) {
                if (!fallbackName || /^(mesh|primitive)(_\d+)?$/i.test(fallbackName)) {
                  fallbackName = nm;
                }
              }
              cur = cur.parent;
            }
            return {
              nodeId: fallbackName || 'tourbillon_cage',
              layerGroup: resolveLayerGroup(fallbackName || 'tourbillon_cage'),
            };
          };

          // 1. Bind every named kinematic/explodable node in gltf.scene preserving exact CAD hierarchy
          root.traverse((obj) => {
            if (!obj.name || rootNames.has(obj.name.toLowerCase())) return;

            // Hide static CAD hairspring solids (replaced by live breathing procedural Hairspring)
            if (!config.nodes.cam_56 && isHairspringName(obj.name)) {
              obj.visible = false;
              return;
            }

            const spec = config.nodes[obj.name];
            const isExplicitConfigNode = Boolean(spec);
            const isKnownMovable =
              isExplicitConfigNode ||
              obj.name.toLowerCase() in config.gear_ratios ||
              obj.name.toLowerCase() === 'peripheral_rotor' ||
              obj.name.toLowerCase() === 'hour_hand' ||
              obj.name.toLowerCase() === 'minute_hand';

            const hasExplicitConfigDescendant = (parentObj: THREE.Object3D): boolean => {
              let found = false;
              parentObj.traverse((child) => {
                if (child !== parentObj && child.name && child.name in config.nodes) {
                  found = true;
                }
              });
              return found;
            };

            // Bind top-level exterior/dial/bridge parts only when they are not pure wrapper groups
            // containing individually configured children (prevents double-exploding).
            const isDirectRootChild =
              (obj.parent === root || (firstChild !== undefined && obj.parent === firstChild)) &&
              !hasExplicitConfigDescendant(obj);

            if ((isKnownMovable || isDirectRootChild) && !boundNodeIds.has(obj.name)) {
              boundNodeIds.add(obj.name);
              const group = spec?.layer_group ?? resolveLayerGroup(obj.name, spec?.layer);
              const explodeVec = spec?.explode_vector_mm ?? defaultExplodeForNode(obj.name, group);

              // Determine whether this node rotates dynamically
              const testRot = getNodeRotationRad(obj.name, kinematicsRef.current, config);
              boundNodes.push({
                id: obj.name,
                object: obj,
                basePosition: obj.position.clone(),
                baseRotationZ: obj.rotation.z,
                explodeVector: explodeVec,
                rotateEnabled: testRot !== null || spec?.kinematic_role === 'gear',
              });
            }
          });

          // 2. Tag every Mesh for PBR materials, planar horology UVs, shadows, and independent layer toggles
          root.traverse((obj) => {
            if (!(obj instanceof THREE.Mesh)) return;

            // Skip meshes inside hidden static hairspring subtrees
            let anc: THREE.Object3D | null = obj;
            while (anc) {
              if (!config.nodes.cam_56 && isHairspringName(anc.name)) {
                obj.visible = false;
                return;
              }
              anc = anc.parent;
            }

            const { nodeId, layerGroup } = findOwnerSpec(obj);
            if (chosen.mode !== 'phase3' && nodeId === 'case_bezel') alignBezelNormals(obj.geometry);
            const parentName = obj.parent?.name ?? '';
            const useOwnName = obj.name && !/^(mesh|primitive)(_\d+)?$/i.test(obj.name);
            const semanticName = useOwnName ? obj.name : parentName || nodeId;

            const hint = config.nodes[nodeId]?.material_hint;
            const sourceName = Array.isArray(obj.material) ? obj.material[0]?.name : obj.material.name;
            const matKey = cadFinish[sourceName] ?? resolveMaterialKey(semanticName, hint, config.material_prefix_rules);

            // Inspect incoming GLB material for Blender Cycles-baked occlusionTexture (aoMap)
            const incomingMatRaw = Array.isArray(obj.material) ? obj.material[0] : obj.material;
            const incomingAoMap: THREE.Texture | null =
              incomingMatRaw &&
              'aoMap' in incomingMatRaw &&
              (incomingMatRaw as THREE.MeshStandardMaterial).aoMap instanceof THREE.Texture
                ? (incomingMatRaw as THREE.MeshStandardMaterial).aoMap
                : null;

            // The CAD atlas occupies glTF UV0. Reserve Three's uv1 for AO
            // and keep uv free for the millimetre-scale finishing patterns.
            if (chosen.mode === 'phase3' && incomingAoMap) {
              const geo = obj.geometry;
              if (geo.getAttribute('uv1')) geo.setAttribute('jewelUV', geo.getAttribute('uv1'));
              geo.setAttribute('uv1', geo.getAttribute('uv'));
              geo.deleteAttribute('uv');
            }
            const polishedCase = chosen.mode === 'phase3' && matKey === 'pink_gold_5n_polished' &&
              ['case_midcase', 'case_bezel', 'case_caseback', 'case_crown'].includes(nodeId);
            if (obj.geometry instanceof THREE.BufferGeometry) {
              // Phase 3 V4.2 bakes polishCaseNormals offline before Draco compression.
              if (polishedCase && !gltf.parser.json.extensionsUsed?.includes('KHR_draco_mesh_compression')) {
                polishCaseNormals(obj.geometry, nodeId);
              }
              ensurePlanarHorologyUVs(obj.geometry, matKey, config.geometry.dial_diameter_mm);
            }

            let aoBoundMaterial: THREE.MeshPhysicalMaterial | null = null;
            if (incomingAoMap) {
              const isHorizontalAxis = config.nodes[nodeId]?.rotation_axis[0] === 1;
              const skipStaticAo = chosen.mode === 'phase3' && (
                DYNAMIC_GEAR_NO_STATIC_AO.has(nodeId) ||
                (nodeId === 'case_crown' && matKey === 'black_polished_steel')
              );
              const cloned = materialSet.ensureReady(matKey).clone();
              if (polishedCase) {
                // XY grain collapses to streaks on upright walls and lug flanks.
                // Use a uniform mirror polish here. The AO mask is handled below.
                cloned.roughnessMap = null;
                cloned.roughness = nodeId === 'case_crown' ? .17 : .145;
              }
              if ((isHorizontalAxis || nodeId === 'keyless_works') &&
                (matKey === 'satin_brass' || matKey === 'black_polished_steel' || matKey === 'brushed_rhodium')) {
                // X-axis pinions/clutches/stem and off-center bushings must not
                // inherit Z-axis planar/linear anisotropy that flashes as they spin.
                cloned.anisotropy = 0;
              }
              if (!skipStaticAo) {
                if (!obj.geometry.getAttribute('uv1')) {
                  throw new Error(`Missing baked UV channel on ${semanticName}`);
                }
                incomingAoMap.anisotropy = 4;
                incomingAoMap.channel = 1;
                cloned.aoMap = incomingAoMap;
                cloned.aoMapIntensity = matKey === 'enamel' ? 0.55 : 0.9;
              }
              if (obj.geometry.getAttribute('jewelUV')) {
                // The jewel seat, concavity and drilled bore are CAD geometry.
                // Shape the transmitted colour at each stone's individual rim.
                cloned.customProgramCacheKey = () => 'v3b-corundum-socket';
                cloned.onBeforeCompile = (shader) => {
                  shader.vertexShader = 'attribute vec2 jewelUV; varying vec2 vStone;\n' +
                    shader.vertexShader.replace('#include <begin_vertex>',
                      '#include <begin_vertex>\n vStone = 2.0 * jewelUV - 1.0;');
                  shader.fragmentShader = 'varying vec2 vStone;\n' + shader.fragmentShader.replace(
                    '#include <color_fragment>', `#include <color_fragment>
                      float radius = length(vStone);
                      float rim = smoothstep(0.67, 0.99, radius);
                      float inner = smoothstep(0.15, 0.50, radius);
                      diffuseColor.rgb *= (0.20 + 1.25 * inner) * (1.0 - 0.78 * rim);
                    `);
                  shader.fragmentShader = shader.fragmentShader.replace(
                    '#include <transmission_fragment>', `#include <transmission_fragment>
                     // Longer internal light paths at the bevel and the oil sink.
                     totalDiffuse *= mix(vec3(.37,.16,.29), vec3(1.), inner * (1. - rim));`);
                };
              }
              // Three's glossy specular-occlusion term approaches 1 head-on.
              // Retain local indirect shadow in the polished screw and jewel sinks.
              if (cloned.metalness > 0.8) {
                const striped = matKey === 'cotes_de_geneve';
                const radialWheel = !isHorizontalAxis &&
                  nodeId !== 'keyless_works' && nodeId !== 'bridges' && nodeId !== 'upper_bridge' &&
                  (matKey === 'satin_brass' || matKey === 'mass' ||
                    nodeId === 'ratchet_wheel' || nodeId === 'reverser_wheel');
                const caseWall = polishedCase && nodeId !== 'case_crown';
                const prefix = skipStaticAo ? 'dyn-' : 'ao-';
                cloned.customProgramCacheKey = () => prefix + (caseWall ? 'case-wall' :
                  striped ? 'anglage' : radialWheel ? 'radial' : 'metal');
                cloned.onBeforeCompile = (shader) => {
                  // Correct reflection parallax for the finite studio, including
                  // the broad flat faces of the bridges and the hour indices.
                  const env = THREE.ShaderChunk.envmap_physical_pars_fragment.replace(
                    'envMapRotation * reflectVec',
                    `envMapRotation * normalize(reflectVec + .014 * clamp(
                      cameraPosition - (vec4(vViewPosition, 0.) * viewMatrix).xyz,
                      vec3(-24.), vec3(24.)))`);
                  shader.fragmentShader = shader.fragmentShader.replace('#include <envmap_physical_pars_fragment>', env);
                  // Reuse the two directional shadow samples. A wheel under
                  // a bridge sees less of the corresponding side of the tent.
                  const lights = THREE.ShaderChunk.lights_fragment_begin.replace(
                    /directLight\.color \*= (.*getShadow\( directionalShadowMap.*);/,
                    `watchShadow[ UNROLLED_LOOP_INDEX ] = $1;
                     directLight.color *= watchShadow[ UNROLLED_LOOP_INDEX ];`);
                  shader.fragmentShader = shader.fragmentShader.replace(
                    '#include <lights_fragment_begin>', 'vec2 watchShadow = vec2(1.);\n' + lights);
                  if (radialWheel) {
                    shader.fragmentShader = shader.fragmentShader.replace(
                      '#include <normal_fragment_begin>', `#include <normal_fragment_begin>
                      #ifdef USE_ANISOTROPY
                        // XY UVs are centred on the local wheel pivot.
                        vec2 radial = vUv - .5;
                        radial *= inversesqrt(max(dot(radial, radial), 1.e-9));
                        tbn = tbn * mat3(-radial.y, radial.x, 0., -radial.x, -radial.y, 0., 0., 0., 1.);
                      #endif`);
                  }
                  // Satin-grain the broad lands only. Polished bevels and
                  // countersinks reflect a sharper strip of the same light tent.
                  if (striped) {
                    shader.vertexShader = 'varying float vBridgeLand;\n' + shader.vertexShader.replace(
                      '#include <beginnormal_vertex>',
                      '#include <beginnormal_vertex>\n vBridgeLand = smoothstep(.86, .995, abs(normal.z));',
                    );
                    shader.fragmentShader = 'varying float vBridgeLand;\n' + shader.fragmentShader.replace(
                      '#include <roughnessmap_fragment>',
                      '#include <roughnessmap_fragment>\n roughnessFactor = mix(.105, roughnessFactor, vBridgeLand);',
                    );
                  }
                  // The case AO atlas has separate XY projections for +/- Z.
                  // Near-vertical triangles collapse onto a line and may flip
                  // between charts. Use live shadows there, retain AO on faces.
                  if (caseWall) {
                    const varying = 'varying float vCaseAO;\n';
                    shader.vertexShader = varying + shader.vertexShader.replace(
                      '#include <beginnormal_vertex>',
                      '#include <beginnormal_vertex>\n vCaseAO = smoothstep(.18, .72, abs(normal.z));',
                    );
                    shader.fragmentShader = varying + shader.fragmentShader;
                  }
                  const occlusion = caseWall ? THREE.ShaderChunk.aomap_fragment.replace(
                    'aoMapIntensity', '(aoMapIntensity * vCaseAO)',
                  ) : '#include <aomap_fragment>';
                  shader.fragmentShader = shader.fragmentShader.replace(
                    '#include <aomap_fragment>',
                    `${occlusion}
                    #ifdef USE_AOMAP
                      reflectedLight.indirectSpecular *= mix(1.0, ambientOcclusion, 0.82);
                    #endif
                    float keySide = smoothstep(-.50, .50, (vec4(normal,0.) * viewMatrix).y);
                    float visibility = mix(watchShadow.y, watchShadow.x, keySide);
                    reflectedLight.indirectSpecular *= mix(.52, 1., visibility);`,
                  );
                };
              }
              cloned.needsUpdate = true;
              clonedMaterials.push(cloned);
              aoBoundMaterial = cloned;
            }

            // Sapphire crystals must NOT cast dark shadows onto the dial/movement below;
            // stitch thread and hidden internal springs skip shadow casting for mobile GPU headroom.
            const isCrystal = matKey === 'sapphire_crystal';
            const skipCast = isCrystal || matKey === 'thread' || NO_CAST_SHADOW_NODES.has(nodeId);
            obj.castShadow = !skipCast;
            obj.receiveShadow = !isCrystal;
            obj.renderOrder = isCrystal ? 12 : 0;

            boundMeshes.push({
              flex: nodeId === 'barrel_spring' || nodeId === 'hairspring'
                ? elasticRibbon(obj.geometry, nodeId === 'barrel_spring') : undefined,
              nodeId,
              mesh: obj,
              materialKey: matKey,
              layerGroup,
              aoBoundMaterial,
            });
          });

          const cageAnchor = root.getObjectByName('tourbillon_cage') ?? null;

          if (!cancelled) {
            setLoadedScene({
              mode: chosen.mode,
              sceneRoot: root,
              needsRootZUpRotation: !hasBakedZUp,
              cageAnchor,
              boundNodes,
              boundMeshes,
              clonedMaterials,
              meshCount: boundMeshes.length,
            });

            onAssetStatusChange({
              mode: chosen.mode,
              glbLoaded: true,
              kinematicsLoaded: kinematicsLoadedFromAsset,
              sourceLabel: chosen.label,
              meshCount: boundMeshes.length,
            });
          }
          return;
        } catch (error) {
          console.warn(`Could not load ${chosen.url}, trying previous revision`, error);
        }
        }
      } finally {
        dracoLoader.dispose();
      }
      if (!cancelled) {
        setLoadedScene(null);
        onAssetStatusChange({
          mode: 'procedural', glbLoaded: false, kinematicsLoaded: kinematicsLoadedFromAsset,
          sourceLabel: 'Procedural Cal. 2160 Preview', meshCount: 0,
        });
      }
    }

    void loadWatchGlb();
    return () => {
      cancelled = true;
    };
  }, [config, kinematicsLoadedFromAsset, kinematicsRef, onAssetStatusChange]);

  // Apply PBR / X-Ray materials and independent 6-group Layer Visibility to every bound mesh
  useLayoutEffect(() => {
    if (!loadedScene) return;

    // Transparent shells share source textures but never mutate the opaque PBR materials.
    const shells: THREE.MeshPhysicalMaterial[] = [];
    const trainOnly = layerVisibility.gear_train && layerVisibility.tourbillon &&
      !layerVisibility.case_crystal && !layerVisibility.dial_hands &&
      !layerVisibility.plates_bridges && !layerVisibility.peripheral_rotor;
    for (const rec of loadedScene.boundMeshes) {
      const shell = transparentWatch && !xrayMode &&
        (rec.layerGroup === 'case_crystal' || rec.layerGroup === 'dial_hands');
      // The crown and its stem share a node with the case layer. Keep their
      // drive path visible when the train view hides the rest of the case.
      const showCrownDrive = loadedScene.mode === 'phase3' && trainOnly && rec.nodeId === 'case_crown';
      rec.mesh.visible = (layerVisibility[rec.layerGroup] || showCrownDrive) &&
        (!rec.nodeId.startsWith('strap') || (strap && !transparentWatch)) &&
        !((trainOnly || transparentWatch) && rec.nodeId === 'upper_bridge');
      const crystal = rec.materialKey === 'sapphire_crystal';
      const skipCast = crystal || shell || rec.materialKey === 'thread' || NO_CAST_SHADOW_NODES.has(rec.nodeId);
      rec.mesh.castShadow = !skipCast;
      rec.mesh.receiveShadow = !crystal && !shell;
      rec.mesh.renderOrder = crystal ? 12 : 0;

      if (xrayMode) {
        if (rec.materialKey === 'synthetic_ruby' || rec.materialKey === 'cap_jewel') {
          rec.mesh.material = materialSet.materials.xray_ruby;
        } else if (rec.materialKey === 'sapphire_crystal') {
          rec.mesh.material = materialSet.materials.sapphire_crystal;
        } else {
          rec.mesh.material = materialSet.materials.xray_metal;
        }
      } else {
        const original = rec.aoBoundMaterial ?? materialSet.ensureReady(rec.materialKey);
        if (shell && !crystal) {
          const glass = original.clone();
          glass.transparent = true;
          glass.depthWrite = false;
          glass.side = THREE.FrontSide;
          const dial = rec.materialKey === 'silver_opaline_dial' || rec.materialKey === 'enamel';
          const hand = rec.nodeId === 'minute_hand' || rec.nodeId === 'hour_hand';
          glass.opacity = dial ? 0.13 : hand ? 0.53 : rec.layerGroup === 'dial_hands' ? 0.72 :
            rec.nodeId === 'case_caseback' ? 0.14 : 0.38;
          rec.mesh.renderOrder = dial ? 5 : hand ? 7 : rec.layerGroup === 'dial_hands' ? 6 : 4;
          rec.mesh.material = glass;
          shells.push(glass);
        } else {
          rec.mesh.material = original;
        }
      }
    }
    return () => shells.forEach(material => material.dispose());
  }, [loadedScene, strap, layerVisibility, transparentWatch, xrayMode, materialSet]);

  const getMaterial = useMemo(() => {
    return (key: HorologyMaterialKey): THREE.Material => {
      if (xrayMode) {
        if (key === 'synthetic_ruby') return materialSet.materials.xray_ruby;
        if (key === 'sapphire_crystal') return materialSet.materials.sapphire_crystal;
        return materialSet.materials.xray_metal;
      }
      return materialSet.ensureReady(key);
    };
  }, [xrayMode, materialSet]);

  const hairspringExplodeVec = config.nodes.hairspring?.explode_vector_mm ?? [0, 0, 5.2];

  // Drive real-time full-watch kinematics + smooth exploded-view interpolation inside useFrame
  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.05);
    smoothedExplodeRef.current = THREE.MathUtils.damp(
      smoothedExplodeRef.current,
      explodeAmount,
      7.5,
      dt,
    );
    const rawExplode = smoothedExplodeRef.current;
    const isFullWatch = loadedScene?.mode === 'phase2' || loadedScene?.mode === 'phase3';
    const e = rawExplode * (isFullWatch ? 0.78 : 0.68);
    const state = kinematicsRef.current;

    if (stageRootRef.current) {
      stageRootRef.current.position.y = -rawExplode * (isFullWatch ? 0.6 : 1.4);
    }

    if (loadedScene) {
      if (state.drive) for (const rec of loadedScene.boundMeshes) {
        if (rec.flex && rec.mesh.visible) rec.flex(rec.nodeId === 'hairspring'
          ? state.drive.angles.balance_wheel : state.drive.twist);
      }
      for (const node of loadedScene.boundNodes) {
        const horizontal = config.nodes[node.id]?.rotation_axis[0] === 1;
        if (node.rotateEnabled) {
          const rotRad = getNodeRotationRad(node.id, state, config);
          if (rotRad !== null) {
            if (horizontal) node.object.rotation.x = rotRad;
            else node.object.rotation.z = node.baseRotationZ + rotRad;
          }
        }

        // 2. Apply smooth exploded offset along CAD explode_vector_mm
        const [ex, ey, ez] = node.explodeVector;
        node.object.position.set(
          node.basePosition.x + ex * e + (state.drive?.shifts[node.id] ?? 0),
          node.basePosition.y + ey * e,
          node.basePosition.z + ez * e,
        );
        const drive = state.drive;
        if (!drive) continue;
        if (node.id === 'clutch_spring') {
          node.object.scale.x = 1 - drive.release / .224;
          node.object.position.x += 12.398 * (1-node.object.scale.x);
        } else if (node.id === 'detent_tip') {
          node.object.position.z += Math.min(.034,drive.pull*1.3,(.8-drive.pull)*1.3);
        } else if (node.id.endsWith('_coil')) {
          node.object.scale.x = 1 - 2.5*drive.compression/18.2;
        }
      }

      if (hairspringPortalGroupRef.current) {
        hairspringPortalGroupRef.current.position.set(
          hairspringExplodeVec[0] * e,
          hairspringExplodeVec[1] * e,
          hairspringExplodeVec[2] * e,
        );
      }
      return;
    }

    // Procedural Phase 1 fallback animation when no GLB exists
    if (fbFixed4thRef.current) fbFixed4thRef.current.position.set(0, 0, -4.5 * e);
    if (fbCageRootRef.current) fbCageRootRef.current.rotation.z = state.cageAngleRad;
    if (fbEscapeRef.current) {
      fbEscapeRef.current.rotation.z = state.escapeWheelRelRad;
      fbEscapeRef.current.position.set(
        config.geometry.escape_center_mm[0],
        config.geometry.escape_center_mm[1],
        -1.8 * e,
      );
    }
    if (fbPalletRef.current) {
      fbPalletRef.current.rotation.z = state.palletAngleRad;
      fbPalletRef.current.position.set(
        config.geometry.pallet_center_mm[0],
        config.geometry.pallet_center_mm[1],
        0.9 * e,
      );
    }
    if (fbBalanceRef.current) {
      fbBalanceRef.current.rotation.z = state.balanceAngleRad;
      fbBalanceRef.current.position.set(0, 0, 3.2 * e);
    }
    if (fbHairspringRef.current) fbHairspringRef.current.position.set(0, 0, 5.2 * e);
    if (fbBridgeRef.current) fbBridgeRef.current.position.set(0, 0, 7.8 * e);
  });

  if (loadedScene) {
    const rootRot: [number, number, number] = loadedScene.needsRootZUpRotation
      ? [-Math.PI / 2, 0, 0]
      : [0, 0, 0];

    return (
      <group ref={stageRootRef} name="vc6000t_stage_root">
        <group rotation={rootRot}>
          <primitive object={loadedScene.sceneRoot} />
        </group>

        {/* Mount live breathing Breguet-overcoil Hairspring directly inside tourbillon_cage */}
        {loadedScene.cageAnchor && !config.nodes.cam_56 &&
          createPortal(
            <group ref={hairspringPortalGroupRef} name="hairspring_live_portal">
              <Hairspring
                config={config}
                kinematicsRef={kinematicsRef}
                material={getMaterial('hairspring_alloy')}
                colletMaterial={getMaterial('pink_gold_5n')}
                studMaterial={getMaterial('brushed_rhodium')}
                visible={layerVisibility.tourbillon}
              />
            </group>,
            loadedScene.cageAnchor,
          )}
      </group>
    );
  }

  // Never mount the isolated mechanism while the complete watch is downloading.
  if (!proceduralFallback) return null;
  return (
    <group ref={stageRootRef} name="calibre_2160_procedural_root">
      <group rotation={[-Math.PI / 2, 0, 0]}>
        <group ref={fbFixed4thRef} visible={layerVisibility.gear_train}>
          <FallbackFixedFourthWheel getMaterial={getMaterial} />
        </group>

        <group ref={fbCageRootRef} visible={layerVisibility.tourbillon}>
          <FallbackTourbillonCage getMaterial={getMaterial} />
          <group
            ref={fbEscapeRef}
            position={[config.geometry.escape_center_mm[0], config.geometry.escape_center_mm[1], 0]}
          >
            <FallbackEscapeWheel getMaterial={getMaterial} />
          </group>
          <group
            ref={fbPalletRef}
            position={[config.geometry.pallet_center_mm[0], config.geometry.pallet_center_mm[1], 0]}
          >
            <FallbackPalletFork getMaterial={getMaterial} config={config} />
          </group>
          <group ref={fbBalanceRef}>
            <FallbackBalanceWheel getMaterial={getMaterial} config={config} />
          </group>
          <group ref={fbHairspringRef}>
            <Hairspring
              config={config}
              kinematicsRef={kinematicsRef}
              material={getMaterial('hairspring_alloy')}
              colletMaterial={getMaterial('pink_gold_5n')}
              studMaterial={getMaterial('brushed_rhodium')}
              visible={layerVisibility.tourbillon}
            />
          </group>
        </group>

        <group ref={fbBridgeRef} visible={layerVisibility.plates_bridges}>
          <FallbackUpperBridge getMaterial={getMaterial} />
        </group>
      </group>
    </group>
  );
}
