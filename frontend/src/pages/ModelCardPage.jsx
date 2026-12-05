import { useEffect, useState } from 'react';
import { BarChart3, Database } from 'lucide-react';
import { getModelCard } from '../lib/api';
import { fmt, pct } from '../lib/format';
import Alert from '../components/Alert';
import PlotlyChart from '../components/PlotlyChart';

export default function ModelCardPage() {
  const [card, setCard] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => { getModelCard().then(setCard).catch((e) => setError(e.message)); }, []);

  return (
    <div className="container">
      <div className="page-head fade-in">
        <span className="eyebrow"><BarChart3 size={14} /> Model card</span>
        <h1>About the <span className="gradient-text">model</span></h1>
        <p>Everything shown here is read from the model&apos;s own files, so nothing is invented.</p>
      </div>
      <section className="section stack">
        {error && <Alert kind="error">{error}</Alert>}
        {!card && !error && <p className="muted">Loading…</p>}
        {card && !card.trained && (
          <div className="card empty">
            <Database size={44} />
            <h2>No trained model loaded</h2>
            <p>Add <code>model.pt</code>, <code>config.json</code> and <code>metrics.json</code> to <code>models/best_model/</code> and restart the server to see performance numbers here.</p>
          </div>
        )}
        {card?.trained && <Trained card={card} />}
      </section>
    </div>
  );
}

function Trained({ card }) {
  const m = card.metrics;
  return (
    <>
      <div className="grid grid--3">
        <div className="card stat-big"><div className="stat-big__value">{fmt(m.pr_auc)}</div><div className="stat-big__label">PR-AUC</div></div>
        <div className="card stat-big"><div className="stat-big__value">{pct(m.precision)}</div><div className="stat-big__label">Planet precision</div></div>
        <div className="card stat-big"><div className="stat-big__value">{pct(m.recall)}</div><div className="stat-big__label">Planet recall</div></div>
      </div>
      <div className="card">
        <h3>Details</h3>
        <dl className="kv">
          <dt>Version</dt><dd>{card.version}</dd>
          {(m.trained_at || card.config.trained_at) && (<><dt>Trained</dt><dd>{m.trained_at || card.config.trained_at}</dd></>)}
          {(m.dataset || card.config.trained_on) && (<><dt>Dataset</dt><dd>{m.dataset || card.config.trained_on}</dd></>)}
          {m.split_strategy && (<><dt>Split strategy</dt><dd>{m.split_strategy}</dd></>)}
          {m.roc_auc != null && (<><dt>ROC-AUC</dt><dd>{fmt(m.roc_auc)}</dd></>)}
          {m.f1 != null && (<><dt>F1</dt><dd>{fmt(m.f1)}</dd></>)}
          {m.n_train != null && (<><dt>Train / val / test</dt><dd>{m.n_train} / {m.n_val} / {m.n_test}</dd></>)}
        </dl>
      </div>
      <div className="grid grid--2">
        {card.charts.confusion && <div className="card"><h3>Confusion matrix</h3><PlotlyChart figure={card.charts.confusion} /></div>}
        {card.charts.roc && <div className="card"><h3>ROC curve</h3><PlotlyChart figure={card.charts.roc} /></div>}
        {card.charts.pr && <div className="card"><h3>Precision-recall curve</h3><PlotlyChart figure={card.charts.pr} /></div>}
      </div>
    </>
  );
}
