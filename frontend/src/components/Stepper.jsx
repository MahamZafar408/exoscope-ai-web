import { Check } from 'lucide-react';

const STEPS = ['Choose a star', 'Check the settings', 'Read the verdict'];

export default function Stepper({ current }) {
  return (
    <ol className="stepper" style={{ listStyle: 'none', padding: 0 }} aria-label="Progress">
      {STEPS.map((label, i) => {
        const state = i < current ? 'done' : i === current ? 'active' : '';
        return (
          <li key={label} style={{ display: 'contents' }}>
            <div className={`step ${state ? `step--${state}` : ''}`} aria-current={state === 'active' ? 'step' : undefined}>
              <span className="step__dot">{state === 'done' ? <Check size={16} /> : i + 1}</span>
              <span>{label}</span>
            </div>
            {i < STEPS.length - 1 && <span className="step__line" aria-hidden="true" />}
          </li>
        );
      })}
    </ol>
  );
}
