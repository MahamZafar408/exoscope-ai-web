import { useCallback, useRef, useState } from 'react';
import { Download, FileText, Sparkles, Upload } from 'lucide-react';
import { exampleCsvUrl, inspectCsv, runBls } from '../lib/api';
import Alert from './Alert';
import ParamFields, { paramsValid } from './ParamFields';

export default function UploadForm({ onAnalyze }) {
  const input = useRef(null);
  const [file, setFile] = useState(null);
  const [info, setInfo] = useState(null); // {ok, summary|message}
  const [over, setOver] = useState(false);
  const [params, setParams] = useState({ period: '', t0: '', duration: '' });
  const [bls, setBls] = useState({ phase: 'idle' });

  const choose = useCallback(async (f) => {
    if (!f) return;
    setFile(f);
    setInfo({ phase: 'checking' });
    setBls({ phase: 'idle' });
    try {
      setInfo({ phase: 'ok', summary: await inspectCsv(f) });
    } catch (e) {
      setInfo({ phase: 'error', message: e.message });
    }
  }, []);

  async function suggest() {
    setBls({ phase: 'running' });
    try {
      setBls({ phase: 'done', result: await runBls(file) });
    } catch (e) {
      setBls({ phase: 'error', message: e.message });
    }
  }
  const accept = () => setParams({
    period: String(+bls.result.period_days.toFixed(5)),
    t0: String(+bls.result.t0.toFixed(5)),
    duration: String(+bls.result.duration_hours.toFixed(3)),
  });
  const ready = info?.phase === 'ok' && paramsValid(params);

  return (
    <div className="stack">
      <p style={{ margin: 0 }}>
        Upload a CSV file of brightness measurements with columns <code>time</code> (in days), <code>flux</code> and optionally <code>flux_err</code>.
        Files are checked in memory and never saved. Maximum size 10 MB.{' '}
        <a href={exampleCsvUrl('demo_01')}><Download size={14} style={{ verticalAlign: '-2px' }} /> Download an example file</a>
      </p>

      <div
        className={`dropzone${over ? ' dropzone--over' : ''}`} role="button" tabIndex={0}
        onClick={() => input.current?.click()} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && input.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); choose(e.dataTransfer.files?.[0]); }}
      >
        <Upload size={34} />
        <p><strong>{file ? file.name : 'Drag a CSV file here, or click to browse'}</strong></p>
        <p className="hint">{file ? `${(file.size / 1024).toFixed(0)} KB` : '.csv · up to 10 MB'}</p>
        <input ref={input} type="file" accept=".csv,text/csv" hidden onChange={(e) => choose(e.target.files?.[0])} />
      </div>

      {info?.phase === 'checking' && <p className="muted"><span className="spinner-sm" /> Checking your file…</p>}
      {info?.phase === 'error' && <Alert kind="error" title="This file can't be used yet">{info.message}</Alert>}
      {info?.phase === 'ok' && (
        <div className="stack">
          <Alert kind="ok" title="File looks good">
            {info.summary.n_points.toLocaleString()} data points covering {info.summary.span_days.toFixed(1)} days
            (time {info.summary.t_start.toFixed(2)} to {info.summary.t_end.toFixed(2)}).
          </Alert>
          {info.summary.notes.map((n) => <Alert key={n} kind="info">{n}</Alert>)}

          <h3 style={{ marginTop: 24 }}><FileText size={20} /> Describe the transit you want checked</h3>
          <p style={{ margin: 0 }}>This tool checks a transit signal you already know about. Fill in its timing:</p>
          <ParamFields values={params} onChange={setParams} idPrefix="csv" />

          <div className="card" style={{ background: 'rgba(8,20,56,.5)' }}>
            <div className="row row--between">
              <div>
                <strong>Don&apos;t know the timing?</strong> <span className="badge badge--warn">Experimental</span>
                <p className="hint" style={{ margin: '4px 0 0' }}>We can search your data for repeating dips. It can lock onto the wrong period, so double-check it.</p>
              </div>
              <button type="button" className="btn" onClick={suggest} disabled={bls.phase === 'running'}>
                {bls.phase === 'running' ? <span className="spinner-sm" /> : <Sparkles size={18} />} Suggest values
              </button>
            </div>
            {bls.phase === 'error' && <div style={{ marginTop: 12 }}><Alert kind="error">{bls.message}</Alert></div>}
            {bls.phase === 'done' && (
              <div className="row" style={{ marginTop: 14 }}>
                <span className="chip">Period {bls.result.period_days.toFixed(4)} d</span>
                <span className="chip">Epoch {bls.result.t0.toFixed(4)}</span>
                <span className="chip">Duration {bls.result.duration_hours.toFixed(2)} h</span>
                <button type="button" className="btn btn--sm btn--primary" onClick={accept}>Use these values</button>
              </div>
            )}
          </div>
        </div>
      )}

      <div className="row">
        <button type="button" className="btn btn--primary btn--lg" disabled={!ready} onClick={() => onAnalyze(file, params)}>
          Analyze my light curve
        </button>
        {!ready && <span className="hint">{!file ? 'Choose a file first.' : info?.phase !== 'ok' ? 'Fix the file problem above.' : 'Fill in all three timing values.'}</span>}
      </div>
    </div>
  );
}
