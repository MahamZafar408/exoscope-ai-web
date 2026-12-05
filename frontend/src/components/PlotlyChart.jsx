import { useEffect, useRef, useState } from 'react';

const FONT = { color: '#c9d8f5', family: 'Inter, "Segoe UI", system-ui, sans-serif', size: 13 };
const GRID = 'rgba(120,160,255,0.14)';

/** Apply the site theme to a server-built Plotly figure (titles are shown by the page). */
function themed(fig) {
  const axis = (a = {}) => ({
    ...a, gridcolor: GRID, zerolinecolor: 'rgba(120,160,255,0.3)', linecolor: 'rgba(120,160,255,0.3)',
    tickfont: { color: '#9db3d9' }, title: a.title ? { ...(typeof a.title === 'string' ? { text: a.title } : a.title), font: { color: '#c9d8f5' } } : a.title,
  });
  const layout = {
    ...fig.layout,
    title: undefined,
    height: 430,
    autosize: true,
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    font: FONT,
    margin: { l: 70, r: 24, t: 28, b: 60 },
    xaxis: axis(fig.layout.xaxis),
    yaxis: axis(fig.layout.yaxis),
    legend: { ...fig.layout.legend, font: { color: '#c9d8f5' }, y: 1.08 },
    hoverlabel: { bgcolor: '#0b1a45', bordercolor: '#3b82f6', font: { color: '#fff' } },
  };
  return { data: fig.data, layout };
}

export default function PlotlyChart({ figure }) {
  const ref = useRef(null);
  const plotly = useRef(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let cancelled = false;
    import('plotly.js-cartesian-dist-min').then((m) => {
      if (cancelled) return;
      plotly.current = m.default || m;
      setReady(true);
    });
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!ready || !ref.current) return undefined;
    const el = ref.current;
    const { data, layout } = themed(figure);
    plotly.current.react(el, data, layout, { responsive: true, displaylogo: false, displayModeBar: 'hover' });
    const ro = new ResizeObserver(() => plotly.current && plotly.current.Plots.resize(el));
    ro.observe(el);
    return () => { ro.disconnect(); plotly.current.purge(el); };
  }, [ready, figure]);

  return (
    <div className="chart-box">
      {!ready && <div className="chart-box__loading">Loading chart…</div>}
      <div ref={ref} />
    </div>
  );
}
