/** Thin fetch wrapper. Every failure becomes an Error with a message safe to show to users. */

// In production, VITE_API_BASE is your Hugging Face Space URL. Locally it is empty,
// so requests go to /api and the Vite proxy / FastAPI server handles them.
const BASE = `${(import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')}/api`;

async function request(path, options) {
  let res;
  try {
    res = await fetch(`${BASE}${path}`, options);
  } catch {
    throw new Error("Can't reach the ExoScope server. Make sure it is running, then try again.");
  }
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* non-JSON response */
  }
  if (!res.ok) throw new Error(data?.detail || `The server returned an error (${res.status}).`);
  return data;
}

const json = (body) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

const form = (file, fields = {}) => {
  const fd = new FormData();
  fd.append('file', file);
  Object.entries(fields).forEach(([k, v]) => fd.append(k, String(v)));
  return { method: 'POST', body: fd };
};

export const getStatus = () => request('/status');
export const getDemos = () => request('/demos');
export const getKoi = (kic) => request(`/koi/${encodeURIComponent(kic)}`);
export const analyze = (body) => request('/analyze', json(body));
export const analyzeCsv = (file, p) =>
  request('/analyze/csv', form(file, { period_days: p.period, t0: p.t0, duration_hours: p.duration }));
export const inspectCsv = (file) => request('/csv/inspect', form(file));
export const runBls = (file) => request('/bls', form(file));
export const explain = (id) => request(`/explain/${id}`, { method: 'POST' });
export const getModelCard = () => request('/model-card');
export const reportUrl = (id) => `${BASE}/report/${id}`;
export const exampleCsvUrl = (demoId) => `${BASE}/demos/${demoId}/csv`;