import type { KinematicsConfig, KinematicsState } from '../types/horology';
import { DEFAULT_SHOWCASE_TIME_SEC, solveCalibre2160 } from './kinematics';

const turn = 2 * Math.PI;
const capacity = 80 * 3600;
const secondsPerDrumTurn = 8 * 3600;

// V4.2 CAD neutral position (10:09). Angles are relative to the STEP assembly.
const referenceSeconds = 36540;
const camRatio = 183 / 14 * 8 / 48 * 8 / 56;
const minutesPerStemTurn = 60 * 7 / 12;
const pitch = turn / 8;
// Smooth Breguet clutch ramp lift (mm) matched to V4.2 CAD tooth geometry.
// Zero collision across 0..45°; 0.135 mm peak sits inside the 0.139 mm spring envelope.
function clutchLift(relRad: number): number {
  const deg = ((((relRad % pitch) + pitch) % pitch) / pitch) * 45;
  if (deg <= 2.5 || deg >= 25.0) return 0;
  if (deg < 3.6) return 0.135 * (deg - 2.5) / 1.1;
  if (deg <= 15.2) return 0.135;
  return 0.135 * (25.0 - deg) / 9.8;
}
// Effective pendulum response with the train engaged. The V4.2 mass is centred
// on CAD -Y at rest. Damping and reflected inertia are visual estimates.
const angularResponse = 64;
const drag = 3.5;

export const parts: Record<string, string> = {
  mainspring_barrel: '发条盒 · 96 齿',
  center_wheel: '二轮 · 80 / 12 齿',
  third_wheel: '三轮 · 75 / 10 齿',
  fourth_transfer_wheel: '四轮 · 60 / 10 齿',
  fifth_wheel: '五轮 · 44 / 22 齿',
  tourbillon_cage: '陀飞轮框架 · 120 齿',
  fixed_fourth_wheel: '固定秒轮 · 60 齿',
  escape_wheel: '擒纵轮 · 15 / 6 齿',
  cannon_pinion: '分轮 · 12 齿',
  minute_wheel: '跨轮 · 36 / 10 齿',
  hour_wheel: '时轮 · 40 齿',
  ratchet_wheel: '棘轮与条轴 · 67 / 37 齿',
  crown_wheel: '小钢轮 · 30 齿',
  winding_wheel: '上链轮 · 64 / 10 齿',
  winding_idler: '上链中间轮 · 68 齿',
  reverser_wheel: '换向轮 · 35 齿',
  peripheral_rotor: '边缘自动陀 · 183 内齿',
  auto_pinion: '自动上链输入 · 14 齿',
  reduction_48: '减速轮 · 48 / 8 齿',
  cam_56: '偏心轮 · 56 齿',
  manual_bevel12: '上链离合轮 · 12 齿',
  manual_41: '上链传动轮 · 24 / 41 齿',
  setting_bevel12: '拨针离合轮 · 12 齿',
  setting_14: '拨针轮 · 24 / 14 齿',
  setting_53: '拨针过轮 · 53 齿',
  setting_52: '拨针过轮 · 52 齿',
  case_crown: '表冠与柄轴',
};

export function windingAngles(arbor: number, rotor: number, crown: number, minute = 0) {
  const winding = -arbor * 67 / 64;
  const roller = rotor * 13.8 / 0.38;
  const manual = arbor * 67 / 41;
  const input = rotor * 183 / 14;
  return {
    ratchet_wheel: arbor,
    crown_wheel: -arbor * 67 / 30,
    winding_wheel: winding,
    winding_idler: -winding * 10 / 68,
    reverser_wheel: -arbor * 37 / 35,
    peripheral_rotor: rotor,
    auto_pinion: input, reduction_48: -input * 8 / 48, cam_56: rotor * camRatio,
    manual_41: manual, manual_bevel12: 2 * manual,
    setting_52: -minute * 12 / 52, setting_53: minute * 12 / 53,
    setting_14: -minute * 12 / 14, setting_bevel12: -minute * 12 / 7,
    roller_0: roller, roller_1: roller, roller_2: roller,
    sliding_hub: crown, case_crown: crown, clutch_spring: crown,
  };
}

type Command = { turns: number; setting: boolean; done: number };
export class Transmission {
  private seconds = DEFAULT_SHOWCASE_TIME_SEC;
  private offset = 0;
  private wall = NaN;
  private rotor = 0;
  private velocity = 0;
  private gx = 0;
  private gy = -1;
  private caseTurn = 0;
  // Screen-relative direction, +Z points out of the display.
  readonly down: [number,number,number] = [0,-1,0];
  private arbor = 0;
  private crown = 0;
  private commands: Command[] = [];
  private reserve = capacity / 2;
  private setting = false;
  private pull = 0;
  private pawlEnd = 0;
  private pawlPending = 0;
  private holdingWind = false;
  private holdTurns = 0;
  private previousMinute = -turn / 60;
  fold = 0;
  cover = 0;
  compression = 0;

  spin(sign: 1 | -1) {
    this.velocity = sign * 48;
  }

  gravity(x: number, y: number, caseTurn: number) {
    this.gx = x;
    this.gy = y;
    this.caseTurn = caseTurn;
  }

  turnCrown(setting: boolean, direction: 1 | -1) {
    const turns = direction * (setting ? 5 / minutesPerStemTurn : 1);
    this.commands.push({ turns, setting, done: 0 });
  }

  setHoldWind(active: boolean, completeTurn?: boolean) {
    if (active) {
      if (!this.holdingWind) {
        this.holdingWind = true;
        this.holdTurns = 0;
      }
      return;
    }
    if (!this.holdingWind) return;
    this.holdingWind = false;
    const isTap = completeTurn ?? this.holdTurns < 0.07;
    if (isTap) {
      this.commands.push({ turns: Math.max(0.01, 1 - this.holdTurns), setting: false, done: 0 });
    } else {
      this.commands = this.commands.filter(c => c.setting);
    }
    this.holdTurns = 0;
  }

  private windForwardCrown(dCrown: number) {
    // Close any Breguet clutch backlash (< 45°) before engaging manual_bevel12.
    const manualBevel = this.arbor * 134 / 41;
    const rel = (((this.crown - manualBevel) % pitch) + pitch) % pitch;
    const gap = rel > 1e-6 ? pitch - rel : 0;
    const takeup = Math.min(dCrown, gap);
    this.crown += dCrown;
    const engaged = dCrown - takeup;
    if (engaged > 0) this.wind(engaged * 41 / 134);
  }

  private wind(rad: number) {
    this.arbor += rad;
    // Slipping bridle at full wind. Only the stored energy saturates.
    this.reserve = Math.min(capacity, this.reserve + rad / turn * secondsPerDrumTurn);
  }

  private inputs(dt: number, minute: number) {
    // Use real time for the rotor, independent of the dial playback multiplier.
    // Camera orbit is inverse case motion. Bearing drag acts on relative speed.
    const orbit = dt > 0 && dt < .5 ? this.caseTurn / dt : 0;
    this.caseTurn = 0;
    const pawlStep = turn / 48 * 64 / 67;
    for (let t = Math.min(dt, 30); t > 0;) {
      const h = Math.min(t, 1 / 240);
      t -= h;
      const torque = angularResponse * (this.gx*Math.cos(this.rotor) + this.gy*Math.sin(this.rotor));
      if (!orbit && Math.abs(this.velocity)<.004 && Math.abs(torque)<.12) {
        this.velocity = 0;
      } else {
        const before = this.rotor;
        this.velocity += h * (torque - drag * (this.velocity + orbit));
        this.rotor += h * (this.velocity + orbit);
        // Count the actual extrema crossed, even when a frame skips the tip.
        // Returning to the same end without finishing a stroke cannot wind.
        const half = Math.PI / camRatio;
        const edge = this.rotor > before ? Math.floor(this.rotor/half) : Math.ceil(this.rotor/half);
        const end = Math.abs(edge % 2);
        if (end !== this.pawlEnd && (before-edge*half)*(this.rotor-edge*half) <= 0) {
          this.pawlEnd = end;
          if (!this.holdingWind && (!this.commands.length || this.setting)) this.pawlPending += pawlStep;
        }
      }
      const manualActive = this.holdingWind || (this.commands.length > 0 && !this.commands[0].setting);
      if (this.pawlPending > 0 && !manualActive) {
        // Cap pawl drain to <= 6.0 teeth/s on the winding train so solid
        // spokeless gears never hit stroboscopic wagon-wheel reversal.
        const advance = Math.min(this.pawlPending, h * pawlStep * 4.5);
        this.pawlPending -= advance;
        this.wind(advance);
      }
      const cmd = this.holdingWind ? undefined : this.commands[0];
      if (this.holdingWind) this.setting = false;
      else if (cmd) this.setting = cmd.setting;
      const target = this.setting ? .8 : 0;
      const prevPull = this.pull;
      this.pull += Math.sign(target-this.pull) * Math.min(Math.abs(target-this.pull), h*4);
      // Index the unloaded clutch while traversing neutral so the dogs seat in a gap.
      if (
        (this.pull > .139 && this.pull < .7) ||
        (prevPull <= .139 && this.pull >= .7) ||
        (prevPull >= .7 && this.pull <= .139)
      ) {
        const match = this.setting ? -minute * 12 / 7 : this.arbor * 134 / 41;
        this.crown = match + Math.round((this.crown - match) / pitch) * pitch;
      }
      if (this.pull !== target) continue;
      if (this.holdingWind) {
        const turns = h / 3.2;
        this.holdTurns += turns;
        this.windForwardCrown(turns * turn);
        continue;
      }
      if (!cmd) continue;
      const duration = this.setting ? 0.65 : cmd.turns > 0 ? 3.2 * Math.abs(cmd.turns) : 2.4 * Math.abs(cmd.turns);
      const progress = Math.min(1 - cmd.done, h / duration);
      const turns = progress * cmd.turns;
      cmd.done += progress;
      const dCrown = turns * turn;
      if (this.setting) {
        this.crown += dCrown;
        this.offset += turns * minutesPerStemTurn * 60;
      } else if (dCrown > 0) {
        this.windForwardCrown(dCrown);
      } else {
        this.crown += dCrown;
      }
      if (cmd.done >= 1) this.commands.shift();
    }
  }

  step(dt: number, rate: number, setting: boolean, config: KinematicsConfig, clock?: Date): KinematicsState {
    const start = windingAngles(this.arbor, this.rotor, this.crown, this.previousMinute);
    const oldOffset = this.offset;
    if (!this.commands.length && !this.holdingWind) this.setting = setting;
    this.inputs(dt, this.previousMinute);
    let elapsed = dt * rate;
    if (clock) {
      const wall = clock.getTime() / 1000;
      if (Number.isNaN(this.wall) || wall < this.wall) {
        this.seconds = clock.getHours() * 3600 + clock.getMinutes() * 60 +
          clock.getSeconds() + clock.getMilliseconds() / 1000;
        this.offset = 0;
        elapsed = 0;
      } else elapsed = wall - this.wall;
      this.wall = wall;
    } else this.wall = NaN;
    const run = Math.min(this.reserve, elapsed);
    this.reserve -= run;
    this.seconds += run;
    if (this.setting && !clock) this.offset -= run;
    // In V4.2 CAD rest pose (cage = 0), the blackened small-seconds screw sits at -30° (55.0s).
    // Advancing the physical escapement/cage solve by +5.0s (+25 beats = +30° CW) aligns the
    // blackened screw with 12 o'clock at 0.0s while preserving exact escapement & gear meshing.
    const screwLeadSec = config.nodes.cam_56 ? 5 : 0;
    const state = solveCalibre2160(
      this.seconds + screwLeadSec, config, this.rotor, this.velocity, this.offset - screwLeadSec,
    );
    const cage = state.cageAngleRad + referenceSeconds * turn / 60;
    if (screwLeadSec) {
      state.cageAngleDeg += screwLeadSec * 6;
      state.cageAngleRad += screwLeadSec * turn / 60;
      const normDeg = (((-state.cageAngleDeg) % 360) + 360) % 360;
      state.smallSeconds = normDeg / 6;
    }
    const minute = this.setting && !clock
      ? this.previousMinute - (this.offset - oldOffset + run) * turn / 3600
      : state.cageAngleRad / 60 + referenceSeconds * turn / 3600 - this.offset * turn / 3600;
    this.previousMinute = minute;
    const angles = windingAngles(this.arbor, this.rotor, this.crown, minute);
    const rpm: Record<string, number> = {};
    // Average running speeds include lock time. Report in playback time.
    for (const [id, ratio] of Object.entries(config.gear_ratios)) {
      rpm[id] = dt ? ratio * config.physics.cage_direction * run / dt : 0;
    }
    if (!clock && dt) {
      for (const id of ['cannon_pinion', 'minute_wheel', 'hour_wheel']) {
        rpm[id] -= config.gear_ratios[id] * (this.offset - oldOffset) / dt;
      }
    }
    for (const id of Object.keys(angles) as (keyof typeof angles)[]) {
      rpm[id] = dt ? (angles[id] - start[id]) * 60 / (turn * dt) : 0;
    }
    const all: Record<string,number> = {
      ...angles, tourbillon_cage: cage, escape_wheel: 10*cage,
      pallet_fork: state.palletAngleRad - 5.25*turn/360,
      balance_wheel: state.balanceAngleRad + 25*turn/360,
      fifth_wheel: -120/44*cage, fourth_transfer_wheel: cage, third_wheel: -cage/7.5,
      center_wheel: cage/60, mainspring_barrel: -cage/480, barrel_spring: -cage/480,
      cannon_pinion: minute, minute_wheel: -minute/3, hour_wheel: minute/12,
      strap_fold: -this.fold * Math.PI, strap_cover: -this.cover * Math.PI/2,
    };
    const lift = clutchLift(this.crown - angles.manual_bevel12);
    const release = this.pull < .139 ? Math.max(0, lift - this.pull) : 0;
    const shifts: Record<string,number> = {
      case_crown: this.pull, clutch_spring: this.pull, sliding_hub: this.pull + release,
      double_pawl: .162 * (1 - Math.cos(angles.cam_56)),
      strap_12_left: this.compression*1.25, strap_12_right: -this.compression*1.25,
      strap_6_left: this.compression*1.25, strap_6_right: -this.compression*1.25,
    };
    state.drive = { angles: all, rpm, reserve: this.reserve, pull:this.pull, shifts, release,
      compression:this.compression, twist:(this.reserve-capacity/2)/secondsPerDrumTurn*turn };
    return state;
  }
}
