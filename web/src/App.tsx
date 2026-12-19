import { useCallback, useEffect, useRef, useState } from 'react';
import type {
  AssetStatus,
  CameraPresetId,
  KinematicsConfig,
  KinematicsState,
  LayerGroupKey,
  LayerPreset,
  LayerVisibility,
  PlaybackSpeed,
  StudioTheme,
} from './types/horology';
import {
  DEFAULT_CALIBRE_2160_CONFIG,
  DEFAULT_SHOWCASE_TIME_SEC,
  loadWatchKinematicsConfig,
  solveCalibre2160,
} from './engine/kinematics';
import { StudioScene } from './components/StudioScene';
import { TelemetryHud } from './components/TelemetryHud';
import { ControlDeck } from './components/ControlDeck';

const FULL_WATCH_LAYERS: LayerVisibility = {
  case_crystal: true,
  dial_hands: true,
  peripheral_rotor: true,
  plates_bridges: true,
  gear_train: true,
  tourbillon: true,
};

const NAKED_MOVEMENT_LAYERS: LayerVisibility = {
  case_crystal: false,
  dial_hands: false,
  peripheral_rotor: true,
  plates_bridges: true,
  gear_train: true,
  tourbillon: true,
};

const TOURBILLON_ONLY_LAYERS: LayerVisibility = {
  case_crystal: false,
  dial_hands: false,
  peripheral_rotor: false,
  plates_bridges: false,
  gear_train: false,
  tourbillon: true,
};

export function App() {
  const [config, setConfig] = useState<KinematicsConfig>(DEFAULT_CALIBRE_2160_CONFIG);
  const [kinematicsLoaded, setKinematicsLoaded] = useState<boolean | null>(null);

  const [strap, setStrap] = useState(true);
  const [theme, setTheme] = useState<StudioTheme>('dark');
  const [isPlaying, setIsPlaying] = useState(true);
  const [speed, setSpeed] = useState<PlaybackSpeed>(1);
  const [syncRealTime, setSyncRealTime] = useState(false);
  const [rotorImpulseNonce, setRotorImpulseNonce] = useState(0);
  const [explodeAmount, setExplodeAmount] = useState(0);
  const [layerVisibility, setLayerVisibility] = useState<LayerVisibility>(FULL_WATCH_LAYERS);
  const [transparentWatch, setTransparentWatch] = useState(false);
  const [xrayMode, setXrayMode] = useState(false);
  const [activePreset, setActivePreset] = useState<{ id: CameraPresetId; nonce: number } | null>(
    null,
  );

  const [assetStatus, setAssetStatus] = useState<AssetStatus>({
    mode: 'loading',
    glbLoaded: false,
    kinematicsLoaded: false,
    sourceLabel: 'Loading Calibre 2160...',
    meshCount: 0,
  });

  // High-frequency kinematics state stored in ref for 60fps Three.js loop
  const kinematicsRef = useRef<KinematicsState>(
    solveCalibre2160(DEFAULT_SHOWCASE_TIME_SEC, DEFAULT_CALIBRE_2160_CONFIG),
  );

  // Throttled snapshot for React HUD (~24 Hz)
  const [hudTelemetry, setHudTelemetry] = useState<KinematicsState>(kinematicsRef.current);

  useEffect(() => {
    let mounted = true;
    loadWatchKinematicsConfig().then(({ config: loaded, loadedFromAsset }) => {
      if (!mounted) return;
      setConfig(loaded);
      setKinematicsLoaded(loadedFromAsset);
    });
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    const id = window.setInterval(() => {
      setHudTelemetry({ ...kinematicsRef.current });
    }, 42);
    return () => window.clearInterval(id);
  }, []);

  const handleSpeedChange = useCallback((nextSpeed: PlaybackSpeed) => {
    setSyncRealTime(false);
    setSpeed(nextSpeed);
    setIsPlaying(true);
  }, []);

  const handleTogglePlay = useCallback(() => {
    setSyncRealTime(false);
    setIsPlaying((prev) => !prev);
  }, []);

  const handleToggleSyncRealTime = useCallback(() => {
    setSyncRealTime((prev) => {
      const next = !prev;
      if (next) {
        setIsPlaying(true);
        setSpeed(1);
      }
      return next;
    });
  }, []);

  const handleToggleLayer = useCallback((key: LayerGroupKey) => {
    setLayerVisibility((prev) => ({
      ...prev,
      [key]: !prev[key],
    }));
  }, []);

  const handleApplyLayerPreset = useCallback((preset: LayerPreset) => {
    setTransparentWatch(preset === 'transparent');
    setXrayMode(false);
    if (preset === 'transparent') {
      setLayerVisibility({ ...FULL_WATCH_LAYERS, peripheral_rotor: false, plates_bridges: false });
    } else if (preset === 'full') setLayerVisibility(FULL_WATCH_LAYERS);
    else if (preset === 'movement') setLayerVisibility(NAKED_MOVEMENT_LAYERS);
    else if (preset === 'train') setLayerVisibility({ ...TOURBILLON_ONLY_LAYERS, gear_train: true });
    else setLayerVisibility(TOURBILLON_ONLY_LAYERS);
  }, []);

  const handleSelectCamera = useCallback((id: CameraPresetId) => {
    setActivePreset((prev) => ({ id, nonce: (prev?.nonce ?? 0) + 1 }));
  }, []);

  const handleToggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  const handleSpinRotor = useCallback(() => {
    setRotorImpulseNonce((n) => n + 1);
  }, []);

  return (
    <main className={`studio-shell theme-${theme}`} data-theme={theme}>
      <div className="viewport-stage">
        {kinematicsLoaded !== null && <StudioScene
          strap={strap}
          config={config}
          assetMode={assetStatus.mode}
          theme={theme}
          isPlaying={isPlaying}
          speed={speed}
          syncRealTime={syncRealTime}
          rotorImpulseNonce={rotorImpulseNonce}
          explodeAmount={explodeAmount}
          layerVisibility={layerVisibility}
          transparentWatch={transparentWatch}
          xrayMode={xrayMode}
          activePreset={activePreset}
          kinematicsRef={kinematicsRef}
          onAssetStatusChange={setAssetStatus}
          kinematicsLoadedFromAsset={kinematicsLoaded}
        />}
        {assetStatus.mode === 'loading' && (
          <div className="watch-loading" role="status">
            <span aria-hidden="true">✠</span>正在载入完整腕表
            <small>原精度模型 · 可先查看顶部「渲染图」</small>
          </div>
        )}
      </div>

      <TelemetryHud
        config={config}
        telemetry={hudTelemetry}
        assetStatus={assetStatus}
        syncRealTime={syncRealTime}
      />

      <ControlDeck
        strap={strap}
        onStrap={setStrap}
        theme={theme}
        onToggleTheme={handleToggleTheme}
        isPlaying={isPlaying}
        onTogglePlay={handleTogglePlay}
        speed={speed}
        onSpeedChange={handleSpeedChange}
        syncRealTime={syncRealTime}
        onToggleSyncRealTime={handleToggleSyncRealTime}
        onSpinRotor={handleSpinRotor}
        explodeAmount={explodeAmount}
        onExplodeChange={setExplodeAmount}
        layerVisibility={layerVisibility}
        onToggleLayer={handleToggleLayer}
        transparentWatch={transparentWatch}
        onApplyLayerPreset={handleApplyLayerPreset}
        xrayMode={xrayMode}
        onToggleXray={() => setXrayMode((v) => !v)}
        onSelectCamera={handleSelectCamera}
      />
    </main>
  );
}

export default App;
