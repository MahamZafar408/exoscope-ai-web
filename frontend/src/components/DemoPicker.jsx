import { useEffect, useState } from 'react';
import { ArrowRight, Orbit, Sparkles, Waves, CircleOff } from 'lucide-react';
import { getDemos } from '../lib/api';
import { kindLabel } from '../lib/format';
import Alert from './Alert';

const ICON = { planet: Orbit, eclipsing_binary: Sparkles, none: CircleOff, systematics: Waves };

export default function DemoPicker({ onPick }) {
  const [demos, setDemos] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    getDemos().then(setDemos).catch((e) => setError(e.message));
  }, []);
  if (error) return <Alert kind="error">{error}</Alert>;
  if (!demos) return <p className="muted">Loading demo stars…</p>;
  return (
    <div className="stack">
      <p style={{ margin: 0 }}>
        New here? Click any card to see a full analysis in seconds. These demo stars come with the app, so they <strong>work offline</strong>.
        They are labelled with the NASA archive disposition (or how they were built, for synthetic ones), which makes it easy to compare with the model's verdict.
      </p>
      <div className="grid grid--auto">
        {demos.map((d) => {
          const Icon = ICON[d.kind] || Orbit;
          return (
            <button key={d.id} type="button" className="card card--hover demo-card" onClick={() => onPick(d)}>
              <div className="row"><span className="card__icon"><Icon size={22} /></span><h3>{d.name.replace(/^Synthetic \d+: /, '')}</h3></div>
              <p>{d.description}</p>
              <div className="demo-card__meta">
                <span className="chip">{kindLabel[d.kind] || d.kind}</span>
                <span className="chip">every {d.period_days} d</span>
              </div>
              <span className="demo-card__cta">Analyze this star <ArrowRight size={16} /></span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
