import type { AssetStatus, EscapementPhase, KinematicsConfig, KinematicsState } from '../types/horology';

interface TelemetryHudProps {
  config: KinematicsConfig;
  telemetry: KinematicsState;
  assetStatus: AssetStatus;
  syncRealTime: boolean;
}

const PHASE_LABELS: Record<EscapementPhase, { zh: string; en: string }> = {
  LOCK: { zh: '锁止', en: 'LOCK' },
  UNLOCK: { zh: '解锁', en: 'UNLOCK' },
  IMPULSE: { zh: '传冲', en: 'IMPULSE' },
  DROP: { zh: '落锁', en: 'DROP' },
};

function pad2(n: number): string {
  return String(Math.floor(n)).padStart(2, '0');
}

export function TelemetryHud({ config, telemetry, assetStatus, syncRealTime }: TelemetryHudProps) {
  const amp = config.physics.balance_amplitude_deg;
  const balancePct = Math.max(0, Math.min(100, ((telemetry.balanceAngleDeg + amp) / (2 * amp)) * 100));
  const cageDegNorm = (((-telemetry.cageAngleDeg) % 360) + 360) % 360;
  const phaseInfo = PHASE_LABELS[telemetry.escapementPhase];

  const timeStr = `${pad2(telemetry.displayHours)}:${pad2(telemetry.displayMinutes)}:${pad2(
    Math.floor(telemetry.smallSeconds),
  )}`;

  const badgeText =
    assetStatus.mode === 'loading' ? 'Cal. 2160' : assetStatus.mode === 'phase3'
      ? 'Ref. 6000T · Cycles AO'
      : assetStatus.mode === 'phase2'
        ? 'Ref. 6000T Full GLB'
        : assetStatus.mode === 'phase1'
          ? 'Phase 1 CAD GLB'
          : 'Procedural MVP';

  return (
    <>
      {/* Top-Left Maison & Calibre Plaque */}
      <header className="brand-plaque glass-panel" aria-label="Timepiece Identity">
        <div className="brand-kicker">
          <span className="maltese-glyph" aria-hidden="true">✠</span>
          <span>VACHERON CONSTANTIN · GENÈVE</span>
        </div>
        <h1 className="brand-title">Traditionnelle Tourbillon</h1>
        <div className="brand-meta">
          <span>Ref. 6000T / {config.calibre}</span>
          <span className="meta-dot">·</span>
          <span>Ø41.0 × 10.4 mm (1:1)</span>
          <span className={`asset-pill ${assetStatus.glbLoaded ? 'is-cad' : 'is-preview'}`}>
            {badgeText}
          </span>
        </div>
      </header>

      {/* Top-Right Live Horological Telemetry */}
      <aside className="telemetry-panel glass-panel" aria-label="Horological Telemetry">
        <div className="telemetry-header">
          <span className="telemetry-caption">CAL. 2160 实时运动学遥测</span>
          <span className="freq-badge">
            {config.physics.vph.toLocaleString()} vph · {config.physics.frequency_hz.toFixed(1)} Hz
          </span>
        </div>

        <div className="telemetry-grid">
          {/* Watch Time & Going Train Lockstep */}
          <div className="metric-card">
            <div className="metric-label">
              表盘走时 Display Time {syncRealTime ? '· 实时同步' : '· 10:10 展陈基准'}
            </div>
            <div className="metric-value mono">
              {timeStr}
              <span className="metric-unit"> · 80h PR</span>
            </div>
          </div>

          {/* Balance Wheel Angle */}
          <div className="metric-card">
            <div className="metric-label">摆轮转角 Balance (2.5 Hz)</div>
            <div className="metric-value mono">
              {telemetry.balanceAngleDeg >= 0 ? '+' : ''}
              {telemetry.balanceAngleDeg.toFixed(1)}°
            </div>
            <div className="balance-bar" aria-hidden="true">
              <div className="balance-lift-zone" />
              <div className="balance-center-tick" />
              <div className="balance-needle" style={{ left: `${balancePct}%` }} />
            </div>
          </div>

          {/* Escapement Phase */}
          <div className="metric-card">
            <div className="metric-label">擒纵相位 Escapement</div>
            <div className={`phase-pill phase-${telemetry.escapementPhase.toLowerCase()}`}>
              <span className="phase-dot" />
              <span className="mono">{phaseInfo.en}</span>
              <span className="phase-zh">{phaseInfo.zh}</span>
            </div>
            <div className="metric-sub mono">
              Pallet {telemetry.palletAngleDeg >= 0 ? '+' : ''}
              {telemetry.palletAngleDeg.toFixed(2)}° · Beat #{telemetry.beatCount}
            </div>
          </div>

          {/* Tourbillon Cage / Small Seconds */}
          <div className="metric-card">
            <div className="metric-label">框架公转 / 6点位小秒针 Cage</div>
            <div className="metric-value mono">
              {cageDegNorm.toFixed(1)}°
              <span className="metric-unit"> / {telemetry.smallSeconds.toFixed(1)}s</span>
            </div>
            <div className="metric-sub mono">
              Z₄={config.physics.z_fourth_wheel} : Zₑₚ={config.physics.z_escape_pinion} (
              {config.physics.planetary_ratio}:1) · 60:1 走时轮系
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
