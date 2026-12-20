import { useEffect, useState } from 'react';
import type { Transmission } from '../engine/transmission';

type TiltStatus = 'idle' | 'gesture' | 'requesting' | 'waiting' | 'active' | 'denied' | 'unavailable';
type Sensor = typeof DeviceOrientationEvent & {
  requestPermission?: () => Promise<string>;
};

// Keep the user gesture on the cover, even if the 3D scene takes time to load.
let permission: Promise<boolean> | undefined;
let optedOut = false;
const touch = navigator.maxTouchPoints > 0;
const sensor = window.isSecureContext ? window.DeviceOrientationEvent as Sensor | undefined : undefined;

export function prepareRotorTilt() {
  if (!touch || optedOut || permission || !sensor?.requestPermission) return;
  try {
    permission = sensor.requestPermission().then(result => result === 'granted', () => false);
  } catch {
    permission = Promise.resolve(false);
  }
}

function initialStatus(): TiltStatus {
  if (!touch || optedOut) return 'idle';
  if (!sensor) return 'unavailable';
  if (!sensor.requestPermission) return 'waiting';
  return permission ? 'requesting' : 'gesture';
}

export function useRotorTilt(drive: Transmission) {
  const [status, setStatus] = useState(initialStatus);
  const listening = status === 'waiting' || status === 'active';
  const toggle = () => {
    optedOut = listening || status === 'requesting';
    if (status === 'denied') permission = undefined;
    prepareRotorTilt();
    setStatus(initialStatus());
  };

  useEffect(() => {
    if (status === 'gesture') {
      // Direct #3d visits skip the cover. Use the first tap on the watch.
      const start = (event: MouseEvent) => {
        if (!(event.target instanceof HTMLCanvasElement)) return;
        prepareRotorTilt();
        setStatus(initialStatus());
      };
      window.addEventListener('click', start, true);
      return () => window.removeEventListener('click', start, true);
    }
    if (status !== 'requesting') return;
    let cancelled = false;
    permission?.then(allowed => {
      if (!cancelled) setStatus(allowed ? 'waiting' : 'denied');
    });
    return () => { cancelled = true; };
  }, [status]);
  useEffect(() => {
    if (!listening) return;
    const timeout = window.setTimeout(() => setStatus('unavailable'), 4000);
    let first = true;
    const update = ({ beta, gamma }: DeviceOrientationEvent) => {
      if (beta == null || gamma == null || !Number.isFinite(beta) || !Number.isFinite(gamma)) return;
      const rad = Math.PI / 180;
      const b = beta * rad, g = gamma * rad;
      const a = (screen.orientation?.angle ?? window.orientation ?? 0) * rad;
      const x = Math.sin(g)*Math.cos(b), y = -Math.sin(b);
      const {down} = drive;
      const blend = first ? 1 : .25;
      down[0] += blend * (x*Math.cos(a) - y*Math.sin(a) - down[0]);
      down[1] += blend * (x*Math.sin(a) + y*Math.cos(a) - down[1]);
      down[2] += blend * (-Math.cos(g)*Math.cos(b) - down[2]);
      if (first) {
        window.clearTimeout(timeout);
        first = false;
        setStatus('active');
      }
    };
    window.addEventListener('deviceorientation', update);
    return () => {
      window.clearTimeout(timeout);
      window.removeEventListener('deviceorientation', update);
      drive.down[0] = drive.down[2] = 0;
      drive.down[1] = -1;
    };
  }, [drive, listening]);

  const label = {idle:'启用倾斜',gesture:'轻触启用倾斜',requesting:'等待授权',waiting:'等待感应',active:'倾斜已开启',
    denied:'未授权 · 可拖动', unavailable:'无感应 · 可拖动'}[status];
  return {touch, toggle, label, listening};
}
