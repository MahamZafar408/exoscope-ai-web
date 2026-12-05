import { Suspense, lazy, useEffect, useState } from 'react';
import { ArrowLeft, Brain, Download, Info, Orbit as OrbitIcon, TriangleAlert } from 'lucide-react';
import { explain, reportUrl } from '../lib/api';
import { fmt } from '../lib/format';
import Alert from './Alert';
import PlotlyChart from './PlotlyChart';
import VerdictCard from './VerdictCard';

const OrbitViewer3D = lazy(() => import('../three/OrbitViewer3D'));

const TABS = [
  { key: 'raw', label: 'Raw brightness', title: 'Raw brightness over time',
    help: 'Each dot is one measurement of the star\'s brightness. Orange triangles mark when a transit should happen. Slow drifts up and down are normal and come from the star and the telescope.' },
  { key: 'flat', label: 'Cleaned', title: 'Cleaned (flattened) brightness',
    help: 'The slow drifts have been removed while protecting the transits, so only sudden dips remain. This is what the model really looks at.' },
  { key: 'global', label: 'Folded view', title: 'All orbits stacked (folded view)',
    help: 'Every orbit is laid on top of the others. A real repeating transit shows up as one dip at the centre (phase 0). Extra dips elsewhere can mean two stars eclipsing each other.' },
  { key: 'local', label: 'Close-up', title: 'Close-up of the dip',
    help: 'A zoom on the dip, in hours either side of the middle of the transit. A planet usually makes a flat-bottomed, U-shaped dip; V-shaped dips often come from eclipsing stars.' },
];

function Warnings({ items }) {
  if (!items.length) return null;
  return (
    <section className="stack" aria-label="Data-quality notes">
      {items.map((w) => (
        <Alert key={w} kind={w.startsWith('This is a synthetic') ? 'info' : 'warn'}>{w}</Alert>
      ))}
    </section>
  );
}

function ArchiveCompare({ analysis }) {
  if (!analysis.nasa_disposition) return null;
  const verdict = { agrees: ['ok', 'The model agrees with the archive'], disagrees: ['warn', 'The model differs from the archive'], inconclusive: ['info', 'The model is inconclusive here'] }[analysis.agreement];
  return (
    <section className="card" aria-labelledby="cmp-title">
      <h3 id="cmp-title"><Info size={20} /> Compared with NASA&apos;s own label</h3>
      <div className="compare">
        <div className="stat">
          <div className="stat__label">NASA archive disposition</div>
          <div className="stat__value">{analysis.nasa_disposition}</div>
          <span className="hint">{analysis.inputs.koi_name}</span>
        </div>
        <span className="compare__vs">vs</span>
        <div className="stat">
          <div className="stat__label">This model says</div>
          <div className="stat__value" style={{ fontSize: '1.1rem' }}>{analysis.prediction.label}</div>
        </div>
      </div>
      {verdict && <p style={{ margin: '14px 0 0' }}><span className={`badge badge--${verdict[0]}`}>{verdict[1]}</span></p>}
      <p className="hint" style={{ margin: '10px 0 0' }}>Archive labels come from the Kepler cumulative KOI table. A disagreement does not mean either side is wrong.</p>
    </section>
  );
}

function OrbitSection({ analysis }) {
  const o = analysis.orbit;
  return (
    <section aria-labelledby="orbit-title">
      <h2 id="orbit-title" style={{ display: 'flex', gap: 10, alignItems: 'center' }}><OrbitIcon size={26} /> The transit in 3D</h2>
      <div className="orbit">
        <Suspense fallback={<div className="orbit__stage" style={{ display: 'grid', placeItems: 'center' }}>Loading 3D view…</div>}>
          <OrbitViewer3D period={o.period_days} durationHours={o.duration_hours} depthPpm={o.depth_ppm} />
        </Suspense>
        <div className="card">
          <h3>What you are seeing</h3>
          <p>
            A planet circling its star. When it passes <em>in front</em>, it blocks a little starlight, and that tiny dip is the signal Kepler measured.
            The strip at the bottom shows the brightness an observer would see. The animation slows down during each transit so you can watch it. Drag to rotate, scroll to zoom.
          </p>
          <dl className="kv">
            <dt>Orbit length</dt><dd>{fmt(o.period_days, 3)} days</dd>
            <dt>Transit lasts</dt><dd>{fmt(o.duration_hours, 2)} hours</dd>
            <dt>Measured dip</dt><dd>{o.depth_ppm ? `${Math.round(o.depth_ppm).toLocaleString()} ppm (${(o.depth_ppm / 1e4).toFixed(2)}%)` : 'not measurable'}</dd>
          </dl>
          <p className="hint" style={{ marginTop: 14 }}>
            Illustration only: built from the timing and dip depth above. Sizes and distances are not to scale, and this is not evidence about the real system.
          </p>
        </div>
      </div>
    </section>
  );
}

function Charts({ analysis, status }) {
  const [tab, setTab] = useState('raw');
  const [explained, setExplained] = useState(null);
  const [state, setState] = useState({ phase: 'idle' });
  useEffect(() => { setExplained(null); setState({ phase: 'idle' }); setTab('raw'); }, [analysis.id]);

  async function run() {
    setState({ phase: 'loading' });
    try {
      setExplained(await explain(analysis.id));
      setState({ phase: 'done' });
      setTab('local');
    } catch (e) {
      setState({ phase: 'error', message: e.message });
    }
  }
  const current = TABS.find((t) => t.key === tab);
  const figure = explained && (tab === 'global' || tab === 'local') ? explained.charts[tab] : analysis.charts[tab];
  const stub = status?.is_stub;
  return (
    <section aria-labelledby="charts-title">
      <h2 id="charts-title">The data behind the verdict</h2>
      <div className="card">
        <div className="tabs" role="tablist" aria-label="Charts">
          {TABS.map((t) => (
            <button key={t.key} role="tab" className="tab" aria-selected={tab === t.key} onClick={() => setTab(t.key)}>{t.label}</button>
          ))}
        </div>
        <div className="chart-explain" style={{ marginTop: 16 }}><Info size={18} /><span><strong>{current.title}.</strong> {current.help}</span></div>
        <PlotlyChart figure={figure} />
        {explained && (tab === 'global' || tab === 'local') && (
          <div className="explain-note"><Brain size={18} style={{ flex: 'none', marginTop: 2, color: '#fb923c' }} />
            <span>Orange bars show how strongly each part of the view influenced the score. {analysis.explain_caption}</span></div>
        )}
      </div>

      <div className="card" style={{ marginTop: 18 }}>
        <div className="row row--between">
          <div style={{ maxWidth: 640 }}>
            <h3><Brain size={20} /> Why did the model say that?</h3>
            <p style={{ margin: 0 }}>
              {stub
                ? 'This needs a trained model. It is switched off in demo mode because the placeholder scorer is not a neural network.'
                : 'Highlight the parts of the folded view and close-up that pushed the score up or down.'}
            </p>
          </div>
          <button type="button" className="btn btn--primary" onClick={run} disabled={stub || state.phase === 'loading'}
            title={stub ? 'Disabled in demo mode' : undefined}>
            {state.phase === 'loading' ? <span className="spinner-sm" /> : <Brain size={18} />}
            {explained ? 'Recompute explanation' : 'Explain this prediction'}
          </button>
        </div>
        {state.phase === 'error' && <div style={{ marginTop: 12 }}><Alert kind="error">{state.message}</Alert></div>}
        {state.phase === 'done' && <div style={{ marginTop: 12 }}><Alert kind="ok">Done. The Folded view and Close-up charts now show the highlights.</Alert></div>}
      </div>
    </section>
  );
}

export default function Results({ analysis, status, onReset }) {
  return (
    <div className="container section results-grid fade-in">
      <div className="results-top">
        <button type="button" className="btn" onClick={onReset}><ArrowLeft size={18} /> Analyze another star</button>
        <a className="btn btn--ghost" href={reportUrl(analysis.id)} download><Download size={18} /> Download results (JSON)</a>
      </div>
      <VerdictCard analysis={analysis} />
      <Warnings items={analysis.warnings} />
      <ArchiveCompare analysis={analysis} />
      <OrbitSection analysis={analysis} />
      <Charts analysis={analysis} status={status} />
      <p className="faint" style={{ textAlign: 'center' }}><TriangleAlert size={14} style={{ verticalAlign: '-2px' }} /> {analysis.disclaimer}</p>
    </div>
  );
}
