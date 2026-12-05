import { Ban, Crosshair, Gauge, Image, ScanSearch, ShieldAlert, Telescope } from 'lucide-react';

const ITEMS = [
  { Icon: Telescope, title: 'Trained on Kepler labels only', text: 'The model learned from Kepler KOI labels, which are not a random sample of stars. It has not been tested on TESS or other telescopes.' },
  { Icon: Crosshair, title: 'Needs a known period and epoch', text: 'It does not search for transits. You must supply the timing of a signal that has already been spotted.' },
  { Icon: ScanSearch, title: 'It only sees brightness', text: 'Many false positives are caught by checks on where on the sky the dimming happens, or by contamination tests. A model that only sees brightness cannot see those clues.' },
  { Icon: Gauge, title: 'There is a performance ceiling', text: 'Even a good model makes mistakes on hard cases, so use its output to prioritise follow-up, not to settle a question.' },
  { Icon: Image, title: 'Scores are not calibrated probabilities', text: 'Unless the Model card says a score is "Calibrated", a score of 0.9 does not mean a 90% chance of being a planet.' },
  { Icon: Ban, title: 'Not for discovery claims', text: 'A result from this tool is a screening signal. It must never be reported as the discovery or confirmation of a planet.' },
  { Icon: ShieldAlert, title: 'Kepler only', text: 'Only Kepler long-cadence data is supported for star-ID lookups. Uploads must already be in days.' },
];

export default function LimitationsPage() {
  return (
    <div className="container">
      <div className="page-head fade-in">
        <span className="eyebrow"><ShieldAlert size={14} /> Honest limits</span>
        <h1>What this tool <span className="gradient-text">can&apos;t</span> do</h1>
        <p>Knowing the limits matters as much as the score. Please read these before relying on a result.</p>
      </div>
      <section className="section grid grid--2">
        {ITEMS.map(({ Icon, title, text }) => (
          <div key={title} className="card card--hover">
            <h3><span className="card__icon"><Icon size={22} /></span>{title}</h3>
            <p style={{ margin: 0 }}>{text}</p>
          </div>
        ))}
      </section>
    </div>
  );
}
