export const fmt = (v, digits = 3) => (v === null || v === undefined || Number.isNaN(v) ? '—' : Number(v).toFixed(digits));
export const pct = (v, digits = 1) => (v === null || v === undefined ? '—' : `${(v * 100).toFixed(digits)}%`);
export const kindLabel = {
  planet: 'Planet-like signal',
  eclipsing_binary: 'Eclipsing-binary-like',
  none: 'No transit present',
  systematics: 'Instrument-noise-like',
};
