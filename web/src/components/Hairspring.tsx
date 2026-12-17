import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import type { KinematicsConfig, KinematicsState } from '../types/horology';

interface HairspringProps {
  config: KinematicsConfig;
  kinematicsRef: React.MutableRefObject<KinematicsState>;
  material: THREE.Material;
  colletMaterial: THREE.Material;
  studMaterial: THREE.Material;
  visible: boolean;
}

const SEGMENTS = 360;
const STATIONS = SEGMENTS + 1;
// 4 faces (top, bottom, outer, inner) * 2 vertices per station = 8 vertices per station
const VERTS_PER_STATION = 8;

function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = Math.max(0, Math.min(1, (x - edge0) / (edge1 - edge0)));
  return t * t * (3 - 2 * t);
}

/**
 * Dynamic Breathing Breguet-Overcoil Hairspring for Calibre 2160.
 *
 * Geometry:
 * - 11-turn Archimedean spiral from R_in = 0.55 mm to R_out = 2.35 mm
 * - Base coil plane Z = 2.95 .. 3.07 mm (blade height 0.12 mm, thickness 0.032 mm)
 * - Outer ~0.85 turns rise smoothly via an authentic Breguet knee to Z = 3.22 mm
 *   with a Phillips terminal curve pinned to the fixed outer stud on the cage.
 * - Inner collet rotates in exact lockstep with balanceAngleRad while all intermediate
 *   coils breathe concentrically without self-intersection or GC allocations.
 */
export function Hairspring({
  config,
  kinematicsRef,
  material,
  colletMaterial,
  studMaterial,
  visible,
}: HairspringProps) {
  const colletRef = useRef<THREE.Group>(null);
  const {
    hairspring_inner_radius_mm: rIn,
    hairspring_outer_radius_mm: rOut,
    hairspring_turns: turns,
    hairspring_z_base_mm: zBase,
    hairspring_z_overcoil_mm: zOvercoil,
    hairspring_overcoil_rise_turns: overcoilRiseTurns,
    hairspring_overcoil_terminal_radius_mm: terminalRadius,
    hairspring_stud_angle_deg: studAngleDeg,
    hairspring_blade_height_mm: bladeH,
    hairspring_blade_thickness_mm: bladeW,
  } = config.geometry;

  const studAngleRad = (studAngleDeg * Math.PI) / 180;
  const totalTheta = turns * Math.PI * 2 + studAngleRad;
  const overcoilStartU = Math.max(0.84, 1 - overcoilRiseTurns / Math.max(1, turns));
  const terminalTuck = Math.max(0.15, rOut - terminalRadius);

  const { geometry, studPos } = useMemo(() => {
    const geom = new THREE.BufferGeometry();
    const vertexCount = STATIONS * VERTS_PER_STATION;
    const positions = new Float32Array(vertexCount * 3);
    const normals = new Float32Array(vertexCount * 3);

    // Build index buffer for 4 crisp ribbon faces along SEGMENTS
    // Vertex layout per station s (base = s * 8):
    //   0: Top-Inner,    1: Top-Outer    (normal ~ +Z)
    //   2: Bottom-Outer, 3: Bottom-Inner (normal ~ -Z)
    //   4: Outer-Bottom, 5: Outer-Top    (normal ~ +radial)
    //   6: Inner-Top,    7: Inner-Bottom (normal ~ -radial)
    const indices: number[] = [];
    for (let s = 0; s < SEGMENTS; s++) {
      const a = s * VERTS_PER_STATION;
      const b = (s + 1) * VERTS_PER_STATION;

      // Top face
      indices.push(a + 0, a + 1, b + 1, a + 0, b + 1, b + 0);
      // Bottom face
      indices.push(a + 2, a + 3, b + 3, a + 2, b + 3, b + 2);
      // Outer face
      indices.push(a + 4, b + 4, b + 5, a + 4, b + 5, a + 5);
      // Inner face
      indices.push(a + 6, b + 6, b + 7, a + 6, b + 7, a + 7);
    }

    geom.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geom.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
    geom.setIndex(indices);

    // Compute fixed stud terminal position at exact studAngleDeg & overcoil_terminal_radius_mm
    const endR = rOut - terminalTuck;
    const sx = endR * Math.cos(totalTheta);
    const sy = endR * Math.sin(totalTheta);
    const sz = zOvercoil + bladeH * 0.5;

    return {
      geometry: geom,
      studPos: [sx, sy, sz] as [number, number, number],
    };
  }, [rOut, terminalTuck, totalTheta, zOvercoil, bladeH]);

  useEffect(() => {
    return () => {
      geometry.dispose();
    };
  }, [geometry]);

  // Helper to update ribbon vertices + analytical normals for a given balance angle
  const updateRibbon = useMemo(() => {
    const halfW = bladeW * 0.5;
    const coilPitch = (rOut - rIn) / Math.max(1, turns);
    // Max breathing radial delta kept safely below 42% of coil pitch at 285 deg (4.97 rad)
    const breathGain = (coilPitch * 0.42) / (290 * (Math.PI / 180));

    return (balanceAngleRad: number) => {
      const posAttr = geometry.getAttribute('position') as THREE.BufferAttribute;
      const normAttr = geometry.getAttribute('normal') as THREE.BufferAttribute;
      const pos = posAttr.array as Float32Array;
      const norm = normAttr.array as Float32Array;

      for (let s = 0; s < STATIONS; s++) {
        const u = s / SEGMENTS;

        // Angular twist tapers smoothly to 0 across the terminal overcoil
        const clampEnvelope = 1 - smoothstep(overcoilStartU - 0.05, 0.985, u);
        const twistWeight = (1 - u) * clampEnvelope;
        const theta = u * totalTheta + balanceAngleRad * twistWeight;

        // Concentric breathing: winding tight (+angle) contracts coils slightly, unwinding expands
        const radialBreath =
          -breathGain *
          balanceAngleRad *
          Math.sin(Math.PI * Math.min(1, u / Math.max(0.8, overcoilStartU))) *
          clampEnvelope;

        // Breguet overcoil knee lifts outer ~0.65 turn to zOvercoil and tucks inward to terminalRadius
        const overcoilLift = smoothstep(overcoilStartU, Math.min(0.98, overcoilStartU + 0.045), u);
        const phillipsTuck = smoothstep(overcoilStartU + 0.01, 1.0, u) * terminalTuck;

        const r = Math.max(rIn * 0.92, rIn + (rOut - rIn) * u + radialBreath - phillipsTuck);
        const zBot = zBase + (zOvercoil - zBase) * overcoilLift;
        const zTop = zBot + bladeH;

        const cosT = Math.cos(theta);
        const sinT = Math.sin(theta);

        const rInner = r - halfW;
        const rOuter = r + halfW;

        const xi = rInner * cosT;
        const yi = rInner * sinT;
        const xo = rOuter * cosT;
        const yo = rOuter * sinT;

        const v = s * VERTS_PER_STATION * 3;

        // 0: Top-Inner (+Z)
        pos[v + 0] = xi;
        pos[v + 1] = yi;
        pos[v + 2] = zTop;
        norm[v + 0] = 0;
        norm[v + 1] = 0;
        norm[v + 2] = 1;

        // 1: Top-Outer (+Z)
        pos[v + 3] = xo;
        pos[v + 4] = yo;
        pos[v + 5] = zTop;
        norm[v + 3] = 0;
        norm[v + 4] = 0;
        norm[v + 5] = 1;

        // 2: Bottom-Outer (-Z)
        pos[v + 6] = xo;
        pos[v + 7] = yo;
        pos[v + 8] = zBot;
        norm[v + 6] = 0;
        norm[v + 7] = 0;
        norm[v + 8] = -1;

        // 3: Bottom-Inner (-Z)
        pos[v + 9] = xi;
        pos[v + 10] = yi;
        pos[v + 11] = zBot;
        norm[v + 9] = 0;
        norm[v + 10] = 0;
        norm[v + 11] = -1;

        // 4: Outer-Bottom (+radial)
        pos[v + 12] = xo;
        pos[v + 13] = yo;
        pos[v + 14] = zBot;
        norm[v + 12] = cosT;
        norm[v + 13] = sinT;
        norm[v + 14] = 0;

        // 5: Outer-Top (+radial)
        pos[v + 15] = xo;
        pos[v + 16] = yo;
        pos[v + 17] = zTop;
        norm[v + 15] = cosT;
        norm[v + 16] = sinT;
        norm[v + 17] = 0;

        // 6: Inner-Top (-radial)
        pos[v + 18] = xi;
        pos[v + 19] = yi;
        pos[v + 20] = zTop;
        norm[v + 18] = -cosT;
        norm[v + 19] = -sinT;
        norm[v + 20] = 0;

        // 7: Inner-Bottom (-radial)
        pos[v + 21] = xi;
        pos[v + 22] = yi;
        pos[v + 23] = zBot;
        norm[v + 21] = -cosT;
        norm[v + 22] = -sinT;
        norm[v + 23] = 0;
      }

      posAttr.needsUpdate = true;
      normAttr.needsUpdate = true;
    };
  }, [geometry, rIn, rOut, turns, totalTheta, overcoilStartU, terminalTuck, zBase, zOvercoil, bladeH, bladeW]);

  // Populate initial geometry before first paint
  useEffect(() => {
    updateRibbon(kinematicsRef.current.balanceAngleRad);
    geometry.computeBoundingSphere();
  }, [updateRibbon, geometry, kinematicsRef]);

  useFrame(() => {
    if (!visible) return;
    const angle = kinematicsRef.current.balanceAngleRad;
    updateRibbon(angle);
    if (colletRef.current) {
      colletRef.current.rotation.z = angle;
    }
  });

  if (!visible) return null;

  return (
    <group name="hairspring_assembly">
      {/* Dynamic breathing Breguet-overcoil blued steel spiral ribbon */}
      <mesh
        name="hairspring_spiral"
        geometry={geometry}
        material={material}
        castShadow
        receiveShadow
        frustumCulled={false}
      />

      {/* Inner split collet pinned to balance staff, rotating with balance wheel */}
      <group ref={colletRef} position={[0, 0, zBase + bladeH * 0.5]}>
        <mesh
          name="hairspring_collet"
          rotation={[Math.PI / 2, 0, 0]}
          material={colletMaterial}
          castShadow
        >
          <cylinderGeometry args={[rIn, rIn, bladeH * 1.45, 28]} />
        </mesh>
      </group>

      {/* Fixed outer Breguet overcoil stud block pinned to carriage */}
      <group position={studPos}>
        <mesh name="hairspring_stud" material={studMaterial} castShadow>
          <boxGeometry args={[0.32, 0.24, 0.24]} />
        </mesh>
        <mesh
          name="hairspring_stud_pin"
          position={[0, 0, 0.14]}
          rotation={[Math.PI / 2, 0, 0]}
          material={colletMaterial}
        >
          <cylinderGeometry args={[0.07, 0.07, 0.08, 12]} />
        </mesh>
      </group>
    </group>
  );
}
