# ExoScope AI frontend

React 18 + Vite, plain CSS (`src/styles`), Three.js (`src/three`), Plotly (charts are built
server-side and themed in `components/PlotlyChart.jsx`).

```
src/
  lib/          api client, hash router, formatting
  components/   Navbar, DemoPicker, KicForm, UploadForm, VerdictCard, Gauge, Results, ...
  pages/        Analyze, Guide, ModelCard, Limitations
  three/        Background3D (starfield), HeroScene, OrbitViewer3D
  styles/       theme.css (design tokens), base, layout, components, pages
```

`npm run dev` for hot reload (needs the API on :8000), `npm run build` to refresh `dist/`
(committed so the app runs without Node).
