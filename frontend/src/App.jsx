import { Suspense, lazy, useEffect, useState } from 'react';
import { getStatus } from './lib/api';
import { useHashRoute } from './lib/useHashRoute';
import Alert from './components/Alert';
import DemoBanner from './components/DemoBanner';
import Navbar from './components/Navbar';
import AnalyzePage from './pages/AnalyzePage';
import GuidePage from './pages/GuidePage';
import LimitationsPage from './pages/LimitationsPage';
import ModelCardPage from './pages/ModelCardPage';

const Background3D = lazy(() => import('./three/Background3D'));

export default function App() {
  const route = useHashRoute();
  const [status, setStatus] = useState(null);
  const [statusError, setStatusError] = useState(null);
  useEffect(() => { getStatus().then(setStatus).catch((e) => setStatusError(e.message)); }, []);

  return (
    <>
      <Suspense fallback={null}><Background3D /></Suspense>
      <Navbar route={route} />
      <DemoBanner text={status?.banner} />
      <main className="main">
        {statusError && <div className="container section"><Alert kind="error" title="Server not reachable">{statusError}</Alert></div>}
        {status?.error && <div className="container section"><Alert kind="error" title="The model could not be loaded">{status.error}</Alert></div>}
        {route === 'analyze' && <AnalyzePage status={status} />}
        {route === 'guide' && <GuidePage />}
        {route === 'model' && <ModelCardPage />}
        {route === 'limits' && <LimitationsPage />}
      </main>
      <footer className="footer">
        <div className="container">
          <span>{status?.disclaimer || 'This is a model score for vetting, not confirmation of a planet.'}</span>
          <span>ExoScope AI v{status?.app_version || '0.1.0'}{status?.model_version ? ` · model: ${status.model_version}` : ''}</span>
        </div>
      </footer>
    </>
  );
}
