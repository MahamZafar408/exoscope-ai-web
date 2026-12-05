import { Suspense, lazy, useRef, useState } from 'react';
import { FileUp, Orbit, Telescope } from 'lucide-react';
import { analyze, analyzeCsv } from '../lib/api';
import Alert from '../components/Alert';
import DemoPicker from '../components/DemoPicker';
import KicForm from '../components/KicForm';
import LoadingOverlay from '../components/LoadingOverlay';
import Results from '../components/Results';
import Stepper from '../components/Stepper';
import UploadForm from '../components/UploadForm';

const HeroScene = lazy(() => import('../three/HeroScene'));

const TABS = [
  { key: 'demo', label: 'Try a demo star', Icon: Orbit },
  { key: 'kic', label: 'Kepler star ID', Icon: Telescope },
  { key: 'csv', label: 'Upload your data', Icon: FileUp },
];

export default function AnalyzePage({ status }) {
  const [tab, setTab] = useState('demo');
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const workflow = useRef(null);

  async function run(job, info) {
    setError(null);
    setBusy(info);
    try {
      setAnalysis(await job());
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  }
  const quick = { title: 'Analyzing…', hint: 'Cleaning the data, folding it on the orbit and scoring it.' };
  const onDemo = (d) => run(() => analyze({ source: 'demo', demo_id: d.id }), { ...quick, title: `Analyzing ${d.name.replace(/^Synthetic \d+: /, '')}…` });
  const onKic = (body) => run(() => analyze(body), { title: 'Fetching the Kepler light curve…', hint: 'Downloading from NASA\'s MAST archive can take 30–90 seconds the first time. It is saved afterwards, so repeats are instant.' });
  const onCsv = (file, p) => run(() => analyzeCsv(file, p), quick);

  if (analysis) {
    return (
      <>
        {busy && <LoadingOverlay {...busy} />}
        <Results analysis={analysis} status={status} onReset={() => { setAnalysis(null); setError(null); }} />
      </>
    );
  }
  return (
    <>
      {busy && <LoadingOverlay {...busy} />}
      <section className="hero">
        <div className="container hero__grid">
          <div className="fade-in">
            <span className="eyebrow"><Telescope size={14} /> Kepler transit vetting</span>
            <h1>Is that dip in starlight <span className="gradient-text">a planet?</span></h1>
            <p className="hero__lead">
              When a planet passes in front of its star, the star dims slightly. ExoScope AI looks at that dip and tells you
              how <strong>planet-like</strong> it appears, using a neural network trained on Kepler data. No account and no setup needed.
            </p>
            <div className="row" style={{ marginTop: 22 }}>
              <button type="button" className="btn btn--primary btn--lg" onClick={() => { setTab('demo'); workflow.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }}>
                Try a demo star
              </button>
              <a className="btn btn--ghost btn--lg" href="#/guide">How it works</a>
            </div>
            <div className="hero__chips">
              <span className="chip">Checks known signals</span><span className="chip">Never claims discoveries</span><span className="chip">Explains every result</span>
            </div>
          </div>
          <Suspense fallback={<div className="hero__canvas" />}><HeroScene /></Suspense>
        </div>
      </section>

      <section className="container section" ref={workflow} style={{ scrollMarginTop: 120 }}>
        <Stepper current={0} />
        <div className="tabs" role="tablist" aria-label="How do you want to start?">
          {TABS.map(({ key, label, Icon }) => (
            <button key={key} role="tab" className="tab" aria-selected={tab === key} onClick={() => { setTab(key); setError(null); }}>
              <Icon size={18} /> {label}
            </button>
          ))}
        </div>
        {error && <div style={{ marginTop: 18 }}><Alert kind="error" title="That didn't work">{error}</Alert></div>}
        <div className="card" style={{ marginTop: 18 }} role="tabpanel">
          {tab === 'demo' && <DemoPicker onPick={onDemo} />}
          {tab === 'kic' && <KicForm onAnalyze={onKic} />}
          {tab === 'csv' && <UploadForm onAnalyze={onCsv} />}
        </div>
        <p className="faint" style={{ marginTop: 16 }}>
          ExoScope AI vets <em>known</em> transit signals. It does not search the sky for new planets.
        </p>
      </section>
    </>
  );
}
