import type {
  EscapementPhase,
  KinematicsConfig,
  KinematicsState,
  LayerGroupKey,
  NodeKinematicsSpec,
  Vec3Tuple,
} from '../types/horology';

const DEG2RAD = Math.PI / 180;
const RAD2DEG = 180 / Math.PI;

/** Classic haute horlogerie showcase time: 10:10:00 (in seconds since 12:00:00) */
export const DEFAULT_SHOWCASE_TIME_SEC = 10 * 3600 + 10 * 60;

/**
 * Exact pallet fork center O_pallet in cage-local XY coordinates:
 * - O_balance = (0, 0)
 * - O_escape  = (2.640, 0.000)
 * - L_ep = R_e / cos(30 deg) = 2.2516660498 mm
 * - L_bp = 2.750 mm
 */
function computeDefaultPalletCenter(): [number, number] {
  const d = 2.64;
  const lEp = 1.95 / Math.cos(30 * DEG2RAD);
  const lBp = 2.75;
  const x = (d * d + lBp * lBp - lEp * lEp) / (2 * d);
  const y = Math.sqrt(Math.max(0, lBp * lBp - x * x));
  return [x, y];
}

const DEFAULT_PALLET_CENTER = computeDefaultPalletCenter();

/** Exact Calibre 2160 going train + motion works ratios relative to cageAngleRad */
export const DEFAULT_GEAR_RATIOS: Record<string, number> = {
  fixed_fourth_wheel: 0.0,
  tourbillon_cage: 1.0,
  escape_wheel: 10.0,
  escape_pinion: 10.0,
  fifth_wheel: -120 / 44,
  fourth_transfer_wheel: 1.0, // 60 teeth driving the 22-leaf pinion
  third_wheel: -1 / 7.5, // CCW 8 rev/hr (Z_3=75 meshes Z_4p=10)
  center_wheel: 1 / 60, // CW 1 rev/hr (Z_2=80 meshes Z_3p=10, exact 60:1)
  mainspring_barrel: -1 / 480, // CCW 1 rev/8 hr (Z_1=96 meshes Z_2p=12, 80h PR)
  barrel: -1 / 480,
  ratchet_wheel: 0,
  cannon_pinion: 1 / 60, // CW 1 rev/hr
  minute_hand: 1 / 60, // CW 1 rev/hr
  minute_wheel: -1 / 180, // CCW 1/3 rev/hr (Z_cp=12 -> Z_mw=36)
  hour_wheel: 1 / 720, // CW 1 rev/12 hr (Z_mp=10 -> Z_hw=40, exact 12:1)
  hour_hand: 1 / 720, // CW 1 rev/12 hr
};

export const DEFAULT_MATERIAL_PREFIX_RULES: Record<string, string> = {
  ruby_: 'synthetic_ruby',
  blued_: 'blued_steel',
  upper_bridge_chaton: 'satin_gold_5n',
  upper_bridge_: 'black_polished_steel',
  cage_peripheral_: 'satin_gold_5n',
  cage_: 'brushed_rhodium_steel',
  fixed_fourth_: 'satin_gold_5n',
  balance_wheel_: 'satin_gold_5n',
  balance_weights: 'satin_gold_5n',
  balance_staff_: 'escapement_steel',
  escape_: 'escapement_steel',
  pallet_: 'escapement_steel',
  // Phase 2 / Phase 3 Full Watch Prefixes
  crystal_: 'sapphire_crystal',
  sapphire_: 'sapphire_crystal',
  case_caseback: 'case_caseback_engraved',
  case_: 'pink_gold_5n_polished',
  dial_plate: 'silver_opaline_dial',
  dial_tourbillon_ring: 'pink_gold_5n_polished',
  dial_indices: 'pink_gold_5n_polished',
  dial_emblem: 'pink_gold_5n_polished',
  dial_: 'silver_opaline_dial',
  hour_hand: 'pink_gold_5n_polished',
  minute_hand: 'pink_gold_5n_polished',
  peripheral_rotor_weight: 'gold_22k_rotor',
  rotor_gold_mass: 'gold_22k_rotor',
  peripheral_rotor_ring: 'brushed_rhodium_steel',
  rotor_carrier_ring: 'brushed_rhodium_steel',
  peripheral_rotor: 'gold_22k_rotor',
  rotor_: 'gold_22k_rotor',
  bridge_steel_screws: 'black_polished_steel',
  mainplate: 'perlage',
  barrel_bridge: 'cotes_de_geneve',
  train_bridge: 'cotes_de_geneve',
  tourbillon_lower_bridge: 'cotes_de_geneve',
  bridge_: 'cotes_de_geneve',
  mainspring_barrel: 'satin_brass',
  ratchet_: 'brushed_rhodium_steel',
  click: 'escapement_steel',
  center_wheel: 'satin_brass',
  third_wheel: 'satin_brass',
  fourth_transfer_: 'satin_brass',
  fifth_wheel: 'satin_brass',
  cannon_pinion: 'escapement_steel',
  minute_wheel: 'satin_brass',
  hour_wheel: 'satin_brass',
  winding_: 'escapement_steel',
  crown_wheel: 'brushed_rhodium_steel',
  keyless_: 'escapement_steel',
};

/**
 * Built-in Calibre 2160 (Ref. 6000T/000R-B346) default kinematics config.
 */
export const DEFAULT_CALIBRE_2160_CONFIG: KinematicsConfig = {
  schema_version: '2.0.0',
  phase: 'phase1',
  calibre: 'Calibre 2160',
  reference: '6000T/000R-B346',
  units: 'mm',
  up_axis: 'Z',
  tourbillon_center_mm: [0, 0, 0],
  physics: {
    frequency_hz: 2.5,
    vph: 18000,
    beats_per_second: 5,
    cage_period_sec: 60.0,
    z_fourth_wheel: 60,
    z_escape_pinion: 6,
    z_escape_wheel: 15,
    planetary_ratio: 10,
    escape_advance_per_beat_deg: 12.0,
    cage_advance_per_beat_deg: 1.2,
    balance_amplitude_deg: 285.0,
    balance_lift_angle_deg: 50.0,
    pallet_lift_angle_deg: 10.5,
    lock_ratio: 0.12,
    impulse_ratio: 0.72,
    drop_ratio: 0.16,
    cage_direction: -1,
  },
  geometry: {
    case_diameter_mm: 41.0,
    dial_diameter_mm: 35.2,
    aperture_diameter_mm: 12.0,
    cage_outer_diameter_mm: 11.2,
    fourth_wheel_pitch_radius_mm: 2.4,
    escape_pinion_pitch_radius_mm: 0.24,
    center_distance_fourth_escape_mm: 2.64,
    center_distance_balance_pallet_mm: 2.75,
    impulse_pin_radius_mm: 0.5,
    escape_center_mm: [2.64, 0.0],
    pallet_center_mm: DEFAULT_PALLET_CENTER,
    balance_center_mm: [0.0, 0.0],
    balance_outer_diameter_mm: 9.2,
    hairspring_inner_radius_mm: 0.55,
    hairspring_outer_radius_mm: 2.35,
    hairspring_turns: 11,
    hairspring_z_base_mm: 2.95,
    hairspring_z_overcoil_mm: 3.13,
    hairspring_overcoil_rise_turns: 0.65,
    hairspring_overcoil_terminal_radius_mm: 1.65,
    hairspring_stud_angle_deg: 90.0,
    hairspring_max_radial_strain: 0.055,
    hairspring_blade_height_mm: 0.12,
    hairspring_blade_thickness_mm: 0.035,
  },
  gear_ratios: { ...DEFAULT_GEAR_RATIOS },
  material_prefix_rules: { ...DEFAULT_MATERIAL_PREFIX_RULES },
  nodes: {
    fixed_fourth_wheel: {
      id: 'fixed_fourth_wheel',
      parent: null,
      kinematic_role: 'static',
      layer_group: 'gear_train',
      pivot_mm: [0, 0, 0],
      rotation_axis: [0, 0, 1],
      explode_vector_mm: [0, 0, -4.5],
      z_range_mm: [0.0, 0.35],
      material_hint: 'satin_gold_5n',
    },
    tourbillon_cage: {
      id: 'tourbillon_cage',
      parent: null,
      kinematic_role: 'cage',
      layer_group: 'tourbillon',
      pivot_mm: [0, 0, 0],
      rotation_axis: [0, 0, 1],
      explode_vector_mm: [0, 0, 0.0],
      z_range_mm: [0.0, 3.96],
      material_hint: 'brushed_rhodium_steel',
    },
    escape_wheel: {
      id: 'escape_wheel',
      parent: 'tourbillon_cage',
      kinematic_role: 'escape_wheel',
      layer_group: 'tourbillon',
      pivot_mm: [2.64, 0, 0],
      rotation_axis: [0, 0, 1],
      explode_vector_mm: [0, 0, -1.8],
      z_range_mm: [0.02, 2.22],
      material_hint: 'escapement_steel',
    },
    pallet_fork: {
      id: 'pallet_fork',
      parent: 'tourbillon_cage',
      kinematic_role: 'pallet_fork',
      layer_group: 'tourbillon',
      pivot_mm: [DEFAULT_PALLET_CENTER[0], DEFAULT_PALLET_CENTER[1], 0],
      rotation_axis: [0, 0, 1],
      explode_vector_mm: [0, 0, 0.9],
      z_range_mm: [0.6, 2.22],
      material_hint: 'escapement_steel',
    },
    balance_wheel: {
      id: 'balance_wheel',
      parent: 'tourbillon_cage',
      kinematic_role: 'balance_wheel',
      layer_group: 'tourbillon',
      pivot_mm: [0, 0, 0],
      rotation_axis: [0, 0, 1],
      explode_vector_mm: [0, 0, 3.2],
      z_range_mm: [0.58, 4.18],
      material_hint: 'satin_gold_5n',
    },
    hairspring: {
      id: 'hairspring',
      parent: 'tourbillon_cage',
      kinematic_role: 'hairspring_procedural',
      layer_group: 'tourbillon',
      pivot_mm: [0, 0, 2.95],
      rotation_axis: [0, 0, 1],
      explode_vector_mm: [0, 0, 5.2],
      z_range_mm: [2.95, 3.25],
      material_hint: 'hairspring_alloy',
    },
    upper_bridge: {
      id: 'upper_bridge',
      parent: null,
      kinematic_role: 'static',
      layer_group: 'plates_bridges',
      pivot_mm: [0, 0, 0],
      rotation_axis: [0, 0, 1],
      explode_vector_mm: [0, 0, 7.8],
      z_range_mm: [4.05, 4.58],
      material_hint: 'black_polished_steel',
    },
  },
};

function clamp01(x: number): number {
  return x <= 0 ? 0 : x >= 1 ? 1 : x;
}

function smootherstep(x: number): number {
  const t = clamp01(x);
  return t * t * t * (t * (6 * t - 15) + 10);
}

/**
 * Map any Phase 1 or Phase 2 CAD node ID / layer string to one of the 6 intuitive UI LayerGroups.
 */
export function resolveLayerGroup(nodeId: string, rawLayer?: string): LayerGroupKey {
  const n = nodeId.toLowerCase();
  const l = (rawLayer ?? '').toLowerCase();

  if (
    n.startsWith('strap') ||
    n.startsWith('case_') ||
    n.startsWith('crystal_') ||
    n.includes('sapphire') ||
    n.includes('bezel') ||
    n.includes('crown') && !n.includes('crown_wheel') ||
    l.includes('case') ||
    l.includes('crystal') ||
    l.includes('exterior')
  ) {
    return 'case_crystal';
  }

  if (
    n.startsWith('dial') ||
    n.includes('hour_hand') ||
    n.includes('minute_hand') ||
    n === 'hands' ||
    l.includes('dial') ||
    l.includes('hand')
  ) {
    return 'dial_hands';
  }

  if (
    n.includes('peripheral_rotor') ||
    n.includes('rotor') ||
    n.includes('auto_winding') ||
    n.includes('guide_roller') ||
    l.includes('rotor') ||
    l.includes('automatic')
  ) {
    return 'peripheral_rotor';
  }

  if (
    n.includes('tourbillon_cage') ||
    n.includes('escape_') ||
    n.includes('pallet_') ||
    n.includes('balance_') ||
    n.includes('hairspring') ||
    n === 'tourbillon_core' ||
    n === 'tourbillon_assembly' ||
    l.includes('tourbillon') ||
    l.includes('escapement') ||
    l.includes('balance')
  ) {
    return 'tourbillon';
  }

  if (
    n.includes('mainplate') ||
    n.includes('bridge') ||
    n.includes('plate') ||
    l.includes('bridge') ||
    l.includes('plate')
  ) {
    return 'plates_bridges';
  }

  return 'gear_train';
}

/**
 * Deterministic Full Calibre 2160 Real-Time Kinematic Solver.
 *
 * Drives simultaneously in exact physical lockstep:
 * - 2.5 Hz / 18,000 vph Balance Wheel (theta_b = 285 deg * sin(5*pi*t))
 * - Opposite-sign pin-slot tracked Swiss Lever Pallet Fork (+/-5.25 deg)
 * - 15-tooth Escape Wheel (10 rpm cage-local) + Maltese Cross Cage (1.000 rpm CW)
 * - Full Going Train (5th -> 4th Transfer -> 3rd -> Center -> 80h Mainspring Barrel)
 * - 12:1 Motion Works (Cannon Pinion -> Minute Wheel -> Hour Wheel) & Dauphine Hands
 */
export function solveCalibre2160(
  simTimeSec: number,
  config: KinematicsConfig = DEFAULT_CALIBRE_2160_CONFIG,
  peripheralRotorRad = 0,
  peripheralRotorVelRadPerSec = 0,
  dialOffsetSec = 0,
): KinematicsState {
  const {
    frequency_hz: f,
    balance_amplitude_deg: amplitudeDeg,
    balance_lift_angle_deg: balanceLiftDeg,
    pallet_lift_angle_deg: palletLiftDeg,
    escape_advance_per_beat_deg: escapeStepDeg,
    cage_advance_per_beat_deg: cageStepDeg,
    lock_ratio: unlockEnd,
    impulse_ratio: impulseSpan,
    drop_ratio: dropSpan,
    cage_direction: cageDir,
  } = config.physics;
  const {
    center_distance_balance_pallet_mm: lBp,
    impulse_pin_radius_mm: rPin,
  } = config.geometry;

  const omega = 2 * Math.PI * f; // 5*pi rad/s for 2.5 Hz
  const phi = omega * simTimeSec;

  // Balance wheel harmonic oscillation
  const balanceAngleDeg = amplitudeDeg * Math.sin(phi);
  const balanceAngleRad = balanceAngleDeg * DEG2RAD;
  const balanceVelocityDegPerSec = amplitudeDeg * omega * Math.cos(phi);

  // Nearest zero-crossing beat index k
  const k = Math.round(phi / Math.PI);
  const swingDir = ((k % 2) + 2) % 2 === 0 ? 1 : -1;

  // Directed balance angle along current beat sweep (-A -> +A)
  const directedAngleDeg = swingDir * balanceAngleDeg;
  const halfLiftDeg = balanceLiftDeg * 0.5;

  let p: number;
  if (directedAngleDeg <= -halfLiftDeg) {
    p = 0;
  } else if (directedAngleDeg >= halfLiftDeg) {
    p = 1;
  } else {
    p = (directedAngleDeg + halfLiftDeg) / balanceLiftDeg;
  }

  const ratioSum = Math.max(1e-6, unlockEnd + impulseSpan + dropSpan);
  const tUnlockEnd = Math.max(0.05, Math.min(0.45, unlockEnd / ratioSum));
  const tImpulseEnd = Math.max(
    tUnlockEnd + 0.15,
    Math.min(0.95, (unlockEnd + impulseSpan) / ratioSum),
  );
  const tDropEnd = 0.99;

  let escapementPhase: EscapementPhase = 'LOCK';
  if (p > 0 && p < tUnlockEnd) {
    escapementPhase = 'UNLOCK';
  } else if (p >= tUnlockEnd && p < tImpulseEnd) {
    escapementPhase = 'IMPULSE';
  } else if (p >= tImpulseEnd && p < tDropEnd) {
    escapementPhase = 'DROP';
  }

  const escapeCurve = smootherstep((p - tUnlockEnd) / (tDropEnd - tUnlockEnd));

  // Exact opposite-sign nose-to-nose Swiss lever pin-slot tracking
  const halfPalletLiftRad = palletLiftDeg * 0.5 * DEG2RAD;
  let palletAngleRad: number;
  if (balanceAngleDeg <= -halfLiftDeg) {
    palletAngleRad = halfPalletLiftRad;
  } else if (balanceAngleDeg >= halfLiftDeg) {
    palletAngleRad = -halfPalletLiftRad;
  } else {
    const rawPalletRad = -Math.atan2(
      rPin * Math.sin(balanceAngleRad),
      lBp - rPin * Math.cos(balanceAngleRad),
    );
    palletAngleRad = Math.max(-halfPalletLiftRad, Math.min(halfPalletLiftRad, rawPalletRad));
  }
  const palletAngleDeg = palletAngleRad * RAD2DEG;
  let continuousSteps = k + escapeCurve;
  if (config.nodes.cam_56) {
    // V4.2 fork sweeps were fitted separately to the entry and exit pallet.
    const travel = 5.25 - swingDir * palletAngleDeg;
    const curve = swingDir > 0
      ? [[0,0],[2,-.25],[5,-.62],[6,-.74],[7.92,-.76],[9.5,10.6],[10.5,12.56]]
      : [[0,12.56],[6.8,12.56],[7.94,12.56],[9.7,22.87],[10.5,24]];
    let j = 1;
    while (j < curve.length - 1 && travel > curve[j][0]) j++;
    const [x,y] = curve[j-1], [u,v] = curve[j];
    continuousSteps = k - (swingDir < 0 ? 1 : 0) + (y + (v-y)*clamp01((travel-x)/(u-x)))/12;
  }
  const cageAngleDeg = cageDir * continuousSteps * cageStepDeg;
  const escapeWheelRelDeg = cageDir * continuousSteps * escapeStepDeg;
  const cageAngleRad = cageAngleDeg * DEG2RAD;
  const escapeWheelRelRad = escapeWheelRelDeg * DEG2RAD;

  // Full Calibre 2160 Going Train & 12:1 Motion Works locked to exact cageAngleRad
  const ratios = config.gear_ratios;
  const fifthWheelRad = (ratios.fifth_wheel ?? -6.0) * cageAngleRad;
  const fourthTransferWheelRad = (ratios.fourth_transfer_wheel ?? 1.0) * cageAngleRad;
  const thirdWheelRad = (ratios.third_wheel ?? -1 / 7.5) * cageAngleRad;
  const centerWheelRad = (ratios.center_wheel ?? 1 / 60) * cageAngleRad;
  const mainspringBarrelRad = (ratios.mainspring_barrel ?? -1 / 480) * cageAngleRad;
  // The friction fit lets the hands move without back-driving the going train.
  const dialAngle = cageAngleRad - dialOffsetSec * Math.PI / 30;
  const cannonPinionRad = (ratios.cannon_pinion ?? 1 / 60) * dialAngle;
  const minuteWheelRad = (ratios.minute_wheel ?? -1 / 180) * dialAngle;
  const hourWheelRad = (ratios.hour_wheel ?? 1 / 720) * dialAngle;
  const minuteHandRad = (ratios.minute_hand ?? 1 / 60) * dialAngle;
  const hourHandRad = (ratios.hour_hand ?? 1 / 720) * dialAngle;

  // Clock time readout (hours 1..12, minutes 0..59, small seconds 0..60)
  const totalSecMod12h = (((simTimeSec + dialOffsetSec) % 43200) + 43200) % 43200;
  const rawHours = Math.floor(totalSecMod12h / 3600);
  const displayHours = rawHours === 0 ? 12 : rawHours;
  const displayMinutes = Math.floor((totalSecMod12h % 3600) / 60);
  const normalizedCageDeg = (((-cageAngleDeg) % 360) + 360) % 360;
  const smallSeconds = normalizedCageDeg / 6.0;
  const beatCount = Math.floor(continuousSteps + 1e-6);

  return {
    simTimeSec,
    beatCount,
    balanceAngleRad,
    balanceAngleDeg,
    balanceVelocityDegPerSec,
    palletAngleRad,
    palletAngleDeg,
    escapeWheelRelRad,
    escapeWheelRelDeg,
    cageAngleRad,
    cageAngleDeg,
    fifthWheelRad,
    fourthTransferWheelRad,
    thirdWheelRad,
    centerWheelRad,
    mainspringBarrelRad,
    cannonPinionRad,
    minuteWheelRad,
    hourWheelRad,
    minuteHandRad,
    hourHandRad,
    peripheralRotorRad,
    peripheralRotorVelRadPerSec,
    displayHours,
    displayMinutes,
    smallSeconds,
    escapementPhase,
    liftProgress: p,
  };
}

/**
 * Look up the exact rotation angle around local +Z for ANY node in the Phase 1 or Phase 2 tree.
 */
export function getNodeRotationRad(
  nodeId: string,
  state: KinematicsState,
  config: KinematicsConfig,
): number | null {
  const n = nodeId.toLowerCase();
  const nodeSpec = config.nodes[nodeId] ?? config.nodes[n];
  const role = (nodeSpec?.kinematic_role ?? '').toLowerCase();

  if (state.drive?.angles[n] !== undefined) return state.drive.angles[n];
  if (n === 'cannon_pinion') return state.cannonPinionRad;
  if (n === 'minute_wheel') return state.minuteWheelRad;
  if (n === 'hour_wheel') return state.hourWheelRad;
  if (role === 'static' || role === 'hairspring_procedural') return null;
  if (role === 'cage' || n === 'tourbillon_cage') return state.cageAngleRad;
  if (role === 'escape_wheel' || n === 'escape_wheel') return state.escapeWheelRelRad;
  if (role === 'pallet_fork' || n === 'pallet_fork') return state.palletAngleRad;
  if (role === 'balance_wheel' || n === 'balance_wheel') return state.balanceAngleRad;
  if (role === 'peripheral_rotor' || n === 'peripheral_rotor') return state.peripheralRotorRad;
  if (role === 'minute_hand' || n === 'minute_hand') return state.minuteHandRad;
  if (role === 'hour_hand' || n === 'hour_hand') return state.hourHandRad;

  if (nodeSpec?.ratio_to_cage !== undefined && Number.isFinite(nodeSpec.ratio_to_cage)) {
    return nodeSpec.ratio_to_cage === 0 ? null : nodeSpec.ratio_to_cage * state.cageAngleRad;
  }

  if (n in config.gear_ratios) {
    const ratio = config.gear_ratios[n];
    return ratio === 0 ? null : ratio * state.cageAngleRad;
  }

  return null;
}

function asVec3(val: unknown, fallback: Vec3Tuple): Vec3Tuple {
  if (Array.isArray(val) && val.length >= 3) {
    const nums = val.slice(0, 3).map(Number);
    if (nums.every((n) => Number.isFinite(n))) {
      return [nums[0], nums[1], nums[2]];
    }
  }
  return fallback;
}

function asVec2(val: unknown, fallback: [number, number]): [number, number] {
  if (Array.isArray(val) && val.length >= 2) {
    const nums = val.slice(0, 2).map(Number);
    if (nums.every((n) => Number.isFinite(n))) {
      return [nums[0], nums[1]];
    }
  }
  return fallback;
}

function asNum(val: unknown, fallback: number): number {
  const n = Number(val);
  return Number.isFinite(n) ? n : fallback;
}

/**
 * Normalize either Phase 1 or Phase 2 kinematics.json into KinematicsConfig.
 */
export function normalizeKinematicsJson(
  raw: Record<string, unknown>,
  detectedPhase: 'phase1' | 'phase2' | 'phase3' = 'phase1',
): KinematicsConfig {
  const base = DEFAULT_CALIBRE_2160_CONFIG;
  const calRaw = (raw.caliber as Record<string, unknown> | undefined) ?? {};
  const escRaw = (raw.escapement as Record<string, unknown> | undefined) ?? {};
  const hsRaw = (raw.hairspring as Record<string, unknown> | undefined) ?? {};
  const pRaw = (raw.physics as Record<string, unknown> | undefined) ?? raw;
  const gRaw = (raw.geometry as Record<string, unknown> | undefined) ?? raw;
  const coordRaw = (raw.coordinate_convention as Record<string, unknown> | undefined) ?? {};

  const gearRatios: Record<string, number> = { ...DEFAULT_GEAR_RATIOS };
  let z4FromGears: number | undefined;
  let zepFromGears: number | undefined;
  let r4FromGears: number | undefined;
  let repFromGears: number | undefined;

  if (Array.isArray(raw.gears)) {
    for (const g of raw.gears) {
      if (!g || typeof g !== 'object') continue;
      const rec = g as Record<string, unknown>;
      const gid = String(rec.id ?? '');
      if (gid && rec.ratio_to_cage !== undefined && Number.isFinite(Number(rec.ratio_to_cage))) {
        gearRatios[gid] = Number(rec.ratio_to_cage);
        if (typeof rec.parent_node === 'string' && rec.parent_node) {
          gearRatios[rec.parent_node] = Number(rec.ratio_to_cage);
        }
      }
      if (gid === 'fixed_fourth_wheel') {
        z4FromGears = asNum(rec.teeth, base.physics.z_fourth_wheel);
        r4FromGears = asNum(rec.pitch_radius_mm, base.geometry.fourth_wheel_pitch_radius_mm);
      } else if (gid === 'escape_pinion') {
        zepFromGears = asNum(rec.teeth, base.physics.z_escape_pinion);
        repFromGears = asNum(rec.pitch_radius_mm, base.geometry.escape_pinion_pitch_radius_mm);
      }
    }
  }

  const z4 = asNum(z4FromGears ?? pRaw.z_fourth_wheel ?? pRaw.Z_4, base.physics.z_fourth_wheel);
  const zep = asNum(zepFromGears ?? pRaw.z_escape_pinion ?? pRaw.Z_ep, base.physics.z_escape_pinion);
  const ze = asNum(
    escRaw.escape_teeth ?? pRaw.z_escape_wheel ?? pRaw.Z_e,
    base.physics.z_escape_wheel,
  );
  const ratio = zep > 0 ? z4 / zep : base.physics.planetary_ratio;
  const freq = asNum(
    calRaw.frequency_hz ?? pRaw.frequency_hz ?? pRaw.f_hz,
    base.physics.frequency_hz,
  );
  const escapeStep = asNum(
    escRaw.escape_step_deg_per_beat ?? pRaw.escape_advance_per_beat_deg,
    360 / (2 * ze),
  );
  const cageStep = asNum(
    escRaw.cage_step_deg_per_beat ?? pRaw.cage_advance_per_beat_deg,
    escapeStep / ratio,
  );

  const mergedNodes: Record<string, NodeKinematicsSpec> = {};
  for (const [k, v] of Object.entries(base.nodes)) {
    mergedNodes[k] = { ...v };
  }

  const rawNodes = raw.nodes ?? raw.parts ?? raw.components;
  const rootNames = new Set(['cal2160_phase1', 'vc6000t_full', 'cal2160_full', 'watch_root']);

  const ingestNode = (id: string, rec: Record<string, unknown>) => {
    const prev = mergedNodes[id];
    const parentRaw = rec.parent;
    const parentNorm =
      parentRaw === null || (typeof parentRaw === 'string' && rootNames.has(parentRaw))
        ? null
        : typeof parentRaw === 'string'
          ? parentRaw
          : (prev?.parent ?? null);

    const ratioVal =
      rec.ratio_to_cage !== undefined && Number.isFinite(Number(rec.ratio_to_cage))
        ? Number(rec.ratio_to_cage)
        : gearRatios[id];

    if (ratioVal !== undefined) {
      gearRatios[id] = ratioVal;
    }

    const layerStr = typeof rec.layer === 'string' ? rec.layer : prev?.layer;

    mergedNodes[id] = {
      id,
      parent: parentNorm,
      kinematic_role:
        typeof rec.kinematic_role === 'string' ? rec.kinematic_role : prev?.kinematic_role,
      layer: layerStr,
      layer_group: resolveLayerGroup(id, layerStr),
      pivot_mm: asVec3(rec.pivot_mm ?? rec.pivot, prev?.pivot_mm ?? [0, 0, 0]),
      rotation_axis: asVec3(rec.rotation_axis ?? rec.axis, prev?.rotation_axis ?? [0, 0, 1]),
      explode_vector_mm: asVec3(
        rec.explode_vector_mm ?? rec.explode_vector,
        prev?.explode_vector_mm ?? [0, 0, 0],
      ),
      ratio_to_cage: ratioVal,
      material_hint:
        typeof rec.default_material_id === 'string'
          ? rec.default_material_id
          : typeof rec.material_hint === 'string'
            ? rec.material_hint
            : prev?.material_hint,
    };
  };

  if (Array.isArray(rawNodes)) {
    for (const item of rawNodes) {
      if (item && typeof item === 'object') {
        const rec = item as Record<string, unknown>;
        const id = String(rec.id ?? rec.name ?? '');
        if (id) ingestNode(id, rec);
      }
    }
  } else if (rawNodes && typeof rawNodes === 'object') {
    for (const [key, val] of Object.entries(rawNodes as Record<string, unknown>)) {
      if (val && typeof val === 'object') {
        const rec = val as Record<string, unknown>;
        const id = String(rec.id ?? key);
        if (id) ingestNode(id, rec);
      }
    }
  }

  // Detect Phase 2 / Phase 3 full-watch tourbillon offset (0, -7.800, 0) from JSON or node pivots
  const isFullWatch =
    detectedPhase === 'phase3' ||
    detectedPhase === 'phase2' ||
    Boolean(mergedNodes.case_midcase || mergedNodes.dial_plate || mergedNodes.peripheral_rotor) ||
    Boolean(coordRaw.tourbillon_center_mm || calRaw.tourbillon_center_mm);

  const resolvedPhase: 'phase1' | 'phase2' | 'phase3' =
    detectedPhase === 'phase3' ? 'phase3' : isFullWatch ? 'phase2' : 'phase1';

  const defaultTourbCenter: Vec3Tuple = isFullWatch ? [0, -7.8, 0] : [0, 0, 0];
  const tourbillonCenter = asVec3(
    coordRaw.tourbillon_center_mm ??
      calRaw.tourbillon_center_mm ??
      escRaw.tourbillon_center_mm ??
      mergedNodes.tourbillon_cage?.pivot_mm,
    defaultTourbCenter,
  );

  const escapeCenter = asVec2(
    escRaw.o_escape_xy_mm ?? gRaw.escape_center_mm ?? mergedNodes.escape_wheel?.pivot_mm,
    base.geometry.escape_center_mm,
  );
  const palletCenter = asVec2(
    escRaw.o_pallet_xy_mm ?? gRaw.pallet_center_mm ?? mergedNodes.pallet_fork?.pivot_mm,
    base.geometry.pallet_center_mm,
  );

  const flatZRange = Array.isArray(hsRaw.flat_z_range_mm) ? hsRaw.flat_z_range_mm : null;
  const overcoilZRange = Array.isArray(hsRaw.overcoil_z_range_mm)
    ? hsRaw.overcoil_z_range_mm
    : null;

  const prefixRules =
    raw.material_prefix_rules && typeof raw.material_prefix_rules === 'object'
      ? {
          ...DEFAULT_MATERIAL_PREFIX_RULES,
          ...(raw.material_prefix_rules as Record<string, string>),
        }
      : { ...DEFAULT_MATERIAL_PREFIX_RULES };

  return {
    schema_version: String(raw.$schema_version ?? raw.schema_version ?? base.schema_version),
    phase: resolvedPhase,
    calibre: String(calRaw.caliber ?? raw.calibre ?? base.calibre),
    reference: String(calRaw.reference ?? raw.reference ?? base.reference),
    units: 'mm',
    up_axis: raw.up_axis === 'Y' ? 'Y' : 'Z',
    tourbillon_center_mm: tourbillonCenter,
    physics: {
      frequency_hz: freq,
      vph: asNum(calRaw.vph ?? pRaw.vph, Math.round(freq * 7200)),
      beats_per_second: asNum(calRaw.beats_per_second ?? pRaw.beats_per_second, freq * 2),
      cage_period_sec: asNum(
        calRaw.tourbillon_period_s ?? pRaw.cage_period_sec,
        (2 * ze * ratio) / (freq * 2),
      ),
      z_fourth_wheel: z4,
      z_escape_pinion: zep,
      z_escape_wheel: ze,
      planetary_ratio: ratio,
      escape_advance_per_beat_deg: escapeStep,
      cage_advance_per_beat_deg: cageStep,
      balance_amplitude_deg: asNum(
        escRaw.balance_amplitude_deg ?? pRaw.balance_amplitude_deg,
        base.physics.balance_amplitude_deg,
      ),
      balance_lift_angle_deg: asNum(
        escRaw.balance_lift_deg ?? pRaw.balance_lift_angle_deg,
        base.physics.balance_lift_angle_deg,
      ),
      pallet_lift_angle_deg: asNum(
        escRaw.pallet_lift_deg ?? pRaw.pallet_lift_angle_deg,
        base.physics.pallet_lift_angle_deg,
      ),
      lock_ratio: asNum(escRaw.lock_ratio ?? pRaw.lock_ratio, base.physics.lock_ratio),
      impulse_ratio: asNum(escRaw.impulse_ratio ?? pRaw.impulse_ratio, base.physics.impulse_ratio),
      drop_ratio: asNum(escRaw.drop_ratio ?? pRaw.drop_ratio, base.physics.drop_ratio),
      cage_direction: (calRaw.cage_direction ?? pRaw.cage_direction) === 1 ? 1 : -1,
    },
    geometry: {
      ...base.geometry,
      case_diameter_mm: asNum(calRaw.case_diameter_mm, base.geometry.case_diameter_mm),
      dial_diameter_mm: asNum(calRaw.dial_diameter_mm, base.geometry.dial_diameter_mm),
      aperture_diameter_mm: asNum(
        calRaw.aperture_diameter_mm ?? gRaw.aperture_diameter_mm,
        base.geometry.aperture_diameter_mm,
      ),
      fourth_wheel_pitch_radius_mm: r4FromGears ?? base.geometry.fourth_wheel_pitch_radius_mm,
      escape_pinion_pitch_radius_mm: repFromGears ?? base.geometry.escape_pinion_pitch_radius_mm,
      center_distance_fourth_escape_mm: asNum(
        escRaw.center_distance_fourth_escape_mm,
        base.geometry.center_distance_fourth_escape_mm,
      ),
      center_distance_balance_pallet_mm: asNum(
        escRaw.center_distance_balance_pallet_mm,
        base.geometry.center_distance_balance_pallet_mm,
      ),
      impulse_pin_radius_mm: asNum(
        escRaw.impulse_pin_radius_mm,
        base.geometry.impulse_pin_radius_mm,
      ),
      escape_center_mm: escapeCenter,
      pallet_center_mm: palletCenter,
      hairspring_inner_radius_mm: asNum(
        hsRaw.inner_radius_mm ?? gRaw.hairspring_inner_radius_mm,
        base.geometry.hairspring_inner_radius_mm,
      ),
      hairspring_outer_radius_mm: asNum(
        hsRaw.outer_radius_mm ?? gRaw.hairspring_outer_radius_mm,
        base.geometry.hairspring_outer_radius_mm,
      ),
      hairspring_turns: asNum(hsRaw.turns ?? gRaw.hairspring_turns, base.geometry.hairspring_turns),
      hairspring_z_base_mm: asNum(
        flatZRange?.[0] ?? gRaw.hairspring_z_base_mm,
        base.geometry.hairspring_z_base_mm,
      ),
      hairspring_z_overcoil_mm: asNum(
        overcoilZRange?.[0] ?? gRaw.hairspring_z_overcoil_mm,
        base.geometry.hairspring_z_overcoil_mm,
      ),
      hairspring_overcoil_rise_turns: asNum(
        hsRaw.overcoil_rise_turns,
        base.geometry.hairspring_overcoil_rise_turns,
      ),
      hairspring_overcoil_terminal_radius_mm: asNum(
        hsRaw.overcoil_terminal_radius_mm,
        base.geometry.hairspring_overcoil_terminal_radius_mm,
      ),
      hairspring_stud_angle_deg: asNum(
        hsRaw.stud_angle_deg,
        base.geometry.hairspring_stud_angle_deg,
      ),
      hairspring_max_radial_strain: asNum(
        hsRaw.max_radial_strain,
        base.geometry.hairspring_max_radial_strain,
      ),
      hairspring_blade_height_mm: asNum(
        hsRaw.wire_axial_height_mm,
        base.geometry.hairspring_blade_height_mm,
      ),
      hairspring_blade_thickness_mm: asNum(
        hsRaw.wire_radial_thickness_mm,
        base.geometry.hairspring_blade_thickness_mm,
      ),
    },
    gear_ratios: gearRatios,
    material_prefix_rules: prefixRules,
    nodes: mergedNodes,
  };
}

async function fetchJsonIfValid(url: string): Promise<Record<string, unknown> | null> {
  try {
    const res = await fetch(url, { cache: 'no-store' });
    if (!res.ok) return null;
    const contentType = res.headers.get('content-type') ?? '';
    if (!contentType.includes('application/json') && !contentType.includes('text/plain')) {
      return null;
    }
    return (await res.json()) as Record<string, unknown>;
  } catch {
    return null;
  }
}

/**
 * Load Phase 3 Cycles-baked master kinematics.json first, falling back seamlessly
 * to Phase 2 -> Phase 1 -> built-in defaults.
 */
export async function loadWatchKinematicsConfig(): Promise<{
  config: KinematicsConfig;
  loadedFromAsset: boolean;
  resolvedPhase: 'phase3' | 'phase2' | 'phase1';
}> {
  const phase3Json = await fetchJsonIfValid('./assets/phase3/6000t-v42.json');
  if (phase3Json) {
    return {
      config: normalizeKinematicsJson(phase3Json, 'phase3'),
      loadedFromAsset: true,
      resolvedPhase: 'phase3',
    };
  }

  const phase2Json = await fetchJsonIfValid('./assets/phase2/kinematics.json');
  if (phase2Json) {
    return {
      config: normalizeKinematicsJson(phase2Json, 'phase2'),
      loadedFromAsset: true,
      resolvedPhase: 'phase2',
    };
  }

  const phase1Json = await fetchJsonIfValid('./assets/phase1/kinematics.json');
  if (phase1Json) {
    return {
      config: normalizeKinematicsJson(phase1Json, 'phase1'),
      loadedFromAsset: true,
      resolvedPhase: 'phase1',
    };
  }

  return {
    config: DEFAULT_CALIBRE_2160_CONFIG,
    loadedFromAsset: false,
    resolvedPhase: 'phase1',
  };
}

export { DEG2RAD, RAD2DEG };
