import { useEffect, useRef } from 'react';
import { parts, type Transmission } from '../engine/transmission';
import type { KinematicsState } from '../types/horology';
import './drive.css';
import { useRotorTilt } from './useRotorTilt';

interface Props {
  selected: string;
  select: (id: string) => void;
  drive: Transmission;
  state: KinematicsState;
  setting: boolean;
  setSetting: (value: boolean) => void;
  showTrain: (rotor: boolean) => void;
  showClasp: () => void;
  speed: number;
}

export function DrivePanel({ selected, select, drive, state, setting, setSetting, showTrain, showClasp, speed }: Props) {
  const tilt = useRotorTilt(drive);
  const pointerWindRef = useRef(false);
  const pressStartRef = useRef(0);
  useEffect(() => {
    const stop = () => {
      if (!pressStartRef.current) {
        drive.setHoldWind(false, false);
        return;
      }
      const heldMs = performance.now() - pressStartRef.current;
      pressStartRef.current = 0;
      drive.setHoldWind(false, heldMs < 220);
    };
    const cancel = () => {
      pressStartRef.current = 0;
      drive.setHoldWind(false, false);
    };
    const checkButtons = (e: PointerEvent) => {
      if (e.pointerType === 'mouse' && (e.buttons & 1) === 0) stop();
    };
    if (setting) cancel();
    window.addEventListener('pointerup', stop, true);
    window.addEventListener('pointercancel', cancel, true);
    window.addEventListener('mouseup', stop, true);
    window.addEventListener('touchend', stop, true);
    window.addEventListener('touchcancel', cancel, true);
    window.addEventListener('pointermove', checkButtons, true);
    window.addEventListener('blur', cancel);
    return () => {
      window.removeEventListener('pointerup', stop, true);
      window.removeEventListener('pointercancel', cancel, true);
      window.removeEventListener('mouseup', stop, true);
      window.removeEventListener('touchend', stop, true);
      window.removeEventListener('touchcancel', cancel, true);
      window.removeEventListener('pointermove', checkButtons, true);
      window.removeEventListener('blur', cancel);
      cancel();
    };
  }, [drive, setting]);
  const gravity = <span className="rotor-gravity" title="拖动腕表，自动陀会随重力和惯性摆动">
    重力模式
    {tilt.touch && <button type="button" onClick={tilt.toggle} aria-pressed={tilt.listening}>{tilt.label}</button>}
  </span>;
  if (!selected) return (
    <div className="drive-toggle glass-panel">
      <button type="button" onClick={() => select('mainspring_barrel')}>轮系与表冠</button>
      {gravity}
    </div>
  );
  const rpm = state.drive?.rpm[selected] ?? 0;
  const reference = selected === 'escape_wheel' ? '相对框架' : selected === 'case_crown' || selected.includes('bevel') ? '从表冠看' : '从表盘看';
  const direction = Math.abs(rpm) < 0.00005 ? '静止' : rpm > 0 ? '逆时针' : '顺时针';
  const remaining = (state.drive?.reserve ?? 0) / 3600;
  const clutch = state.drive;
  const clutchStatus = !clutch ? '' : clutch.release > 1e-6 ? '上链离合暂时退让'
    : clutch.pull <= 1e-6 ? '上链端接合'
    : clutch.pull >= .8 - 1e-6 ? '拨针端接合'
    : '离合切换中';
  return (
    <section className="drive-panel glass-panel" aria-label="传动观察">
      <div>
        <select aria-label="选择轮件" value={selected} onChange={e => select(e.target.value)}>
          {Object.entries(parts).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
        </select>
        <button type="button" aria-label="关闭传动观察" onClick={() => select('')}>×</button>
      </div>
      <output>{reference} · {direction} · {Math.abs(rpm).toFixed(4)} rpm</output>
      {gravity}
      <small>播放平均转速 · {speed}× 走时{speed >= 10 && '，高速可能出现频闪'}</small>
      <div>
        <button onClick={() => showTrain(false)}>查看轮系</button>
        <button onClick={() => showTrain(true)}>带自动陀</button>
      </div>
      <div>
        <button aria-pressed={!setting} onClick={() => setSetting(false)}>按入上链</button>
        <button aria-pressed={setting} onClick={() => setSetting(true)}>拉出拨针</button>
      </div>
      {clutchStatus && <small>{clutchStatus}</small>}
      <div>
        <button
          title={setting ? undefined : '单击上链一圈，按住可持续上链'}
          onPointerDown={e => {
            if (setting || e.button !== 0) return;
            pointerWindRef.current = true;
            pressStartRef.current = performance.now();
            drive.setHoldWind(true);
          }}
          onContextMenu={e => {
            if (!setting) {
              e.preventDefault();
              pressStartRef.current = 0;
              drive.setHoldWind(false, false);
            }
          }}
          onClick={() => {
            if (setting) {
              drive.turnCrown(true, 1);
            } else if (pointerWindRef.current) {
              pointerWindRef.current = false;
            } else {
              drive.turnCrown(false, 1);
            }
          }}
        >
          {setting ? '拨快 5 分' : '上链一圈'}
        </button>
        <button onClick={() => drive.turnCrown(setting, -1)}>{setting ? '回拨 5 分' : '反转空行'}</button>
      </div>
      <div>
        <button onClick={() => drive.spin(1)}>正拨自动陀</button>
        <button onClick={() => drive.spin(-1)}>反拨自动陀</button>
      </div>
      <label>模拟动储 · {remaining.toFixed(2)} / 80 h {remaining === 0 && '已停走'}</label>
      <progress value={remaining} max="80" aria-label="模拟动储" />
      <small>按 V4.2 齿数联动。棘爪与弹簧采用运动近似，动储为估算值。</small>
      <button onClick={showClasp}>查看折叠扣</button>
      <label>主铰链 {Math.round(drive.fold*180)}°<input type="range" min="0" max="180" value={Math.round(drive.fold*180)}
        onChange={e => {drive.fold=e.currentTarget.valueAsNumber/180;}} /></label>
      <label>扣盖 {Math.round(drive.cover*90)}°<input type="range" min="0" max="90" value={Math.round(drive.cover*90)}
        onChange={e => {drive.cover=e.currentTarget.valueAsNumber/90;}} /></label>
      <label>生耳 {(drive.compression*1.25).toFixed(2)} mm<input type="range" min="0" max="100" value={Math.round(drive.compression*100)}
        onChange={e => {drive.compression=e.currentTarget.valueAsNumber/100;}} /></label>
    </section>
  );
}
