import { fmt } from '../lib/format';

/** Score bar: red = false-positive zone, amber = inconclusive band, green = candidate zone. */
export default function Gauge({ score, threshold, band, kind }) {
  const lo = Math.max(0, threshold - band);
  const hi = Math.min(1, threshold + band);
  const left = `${Math.min(100, Math.max(0, score * 100))}%`;
  return (
    <div className="gauge">
      <div className="gauge__track" role="img" aria-label={`${kind} ${fmt(score)} on a scale from 0 to 1`}>
        <div className="gauge__zone--bad" style={{ width: `${lo * 100}%` }} />
        <div className="gauge__zone--mid" style={{ width: `${(hi - lo) * 100}%` }} />
        <div className="gauge__zone--ok" style={{ width: `${(1 - hi) * 100}%` }} />
      </div>
      <div className="gauge__marker" style={{ left }}>
        <span className="gauge__marker-val">{fmt(score)}</span>
        <span className="gauge__marker-tip" />
      </div>
      <div className="gauge__scale"><span>0 (looks unlike a planet)</span><span>1 (looks planet-like)</span></div>
      <div className="gauge__legend">
        <span><i style={{ background: '#fb7185' }} />Likely false positive</span>
        <span><i style={{ background: '#fbbf24' }} />Inconclusive (within ±{fmt(band, 2)} of {fmt(threshold, 2)})</span>
        <span><i style={{ background: '#34d399' }} />Likely planet candidate</span>
      </div>
    </div>
  );
}
