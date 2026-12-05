---
title: ExoScope AI
emoji: 🔭
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# ExoScope AI 🔭

A **vetting tool** for Kepler planet candidates. You give it a star and a known transit
period/epoch; it flattens and phase-folds the light curve and a two-branch 1D CNN scores how
planet-like the signal looks. It is **not** a discovery system, and a score is never a
confirmation: results are labelled *Likely planet candidate*, *Likely false positive* or
*Inconclusive*.

> Until you add `models/best_model/model.pt` the app runs in **DEMO MODE** with an
> untrained placeholder scorer (a permanent red banner says so).

![ExoScope AI home](docs/screenshot.png)
![ExoScope AI results](docs/screenshot-results.png)

## Two ways to run it

| | Command | Open |
|---|---|---|
| **Web app** (React + 3D, beginner-friendly) | `python run_web.py` | http://localhost:8000 |
| Streamlit app (original) | `streamlit run app/streamlit_app.py` | http://localhost:8501 |

Both use the same `src/exoscope/` package. The web app is a FastAPI server (`api/`) that serves
the pre-built React frontend (`frontend/dist/`), so **you do not need Node.js to run it**.

## Quick start (VS Code)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
make install            # or: pip install -r requirements-dev.txt && pip install -e .
make demo-data          # only if data/demo/ is empty (10 synthetic stars are bundled)
python run_web.py       # web app: opens http://localhost:8000 (or: make web)
make run                # Streamlit app (or press F5 -> "Streamlit: ExoScope AI")
make test lint
```

Python 3.11 is the target (3.12 also works). The first Kepler-ID lookup downloads the KOI table
(a few MB) from the NASA Exoplanet Archive and the light curve from MAST (30-90 s, cached in
`data/cache/`). Demo stars and CSV upload work offline.

## Web app

- **Made for newcomers:** a 3-step flow (choose a star, check the settings, read the verdict),
  one-click demo stars, plain-English explanations under every chart, "?" tooltips for jargon,
  drag-and-drop upload with instant file checks, and a glossary on the *How it works* page.
- **3D:** a live starfield, a hero scene, and an orbit viewer for every result. The viewer is built
  from the star's own period, transit duration and measured dip depth, slows down during the
  transit, and shows the matching brightness curve. It is an illustration, not to scale.
- **Same rules as before:** labels are only *Likely planet candidate / Likely false positive /
  Inconclusive*, the red DEMO MODE banner cannot be dismissed, and performance numbers come only
  from `metrics.json`.

API (all under `/api`): `status`, `demos`, `demos/{id}/csv`, `koi/{kic}`, `analyze`,
`analyze/csv`, `csv/inspect`, `bls`, `explain/{id}`, `report/{id}`, `model-card`.
Interactive docs: http://localhost:8000/docs.

### Changing the frontend

Needs Node 20+. Source is in `frontend/src` (React + plain CSS in `styles/`, Three.js in `three/`).

```bash
cd frontend
npm install
npm run dev      # hot reload at http://localhost:5173 (proxies /api to :8000; run `make web-dev` too)
npm run build    # writes frontend/dist, which FastAPI serves
```

## Features

- **Analyze:** demo stars, Kepler KIC ID (KOI lookup, multi-KOI picker, MAST download), or CSV
  upload (`time`, `flux`, optional `flux_err`; validation with specific errors); experimental
  BLS period estimate; four Plotly charts; data-quality warnings; Captum Integrated Gradients
  on demand; NASA archive disposition next to the model output; JSON download.
- **Model Card / Limitations** pages. The Model Card shows only what `metrics.json` contains.

## Architecture

```mermaid
flowchart LR
  React[React + Three.js frontend/] -->|/api| API[FastAPI api/]
  API --> IO
  UI[Streamlit app/] --> IO[io.py CSV + demo]
  UI --> KOI[koi.py KOI table]
  UI --> F[fetch.py MAST + cache]
  IO & F --> P[preprocess.py make_views]
  P --> I[inference.py load / predict / label]
  I --> M[model.py TwoBranchCNN]
  I --> X[explain.py Captum IG]
  P & I & X --> PL[plots.py Plotly]
  PL --> UI
```

All logic lives in `src/exoscope/` (no Streamlit or FastAPI imports there), so both UIs share it. Constants live in `config.py` and the model's `config.json`.

## Plugging in your trained model

1. Put `model.pt`, `config.json`, `metrics.json` (and optionally `calibration.json`) in
   `models/best_model/`; see `models/best_model/README.md` for formats.
2. Replace the internals of `exoscope.preprocess.make_views` with your Phase 3 pipeline
   (keep the signature) so training and serving match.
3. Make sure `src/exoscope/model.py` matches the architecture you trained.

## Deploy to Hugging Face Spaces

Create a Space with the **Docker** SDK, push this repo (this README's front matter sets
`app_port: 7860`). The container serves the React web app; `frontend/dist/` is committed so the
image needs no Node. Large weights: use Git LFS for `model.pt`.

```bash
docker build -t exoscope-ai . && docker run --rm -p 7860:7860 exoscope-ai
```

## Notes and assumptions

- Bundled demo stars are **synthetic** (generated by `scripts/make_demo_data.py`), not real
  Kepler stars, and carry no NASA disposition.
- Flattening is implemented with SciPy (Savitzky-Golay, transit-masked) to mirror
  `lightkurve.flatten`, so serving needs no lightkurve import (it is only used for MAST downloads).
- Calibration is read from JSON (no pickles), so scikit-learn is not imported at runtime.
- `koi_score` and `koi_fpflag_*` are never requested or read.

## Screenshots

`docs/screenshot*.png` were captured from the running web app in demo mode.
