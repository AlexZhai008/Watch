import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import type { HorologyMaterialKey, HorologyMaterialSet } from '../materials/horologyMaterials';
import type { KinematicsConfig } from '../types/horology';

interface FallbackMaterials {
  getMaterial: (key: HorologyMaterialKey) => THREE.Material;
}

/**
 * Helper: create an extruded toothed gear Shape in the XY plane.
 */
function createGearGeometry(
  teeth: number,
  pitchRadius: number,
  addendum: number,
  dedendum: number,
  thickness: number,
  boreRadius: number,
  spokes = 5,
  rimInnerRadius?: number,
  hubRadius?: number,
): THREE.ExtrudeGeometry {
  const rOut = pitchRadius + addendum;
  const rRoot = Math.max(0.08, pitchRadius - dedendum);
  const shape = new THREE.Shape();
  const step = (Math.PI * 2) / teeth;

  for (let i = 0; i < teeth; i++) {
    const a0 = i * step;
    const a1 = a0 + step * 0.16;
    const a2 = a0 + step * 0.28;
    const a3 = a0 + step * 0.56;
    const a4 = a0 + step * 0.68;

    const p0x = rRoot * Math.cos(a0);
    const p0y = rRoot * Math.sin(a0);
    if (i === 0) shape.moveTo(p0x, p0y);
    else shape.lineTo(p0x, p0y);

    shape.lineTo(rRoot * Math.cos(a1), rRoot * Math.sin(a1));
    shape.lineTo(rOut * Math.cos(a2), rOut * Math.sin(a2));
    shape.lineTo(rOut * Math.cos(a3), rOut * Math.sin(a3));
    shape.lineTo(rRoot * Math.cos(a4), rRoot * Math.sin(a4));
  }
  shape.closePath();

  // Central bore
  if (boreRadius > 0.01) {
    const bore = new THREE.Path();
    bore.absarc(0, 0, boreRadius, 0, Math.PI * 2, true);
    shape.holes.push(bore);
  }

  // Skeletonized wheel windows
  if (spokes > 0 && rimInnerRadius && hubRadius && rimInnerRadius > hubRadius + 0.15) {
    const sector = (Math.PI * 2) / spokes;
    const spokePad = 0.17;
    for (let s = 0; s < spokes; s++) {
      const startA = s * sector + spokePad;
      const endA = (s + 1) * sector - spokePad;
      if (endA <= startA + 0.08) continue;

      const hole = new THREE.Path();
      const stepsArc = 10;
      for (let j = 0; j <= stepsArc; j++) {
        const a = startA + ((endA - startA) * j) / stepsArc;
        const x = rimInnerRadius * Math.cos(a);
        const y = rimInnerRadius * Math.sin(a);
        if (j === 0) hole.moveTo(x, y);
        else hole.lineTo(x, y);
      }
      for (let j = stepsArc; j >= 0; j--) {
        const a = startA + ((endA - startA) * j) / stepsArc;
        hole.lineTo(hubRadius * Math.cos(a), hubRadius * Math.sin(a));
      }
      hole.closePath();
      shape.holes.push(hole);
    }
  }

  const geom = new THREE.ExtrudeGeometry(shape, {
    depth: thickness,
    bevelEnabled: true,
    bevelThickness: Math.min(0.018, thickness * 0.12),
    bevelSize: Math.min(0.015, addendum * 0.25),
    bevelSegments: 2,
    curveSegments: 16,
  });
  return geom;
}

/**
 * Create Swiss club-tooth 15-tooth escape wheel geometry (R_e = 1.950 mm).
 */
function createClubToothEscapeWheel(teeth = 15, outerRadius = 1.95, thickness = 0.3): THREE.ExtrudeGeometry {
  const rRoot = outerRadius * 0.72;
  const rMid = outerRadius * 0.87;
  const shape = new THREE.Shape();
  const step = (Math.PI * 2) / teeth;

  for (let i = 0; i < teeth; i++) {
    const a = i * step;
    // Asymmetric forward-raked club tooth profile
    const p0x = rRoot * Math.cos(a);
    const p0y = rRoot * Math.sin(a);
    if (i === 0) shape.moveTo(p0x, p0y);
    else shape.lineTo(p0x, p0y);

    // Leading concave flank
    const aLead = a + step * 0.32;
    shape.lineTo(rMid * Math.cos(aLead), rMid * Math.sin(aLead));
    // Impulse club tip
    const aTip1 = a + step * 0.44;
    const aTip2 = a + step * 0.56;
    shape.lineTo(outerRadius * Math.cos(aTip1), outerRadius * Math.sin(aTip1));
    shape.lineTo((outerRadius * 0.96) * Math.cos(aTip2), (outerRadius * 0.96) * Math.sin(aTip2));
    // Trailing undercut back to root
    const aTrail = a + step * 0.38;
    shape.lineTo(rRoot * Math.cos(aTrail + step * 0.2), rRoot * Math.sin(aTrail + step * 0.2));
  }
  shape.closePath();

  // 3 lightweight crossed-out spokes
  const spokes = 3;
  const sector = (Math.PI * 2) / spokes;
  for (let s = 0; s < spokes; s++) {
    const a0 = s * sector + 0.22;
    const a1 = (s + 1) * sector - 0.22;
    const hole = new THREE.Path();
    for (let j = 0; j <= 10; j++) {
      const ang = a0 + ((a1 - a0) * j) / 10;
      const x = rRoot * 0.86 * Math.cos(ang);
      const y = rRoot * 0.86 * Math.sin(ang);
      if (j === 0) hole.moveTo(x, y);
      else hole.lineTo(x, y);
    }
    for (let j = 10; j >= 0; j--) {
      const ang = a0 + ((a1 - a0) * j) / 10;
      hole.lineTo(0.42 * Math.cos(ang), 0.42 * Math.sin(ang));
    }
    hole.closePath();
    shape.holes.push(hole);
  }

  return new THREE.ExtrudeGeometry(shape, {
    depth: thickness,
    bevelEnabled: true,
    bevelThickness: 0.015,
    bevelSize: 0.012,
    bevelSegments: 2,
  });
}

/**
 * Create iconic Vacheron Constantin Maltese Cross upper tourbillon carriage.
 */
function createMalteseCrossGeometry(outerR = 5.45, thickness = 0.36): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  const arms = 4;
  const innerWaist = 1.48;
  const armHalfTip = 0.31; // radians half-width at flared tip
  const notchDepth = 0.72;

  for (let i = 0; i < arms; i++) {
    const centerA = (i * Math.PI) / 2;
    const aWaistStart = centerA - Math.PI / 4;
    const aLeftTip = centerA - armHalfTip;
    const aRightTip = centerA + armHalfTip;

    const wx = innerWaist * Math.cos(aWaistStart);
    const wy = innerWaist * Math.sin(aWaistStart);
    if (i === 0) shape.moveTo(wx, wy);
    else shape.lineTo(wx, wy);

    // Flared left edge of arm
    const c1x = outerR * 0.62 * Math.cos(centerA - 0.14);
    const c1y = outerR * 0.62 * Math.sin(centerA - 0.14);
    const ltx = outerR * Math.cos(aLeftTip);
    const lty = outerR * Math.sin(aLeftTip);
    shape.quadraticCurveTo(c1x, c1y, ltx, lty);

    // Classic Maltese V-notch tip
    const nx = (outerR - notchDepth) * Math.cos(centerA);
    const ny = (outerR - notchDepth) * Math.sin(centerA);
    shape.lineTo(nx, ny);

    const rtx = outerR * Math.cos(aRightTip);
    const rty = outerR * Math.sin(aRightTip);
    shape.lineTo(rtx, rty);

    // Return to next waist
    const aNextWaist = centerA + Math.PI / 4;
    const c2x = outerR * 0.62 * Math.cos(centerA + 0.14);
    const c2y = outerR * 0.62 * Math.sin(centerA + 0.14);
    shape.quadraticCurveTo(c2x, c2y, innerWaist * Math.cos(aNextWaist), innerWaist * Math.sin(aNextWaist));
  }
  shape.closePath();

  // Central bearing bore
  const bore = new THREE.Path();
  bore.absarc(0, 0, 0.72, 0, Math.PI * 2, true);
  shape.holes.push(bore);

  // Skeletonized window inside each Maltese arm
  for (let i = 0; i < arms; i++) {
    const centerA = (i * Math.PI) / 2;
    const hole = new THREE.Path();
    const r0 = 1.65;
    const r1 = 3.55;
    const w0 = 0.11;
    const w1 = 0.18;
    hole.moveTo(r0 * Math.cos(centerA - w0), r0 * Math.sin(centerA - w0));
    hole.lineTo(r1 * Math.cos(centerA - w1), r1 * Math.sin(centerA - w1));
    hole.lineTo((r1 - 0.35) * Math.cos(centerA), (r1 - 0.35) * Math.sin(centerA));
    hole.lineTo(r1 * Math.cos(centerA + w1), r1 * Math.sin(centerA + w1));
    hole.lineTo(r0 * Math.cos(centerA + w0), r0 * Math.sin(centerA + w0));
    hole.closePath();
    shape.holes.push(hole);
  }

  return new THREE.ExtrudeGeometry(shape, {
    depth: thickness,
    bevelEnabled: true,
    bevelThickness: 0.04,
    bevelSize: 0.035,
    bevelSegments: 3,
    curveSegments: 20,
  });
}

/**
 * Create rounded black-polished upper tourbillon bar bridge spanning the Ø12 mm aperture.
 */
function createUpperBarBridgeGeometry(): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  const halfSpan = 7.4;
  const footR = 1.25;
  const centerR = 1.38;
  const barHalfW = 0.44;

  // Outline: left foot -> tapered upper arm -> center boss -> tapered right arm -> right foot
  shape.moveTo(-halfSpan, footR);
  shape.lineTo(-halfSpan + 1.4, barHalfW * 1.15);
  shape.lineTo(-centerR * 1.15, barHalfW * 0.92);
  shape.quadraticCurveTo(-centerR * 0.75, centerR, 0, centerR);
  shape.quadraticCurveTo(centerR * 0.75, centerR, centerR * 1.15, barHalfW * 0.92);
  shape.lineTo(halfSpan - 1.4, barHalfW * 1.15);
  shape.lineTo(halfSpan, footR);
  shape.absarc(halfSpan, 0, footR, Math.PI / 2, -Math.PI / 2, true);
  shape.lineTo(halfSpan - 1.4, -barHalfW * 1.15);
  shape.lineTo(centerR * 1.15, -barHalfW * 0.92);
  shape.quadraticCurveTo(centerR * 0.75, -centerR, 0, -centerR);
  shape.quadraticCurveTo(-centerR * 0.75, -centerR, -centerR * 1.15, -barHalfW * 0.92);
  shape.lineTo(-halfSpan + 1.4, -barHalfW * 1.15);
  shape.lineTo(-halfSpan, -footR);
  shape.absarc(-halfSpan, 0, footR, -Math.PI / 2, Math.PI / 2, true);
  shape.closePath();

  const centerHole = new THREE.Path();
  centerHole.absarc(0, 0, 0.62, 0, Math.PI * 2, true);
  shape.holes.push(centerHole);

  return new THREE.ExtrudeGeometry(shape, {
    depth: 0.36,
    bevelEnabled: true,
    bevelThickness: 0.08,
    bevelSize: 0.08,
    bevelSegments: 4,
    curveSegments: 24,
  });
}

/**
 * Create balance wheel rim + 4 slim arms (Ø9.20 mm, Z = 2.30..2.75 mm).
 */
function createBalanceWheelGeometry(): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  const rOut = 4.6;
  const rIn = 4.02;
  const hubR = 0.75;
  shape.absarc(0, 0, rOut, 0, Math.PI * 2, false);

  const spokes = 4;
  const sector = (Math.PI * 2) / spokes;
  const pad = 0.095;
  for (let i = 0; i < spokes; i++) {
    const a0 = i * sector + pad;
    const a1 = (i + 1) * sector - pad;
    const hole = new THREE.Path();
    for (let j = 0; j <= 16; j++) {
      const a = a0 + ((a1 - a0) * j) / 16;
      const x = rIn * Math.cos(a);
      const y = rIn * Math.sin(a);
      if (j === 0) hole.moveTo(x, y);
      else hole.lineTo(x, y);
    }
    for (let j = 16; j >= 0; j--) {
      const a = a0 + ((a1 - a0) * j) / 16;
      hole.lineTo(hubR * Math.cos(a), hubR * Math.sin(a));
    }
    hole.closePath();
    shape.holes.push(hole);
  }

  return new THREE.ExtrudeGeometry(shape, {
    depth: 0.42,
    bevelEnabled: true,
    bevelThickness: 0.025,
    bevelSize: 0.025,
    bevelSegments: 2,
    curveSegments: 48,
  });
}

export function FallbackFixedFourthWheel({ getMaterial }: FallbackMaterials) {
  const geom = useMemo(
    () => createGearGeometry(60, 2.4, 0.08, 0.1, 0.35, 0.8, 5, 2.02, 1.05),
    [],
  );
  useEffect(() => () => geom.dispose(), [geom]);

  return (
    <group name="fixed_fourth_wheel">
      <mesh geometry={geom} material={getMaterial('satin_brass')} castShadow receiveShadow />
    </group>
  );
}

export function FallbackTourbillonCage({ getMaterial }: FallbackMaterials) {
  const { lowerGear, maltese } = useMemo(() => {
    const lg = createGearGeometry(114, 5.7, 0.1, 0.12, 0.34, 0.55, 3, 4.92, 1.05);
    const mc = createMalteseCrossGeometry(5.55, 0.34);
    return { lowerGear: lg, maltese: mc };
  }, []);

  useEffect(() => {
    return () => {
      lowerGear.dispose();
      maltese.dispose();
    };
  }, [lowerGear, maltese]);

  const pillarAngles = [Math.PI / 3, Math.PI, (5 * Math.PI) / 3];
  const pillarR = 4.95;

  return (
    <group name="tourbillon_cage">
      {/* Lower peripheral drive gear ring (Ø11.40 mm, 114T, Z = 0.55..0.90 mm) */}
      <mesh
        name="cage_peripheral_drive_ring"
        position={[0, 0, 0.55]}
        geometry={lowerGear}
        material={getMaterial('pink_gold_5n')}
        castShadow
        receiveShadow
      />

      {/* Lower central pivot hub extending down through 4th wheel bore (Ø1.10 mm) */}
      <mesh
        name="cage_lower_hub"
        position={[0, 0, 0.25]}
        rotation={[Math.PI / 2, 0, 0]}
        material={getMaterial('brushed_rhodium')}
        castShadow
      >
        <cylinderGeometry args={[0.55, 0.55, 0.72, 24]} />
      </mesh>

      {/* Lower carriage center ruby jewel */}
      <mesh
        name="ruby_lower_cage_jewel"
        position={[0, 0, 0.52]}
        rotation={[Math.PI / 2, 0, 0]}
        material={getMaterial('synthetic_ruby')}
      >
        <cylinderGeometry args={[0.38, 0.38, 0.16, 20]} />
      </mesh>

      {/* 3 turned carriage pillars at r = 4.95 mm (120 deg apart) */}
      {pillarAngles.map((ang, idx) => {
        const px = pillarR * Math.cos(ang);
        const py = pillarR * Math.sin(ang);
        return (
          <group key={idx} position={[px, py, 0]}>
            <mesh
              name={`cage_pillar_${idx + 1}`}
              position={[0, 0, 2.18]}
              rotation={[Math.PI / 2, 0, 0]}
              material={getMaterial('brushed_rhodium')}
              castShadow
            >
              <cylinderGeometry args={[0.24, 0.24, 2.58, 18]} />
            </mesh>
            {/* Upper & lower stepped chamfered collars */}
            <mesh
              position={[0, 0, 0.96]}
              rotation={[Math.PI / 2, 0, 0]}
              material={getMaterial('black_polished_steel')}
            >
              <cylinderGeometry args={[0.34, 0.34, 0.14, 18]} />
            </mesh>
            <mesh
              position={[0, 0, 3.38]}
              rotation={[Math.PI / 2, 0, 0]}
              material={getMaterial('black_polished_steel')}
            >
              <cylinderGeometry args={[0.34, 0.34, 0.14, 18]} />
            </mesh>
          </group>
        );
      })}

      {/* Upper carriage outer bezel rim connecting pillars & Maltese Cross (Z = 3.46..3.76) */}
      <mesh
        name="cage_upper_rim"
        position={[0, 0, 3.62]}
        material={getMaterial('brushed_rhodium')}
        castShadow
      >
        <torusGeometry args={[5.15, 0.22, 14, 64]} />
      </mesh>

      {/* Iconic Vacheron Constantin Maltese Cross Upper Carriage (Z = 3.45..3.85 mm) */}
      <mesh
        name="cage_maltese_cross"
        position={[0, 0, 3.47]}
        geometry={maltese}
        material={getMaterial('brushed_rhodium')}
        castShadow
        receiveShadow
      />

      {/* Signature thermally blued steel small-seconds indicator screw on +Y arm */}
      <group position={[0, 4.18, 3.84]}>
        <mesh
          name="blued_screw"
          rotation={[Math.PI / 2, 0, 0]}
          material={getMaterial('blued_steel')}
          castShadow
        >
          <cylinderGeometry args={[0.36, 0.36, 0.18, 24]} />
        </mesh>
        {/* Screw slot */}
        <mesh position={[0, 0, 0.085]} material={getMaterial('black_polished_steel')}>
          <boxGeometry args={[0.58, 0.07, 0.035]} />
        </mesh>
      </group>

      {/* Remaining 3 polished Maltese Cross arm screws */}
      {[0, Math.PI, -Math.PI / 2].map((ang, i) => (
        <mesh
          key={i}
          name={`cage_arm_screw_${i + 1}`}
          position={[4.18 * Math.cos(ang), 4.18 * Math.sin(ang), 3.83]}
          rotation={[Math.PI / 2, 0, 0]}
          material={getMaterial('black_polished_steel')}
        >
          <cylinderGeometry args={[0.3, 0.3, 0.14, 20]} />
        </mesh>
      ))}
    </group>
  );
}

export function FallbackEscapeWheel({ getMaterial }: FallbackMaterials) {
  const { wheelGeom, pinionGeom } = useMemo(() => {
    const wg = createClubToothEscapeWheel(15, 1.95, 0.3);
    const pg = createGearGeometry(6, 0.24, 0.06, 0.06, 0.31, 0.08, 0);
    return { wheelGeom: wg, pinionGeom: pg };
  }, []);

  useEffect(() => {
    return () => {
      wheelGeom.dispose();
      pinionGeom.dispose();
    };
  }, [wheelGeom, pinionGeom]);

  return (
    <group name="escape_wheel">
      {/* 6-leaf Escape Pinion meshing directly with Fixed 4th Wheel (Z = 0.02..0.33 mm) */}
      <mesh
        name="escape_pinion"
        position={[0, 0, 0.02]}
        geometry={pinionGeom}
        material={getMaterial('escapement_steel')}
        castShadow
      />

      {/* Steel escape arbor */}
      <mesh
        name="escape_arbor"
        position={[0, 0, 0.85]}
        rotation={[Math.PI / 2, 0, 0]}
        material={getMaterial('escapement_steel')}
      >
        <cylinderGeometry args={[0.13, 0.13, 1.72, 16]} />
      </mesh>

      {/* 15-tooth Swiss Club-Tooth Escape Wheel (Z = 1.25..1.55 mm) */}
      <mesh
        name="escape_wheel_gear"
        position={[0, 0, 1.25]}
        geometry={wheelGeom}
        material={getMaterial('escapement_steel')}
        castShadow
        receiveShadow
      />

      {/* Top pivot ruby jewel */}
      <mesh
        name="ruby_escape_jewel"
        position={[0, 0, 1.68]}
        rotation={[Math.PI / 2, 0, 0]}
        material={getMaterial('synthetic_ruby')}
      >
        <cylinderGeometry args={[0.22, 0.22, 0.12, 16]} />
      </mesh>
    </group>
  );
}

export function FallbackPalletFork({
  getMaterial,
  config,
}: FallbackMaterials & { config: KinematicsConfig }) {
  const [px, py] = config.geometry.pallet_center_mm;
  const [ex, ey] = config.geometry.escape_center_mm;

  // Compute exact directions from O_pallet toward O_balance (0,0) and O_escape
  const angleToBalance = Math.atan2(-py, -px);
  const angleToEscape = Math.atan2(ey - py, ex - px);
  const distToBalance = Math.hypot(px, py);
  const leverLength = Math.max(1.4, distToBalance - 0.62);

  return (
    <group name="pallet_fork">
      {/* Pallet arbor */}
      <mesh
        name="pallet_arbor"
        position={[0, 0, 1.6]}
        rotation={[Math.PI / 2, 0, 0]}
        material={getMaterial('escapement_steel')}
      >
        <cylinderGeometry args={[0.12, 0.12, 1.15, 16]} />
      </mesh>

      {/* Pallet yoke & entry/exit arms embracing the escape wheel (Z = 1.40 mm) */}
      <group rotation={[0, 0, angleToEscape]}>
        {/* Entry arm */}
        <mesh
          name="pallet_entry_arm"
          position={[0.72, 0.56, 1.4]}
          rotation={[0, 0, 0.62]}
          material={getMaterial('escapement_steel')}
          castShadow
        >
          <boxGeometry args={[1.28, 0.22, 0.26]} />
        </mesh>
        {/* Exit arm */}
        <mesh
          name="pallet_exit_arm"
          position={[0.72, -0.56, 1.4]}
          rotation={[0, 0, -0.62]}
          material={getMaterial('escapement_steel')}
          castShadow
        >
          <boxGeometry args={[1.28, 0.22, 0.26]} />
        </mesh>

        {/* Faceted Synthetic Ruby Entry Pallet Stone */}
        <mesh
          name="ruby_entry_pallet_stone"
          position={[1.28, 0.94, 1.4]}
          rotation={[0, 0, 0.35]}
          material={getMaterial('synthetic_ruby')}
          castShadow
        >
          <boxGeometry args={[0.48, 0.16, 0.32]} />
        </mesh>

        {/* Faceted Synthetic Ruby Exit Pallet Stone */}
        <mesh
          name="ruby_exit_pallet_stone"
          position={[1.28, -0.94, 1.4]}
          rotation={[0, 0, -0.35]}
          material={getMaterial('synthetic_ruby')}
          castShadow
        >
          <boxGeometry args={[0.48, 0.16, 0.32]} />
        </mesh>
      </group>

      {/* Lever stem + fork horn + guard pin extending to balance double roller (Z = 1.82 mm) */}
      <group rotation={[0, 0, angleToBalance]}>
        <mesh
          name="pallet_lever_stem"
          position={[leverLength * 0.48, 0, 1.82]}
          material={getMaterial('escapement_steel')}
          castShadow
        >
          <boxGeometry args={[leverLength * 0.96, 0.2, 0.18]} />
        </mesh>
        {/* Left & Right fork horns framing the impulse ruby pin */}
        <mesh
          name="pallet_horn_left"
          position={[leverLength + 0.12, 0.18, 1.82]}
          rotation={[0, 0, 0.32]}
          material={getMaterial('escapement_steel')}
        >
          <boxGeometry args={[0.38, 0.1, 0.18]} />
        </mesh>
        <mesh
          name="pallet_horn_right"
          position={[leverLength + 0.12, -0.18, 1.82]}
          rotation={[0, 0, -0.32]}
          material={getMaterial('escapement_steel')}
        >
          <boxGeometry args={[0.38, 0.1, 0.18]} />
        </mesh>
        {/* Guard dart facing safety roller (Z = 2.00 mm) */}
        <mesh
          name="pallet_guard_dart"
          position={[leverLength + 0.08, 0, 2.0]}
          material={getMaterial('escapement_steel')}
        >
          <boxGeometry args={[0.32, 0.07, 0.08]} />
        </mesh>
      </group>
    </group>
  );
}

export function FallbackBalanceWheel({
  getMaterial,
  config,
}: FallbackMaterials & { config: KinematicsConfig }) {
  const rimGeom = useMemo(() => createBalanceWheelGeometry(), []);
  useEffect(() => () => rimGeom.dispose(), [rimGeom]);

  const [px, py] = config.geometry.pallet_center_mm;
  const pinAngle = Math.atan2(py, px);

  // 8 inertial poise screws evenly placed around the 18K 5N pink gold balance rim
  const poiseAngles = useMemo(
    () => Array.from({ length: 8 }, (_, i) => (i * Math.PI) / 4 + Math.PI / 8),
    [],
  );

  return (
    <group name="balance_wheel">
      {/* Central hardened steel balance staff */}
      <mesh
        name="balance_staff"
        position={[0, 0, 2.38]}
        rotation={[Math.PI / 2, 0, 0]}
        material={getMaterial('escapement_steel')}
      >
        <cylinderGeometry args={[0.16, 0.16, 3.25, 20]} />
      </mesh>

      {/* Impulse Roller (R = 0.60 mm, Z = 1.72..1.90 mm) */}
      <mesh
        name="balance_impulse_roller"
        position={[0, 0, 1.81]}
        rotation={[Math.PI / 2, 0, 0]}
        material={getMaterial('escapement_steel')}
        castShadow
      >
        <cylinderGeometry args={[0.6, 0.6, 0.18, 28]} />
      </mesh>

      {/* D-shaped Synthetic Ruby Impulse Pin (r_pin = 0.50 mm facing pallet fork) */}
      <mesh
        name="ruby_impulse_pin"
        position={[0.5 * Math.cos(pinAngle), 0.5 * Math.sin(pinAngle), 1.82]}
        rotation={[Math.PI / 2, 0, 0]}
        material={getMaterial('synthetic_ruby')}
      >
        <cylinderGeometry args={[0.095, 0.095, 0.28, 16]} />
      </mesh>

      {/* Safety Roller (R = 0.42 mm, Z = 1.94..2.08 mm) */}
      <mesh
        name="balance_safety_roller"
        position={[0, 0, 2.01]}
        rotation={[Math.PI / 2, 0, 0]}
        material={getMaterial('escapement_steel')}
      >
        <cylinderGeometry args={[0.42, 0.42, 0.14, 24]} />
      </mesh>

      {/* 18K 5N Pink Gold Balance Wheel Rim & 4 Arms (Ø9.20 mm, Z = 2.30..2.75 mm) */}
      <mesh
        name="balance_rim_pink_gold"
        position={[0, 0, 2.31]}
        geometry={rimGeom}
        material={getMaterial('pink_gold_5n')}
        castShadow
        receiveShadow
      />

      {/* 8 Inertia Poise Regulation Screws */}
      {poiseAngles.map((ang, i) => (
        <mesh
          key={i}
          name={`balance_poise_screw_${i + 1}`}
          position={[4.66 * Math.cos(ang), 4.66 * Math.sin(ang), 2.52]}
          rotation={[0, 0, ang]}
          material={getMaterial('black_polished_steel')}
        >
          <cylinderGeometry args={[0.14, 0.14, 0.24, 14]} />
        </mesh>
      ))}
    </group>
  );
}

export function FallbackUpperBridge({ getMaterial }: FallbackMaterials) {
  const bridgeGeom = useMemo(() => createUpperBarBridgeGeometry(), []);
  useEffect(() => () => bridgeGeom.dispose(), [bridgeGeom]);

  return (
    <group name="upper_bridge">
      {/* Hand-beveled Black-Polished (Poli Noir) Upper Bar Bridge (Z = 4.05..4.55 mm) */}
      <mesh
        name="upper_bridge_bar"
        position={[0, 0, 4.08]}
        geometry={bridgeGeom}
        material={getMaterial('black_polished_steel')}
        castShadow
        receiveShadow
      />

      {/* 18K 5N Gold Chaton bezel around central cap jewel */}
      <mesh
        name="upper_bridge_chaton"
        position={[0, 0, 4.46]}
        material={getMaterial('pink_gold_5n')}
      >
        <torusGeometry args={[0.64, 0.12, 14, 32]} />
      </mesh>

      {/* Central Synthetic Ruby Cap Jewel (Shock Absorber) */}
      <mesh
        name="ruby_upper_cap_jewel"
        position={[0, 0, 4.48]}
        rotation={[Math.PI / 2, 0, 0]}
        material={getMaterial('synthetic_ruby')}
        castShadow
      >
        <cylinderGeometry args={[0.56, 0.56, 0.22, 28]} />
      </mesh>

      {/* Two polished bridge mounting screws */}
      {[-7.4, 7.4].map((x, idx) => (
        <group key={idx} position={[x, 0, 4.5]}>
          <mesh
            name={`upper_bridge_screw_${idx + 1}`}
            rotation={[Math.PI / 2, 0, 0]}
            material={getMaterial('brushed_rhodium')}
          >
            <cylinderGeometry args={[0.62, 0.62, 0.16, 24]} />
          </mesh>
          <mesh position={[0, 0, 0.085]} material={getMaterial('black_polished_steel')}>
            <boxGeometry args={[1.0, 0.11, 0.03]} />
          </mesh>
        </group>
      ))}
    </group>
  );
}

export type { HorologyMaterialSet };
