import { Brain, Eraser, Layers, ListChecks, Telescope } from 'lucide-react';

const STEPS = [
  { Icon: Telescope, title: 'Pick a star with a known dip', text: 'Choose a demo, a Kepler star ID, or your own data, plus the timing of a transit that has already been spotted.' },
  { Icon: Eraser, title: 'Clean the measurements', text: 'Slow brightness drifts are removed (carefully avoiding the transits) so only sudden dips stand out.' },
  { Icon: Layers, title: 'Fold and zoom', text: 'All orbits are stacked on top of each other and also zoomed in on the dip, giving the model two views to study.' },
  { Icon: Brain, title: 'The model scores it', text: 'A neural network trained on Kepler examples gives a score from 0 to 1 and a plain label: likely candidate, likely false positive, or inconclusive.' },
];

const TERMS = [
  ['Transit', 'A small, temporary dip in a star\'s brightness when something passes in front of it.'],
  ['Light curve', 'A record of how bright a star is over time.'],
  ['Period', 'The time between one transit and the next, in days.'],
  ['Epoch (t0)', 'The time at the middle of one transit. Kepler uses BKJD days (BJD minus 2454833).'],
  ['Duration', 'How long a single transit lasts, in hours.'],
  ['KIC ID / KOI', 'A KIC ID names a Kepler star. A KOI ("Kepler Object of Interest") is a star with a spotted signal worth checking.'],
  ['Folded view', 'All orbits stacked together so repeated dips line up.'],
  ['False positive', 'A signal that looks like a planet but is caused by something else, like two stars eclipsing each other.'],
  ['Model score', 'The model\'s raw 0–1 output. It ranks how planet-like a signal looks; it is not a calibrated probability.'],
];

export default function GuidePage() {
  return (
    <div className="container">
      <div className="page-head fade-in">
        <span className="eyebrow"><ListChecks size={14} /> Guide</span>
        <h1>How <span className="gradient-text">ExoScope AI</span> works</h1>
        <p>A short, jargon-free tour. You do not need to know astronomy to use the tool.</p>
      </div>
      <section className="section grid grid--2" style={{ gap: 26 }}>
        {STEPS.map(({ Icon, title, text }, i) => (
          <div key={title} className="card step-card card--hover">
            <span className="step-card__num">{i + 1}</span>
            <h3><span className="card__icon"><Icon size={22} /></span>{title}</h3>
            <p style={{ margin: 0 }}>{text}</p>
          </div>
        ))}
      </section>
      <section className="section grid grid--2">
        <div className="card">
          <h2>What it can and cannot do</h2>
          <ul className="list-check">
            <li><ListChecks size={18} /> It checks how planet-like a <strong>known</strong> signal looks.</li>
            <li><ListChecks size={18} /> It never says a planet has been found or confirmed. Only people and follow-up observations can do that.</li>
            <li><ListChecks size={18} /> It works with Kepler data only (not TESS).</li>
          </ul>
        </div>
        <div className="card">
          <h2>Glossary</h2>
          <dl className="glossary" style={{ margin: 0 }}>
            {TERMS.map(([t, d]) => (<div key={t}><dt>{t}</dt><dd>{d}</dd></div>))}
          </dl>
        </div>
      </section>
    </div>
  );
}
