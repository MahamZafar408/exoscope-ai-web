import Help from './Help';

const FIELDS = [
  {
    key: 'period', label: 'Orbital period', unit: 'days', placeholder: 'e.g. 3.5225',
    help: 'How long the planet takes to go around its star once. Transits repeat at this interval.',
  },
  {
    key: 't0', label: 'First transit time (epoch)', unit: 'same time system as your data', placeholder: 'e.g. 134.452',
    help: 'The time of the middle of any one transit. For Kepler data use BKJD (BJD minus 2454833).',
  },
  {
    key: 'duration', label: 'Transit duration', unit: 'hours', placeholder: 'e.g. 3.0',
    help: 'How long one transit lasts, from the star starting to dim until it is back to normal.',
  },
];

export const paramsValid = (v) => FIELDS.every((f) => v[f.key] !== '' && Number.isFinite(Number(v[f.key])))
  && Number(v.period) > 0 && Number(v.duration) > 0;

export default function ParamFields({ values, onChange, idPrefix = 'p' }) {
  return (
    <div className="grid grid--3">
      {FIELDS.map((f) => {
        const bad = values[f.key] !== '' && (!Number.isFinite(Number(values[f.key])) || ((f.key === 'period' || f.key === 'duration') && Number(values[f.key]) <= 0));
        return (
          <div className="field" key={f.key}>
            <label htmlFor={`${idPrefix}-${f.key}`}>{f.label}<Help label={`About ${f.label}`}>{f.help}</Help></label>
            <input
              id={`${idPrefix}-${f.key}`} className={`input${bad ? ' input--invalid' : ''}`} inputMode="decimal"
              placeholder={f.placeholder} value={values[f.key]} aria-invalid={bad}
              onChange={(e) => onChange({ ...values, [f.key]: e.target.value })}
            />
            <span className="hint">{f.unit}</span>
          </div>
        );
      })}
    </div>
  );
}
