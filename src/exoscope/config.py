"""Central configuration: constants, thresholds, labels and filesystem paths.

Bin counts and normalisation constants used for *serving* come from the model's
``config.json``; the values here are only defaults (used in stub mode and when the
file omits a key).
"""

from __future__ import annotations

import os
from enum import StrEnum
from pathlib import Path

# --------------------------------------------------------------------------- paths
ROOT_DIR = Path(os.environ.get("EXOSCOPE_ROOT", Path(__file__).resolve().parents[2]))
DATA_DIR = ROOT_DIR / "data"
KOI_DIR = DATA_DIR / "koi"
KOI_TABLE_PATH = KOI_DIR / "koi_cumulative.csv"
# The Colab handoff bundle ships the table under this name;
# it is used when the file above is absent.
KOI_TABLE_COLAB_PATH = KOI_DIR / "koi_cumulative_raw.csv"
DEMO_DIR = DATA_DIR / "demo"
DEMO_INDEX_PATH = DEMO_DIR / "demo_index.csv"
DEFAULT_MODEL_DIR = ROOT_DIR / "models" / "best_model"

MODEL_MODE_ENV = "EXOSCOPE_MODEL_MODE"  # set to "stub" to force the placeholder scorer
MODEL_DIR_ENV = "EXOSCOPE_MODEL_DIR"
CACHE_DIR_ENV = "EXOSCOPE_CACHE_DIR"


def get_model_dir() -> Path:
    """Model artifact folder (``EXOSCOPE_MODEL_DIR`` overrides the default)."""
    return Path(os.environ.get(MODEL_DIR_ENV, DEFAULT_MODEL_DIR))


def get_cache_dir() -> Path:
    """Folder for downloaded light curves (``EXOSCOPE_CACHE_DIR`` overrides the default)."""
    return Path(os.environ.get(CACHE_DIR_ENV, DATA_DIR / "cache"))


def force_stub_mode() -> bool:
    """True when the environment forces the placeholder scorer."""
    return os.environ.get(MODEL_MODE_ENV, "").strip().lower() == "stub"


# ------------------------------------------------------------------ view / model defaults
GLOBAL_BINS = 2001
LOCAL_BINS = 201
DEFAULT_THRESHOLD = 0.5
DEFAULT_INCONCLUSIVE_BAND = 0.1
# Training (Colab Phase 3) normalised EACH view by its own |min|:  "per-view: subtract median,
# divide by |min|".  Legacy value "local_min_abs" (both views divided by the local depth) is still
# understood by preprocess.make_views but must NOT be used with the trained model.
DEFAULT_NORMALIZATION: dict[str, object] = {
    "center": "median",
    "scale": "per_view_min_abs",
    "eps": 1e-8,
}

# Preprocessing defaults. They mirror the values the model was trained with
# (models/best_model/config.json -> "preprocess"), which take priority when present.
MASK_DURATION_FACTOR = 2.0  # transit mask width = 2 x duration
MAX_MASK_PERIOD_FRACTION = 0.5  # the mask never covers more than this share of the period
WINDOW_DURATION_FACTOR = 3.0  # flatten window ~ 3 x duration
WINDOW_MIN_DAYS = 0.75
WINDOW_MAX_DAYS = 5.0
OUTLIER_SIGMA_UPPER = 4.0  # upward outliers (flares, cosmic rays) are dropped after flattening
LOCAL_HALF_WIDTH_DURATIONS = 2.0  # local view spans +/- 2 durations (4 durations wide)
SEGMENT_BREAK_DAYS = 0.5  # flatten each continuous segment separately

# data-quality warning thresholds
MIN_TRANSITS_WARN = 3
MAX_DUTY_CYCLE_WARN = 0.30  # duration / period
LOW_POINT_COUNT = 2000
GAP_THRESHOLD_DAYS = 5.0
GAP_FRACTION_WARN = 0.20
EMPTY_BIN_FRACTION_WARN = 0.25  # share of coarse phase bins with no data
MIN_LOCAL_POINTS = 30

# explainability
IG_STEPS = 50

# BLS (experimental period search)
BLS_MIN_PERIOD_DAYS = 0.5
BLS_MAX_PERIOD_DAYS = 100.0
BLS_N_PERIODS = 4000
BLS_DURATIONS_DAYS = (0.04, 0.08, 0.12, 0.2, 0.3)

# -------------------------------------------------------------------------- uploads
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_UPLOAD_ROWS = 2_000_000
MIN_POINTS = 1000
MIN_SPAN_DAYS = 5.0
MAX_SPAN_DAYS = 5000.0

# ----------------------------------------------------------------------- KOI / MAST
KOI_TAP_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
# Only these archive columns are ever requested or read (no scores, no flag columns).
KOI_COLUMNS = (
    "kepid",
    "kepoi_name",
    "kepler_name",
    "koi_disposition",
    "koi_period",
    "koi_time0bk",
    "koi_duration",
)
FETCH_TIMEOUT_S = 120.0
FETCH_RETRIES = 2
KOI_DOWNLOAD_TIMEOUT_S = 30.0

# ------------------------------------------------------------------------------ UI
DISCLAIMER = "This is a model score for vetting, not confirmation of a planet."
STUB_BANNER = "DEMO MODE: untrained placeholder model. Scores are not meaningful."
EXPLAIN_CAPTION = (
    "Highlights regions that influenced the score. "
    "It's an explanation of the model, not proof of physical cause."
)


class Label(StrEnum):
    """Allowed result labels. Never use 'discovered' or 'confirmed' wording."""

    CANDIDATE = "Likely planet candidate"
    FALSE_POSITIVE = "Likely false positive"
    INCONCLUSIVE = "Inconclusive"
