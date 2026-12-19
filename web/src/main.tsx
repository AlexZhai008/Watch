import { lazy, StrictMode, Suspense, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { CyclesCover } from './components/CyclesCover';
import './index.css';

const Studio = lazy(() => import('./App'));

function Watch() {
  const [interactive, setInteractive] = useState(location.hash === '#3d');
  const [view, setView] = useState(0);
  useEffect(() => {
    const update = () => setInteractive(location.hash === '#3d');
    window.addEventListener('hashchange', update);
    return () => window.removeEventListener('hashchange', update);
  }, []);
  if (!interactive) return <CyclesCover view={view} onView={setView} />;
  return (
    <Suspense fallback={<div className="theme-dark watch-loading" role="status">正在启动 3D 展台…</div>}>
      <Studio />
    </Suspense>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Watch />
  </StrictMode>,
);
