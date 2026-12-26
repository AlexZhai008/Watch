import { useEffect, useRef, useState } from 'react';
import { ArrowUpRight, Box, ChevronLeft, ChevronRight, ZoomIn, ZoomOut } from 'lucide-react';
import './cycles-cover.css';
import { prepareRotorTilt } from './useRotorTilt';

const views = [
  ['front', '正面表盘'],
  ['back', '背透机芯'],
  ['detail', '陀飞轮微距'],
  ['movement', '机芯微距'],
];
const display = (id: string) => './assets/atelier/V42-' + id + '.webp?v=4.2.2';
const original = (id: string) => './assets/atelier/V42-' + id + '.png?v=4.2.1';

export function CyclesCover({ view, onView }: { view: number; onView: (n: number) => void }) {
  const [zoomed, setZoomed] = useState(false);
  const [ready, setReady] = useState<boolean[]>(() => views.map(() => false));
  const [shown, setShown] = useState(view);
  const [prev, setPrev] = useState(view);
  const [id, name] = views[view];
  const photo = useRef<HTMLButtonElement>(null);
  function select(n: number) {
    setZoomed(false);
    onView((n + views.length) % views.length);
  }
  useEffect(() => {
    if (view !== shown && ready[view]) {
      setPrev(shown);
      setShown(view);
    }
  }, [view, shown, ready]);
  function markReady(index: number, img: HTMLImageElement) {
    const done = () => setReady(cur => (cur[index] ? cur : cur.map((v, i) => (i === index ? true : v))));
    if (typeof img.decode === 'function') img.decode().then(done, done);
    else done();
  }
  useEffect(() => {
    const navigate = (e: KeyboardEvent) => {
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      if (e.key === 'ArrowLeft') select(view - 1);
      if (e.key === 'ArrowRight') select(view + 1);
      if (e.key === 'Escape') setZoomed(false);
    };
    window.addEventListener('keydown', navigate);
    return () => window.removeEventListener('keydown', navigate);
  });
  function focusAt(x: number, y: number) {
    const el = photo.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    el.style.setProperty('--focus', ((x - rect.left) / rect.width) * 100 + '% ' +
      ((y - rect.top) / rect.height) * 100 + '%');
  }

  return (
    <main className="cover">
      <header className="cover-signature"><span aria-hidden="true">✠</span> VACHERON CONSTANTIN</header>
      <section className="cover-copy">
        <p className="cover-ref">REF. 6000T <i /> CALIBRE 2160</p>
        <h1>Traditionnelle <em>Tourbillon</em></h1>
        <p className="cover-spec">18K 玫瑰金 <span>·</span> 表径 41 毫米</p>
        <a className="cover-enter" href="#3d" onClick={prepareRotorTilt}>
          <Box size={19} strokeWidth={1.4} />探索机械结构<span>3D</span>
          <ArrowUpRight size={18} strokeWidth={1.6} />
        </a>
      </section>
      <nav className="cover-views" aria-label="Cycles 渲染视角">
        {views.map(([key, label], i) => (
          <button key={key} type="button" aria-pressed={i === view} onClick={() => select(i)}>
            <img src={display(key)} alt="" decoding="async" fetchPriority={i === view ? 'high' : 'low'} />
            {label}
          </button>
        ))}
      </nav>
      <section className="cover-frame" aria-label="Cycles 原图">
        <button className="cover-photo" type="button" ref={photo} aria-pressed={zoomed}
          aria-label={zoomed ? '缩小原图' : '放大原图'}
          onClick={e => {
            if (e.detail) focusAt(e.clientX, e.clientY);
            else photo.current?.style.removeProperty('--focus');
            setZoomed(!zoomed);
          }}
          onPointerMove={e => { if (zoomed) focusAt(e.clientX, e.clientY); }}>
          {views.map(([key, label], i) => {
            const active = i === shown;
            const under = i === prev && prev !== shown;
            return (
              <img
                key={key}
                src={display(key)}
                alt={active ? 'Traditionnelle Tourbillon · ' + label : ''}
                aria-hidden={!active}
                className={active ? 'is-active' : under ? 'is-under' : undefined}
                decoding={i === 0 ? 'sync' : 'async'}
                fetchPriority={i === view ? 'high' : 'low'}
                draggable={false}
                ref={el => { if (el && !ready[i] && el.complete && el.naturalWidth > 0) markReady(i, el); }}
                onLoad={e => markReady(i, e.currentTarget)}
              />
            );
          })}
          <span>{zoomed ? <ZoomOut size={20} /> : <ZoomIn size={20} />}</span>
        </button>
        <div className="cover-caption">
          <span aria-live="polite">0{view + 1} / 04　{name}</span>
          <a href={original(id)} target="_blank" rel="noopener noreferrer">查看原图 <ArrowUpRight size={14} /></a>
          <button type="button" aria-label="上一张" onClick={() => select(view - 1)}><ChevronLeft size={20} /></button>
          <button type="button" aria-label="下一张" onClick={() => select(view + 1)}><ChevronRight size={20} /></button>
        </div>
      </section>
    </main>
  );
}
