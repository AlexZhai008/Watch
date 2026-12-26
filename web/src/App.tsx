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
  loadWatchKinematicsConfig,
  solveCalibre2160,
} from './engine/kinematics';
import { Transmission } from './engine/transmission';
import { DrivePanel } from './components/DrivePanel';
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

const layerPresets: Record<LayerPreset, LayerVisibility> = {
  full: FULL_WATCH_LAYERS,
  movement: NAKED_MOVEMENT_LAYERS,
  tourbillon: TOURBILLON_ONLY_LAYERS,
  train: { ...TOURBILLON_ONLY_LAYERS, gear_train: true },
  transparent: { ...FULL_WATCH_LAYERS, peripheral_rotor: false, plates_bridges: false },
};

export function App() {
  const [config, setConfig] = useState<KinematicsConfig>(DEFAULT_CALIBRE_2160_CONFIG);
  const [kinematicsLoaded, setKinematicsLoaded] = useState<boolean | null>(null);

  const [strap, setStrap] = useState(true);
  const [theme, setTheme] = useState<StudioTheme>('dark');
  const [isPlaying, setIsPlaying] = useState(true);
  const [speed, setSpeed] = useState<PlaybackSpeed>(1);
  const [syncRealTime, setSyncRealTime] = useState(true);
  const [transmission] = useState(() => new Transmission());
  const [setting, setSetting] = useState(false);
  const [selected, setSelected] = useState('');
  const [explodeAmount, setExplodeAmount] = useState(0);
  const [layerVisibility, setLayerVisibility] = useState<LayerVisibility>(FULL_WATCH_LAYERS);
  const [transparentWatch, setTransparentWatch] = useState(false);
  const [xrayMode, setXrayMode] = useState(false);
  const [cameraView, setCameraView] = useState<CameraPresetId | null>('dial');
  const activeLayers = xrayMode ? undefined : (Object.keys(layerPresets) as LayerPreset[]).find(id =>
    (id === 'transparent') === transparentWatch &&
    (Object.keys(layerVisibility) as LayerGroupKey[]).every(key => layerPresets[id][key] === layerVisibility[key]));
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

  // Show local time even while the 3D assets are loading.
  const [hudTelemetry, setHudTelemetry] = useState<KinematicsState>(() => {
    const now = new Date();
    const seconds = now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds() + now.getMilliseconds() / 1000;
    return solveCalibre2160(seconds, config);
  });
  const kinematicsRef = useRef(hudTelemetry);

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
    if (assetStatus.mode === 'loading') return;
    setHudTelemetry({ ...kinematicsRef.current });
    const id = window.setInterval(() => {
      setHudTelemetry({ ...kinematicsRef.current });
    }, 42);
    return () => window.clearInterval(id);
  }, [assetStatus.mode]);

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
    setSetting(false);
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
    setLayerVisibility(layerPresets[preset]);
  }, []);

  const handleSelectCamera = useCallback((id: CameraPresetId) => {
    setActivePreset((prev) => ({ id, nonce: (prev?.nonce ?? 0) + 1 }));
  }, []);

  const handleToggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  const handleSpinRotor = useCallback(() => {
    transmission.spin(1);
  }, [transmission]);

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
          transmission={transmission}
          setting={setting}
          onInspect={setSelected}
          explodeAmount={explodeAmount}
          layerVisibility={layerVisibility}
          transparentWatch={transparentWatch}
          xrayMode={xrayMode}
          activePreset={activePreset}
          onViewChange={setCameraView}
          kinematicsRef={kinematicsRef}
          onAssetStatusChange={setAssetStatus}
          kinematicsLoadedFromAsset={kinematicsLoaded}
        />}
        {assetStatus.mode === 'loading' && (
          <div className="watch-loading" role="status">
            <span aria-hidden="true">✠</span>
            正在载入完整腕表
            {assetStatus.loadProgress !== undefined && assetStatus.loadProgress > 0 && assetStatus.loadProgress < 100
              ? ` ${assetStatus.loadProgress}%`
              : assetStatus.loadProgress === 100
                ? ' · 解析几何中…'
                : ''}
            <small>原精度模型 · 可先查看顶部「渲染图」</small>
          </div>
        )}
      </div>

      <TelemetryHud
        config={config}
        telemetry={hudTelemetry}
        syncRealTime={syncRealTime}
      />

      {assetStatus.mode === 'phase3' && <DrivePanel
        showClasp={() => {setStrap(true); handleApplyLayerPreset('full'); handleSelectCamera('clasp');}}
        selected={selected} select={setSelected} drive={transmission} state={hudTelemetry}
        setting={setting} setSetting={value => { setSetting(value); setSyncRealTime(false); }}
        showTrain={rotor => {
          handleApplyLayerPreset('train');
          if (rotor) setLayerVisibility({ ...TOURBILLON_ONLY_LAYERS, gear_train: true, peripheral_rotor: true });
          handleSelectCamera('movement');
        }}
        speed={speed}
      />}
      <ControlDeck
        cameraView={cameraView}
        activeLayers={activeLayers}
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
