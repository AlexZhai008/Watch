// Run from web with node scripts/check-transmission.mjs.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { buildSync } from 'esbuild';

const json = path => JSON.parse(readFileSync('public/assets/phase3/' + path, 'utf8'));
const model = json('v42/6000t.gltf');
const source = buildSync({
  stdin: { contents: "export * from './src/engine/transmission'; export * from './src/engine/kinematics';",
    resolveDir: process.cwd() },
  write: false, bundle: true, format: 'esm',
}).outputFiles[0].contents;
const { Transmission, normalizeKinematicsJson, getNodeRotationRad, parts } =
  await import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'));
const config = normalizeKinematicsJson(json('6000t-v42.json'), 'phase3');
const nodes = new Map(model.nodes.map(n => [n.name, n]));
const near = (x, y) => assert.ok(Math.abs(x - y) < 1e-7, x + ' vs ' + y);
const turn = 2 * Math.PI;
const angle = (s, name) => getNodeRotationRad(name, s, config) ?? 0;

for (const key of [...Object.keys(parts), 'sliding_hub', 'clutch_spring', 'double_pawl', 'roller_0', 'roller_1', 'roller_2']) {
  const n = nodes.get(key);
  assert.ok(n.children.length, key);
  assert.deepEqual(n.translation, config.nodes[key].pivot_mm, key);
}
const isDraco = model.extensionsUsed?.includes('KHR_draco_mesh_compression');
if (isDraco) {
  const spans = model.meshes.flatMap(m => m.primitives.map(p => {
    const ext = p.extensions?.KHR_draco_mesh_compression;
    assert.ok(ext, 'missing KHR_draco_mesh_compression extension');
    const v = model.bufferViews[ext.bufferView];
    return [v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength];
  })).sort((a, b) => a[0] - b[0]);
  let end = 0;
  for (const [a, b] of spans) { assert.ok(a >= end && a - end < 4, `gap ${a} vs ${end}`); end = b; }
  assert.equal(end, model.buffers[0].byteLength);
} else {
  const spans = model.meshes.flatMap(m => m.primitives.map(p => {
    const a = model.accessors[p.indices], v = model.bufferViews[a.bufferView];
    assert.equal(a.componentType, 5125);
    const first = (v.byteOffset ?? 0) + (a.byteOffset ?? 0);
    return [first, first + a.count * 4];
  })).sort((a,b) => a[0] - b[0]);
  let end = 0;
  for (const [a, b] of spans) { assert.equal(a, end); end = b; }
  assert.equal(end, model.buffers.find(b => b.uri.startsWith('triangles.bin')).byteLength);
}

function check(s) {
  const a = name => angle(s, name);
  const mesh = (one, z1, two, z2) => near(a(one) * z1, -a(two) * z2);
  // All 21 gear pairs in V4.2
  mesh('mainspring_barrel', 96, 'center_wheel', 12);
  mesh('center_wheel', 80, 'third_wheel', 10);
  mesh('third_wheel', 75, 'fourth_transfer_wheel', 10);
  mesh('fourth_transfer_wheel', 60, 'fifth_wheel', 22);
  mesh('fifth_wheel', 44, 'tourbillon_cage', 120);
  mesh('cannon_pinion', 12, 'minute_wheel', 36);
  mesh('minute_wheel', 10, 'hour_wheel', 40);
  mesh('ratchet_wheel', 67, 'crown_wheel', 30);
  mesh('ratchet_wheel', 67, 'winding_wheel', 64);
  mesh('winding_wheel', 10, 'winding_idler', 68);
  mesh('ratchet_wheel', 37, 'reverser_wheel', 35);
  mesh('auto_pinion', 8, 'reduction_48', 48);
  mesh('reduction_48', 8, 'cam_56', 56);
  mesh('manual_bevel12', 12, 'manual_41', -24);
  mesh('manual_41', 41, 'crown_wheel', 30);
  mesh('setting_bevel12', 12, 'setting_14', -24);
  mesh('setting_14', 14, 'setting_53', 53);
  mesh('setting_53', 53, 'setting_52', 52);
  mesh('setting_52', 52, 'cannon_pinion', 12);
  near(a('fixed_fourth_wheel'), 0);
  near((a('tourbillon_cage') - a('fixed_fourth_wheel')) * 60, a('escape_wheel') * 6);
  near(a('case_crown'), a('sliding_hub'));
  near(a('auto_pinion') * 14, a('peripheral_rotor') * 183);
  return s;
}
for (const rate of [0.02, 0.1, 1, 10, 60, 600]) {
  const d = new Transmission();
  const start = d.step(0, rate, false, config);
  for (let i = 0; i < 600; i++) {
    const s = check(d.step(0.1, rate, false, config));
    near(angle(s, 'ratchet_wheel'), 0);
    if (i === 599) {
      near(s.cageAngleRad - start.cageAngleRad, -turn * rate);
      near(s.minuteHandRad - start.minuteHandRad, -turn * rate / 60);
      near(s.beatCount - start.beatCount, 300 * rate);
      near(s.drive.reserve, start.drive.reserve - 60 * rate);
    }
  }
}
for (const sign of [1,-1]) {
  const d = new Transmission();
  const start = d.step(0,0,false,config);
  d.spin(sign);
  let reserve = start.drive.reserve;
  for (let i=0; i<500; i++) {
    const s = check(d.step(1/120,0,false,config));
    assert.ok(s.drive.reserve >= reserve);
    reserve = s.drive.reserve;
    near(angle(s,'case_crown'),0);
    near(s.mainspringBarrelRad,start.mainspringBarrelRad);
  }
  assert.ok(reserve > start.drive.reserve);
}
const d = new Transmission();
const step = (dt, rate=0, setting=false) => check(d.step(dt,rate,setting,config));
const start = step(0);
d.turnCrown(false,-1);
near(step(3).drive.reserve, start.drive.reserve);
d.turnCrown(false,1);
const wound = step(4);
assert.ok(wound.drive.reserve > start.drive.reserve);
near(wound.mainspringBarrelRad, start.mainspringBarrelRad);
d.turnCrown(true,1);
const forward = step(1.5,0,true);
near(forward.minuteHandRad - start.minuteHandRad, -turn / 12);
near(forward.hourHandRad - start.hourHandRad, -turn / 144);
near(forward.centerWheelRad, start.centerWheelRad);
near(forward.drive.reserve, wound.drive.reserve);
d.turnCrown(true,-1);
near(step(1.5,0,true).minuteHandRad,start.minuteHandRad);
for (let i=0;i<40;i++) { d.turnCrown(false,1); step(3.5); }
near(step(0).drive.reserve,80*3600);
const stopped = step(481,600);
near(stopped.drive.reserve,0);
near(step(5,600).cageAngleRad,stopped.cageAngleRad);
d.turnCrown(false,1);
assert.ok(step(4,1).cageAngleRad < stopped.cageAngleRad);
// Auto-winding followed by manual winding must close Breguet backlash and seat the clutch cleanly.
const d2 = new Transmission();
d2.step(0, 0, false, config);
d2.spin(1);
for (let i = 0; i < 400; i++) check(d2.step(1/120, 0, false, config));
const afterAuto = check(d2.step(4, 0, false, config));
d2.turnCrown(false, 1);
const afterManual = check(d2.step(4, 0, false, config));
assert.ok(afterManual.drive.reserve > afterAuto.drive.reserve);
near(afterManual.drive.release, 0);
// Reverse freewheeling must smoothly ratchet the Breguet clutch without winding.
let maxRelease = 0;
d2.turnCrown(false, -1);
for (let i = 0; i < 180; i++) {
  const s = check(d2.step(1/60, 0, false, config));
  maxRelease = Math.max(maxRelease, s.drive.release);
  near(s.drive.reserve, afterManual.drive.reserve);
}
assert.ok(maxRelease > 0.12 && maxRelease <= 0.139, 'smooth clutch lift: ' + maxRelease);
near(check(d2.step(0.1, 0, false, config)).drive.release, 0);
// Press-and-hold continuous winding: holds continuously > 1 turn and stops immediately on release.
const d3 = new Transmission();
const h0 = check(d3.step(0, 0, false, config));
d3.setHoldWind(true);
const hHold = check(d3.step(6.4, 0, false, config));
near(angle(hHold, 'case_crown') - angle(h0, 'case_crown'), 2 * turn);
near(hHold.drive.release, 0);
d3.setHoldWind(false);
const hStop = check(d3.step(2, 0, false, config));
near(angle(hStop, 'case_crown'), angle(hHold, 'case_crown'));
// Quick tap still completes exactly 1 full crown turn.
d3.setHoldWind(true);
check(d3.step(0.08, 0, false, config));
d3.setHoldWind(false);
const hTap = check(d3.step(4, 0, false, config));
near(angle(hTap, 'case_crown') - angle(hStop, 'case_crown'), turn);
// Blackened small-seconds screw (CAD rest -30° CW from 12 o'clock) must match HUD smallSeconds at every second.
const dSync = new Transmission();
for (const sec of [0, 3.8, 15, 30, 45, 55]) {
  const dt = new Date(2026, 0, 1, 10, 9, Math.floor(sec), Math.round((sec % 1) * 1000));
  const s = check(dSync.step(0, 1, false, config, dt));
  const screwCwDeg = (((-30 - s.drive.angles.tourbillon_cage * 180 / Math.PI) % 360) + 360) % 360;
  const hudDeg = (((-s.cageAngleDeg) % 360) + 360) % 360;
  const diff = Math.abs(((screwCwDeg - hudDeg + 540) % 360) - 180);
  assert.ok(diff < 1e-6, `screw ${screwCwDeg}° vs HUD ${hudDeg}° at sec=${sec}`);
}
console.log('PASS · V4.2 index coverage, pivots, all 21 mesh ratios, 6 rates, smooth auto/manual/hold clutch, setting, run-down, restart and small-seconds screw sync');
