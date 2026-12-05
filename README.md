---
title: ExoScope AI
emoji: 🔭
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# 🔭 ExoScope AI

### AI-Powered Vetting of Kepler Exoplanet Candidates

**ExoScope AI** is an interactive machine learning application designed to evaluate known Kepler exoplanet candidates using their stellar light curves.

It combines astronomical data preprocessing, phase-folded transit analysis, and a two-branch 1D Convolutional Neural Network (CNN) to assess how closely an observed signal resembles a planetary transit.

The application provides interactive visualizations, data-quality insights, and model-based predictions through a modern web interface.

> **Important:** ExoScope AI is a candidate-vetting tool, not an autonomous planet-discovery system. Model predictions do not constitute scientific confirmation of an exoplanet.

<p align="center">
  <a href="https://exoscope-ai-web-production.up.railway.app/">
    <strong>🚀 Explore Live Application</strong>
  </a>
</p>

---

## 📸 Application Preview

| Home Page | Analysis Results |
|:---:|:---:|
| ![ExoScope Home](docs/screenshot.png) | ![Analysis Results](docs/screenshot-results.png) |

---

## ✨ Features

### 🔬 Astronomical Data Analysis
- Analyze known Kepler Objects of Interest (KOIs).
- Retrieve candidate information from the NASA Exoplanet Archive.
- Fetch astronomical light curves through the MAST archive.
- Upload custom light-curve CSV files.
- Support for multiple KOIs associated with a stellar identifier.

### 🧠 Deep Learning-Based Classification
- Two-branch 1D Convolutional Neural Network (CNN).
- Processes complementary light-curve representations.
- Evaluates transit-like patterns using a trained model when available.
- Three prediction categories:
  - Likely planet candidate
  - Likely false positive
  - Inconclusive

### 📊 Signal Processing and Visualization
- Light-curve flattening and normalization.
- Transit masking during preprocessing.
- Phase-folding using orbital period and epoch.
- Experimental Box Least Squares (BLS) period estimation.
- Four interactive Plotly charts.
- Data-quality warnings and visual analysis.

### 🌌 Interactive 3D Experience
- Animated astronomical starfield.
- Interactive 3D orbital visualization.
- Transit animation based on orbital parameters.
- Corresponding stellar brightness-curve visualization.

### 🔍 Explainable AI
- Captum Integrated Gradients.
- On-demand model explanations.
- Visualization of signal regions contributing to predictions.

### 🛠️ Additional Capabilities
- One-click demonstration stars.
- Drag-and-drop CSV upload with validation.
- JSON analysis report downloads.
- NASA archive disposition alongside model predictions.
- Dedicated Model Card and Limitations pages.
- Interactive API documentation.

---

## 🧠 How It Works

ExoScope AI follows a structured candidate-vetting workflow:

1. **Input:** Select a Kepler candidate or upload a light-curve CSV.
2. **Data Retrieval:** Retrieve astronomical observations from MAST when using a Kepler identifier.
3. **Preprocessing:** Clean, flatten, normalize, and phase-fold the light curve.
4. **Feature Representation:** Generate complementary light-curve representations.
5. **Classification:** Process the representations using a two-branch 1D CNN.
6. **Explainability:** Generate model explanations using Integrated Gradients.
7. **Visualization:** Present predictions and astronomical visualizations through the web interface.

### Prediction Categories

| Result | Interpretation |
|---|---|
| Likely planet candidate | Signal resembles a planetary transit. |
| Likely false positive | Signal is less consistent with a planetary transit. |
| Inconclusive | Available evidence does not support a confident classification. |

---

## 🏗️ System Architecture

ExoScope AI uses a shared Python core supporting two interfaces: a React-based web application and the original Streamlit application.

```mermaid
flowchart TD
    A[React + Three.js Frontend] --> B[FastAPI Backend]
    C[Streamlit Interface] --> D[Shared Python Core]
    B --> D

    D --> E[Data Input and Retrieval]
    E --> F[Preprocessing and Phase Folding]
    F --> G[Two-Branch CNN]
    G --> H[Inference and Classification]
    H --> I[Model Explainability]
    H --> J[Plotly Visualizations]
    I --> J

    E --> K[NASA Exoplanet Archive]
    E --> L[MAST Archive]
```

---

## 💻 Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React, JavaScript, CSS |
| 3D Visualization | Three.js |
| Backend | Python, FastAPI |
| Alternative Interface | Streamlit |
| Deep Learning | PyTorch, 1D CNN |
| Explainable AI | Captum, Integrated Gradients |
| Data Processing | NumPy, Pandas, SciPy |
| Astronomy | NASA Exoplanet Archive, MAST, Lightkurve |
| Visualization | Plotly |
| Deployment | Docker, Railway |

---

## 🚀 Live Application

Experience ExoScope AI:

**[Launch ExoScope AI](https://exoscope-ai-web-production.up.railway.app/)**

---

## ⚙️ Installation and Setup

### Prerequisites
- Python 3.11 (recommended; Python 3.12 also supported)
- Git
- Node.js 20+ (only for frontend development)

### 1. Clone the Repository

```bash
git clone https://github.com/MahamZafar408/exoscope-ai-web.git
cd exoscope-ai
```

### 2. Create a Virtual Environment

**Windows PowerShell:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements-dev.txt
pip install -e .
```

### 4. Prepare Demo Data

```bash
make demo-data
```

Only required if `data/demo/` is empty.

### 5. Run the Web Application

```bash
python run_web.py
```

Open http://localhost:8000

### Alternative: Run Streamlit

```bash
streamlit run app/streamlit_app.py
```

Open http://localhost:8501

Both interfaces use the same `src/exoscope/` Python package.

---

## 🌐 API Documentation

The FastAPI backend provides the following endpoints:

| Endpoint | Description |
|---|---|
| `/api/status` | Application and model status |
| `/api/demos` | Available demonstration stars |
| `/api/koi/{kic}` | Kepler candidate lookup |
| `/api/analyze` | Analyze a Kepler candidate |
| `/api/analyze/csv` | Analyze an uploaded CSV |
| `/api/csv/inspect` | Validate CSV data |
| `/api/bls` | Experimental BLS period estimation |
| `/api/explain/{id}` | Generate model explanations |
| `/api/report/{id}` | Retrieve analysis reports |
| `/api/model-card` | Model information |

Interactive documentation: http://localhost:8000/docs

---

## 🧪 Model Integration

To integrate a trained CNN, place the following files in:

```text
models/best_model/
```

Required:
- `model.pt`
- `config.json`
- `metrics.json`

Optional:
- `calibration.json`

Training and inference preprocessing must remain consistent. Refer to `models/best_model/README.md` for the expected model format.

---

## ⚠️ Model Status and Limitations

### Demo Mode

Until trained weights are added at `models/best_model/model.pt`, the application operates in **DEMO MODE** using an untrained placeholder scorer.

- A permanent DEMO MODE warning is displayed.
- Demo predictions are not scientifically meaningful.
- Demonstration stars are synthetic datasets, not real Kepler observations.
- Performance metrics are displayed only when provided through `metrics.json`.

### Scientific Limitations

- The application evaluates known candidates rather than discovering new planets.
- A transit-like signal alone cannot confirm an exoplanet.
- Model performance depends on training data, preprocessing, class balance, and calibration.
- NASA archive dispositions provide additional reference information, not independent confirmation of model predictions.

---

## 🐳 Deployment

The application is deployed on Railway using Docker.

To build and run locally:

```bash
docker build -t exoscope-ai .
docker run --rm -p 7860:7860 exoscope-ai
```

Open http://localhost:7860

---

## 🧪 Testing

Run automated tests:

```bash
make test
```

Run code linting:

```bash
make lint
```

---

## 📝 Technical Notes

- Light-curve flattening uses SciPy Savitzky-Golay filtering with transit masking.
- Lightkurve is used for MAST data retrieval.
- Astronomical data is cached locally in `data/cache/`.
- Synthetic demonstration datasets are generated using `scripts/make_demo_data.py`.
- Calibration is loaded from JSON files rather than Python pickles.
- `koi_score` and `koi_fpflag_*` are not requested or used as model inputs.

---

## 👩‍💻 Author

**Maham Zafar**

Computer Science Graduate | AI/ML & Software Development

- [GitHub](https://github.com/MahamZafar408)

---

<p align="center">
  **🔭 ExoScope AI — Exploring the signals behind distant worlds.**
</p>