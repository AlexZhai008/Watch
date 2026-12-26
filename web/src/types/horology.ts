export type EscapementPhase = 'LOCK' | 'UNLOCK' | 'IMPULSE' | 'DROP';

export type StudioTheme = 'dark' | 'light';

export type PlaybackSpeed = 1 | 0.1 | 0.02 | 10 | 60 | 600;

export type CameraPresetId = 'overall' | 'clasp' | 'dial' | 'caseback' | 'profile' | 'movement' | 'macro' | 'escapement' | 'reset';

export type WatchAssetMode = 'loading' | 'phase3' | 'phase2' | 'phase1' | 'procedural';

export type LayerGroupKey =
  | 'case_crystal'
  | 'dial_hands'
  | 'peripheral_rotor'
  | 'plates_bridges'
  | 'gear_train'
  | 'tourbillon';

export type LayerPreset = 'full' | 'movement' | 'tourbillon' | 'train' | 'transparent';

export type LayerVisibility = Record<LayerGroupKey, boolean>;

export type Vec3Tuple = [number, number, number];

export type KinematicRole =
  | 'static'
  | 'cage'
  | 'escape_wheel'
  | 'pallet_fork'
  | 'balance_wheel'
  | 'hairspring_procedural'
  | 'gear'
  | 'minute_hand'
  | 'hour_hand'
  | 'peripheral_rotor'
  | string;

export interface NodeKinematicsSpec {
  id: string;
  parent: string | null;
  kinematic_role?: KinematicRole;
  layer?: string;
  layer_group?: LayerGroupKey;
  pivot_mm: Vec3Tuple;
  rotation_axis: Vec3Tuple;
  explode_vector_mm: Vec3Tuple;
  ratio_to_cage?: number;
  z_range_mm?: [number, number];
  material_hint?: string;
}

export interface KinematicsConfig {
  schema_version: string;
  phase: 'phase1' | 'phase2' | 'phase3';
  calibre: string;
  reference: string;
  units: 'mm';
  up_axis: 'Z' | 'Y';
  tourbillon_center_mm: Vec3Tuple;
  physics: {
    frequency_hz: number;
    vph: number;
    beats_per_second: number;
    cage_period_sec: number;
    z_fourth_wheel: number;
    z_escape_pinion: number;
    z_escape_wheel: number;
    planetary_ratio: number;
    escape_advance_per_beat_deg: number;
    cage_advance_per_beat_deg: number;
    balance_amplitude_deg: number;
    balance_lift_angle_deg: number;
    pallet_lift_angle_deg: number;
    lock_ratio: number;
    impulse_ratio: number;
    drop_ratio: number;
    /** Direction of cage rotation around +Z: -1 = clockwise on dial side */
    cage_direction: 1 | -1;
  };
  geometry: {
    case_diameter_mm: number;
    dial_diameter_mm: number;
    aperture_diameter_mm: number;
    cage_outer_diameter_mm: number;
    fourth_wheel_pitch_radius_mm: number;
    escape_pinion_pitch_radius_mm: number;
    center_distance_fourth_escape_mm: number;
    center_distance_balance_pallet_mm: number;
    impulse_pin_radius_mm: number;
    escape_center_mm: [number, number];
    pallet_center_mm: [number, number];
    balance_center_mm: [number, number];
    balance_outer_diameter_mm: number;
    hairspring_inner_radius_mm: number;
    hairspring_outer_radius_mm: number;
    hairspring_turns: number;
    hairspring_z_base_mm: number;
    hairspring_z_overcoil_mm: number;
    hairspring_overcoil_rise_turns: number;
    hairspring_overcoil_terminal_radius_mm: number;
    hairspring_stud_angle_deg: number;
    hairspring_max_radial_strain: number;
    hairspring_blade_height_mm: number;
    hairspring_blade_thickness_mm: number;
  };
  /** Gear ratio lookup relative to cageAngleRad (nodeId -> multiplier) */
  gear_ratios: Record<string, number>;
  material_prefix_rules?: Record<string, string>;
  nodes: Record<string, NodeKinematicsSpec>;
}

export interface KinematicsState {
  drive?: { angles: Record<string, number>; rpm: Record<string, number>; reserve: number;
    pull: number; shifts: Record<string, number>; release: number; compression: number; twist: number };
  simTimeSec: number;
  beatCount: number;
  balanceAngleRad: number;
  balanceAngleDeg: number;
  balanceVelocityDegPerSec: number;
  palletAngleRad: number;
  palletAngleDeg: number;
  escapeWheelRelRad: number;
  escapeWheelRelDeg: number;
  cageAngleRad: number;
  cageAngleDeg: number;
  // Full Calibre 2160 Going Train & Motion Works (all locked to cageAngleRad)
  fifthWheelRad: number;
  fourthTransferWheelRad: number;
  thirdWheelRad: number;
  centerWheelRad: number;
  mainspringBarrelRad: number;
  cannonPinionRad: number;
  minuteWheelRad: number;
  hourWheelRad: number;
  minuteHandRad: number;
  hourHandRad: number;
  // 22K Peripheral Rotor dynamic state
  peripheralRotorRad: number;
  peripheralRotorVelRadPerSec: number;
  // Human-readable time readout
  displayHours: number;
  displayMinutes: number;
  smallSeconds: number;
  escapementPhase: EscapementPhase;
  liftProgress: number;
}

export interface AssetStatus {
  mode: WatchAssetMode;
  glbLoaded: boolean;
  kinematicsLoaded: boolean;
  sourceLabel: string;
  meshCount: number;
  loadProgress?: number;
}
