import { useEffect, useState } from 'react';

export default function LoadingOverlay({ title, hint }) {
  const [secs, setSecs] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setSecs((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="overlay" role="alertdialog" aria-live="polite" aria-label={title}>
      <div className="card overlay__card fade-in">
        <div className="orbit-spinner" aria-hidden="true">
          <div className="orbit-spinner__star" />
          <div className="orbit-spinner__ring"><div className="orbit-spinner__planet" /></div>
        </div>
        <h2 style={{ fontSize: '1.3rem' }}>{title}</h2>
        <p>{hint}</p>
        <p className="faint" style={{ margin: 0 }}>{secs}s elapsed</p>
      </div>
    </div>
  );
}
