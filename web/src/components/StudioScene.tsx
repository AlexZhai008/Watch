import { useEffect, useLayoutEffect, useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { ContactShadows, Environment } from '@react-three/drei';
import * as THREE from 'three';
import type {
  AssetStatus,
  CameraPresetId,
  KinematicsConfig,
  KinematicsState,
  LayerVisibility,
  PlaybackSpeed,
  StudioTheme,
  WatchAssetMode,
} from '../types/horology';
import type { Transmission } from '../engine/transmission';
import { TourbillonAssembly } from './TourbillonAssembly';
import { WatchOptics } from './WatchOptics';

interface CameraPresetPose {
  roll?: number;
  position: [number, number, number];
  target: [number, number, number];
}

function isFullWatchMode(mode: WatchAssetMode): boolean {
  return mode === 'loading' || mode === 'phase2' || mode === 'phase3';
}

function getCameraPresets(mode: WatchAssetMode, tourbillonCadY: number): Record<CameraPresetId, CameraPresetPose> {
  // CAD Y (-7.800 mm for 6 o'clock) maps to Three.js Z = -Y_cad (+7.800 mm)
  const tz = -tourbillonCadY;

  if (isFullWatchMode(mode)) {
    return {
      overall: { position: [28, 650, 48], target: [0, -5, 7] },
      clasp: { position: [40, 67, -99], target: [0, -6, -116] },
      dial: {
        position: [0, 118, 26],
        target: [0, 2, 3.1],
      },
      caseback: {
        // Match the diagonal axis and foreshortening of the rear reference.
        position: [-45.0, -104, 45.2],
        target: [-2.4, 0, -2.1],
        roll: Math.PI,
      },
      profile: {
        position: [85, 55, 2],
        target: [2, 2, 0],
      },
      movement: {
        position: [-15, -71, -24],
        target: [0, 1, 1.7],
      },
      macro: {
        position: [5.1, 31.8, tz + 18.8],
        target: [0.8, 3.6, tz + 0.45],
      },
      escapement: {
        position: [9.4, 3.4, tz + 5.2],
        target: [1.5, 1.6, tz - 0.5],
      },
      reset: {
        position: [0, 118, 26],
        target: [0, 2, 3.1],
      },
    };
  }

  // Phase 1 Core 5-Piece Tourbillon MVP framing
  return {
    overall: { position: [10, 14, 13], target: [0, 2, 0] },
    clasp: { position: [10, 14, 13], target: [0, 2, 0] },
    dial: {
      position: [10.5, 13.5, 12.8],
      target: [0, 2.0, 0],
    },
    caseback: {
      position: [8.2, -13.2, 9.6],
      target: [0, 1.4, 0],
    },
    profile: { position: [17, 9, 1], target: [0, 2, 0] },
    movement: { position: [8, -13, 10], target: [0, 1, 0] },
    macro: {
      position: [5.6, 7.6, 7.2],
      target: [0.9, 2.0, -0.3],
    },
    escapement: {
      position: [9.2, 2.8, 5.2],
      target: [1.5, 1.5, -0.5],
    },
    reset: {
      position: [10.5, 13.5, 12.8],
      target: [0, 2.0, 0],
    },
  };
}

interface StudioSceneProps {
  onViewChange: (view: CameraPresetId | null) => void;
  onInspect: (id: string) => void;
  config: KinematicsConfig;
  assetMode: WatchAssetMode;
  theme: StudioTheme;
  isPlaying: boolean;
  speed: PlaybackSpeed;
  syncRealTime: boolean;
  transmission: Transmission;
  setting: boolean;
  explodeAmount: number;
  strap: boolean;
  layerVisibility: LayerVisibility;
  transparentWatch: boolean;
  xrayMode: boolean;
  activePreset: { id: CameraPresetId; nonce: number } | null;
  kinematicsRef: React.MutableRefObject<KinematicsState>;
  onAssetStatusChange: (status: AssetStatus) => void;
  kinematicsLoadedFromAsset: boolean;
}

/**
 * Drives the deterministic Calibre 2160 physics clock + 22K peripheral rotor damped
 * pendulum/spin dynamics inside R3F's render loop without React re-renders.
 */
function KinematicsClockDriver({
  config,
  isPlaying,
  speed,
  syncRealTime,
  transmission,
  setting,
  kinematicsRef,
}: {
  config: KinematicsConfig;
  isPlaying: boolean;
  speed: PlaybackSpeed;
  syncRealTime: boolean;
  transmission: Transmission;
  setting: boolean;
  kinematicsRef: React.MutableRefObject<KinematicsState>;
}) {
  const gravity = useMemo(() => new THREE.Vector3(), []);
  const previous = useRef<THREE.Quaternion | null>(null);
  const rotation = useMemo(() => new THREE.Quaternion(), []);
  useFrame(({camera}, delta) => {
    // Camera-local down → scene → watch XY. The glTF root rotates CAD by -90° on X.
    const q = camera.quaternion;
    gravity.fromArray(transmission.down).applyQuaternion(q);
    if (!previous.current) previous.current = q.clone();
    rotation.copy(previous.current).invert().premultiply(q);
    const twist = 2 * Math.atan2(rotation.y * (rotation.w < 0 ? -1 : 1), Math.abs(rotation.w));
    previous.current.copy(q);
    transmission.gravity(gravity.x, -gravity.z, twist);
    kinematicsRef.current = transmission.step(
      Math.min(delta, 0.05), isPlaying ? speed : 0, setting, config, syncRealTime ? new Date() : undefined,
    );
  }, -1);

  return null;
}

/**
 * Smoothly transitions the camera to requested horological viewpoints
 * and yields immediately when the user orbits/zooms manually.
 */
function CameraRig({
  onViewChange,
  activePreset,
  assetMode,
  tourbillonCadY,
}: {
  activePreset: { id: CameraPresetId; nonce: number } | null;
  assetMode: WatchAssetMode;
  tourbillonCadY: number;
  onViewChange: StudioSceneProps['onViewChange'];
}) {
  const { camera, gl, size } = useThree();
  const presets = useMemo(() => getCameraPresets(assetMode, tourbillonCadY), [assetMode, tourbillonCadY]);
  const center = useRef(new THREE.Vector3(...presets.dial.target));
  const goal = useRef({ center: new THREE.Vector3(), q: new THREE.Quaternion(), radius: 0 });
  const moving = useRef(false);
  const initialized = useRef(false);
  const manual = useRef(false);

  useLayoutEffect(() => {
    const id = activePreset?.id ?? 'dial';
    manual.current = false;
    onViewChange(id === 'reset' ? 'dial' : id);
    const pose = presets[id];
    const g = goal.current;
    g.center.set(...pose.target);
    const eye = new THREE.Vector3(...pose.position);
    // Keep the crown in view on tall screens, with space for the lower HUD.
    if (isFullWatchMode(assetMode) && size.width > 0 && size.height > 0) {
      const aspect = size.width / size.height;
      if (id === 'overall' && aspect < .8) {
        eye.set(2, 940, 75);
        g.center.z += 27;
      } else if (['dial', 'reset', 'caseback', 'profile', 'clasp', 'movement'].includes(id)) {
        eye.sub(g.center).multiplyScalar(Math.max(1, .80 / aspect)).add(g.center);
      }
    }
    g.radius = eye.distanceTo(g.center);
    g.q.setFromRotationMatrix(new THREE.Matrix4().lookAt(eye, g.center, new THREE.Vector3(0,1,0)));
    if (pose.roll) g.q.multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,0,1), pose.roll));
    if (!initialized.current) {
      center.current.copy(g.center);
      camera.position.copy(eye);
      camera.quaternion.copy(g.q);
      initialized.current = true;
    } else moving.current = true;
  }, [camera, presets, activePreset, assetMode, size.width, size.height, onViewChange]);

  // Interpolate the orbit, not the chord through the middle of the movement.
  useFrame((_, delta) => {
    if (!moving.current) return;
    const g = goal.current, pivot = center.current;
    const radius = camera.position.distanceTo(pivot);
    const done = camera.quaternion.angleTo(g.q) < .0005 &&
      pivot.distanceTo(g.center) < .005 && Math.abs(radius - g.radius) < .01;
    const t = done ? 1 : 1 - Math.exp(-10 * delta);
    pivot.lerp(g.center, t);
    camera.quaternion.slerp(g.q, t);
    camera.position.set(0, 0, THREE.MathUtils.lerp(radius, g.radius, t))
      .applyQuaternion(camera.quaternion).add(pivot);
    moving.current = !done;
  }, -2);

  useEffect(() => {
    const el = gl.domElement, pivot = center.current;
    const oldTouch = el.style.touchAction;
    el.style.touchAction = 'none';
    const fingers = new Map<number, THREE.Vector2>();
    const axis = new THREE.Vector3(), turn = new THREE.Quaternion();
    const max = isFullWatchMode(assetMode) ? 1000 : 48;
    let mode = 'orbit';
    function apply(dx: number, dy: number, action: string, scale = 1) {
      if (!dx && !dy && scale === 1) return;
      if (!manual.current) {
        manual.current = true;
        onViewChange(null);
      }
      moving.current = false;
      const radius = camera.position.distanceTo(pivot);
      const height = Math.max(1, el.clientHeight);
      if (action === 'pan') {
        const unit = 2 * radius * Math.tan((camera as THREE.PerspectiveCamera).fov * Math.PI / 360) / height;
        pivot.add(axis.set(-dx, dy, 0).multiplyScalar(unit).applyQuaternion(camera.quaternion));
      } else if (action === 'zoom') {
        scale *= Math.exp(-dy * .008);
      } else if (dx || dy) {
        // Screen-local axes stay continuous even with the watch upside down.
        axis.set(-dy, -dx, 0).normalize();
        turn.setFromAxisAngle(axis, Math.hypot(dx, dy) * Math.PI / (height * .60));
        camera.quaternion.multiply(turn).normalize();
      }
      camera.position.set(0, 0, THREE.MathUtils.clamp(radius * scale, 5.2, max))
        .applyQuaternion(camera.quaternion).add(pivot);
    }
    function down(e: PointerEvent) {
      if (e.pointerType !== 'touch' && e.button !== 1 && e.button !== 2) return;
      e.preventDefault();
      moving.current = false;
      el.setPointerCapture(e.pointerId);
      fingers.set(e.pointerId, new THREE.Vector2(e.clientX, e.clientY));
      mode = e.button === 2 || e.shiftKey ? 'pan' : e.ctrlKey ? 'zoom' : 'orbit';
    }
    function move(e: PointerEvent) {
      const p = fingers.get(e.pointerId);
      if (!p) return;
      const dx = e.clientX - p.x, dy = e.clientY - p.y;
      if (fingers.size === 2) {
        const other = [...fingers.values()].find(v => v !== p)!;
        const prev = p.distanceTo(other);
        p.set(e.clientX, e.clientY);
        apply(dx/2, dy/2, 'pan', Math.max(1, prev) / Math.max(1, p.distanceTo(other)));
      } else {
        p.set(e.clientX, e.clientY);
        apply(dx, dy, mode);
      }
    }
    function end(e: PointerEvent) { fingers.delete(e.pointerId); }
    function clear() { fingers.clear(); }
    function stop(e: Event) { e.preventDefault(); }
    function wheel(e: WheelEvent) {
      e.preventDefault();
      apply(0, 0, 'zoom', Math.exp(e.deltaY * (e.deltaMode === 1 ? .04 : .0013)));
    }
    el.addEventListener('pointerdown', down);
    el.addEventListener('pointermove', move);
    el.addEventListener('lostpointercapture', end);
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
    el.addEventListener('contextmenu', stop);
    el.addEventListener('wheel', wheel, { passive: false });
    window.addEventListener('blur', clear);
    return () => {
      el.style.touchAction = oldTouch;
      el.removeEventListener('pointerdown', down);
      el.removeEventListener('pointermove', move);
      el.removeEventListener('lostpointercapture', end);
      el.removeEventListener('pointerup', end);
      el.removeEventListener('pointercancel', end);
      el.removeEventListener('contextmenu', stop);
      el.removeEventListener('wheel', wheel);
      window.removeEventListener('blur', clear);
    };
  }, [camera, gl, assetMode, onViewChange]);
  return null;
}

/**
 * Phase 1 only: Ø12.00 mm Vacheron Constantin dial aperture reference ring
 * (hidden in Phase 2 where the real CAD dial_plate + dial_tourbillon_ring are rendered).
 */
function ApertureReferenceRing({
  theme,
  explodeAmount,
  apertureDiameterMm,
}: {
  theme: StudioTheme;
  explodeAmount: number;
  apertureDiameterMm: number;
}) {
  const radius = apertureDiameterMm * 0.5;
  const opacity = Math.max(0.08, 1 - explodeAmount * 0.85);

  const ticks = useMemo(() => {
    return Array.from({ length: 60 }, (_, i) => {
      const angle = (i / 60) * Math.PI * 2;
      const isMajor = i % 5 === 0;
      return {
        angle,
        isMajor,
        r: radius + (isMajor ? 0.58 : 0.45),
        len: isMajor ? 0.52 : 0.28,
        w: isMajor ? 0.09 : 0.045,
      };
    });
  }, [radius]);

  const bezelColor = theme === 'dark' ? '#d8a684' : '#c99776';
  const tickColor = theme === 'dark' ? '#9ea6b5' : '#4a4e57';

  return (
    <group rotation={[-Math.PI / 2, 0, 0]} position={[0, 3.88, 0]}>
      <mesh receiveShadow>
        <torusGeometry args={[radius + 0.14, 0.14, 16, 96]} />
        <meshPhysicalMaterial
          color={bezelColor}
          metalness={1.0}
          roughness={0.18}
          clearcoat={0.4}
          transparent={explodeAmount > 0.01}
          opacity={opacity}
        />
      </mesh>
      {ticks.map((t, i) => (
        <mesh
          key={i}
          position={[t.r * Math.sin(t.angle), t.r * Math.cos(t.angle), 0.02]}
          rotation={[0, 0, -t.angle]}
        >
          <boxGeometry args={[t.w, t.len, 0.025]} />
          <meshStandardMaterial
            color={t.isMajor ? bezelColor : tickColor}
            metalness={0.85}
            roughness={0.3}
            transparent
            opacity={opacity * (t.isMajor ? 0.85 : 0.45)}
          />
        </mesh>
      ))}
    </group>
  );
}

// Radiance cards from the V3b photography rig, in CAD millimetres.
// Capture once and let Three prefilter the HDR cube for each surface roughness.
function HorologyStudioEnvironment({ theme }: { theme: StudioTheme }) {
  return (
    <Environment key={theme} resolution={512} frames={1}>
      <mesh scale={64}>
        <sphereGeometry args={[1, 48, 32]} />
        <shaderMaterial side={THREE.BackSide} toneMapped={false}
          uniforms={{ gain: { value: theme === 'dark' ? .57 : .51 } }}
          vertexShader={`varying vec3 dir;
            void main(){dir=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`}
          fragmentShader={`varying vec3 dir;
            uniform float gain;
            float panel(vec3 ray, vec3 center, vec2 size, float softness) {
              vec3 n = normalize(center);
              vec3 right = normalize(cross(vec3(0,1,0), n));
              vec3 up = cross(n, right);
              float incidence = dot(ray, n);
              vec2 uv = vec2(dot(ray, right), dot(ray, up)) * (2. * length(center) / max(.001, incidence)) / size;
              float edge = max(abs(uv.x), abs(uv.y));
              return step(.001, incidence) * (1. - smoothstep(1. - softness, 1. + softness, edge))
                     * (1. - .16 * clamp(uv.y, -1., 1.));
            }
            void main() {
              vec3 d = normalize(vec3(dir.x, -dir.z, dir.y));
              // Side cards span the front/back seam. Their reflection follows
              // the cylindrical case and wraps around each pair of lugs.
              vec3 side = vec3(abs(d.x), d.y, d.z);
              float wrap = 1. - smoothstep(.23, .74, abs(d.z));
              float strip = panel(side, vec3(58., 6., -4.), vec2(108., 92.), .94);
              float edge = panel(side, vec3(27., -46., 0.), vec2(69., 14.), .85);
              float rear = smoothstep(.04, .62, -d.z);
              d.xz *= d.z < 0. ? -1. : 1.;
              vec3 light = vec3(.043,.039,.037) + vec3(.12,.115,.11) * smoothstep(.18,.98,d.z);
              light += vec3(3.9,3.7,3.5) * panel(d, vec3(-42,26,48), vec2(40,61), .22);
              light += vec3(6.7,6.9,7.1) * panel(d, vec3(45,5,28), vec2(13,70), .13);
              light += vec3(1.9,1.9,1.87) * panel(d, vec3(26,10,58), vec2(16,65), .24);
              light += vec3(9.,8.5,8.) * panel(d, vec3(16,34,28), vec2(40,3), .17);
              light += vec3(11.,9.8,8.8) * panel(d, vec3(6,46,15), vec2(55,8), .09);
              light += vec3(6.7) * panel(d, vec3(-30,-39,11), vec2(40,9), .15);
              light += vec3(4.,3.86,3.8) * panel(d, vec3(4,-38,59), vec2(44,22), .25);
              light += vec3(.76,.77,.80) * panel(d, vec3(-16,5,61), vec2(36,58), .42);
              // A broad rear bounce fills the gaps between reflected softboxes.
              // Feather it out where the gold and polished bevels are already lit.
              float fill = 1. - smoothstep(.12, 1.85, dot(light, vec3(.213,.715,.072)));
              light += rear * fill * vec3(.32,.33,.35);
              float bounce = .185 + 1.95 * strip + 1.18 * edge;
              light += wrap * vec3(1., .965, .94) * max(vec3(0.), vec3(bounce) - light);
              gl_FragColor=vec4(gain * light,1.);
            }`}
        />
      </mesh>
    </Environment>
  );
}

export function StudioScene({
  onViewChange,
  config,
  assetMode,
  theme,
  isPlaying,
  speed,
  syncRealTime,
  transmission,
  setting,
  onInspect,
  explodeAmount,
  strap,
  layerVisibility,
  transparentWatch,
  xrayMode,
  activePreset,
  kinematicsRef,
  onAssetStatusChange,
  kinematicsLoadedFromAsset,
}: StudioSceneProps) {
  const isDark = theme === 'dark';
  const isFullWatch = isFullWatchMode(assetMode);
  const isMobile =
    typeof window !== 'undefined' && window.matchMedia('(max-width: 768px)').matches;
  // Give thin dial printing subpixel coverage even on 1x screens, without
  // multiplying the memory cost of the HDR buffer on high-density displays.
  const pixels = window.innerWidth * window.innerHeight;
  const dpr = Math.max(1, Math.min(Math.sqrt(3100000 / Math.max(1, pixels)),
    THREE.MathUtils.clamp(window.devicePixelRatio, isMobile ? 1.65 : 1.35, 1.8)));

  const bgColor = isDark ? '#0a0b0f' : '#efede7';
  const initialPresets = getCameraPresets(assetMode, config.tourbillon_center_mm[1]);
  const shadowExtent = isFullWatch ? 28 : 11;

  return (
    <Canvas
      shadows="percentage"
      dpr={dpr}
      camera={{
        fov: 32,
        near: 1,
        far: 1200,
        position: initialPresets.dial.position,
      }}
      gl={{
        antialias: true,
        powerPreference: 'high-performance',
        toneMapping: THREE.AgXToneMapping,
        toneMappingExposure: isDark ? 1.12 : 1.02,
      }}
      className="studio-canvas"
    >
      <color attach="background" args={[bgColor]} />

      <HorologyStudioEnvironment theme={theme} />
      {assetMode === 'phase3' && <WatchOptics dark={isDark}
        transparent={transparentWatch || xrayMode}
        macro={activePreset?.id === 'macro'} />}

      <ambientLight intensity={isDark ? 0.095 : 0.21} color={isDark ? '#c9d4e8' : '#ffffff'} />

      <directionalLight
        position={[24, 38, 22]}
        intensity={isDark ? 1.65 : 1.31}
        color="#fff6ea"
        castShadow
        shadow-mapSize-width={isMobile ? 1024 : 2048}
        shadow-mapSize-height={isMobile ? 1024 : 2048}
        shadow-camera-near={4}
        shadow-camera-far={110}
        shadow-camera-left={-shadowExtent}
        shadow-camera-right={shadowExtent}
        shadow-camera-top={shadowExtent}
        shadow-camera-bottom={-shadowExtent}
        shadow-bias={-0.00012} shadow-normalBias={.012}
        shadow-radius={3}
      />

      <directionalLight
        position={[-22, 18, -18]}
        intensity={isDark ? .44 : .38}
        color="#cfe3ff"
      />

      <directionalLight position={[-12, -24, 9]} intensity={.95} color="#fff5e7"
        castShadow shadow-mapSize-width={isMobile ? 1024 : 2048} shadow-mapSize-height={isMobile ? 1024 : 2048}
        shadow-camera-near={1} shadow-camera-far={75}
        shadow-camera-left={-23} shadow-camera-right={23}
        shadow-camera-top={23} shadow-camera-bottom={-23}
        shadow-bias={-0.00015} shadow-normalBias={0.012} />

      <pointLight
        position={[8, -22, 12]}
        intensity={isDark ? 16 : 21}
        distance={80}
        color="#fff0dd"
      />

      {assetMode !== 'loading' && (
        <KinematicsClockDriver
          config={config}
          isPlaying={isPlaying}
          speed={speed}
          syncRealTime={syncRealTime}
          transmission={transmission}
          setting={setting}
          kinematicsRef={kinematicsRef}
        />
      )}

      <TourbillonAssembly
        onInspect={onInspect}
        proceduralFallback={assetMode === 'procedural'}
        config={config}
        kinematicsRef={kinematicsRef}
        explodeAmount={explodeAmount}
        strap={strap}
        layerVisibility={layerVisibility}
        transparentWatch={transparentWatch}
        xrayMode={xrayMode}
        onAssetStatusChange={onAssetStatusChange}
        kinematicsLoadedFromAsset={kinematicsLoadedFromAsset}
      />

      {!isFullWatch && (
        <ApertureReferenceRing
          theme={theme}
          explodeAmount={explodeAmount}
          apertureDiameterMm={config.geometry.aperture_diameter_mm}
        />
      )}

      {!isFullWatch && <ContactShadows
        position={[0, -2.6, 0]}
        opacity={isDark ? 0.42 : 0.26}
        scale={28}
        blur={2.4}
        far={12}
        color={isDark ? '#020305' : '#4a4337'}
      />}

      <CameraRig
        onViewChange={onViewChange}
        activePreset={activePreset}
        assetMode={assetMode}
        tourbillonCadY={config.tourbillon_center_mm[1]}
      />
    </Canvas>
  );
}
