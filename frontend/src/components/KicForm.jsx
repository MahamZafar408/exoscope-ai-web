import { useState } from 'react';
import { Search, Telescope } from 'lucide-react';
import { getKoi } from '../lib/api';
import Alert from './Alert';
import Help from './Help';
import ParamFields, { paramsValid } from './ParamFields';

const dispositionTone = { CONFIRMED: 'ok', CANDIDATE: 'info', 'FALSE POSITIVE': 'bad' };

export default function KicForm({ onAnalyze }) {
  const [kic, setKic] = useState('');
  const [state, setState] = useState({ phase: 'idle' }); // idle | loading | done | error
  const [selected, setSelected] = useState(null);
  const [manual, setManual] = useState(false);
  const [params, setParams] = useState({ period: '', t0: '', duration: '' });

  async function lookup(value = kic) {
    const id = value.trim();
    if (!id) return;
    if (!/^\d{1,9}$/.test(id)) {
      setSelected(null);
      setManual(false);
      setState({ phase: 'invalid', message: 'A KIC ID is a whole number, for example 11904151.' });
      return;
    }
    setState({ phase: 'loading' });
    setSelected(null);
    setManual(false);
    try {
      const res = await getKoi(id);
      setState({ phase: 'done', ...res });
      if (res.entries.length === 1) setSelected(res.entries[0].koi_name);
      if (res.entries.length === 0) setManual(true);
    } catch (e) {
      setState({ phase: 'error', message: e.message });
    }
  }

  const entries = state.phase === 'done' ? state.entries : [];
  const showManual = manual || state.phase === 'error' || (state.phase === 'done' && entries.length === 0);
  const canGo = ['done', 'error'].includes(state.phase) && (showManual ? paramsValid(params) : !!selected);

  function go() {
    const base = { source: 'kic', kic: state.kic ? String(state.kic) : kic.trim() };
    onAnalyze(showManual
      ? { ...base, period_days: Number(params.period), t0: Number(params.t0), duration_hours: Number(params.duration) }
      : { ...base, koi_name: selected });
  }

  return (
    <div className="stack">
      <p style={{ margin: 0 }}>
        Enter the number of a star observed by NASA&apos;s Kepler telescope (its <strong>KIC ID</strong>). We look up its known transit signal,
        download its brightness measurements, and check it.
      </p>
      <div className="field" style={{ maxWidth: 520 }}>
        <label htmlFor="kic">Kepler star ID (KIC)<Help label="What is a KIC ID?">A number from the Kepler Input Catalog that identifies a star, for example 11904151.</Help></label>
        <div className="row" style={{ flexWrap: 'nowrap' }}>
          <input id="kic" className="input" inputMode="numeric" placeholder="e.g. 11904151" value={kic}
            onChange={(e) => setKic(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && lookup()} />
          <button type="button" className="btn" onClick={() => lookup()} disabled={!kic.trim() || state.phase === 'loading'}>
            {state.phase === 'loading' ? <span className="spinner-sm" /> : <Search size={18} />} Look up
          </button>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <span className="hint">Try an example:</span>
          <button type="button" className="chip" onClick={() => { setKic('11904151'); lookup('11904151'); }}>11904151 (Kepler-10)</button>
        </div>
      </div>

      {state.phase === 'invalid' && <Alert kind="error">{state.message}</Alert>}
      {state.phase === 'error' && <Alert kind="error">{state.message}</Alert>}
      {state.phase === 'done' && entries.length === 0 && (
        <Alert kind="warn" title={`KIC ${state.kic} is not in the list of known transit signals`}>
          This tool checks signals that are already known, so it needs a period, epoch and duration. Enter them below if you have them.
        </Alert>
      )}

      {entries.length > 0 && (
        <div className="stack">
          <div className="label">{entries.length > 1 ? 'This star has several known signals. Pick one:' : 'Known signal found:'}</div>
          <div className="grid" role="radiogroup" aria-label="Known signals for this star">
            {entries.map((e) => (
              <button key={e.koi_name} type="button" role="radio" aria-checked={selected === e.koi_name && !manual}
                className="option" onClick={() => { setSelected(e.koi_name); setManual(false); }}>
                <span className="option__radio" />
                <span style={{ flex: 1 }}>
                  <strong>{e.koi_name}</strong>{e.kepler_name ? ` · ${e.kepler_name}` : ''}
                  <br /><span className="muted">Period {e.period_days.toFixed(4)} d · duration {e.duration_hours.toFixed(2)} h</span>
                </span>
                <span className={`badge badge--${dispositionTone[e.disposition] || 'info'}`} title="NASA archive disposition">{e.disposition}</span>
              </button>
            ))}
          </div>
          <label className="row" style={{ cursor: 'pointer', gap: 8 }}>
            <input type="checkbox" checked={manual} onChange={(e) => setManual(e.target.checked)} /> Enter the transit details by hand instead
          </label>
        </div>
      )}

      {showManual && ['done', 'error'].includes(state.phase) && <ParamFields values={params} onChange={setParams} idPrefix="kic" />}

      <div className="row">
        <button type="button" className="btn btn--primary btn--lg" disabled={!canGo} onClick={go}>
          <Telescope size={20} /> Fetch light curve &amp; analyze
        </button>
        <span className="hint">First download takes 30–90 seconds, then it is saved for next time.</span>
      </div>
    </div>
  );
}
