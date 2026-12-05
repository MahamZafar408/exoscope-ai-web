import { CircleCheck, CircleHelp, CircleX } from 'lucide-react';
import { fmt } from '../lib/format';
import Gauge from './Gauge';
import Help from './Help';

const COPY = {
  candidate: {
    Icon: CircleCheck,
    text: 'The model thinks this dip in starlight looks like a transit caused by a planet. This is a screening result, so it still needs follow-up before anyone treats it as a planet.',
  },
  false_positive: {
    Icon: CircleX,
    text: 'The model thinks this signal looks more like something else, such as a pair of eclipsing stars, instrument noise or no real transit at all.',
  },
  inconclusive: {
    Icon: CircleHelp,
    text: 'The score sits too close to the decision line for the model to commit either way. Treat this as "unclear" and look at the charts below.',
  },
};

export default function VerdictCard({ analysis }) {
  const p = analysis.prediction;
  const { Icon, text } = COPY[p.label_key];
  return (
    <section className={`card verdict verdict--${p.label_key} fade-in`} aria-labelledby="verdict-title">
      <div className="verdict__head">
        <div className="verdict__icon"><Icon size={30} /></div>
        <div>
          <p className="faint" style={{ margin: 0, fontWeight: 650 }}>RESULT FOR {analysis.source.toUpperCase()}</p>
          <h2 id="verdict-title" className="verdict__label">{p.label}</h2>
        </div>
      </div>
      <p style={{ position: 'relative', maxWidth: 760, marginBottom: 4 }}>
        {text}
        {p.is_stub && ' (Demo mode: this score comes from a placeholder, so treat it as an illustration only.)'}
      </p>
      <Gauge score={p.score} threshold={p.threshold} band={p.band} kind={p.score_kind} />
      <div className="verdict__meta">
        <div className="stat">
          <div className="stat__label">{p.score_kind}
            <Help label="What is this score?">
              A number from 0 to 1 produced by the model. Higher means more planet-like. It is not a probability that a planet exists
              {p.score_kind === 'Model score' ? ' (it has not been calibrated).' : '.'}
            </Help>
          </div>
          <div className="stat__value">{fmt(p.score)}</div>
        </div>
        <div className="stat">
          <div className="stat__label">Decision line
            <Help label="What is the threshold?">Scores above the line (plus the amber band) are called candidates; scores below it are called false positives.</Help>
          </div>
          <div className="stat__value">{fmt(p.threshold, 2)} ± {fmt(p.band, 2)}</div>
        </div>
        <div className="stat">
          <div className="stat__label">Transits seen</div>
          <div className="stat__value">{analysis.n_transits_observed}</div>
        </div>
        <div className="stat">
          <div className="stat__label">Model version</div>
          <div className="stat__value" style={{ fontSize: '1.02rem' }}>{p.model_version}</div>
        </div>
      </div>
      <p className="faint" style={{ margin: '18px 0 0', position: 'relative' }}>{analysis.disclaimer}</p>
    </section>
  );
}
