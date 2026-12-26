import { useEffect, useRef, useState } from 'react';
import {
  Camera,
  Clock,
  Eye,
  Layers,
  Moon,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Scan,
  SlidersHorizontal,
  Sun,
  X,
} from 'lucide-react';
import type {
  CameraPresetId,
  LayerGroupKey,
  LayerPreset,
  LayerVisibility,
  PlaybackSpeed,
  StudioTheme,
} from '../types/horology';

interface ControlDeckProps {
  cameraView: CameraPresetId | null;
  activeLayers: LayerPreset | undefined;
  strap: boolean;
  onStrap: (show: boolean) => void;
  theme: StudioTheme;
  onToggleTheme: () => void;
  isPlaying: boolean;
  onTogglePlay: () => void;
  speed: PlaybackSpeed;
  onSpeedChange: (speed: PlaybackSpeed) => void;
  syncRealTime: boolean;
  onToggleSyncRealTime: () => void;
  onSpinRotor: () => void;
  explodeAmount: number;
  onExplodeChange: (value: number) => void;
  layerVisibility: LayerVisibility;
  onToggleLayer: (key: LayerGroupKey) => void;
  transparentWatch: boolean;
  onApplyLayerPreset: (preset: LayerPreset) => void;
  xrayMode: boolean;
  onToggleXray: () => void;
  onSelectCamera: (preset: CameraPresetId) => void;
}

const SPEED_OPTIONS: Array<{ value: PlaybackSpeed; label: string; sub: string }> = [
  { value: 1, label: '1×', sub: '实时' },
  { value: 10, label: '10×', sub: '轮系' },
  { value: 60, label: '60×', sub: '分针' },
  { value: 600, label: '600×', sub: '慢轮' },
  { value: 0.1, label: '0.1x', sub: '慢放' },
  { value: 0.02, label: '0.02x', sub: '逐拍微距' },
];

const CAMERA_BUTTONS: Array<{ id: CameraPresetId; label: string }> = [
  { id: 'dial', label: '正面表盘' },
  { id: 'caseback', label: '背透机芯' },
  { id: 'profile', label: '表冠侧面' },
  { id: 'macro', label: '陀飞轮微距' },
];

const LAYER_ITEMS: Array<{ key: LayerGroupKey; label: string; swatch: string }> = [
  { key: 'case_crystal', label: '表壳与表镜', swatch: '#e6ac8a' },
  { key: 'dial_hands', label: '表盘与指针', swatch: '#e6e3db' },
  { key: 'peripheral_rotor', label: '边缘自动陀 (22K金)', swatch: '#e5b96b' },
  { key: 'plates_bridges', label: '夹板与主甲板', swatch: '#cfd4dc' },
  { key: 'gear_train', label: '发条盒与轮系', swatch: '#d7b16a' },
  { key: 'tourbillon', label: '陀飞轮总成 & 游丝', swatch: '#b81439' },
];

export function ControlDeck({
  cameraView,
  activeLayers,
  strap,
  onStrap,
  theme,
  onToggleTheme,
  isPlaying,
  onTogglePlay,
  speed,
  onSpeedChange,
  syncRealTime,
  onToggleSyncRealTime,
  onSpinRotor,
  explodeAmount,
  onExplodeChange,
  layerVisibility,
  onToggleLayer,
  transparentWatch,
  onApplyLayerPreset,
  xrayMode,
  onToggleXray,
  onSelectCamera,
}: ControlDeckProps) {
  const gallery = useRef<HTMLDialogElement>(null);
  const [shot, setShot] = useState(0);
  const shots = [['front','正面'], ['back','背透'], ['detail','陀飞轮'], ['movement','机芯'], ['clasp','折叠扣']];
  const imageUrl = './assets/atelier/V42-' + shots[shot][0] + '.png';
  const [layersOpen, setLayersOpen] = useState(false);
  const [mobileExpanded, setMobileExpanded] = useState(false);

  useEffect(() => {
    if (!layersOpen) return;
    const close = (e: KeyboardEvent) => { if (e.key === 'Escape') setLayersOpen(false); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [layersOpen]);

  const applyPreset = (preset: LayerPreset) => {
    onApplyLayerPreset(preset);
    setLayersOpen(false);
    onSelectCamera(preset === 'tourbillon' ? 'macro' : (preset === 'movement' || preset === 'train') ? 'movement' : 'dial');
  };

  return (
    <>
    {!layersOpen && (
      <nav className="watch-modes glass-panel" aria-label="腕表显示模式">
        {([
          ['full', '完整腕表'],
          ['movement', '裸机芯'],
          ['train', '轮系透视'],
          ['tourbillon', '陀飞轮'],
          ['transparent', '透明整表'],
        ] as const).map(([id, label]) => {
          return <button type="button" key={id} className="quick-chip" aria-pressed={activeLayers === id}
            onClick={() => applyPreset(id)}>{label}</button>;
        })}
        <button type="button" className="quick-chip" onClick={() => gallery.current?.showModal()}>渲染图</button>
      </nav>
    )}
    <dialog className="atelier" ref={gallery} aria-label="整表渲染图">
      <header><span>6000T · CYCLES</span>
        <a href={imageUrl} target="_blank" rel="noopener noreferrer">查看原图 ↗</a>
        <button type="button" aria-label="关闭渲染图" onClick={() => gallery.current?.close()}><X size={20} /></button>
      </header>
      <img loading="lazy" src={imageUrl} alt={shots[shot][1] + '渲染图'} />
      <nav>{shots.map(([,name],i) => <button key={name} type="button" aria-pressed={shot===i}
        onClick={() => setShot(i)}>{name}</button>)}</nav>
    </dialog>
    <div className="control-dock-wrapper">
      {/* Collapsible Layer Inspector Drawer */}
      {layersOpen && (
        <section id="watch-layers" className="layers-popover glass-panel" aria-label="Layer Visibility">
          <div className="popover-header">
            <div className="popover-title">
              <Layers size={14} />
              <span>整表图层显隐 · 6 Groups</span>
            </div>
            <button
              type="button"
              className="icon-btn-sm"
              onClick={() => setLayersOpen(false)}
              aria-label="Close layers"
            >
              <X size={14} />
            </button>
          </div>

          <div className="layer-quick-presets">
            <button type="button" className="quick-chip" aria-pressed={strap && layerVisibility.case_crystal && !transparentWatch}
              onClick={() => {
                if (!layerVisibility.case_crystal || transparentWatch) { applyPreset('full'); onStrap(true); }
                else onStrap(!strap);
              }}>表带</button>
            <button type="button" className="quick-chip" aria-pressed={cameraView === 'overall'} onClick={() => {
              setLayersOpen(false); onStrap(true); onApplyLayerPreset('full'); onSelectCamera('overall');
            }}>全景</button>
            <button type="button" className="quick-chip" aria-pressed={cameraView === 'clasp' && strap && layerVisibility.case_crystal && !transparentWatch} onClick={() => {
              setLayersOpen(false); onStrap(true); onApplyLayerPreset('full'); onSelectCamera('clasp');
            }}>查看表扣</button>
            <button type="button" className="quick-chip" aria-pressed={activeLayers === 'full'} onClick={() => applyPreset('full')}>
              完整腕表
            </button>
            <button
              type="button"
              className="quick-chip"
              aria-pressed={activeLayers === 'movement'}
              onClick={() => applyPreset('movement')}
            >
              裸机芯
            </button>
            <button type="button" className="quick-chip" aria-pressed={activeLayers === 'train'} onClick={() => applyPreset('train')}>
              轮系透视
            </button>
            <button
              type="button"
              className="quick-chip"
              aria-pressed={activeLayers === 'tourbillon'}
              onClick={() => applyPreset('tourbillon')}
            >
              陀飞轮
            </button>
            <button type="button" className="quick-chip"
              aria-pressed={activeLayers === 'transparent'}
              onClick={() => applyPreset('transparent')}>
              透明整表
            </button>
          </div>

          <div className="layer-list">
            {LAYER_ITEMS.map((item) => {
              const checked = layerVisibility[item.key];
              return (
                <label key={item.key} className={`layer-row ${checked ? 'is-on' : 'is-off'}`}>
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggleLayer(item.key)}
                  />
                  <span className="layer-swatch" style={{ backgroundColor: item.swatch }} />
                  <span className="layer-label">{item.label}</span>
                  <Eye size={13} className="layer-eye" />
                </label>
              );
            })}
          </div>
        </section>
      )}

      {/* Mobile Compact Toggle */}
      <button
        type="button"
        className="mobile-deck-toggle glass-panel"
        onClick={() => setMobileExpanded((v) => !v)}
      >
        <SlidersHorizontal size={15} />
        <span>{mobileExpanded ? '收起控制台' : '机芯控制台'}</span>
      </button>

      {/* Main Floating Glass Control Deck */}
      <nav
        className={`control-deck glass-panel ${mobileExpanded ? 'is-mobile-open' : ''}`}
        aria-label="Horology Studio Controls"
      >
        {/* Group 1: Playback, Speed & Real Time */}
        <div className="deck-group">
          <button
            type="button"
            className={`ctrl-btn primary-btn ${isPlaying && !syncRealTime ? 'is-active' : ''}`}
            onClick={onTogglePlay}
            title={isPlaying ? '暂停' : '运行'}
          >
            {isPlaying ? <Pause size={15} /> : <Play size={15} />}
            <span>{isPlaying ? '暂停' : '运行'}</span>
          </button>

          <select className="ctrl-btn drive-speed" aria-label="走时倍率" value={speed}
            onChange={e => onSpeedChange(Number(e.target.value) as PlaybackSpeed)}>
            {SPEED_OPTIONS.map(opt => <option key={opt.value} value={opt.value}>{opt.label} {opt.sub}</option>)}
          </select>

          <button
            type="button"
            className={`ctrl-btn ${syncRealTime ? 'is-active' : ''}`}
            onClick={onToggleSyncRealTime}
            aria-pressed={syncRealTime}
            title="与本地实时时间同步（时针/分针/6点位小秒针）"
          >
            <Clock size={14} />
            <span>真实时间</span>
          </button>

          <button
            type="button"
            className="ctrl-btn"
            onClick={onSpinRotor}
            title="施加脉冲拨动22K金边缘摆陀"
          >
            <RefreshCw size={14} />
            <span>拨动自动陀</span>
          </button>
        </div>

        <div className="deck-divider" />

        {/* Group 2: Exploded View Slider */}
        <div className="deck-group explode-group">
          <div className="slider-meta">
            <span>爆炸视图</span>
            <span className="mono">{Math.round(explodeAmount * 100)}%</span>
          </div>
          <input
            type="range"
            min={0}
            max={1}
            step={0.01}
            value={explodeAmount}
            onChange={(e) => onExplodeChange(Number(e.target.value))}
            className="horology-slider"
            aria-label="Exploded view percentage"
          />
        </div>

        <div className="deck-divider" />

        {/* Group 3: Camera Presets */}
        <div className="deck-group camera-group">
          <Camera size={14} className="group-icon" />
          <div className="segmented-group" role="group" aria-label="Camera presets">
            {CAMERA_BUTTONS.map((cam) => (
              <button
                key={cam.id}
                type="button"
                className={cameraView === cam.id ? 'seg-btn is-active' : 'seg-btn'}
                aria-pressed={cameraView === cam.id}
                onClick={() => onSelectCamera(cam.id)}
              >
                {cam.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={() => onSelectCamera('reset')}
            title="复位视角"
            aria-label="Reset camera"
          >
            <RotateCcw size={14} />
          </button>
        </div>

        <div className="deck-divider" />

        {/* Group 4: Layers, X-Ray & Dual Studio Theme */}
        <div className="deck-group">
          <button
            type="button"
            className={`ctrl-btn ${layersOpen ? 'is-active' : ''}`}
            aria-expanded={layersOpen}
            aria-controls="watch-layers"
            onClick={() => setLayersOpen((v) => !v)}
          >
            <Layers size={14} />
            <span>图层</span>
          </button>

          <button
            type="button"
            className={`ctrl-btn ${xrayMode ? 'is-xray' : ''}`}
            onClick={onToggleXray}
            aria-pressed={xrayMode}
          >
            <Scan size={14} />
            <span>X-Ray</span>
          </button>

          <button
            type="button"
            className="icon-btn theme-btn"
            onClick={onToggleTheme}
            title={theme === 'dark' ? '切换至日内瓦明亮画廊模式' : '切换至暗夜高级制表工坊模式'}
            aria-label="Toggle studio theme"
          >
            {theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
          </button>
        </div>
      </nav>
    </div>
    </>
  );
}
