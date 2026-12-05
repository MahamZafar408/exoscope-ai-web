"""Model artifact loading, scoring (real or stub), thresholding, labelling and analysis."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import torch

from exoscope import config
from exoscope.config import Label
from exoscope.errors import ExoScopeError
from exoscope.io import LightCurve
from exoscope.model import TwoBranchCNN
from exoscope.preprocess import ViewResult, make_views

logger = logging.getLogger(__name__)

STUB_VERSION = "stub-untrained"


class ModelLoadError(ExoScopeError):
    """The model artifacts exist but cannot be used."""


@dataclass(frozen=True)
class ModelBundle:
    """Everything needed to score a pair of views."""

    model: TwoBranchCNN | None
    config: dict[str, Any]
    is_stub: bool
    version: str
    calibration: dict[str, Any] | None = None
    metrics: dict[str, Any] | None = None

    @property
    def threshold(self) -> float:
        """Decision threshold on the displayed score."""
        return float(self.config["threshold"])

    @property
    def band(self) -> float:
        """Half-width of the inconclusive band around the threshold."""
        return float(self.config["inconclusive_band"])

    @property
    def score_kind(self) -> str:
        """'Calibrated score' only when calibration.json is present."""
        return "Calibrated score" if self.calibration else "Model score"


@dataclass(frozen=True)
class Prediction:
    """Result of scoring one star."""

    score: float
    raw_score: float
    label: Label
    threshold: float
    band: float
    score_kind: str
    model_version: str
    is_stub: bool


def read_json(path: Path) -> dict[str, Any] | None:
    """Read a JSON object; None if missing. Raises ModelLoadError if unreadable."""
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("Cannot read %s: %s", path, exc)
        raise ModelLoadError(f"{path.name} could not be read as JSON.") from exc
    if not isinstance(data, dict):
        raise ModelLoadError(f"{path.name} must contain a JSON object.")
    return data


def default_model_config() -> dict[str, Any]:
    """Config used in stub mode or for keys missing from config.json."""
    return {
        "global_bins": config.GLOBAL_BINS,
        "local_bins": config.LOCAL_BINS,
        "threshold": config.DEFAULT_THRESHOLD,
        "inconclusive_band": config.DEFAULT_INCONCLUSIVE_BAND,
        "normalization": dict(config.DEFAULT_NORMALIZATION),
        "version": STUB_VERSION,
        "trained_on": None,
    }


_MODEL_KWARGS = (
    "global_blocks", "local_blocks", "base_channels", "max_channels", "kernel_size", "hidden",
    "dropout",
)  # fmt: skip


def model_kwargs(cfg: dict[str, Any]) -> dict[str, Any]:
    """Architecture arguments from ``config.json -> "model"`` (written by the Colab notebook)."""
    block = cfg.get("model")
    if not isinstance(block, dict):
        return {}
    return {k: block[k] for k in _MODEL_KWARGS if k in block}


def normalize_metrics(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    """Accept Colab's nested ``metrics.json`` ({"test": {...}, "split_sizes": {...}}) as well as
    the flat format the Model Card reads (``pr_auc``, ``precision``, ``recall`` ...)."""
    if not raw or not isinstance(raw.get("test"), dict):
        return raw
    test, flat = raw["test"], dict(raw)
    flat.update(
        pr_auc=test.get("pr_auc"),
        roc_auc=test.get("roc_auc"),
        precision=test.get("planet_precision"),
        recall=test.get("planet_recall"),
        f1=test.get("planet_f1"),
        confusion_matrix=test.get("confusion_matrix"),
    )
    for split, n in (raw.get("split_sizes") or {}).items():
        flat[f"n_{split}"] = n
    flat.setdefault("dataset", "Kepler KOIs: CONFIRMED vs FALSE POSITIVE")
    flat.setdefault("split_strategy", "by KIC ID (a star never appears in two splits)")
    return {k: v for k, v in flat.items() if v is not None}


def load_model(model_dir: Path | None = None) -> ModelBundle:
    """Load artifacts from ``model_dir``; fall back to stub mode if model.pt is missing.

    Raises:
        ModelLoadError: model.pt exists but is unusable (never silently stubbed).
    """
    model_dir = Path(model_dir or config.get_model_dir())
    cfg = {**default_model_config(), **(read_json(model_dir / "config.json") or {})}
    metrics = normalize_metrics(read_json(model_dir / "metrics.json"))
    weights = model_dir / "model.pt"
    if config.force_stub_mode() or not weights.exists():
        cfg["version"] = STUB_VERSION
        return ModelBundle(None, cfg, True, STUB_VERSION, None, metrics)

    calibration = read_json(model_dir / "calibration.json")
    try:
        model = TwoBranchCNN(int(cfg["global_bins"]), int(cfg["local_bins"]), **model_kwargs(cfg))
        state = torch.load(weights, map_location="cpu", weights_only=True)
        model.load_state_dict(state)
    except Exception as exc:
        logger.exception("Failed to load %s", weights)
        raise ModelLoadError(
            f"The trained model could not be loaded ({type(exc).__name__}: "
            f"{str(exc).splitlines()[0][:200] if str(exc) else 'no details'}). "
            "Run `python scripts/check_model.py` for a full diagnosis, or set "
            "EXOSCOPE_MODEL_MODE=stub."
        ) from exc
    model.eval()
    return ModelBundle(model, cfg, False, str(cfg.get("version", "unknown")), calibration, metrics)


def label_for_score(score: float, threshold: float, band: float) -> Label:
    """Candidate above threshold+band, false positive below threshold-band, else inconclusive."""
    if score >= threshold + band:
        return Label.CANDIDATE
    if score <= threshold - band:
        return Label.FALSE_POSITIVE
    return Label.INCONCLUSIVE


def stub_score(global_view: np.ndarray, local_view: np.ndarray) -> float:
    """Deterministic placeholder: how much deeper the local-view centre is than its edges."""
    n = local_view.size
    centre = float(np.mean(local_view[n // 2 - n // 20 : n // 2 + n // 20 + 1]))
    edges = float(np.mean(np.r_[local_view[: n // 5], local_view[-(n // 5) :]]))
    contrast = edges - centre  # ~1 for a clean, centred dip
    return float(1.0 / (1.0 + np.exp(-6.0 * (contrast - 0.6))))


def apply_calibration(raw: float, calibration: dict[str, Any] | None) -> float:
    """Apply calibration.json (``platt`` or ``isotonic``) to a raw probability."""
    if not calibration:
        return raw
    method = calibration.get("method")
    try:
        if method == "platt":
            p = min(max(raw, 1e-7), 1 - 1e-7)
            z = float(calibration["coef"]) * np.log(p / (1 - p)) + float(calibration["intercept"])
            return float(1.0 / (1.0 + np.exp(-z)))
        if method == "isotonic":
            return float(np.interp(raw, calibration["x"], calibration["y"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise ModelLoadError("calibration.json is malformed.") from exc
    raise ModelLoadError("calibration.json has an unknown 'method' (use 'platt' or 'isotonic').")


def raw_score(bundle: ModelBundle, global_view: np.ndarray, local_view: np.ndarray) -> float:
    """Uncalibrated score in [0, 1]."""
    if bundle.model is None:
        return stub_score(global_view, local_view)
    g = torch.from_numpy(np.ascontiguousarray(global_view, dtype=np.float32))[None, None, :]
    loc = torch.from_numpy(np.ascontiguousarray(local_view, dtype=np.float32))[None, None, :]
    return float(bundle.model.predict_proba(g, loc)[0])


def predict(bundle: ModelBundle, global_view: np.ndarray, local_view: np.ndarray) -> Prediction:
    """Score one pair of views."""
    expected = (int(bundle.config["global_bins"]), int(bundle.config["local_bins"]))
    if (global_view.shape, local_view.shape) != ((expected[0],), (expected[1],)):
        raise ModelLoadError(f"Views must have shapes ({expected[0]},) and ({expected[1]},).")
    raw = raw_score(bundle, global_view, local_view)
    score = apply_calibration(raw, bundle.calibration)
    return Prediction(
        score=score,
        raw_score=raw,
        label=label_for_score(score, bundle.threshold, bundle.band),
        threshold=bundle.threshold,
        band=bundle.band,
        score_kind=bundle.score_kind,
        model_version=bundle.version,
        is_stub=bundle.is_stub,
    )


@dataclass(frozen=True)
class AnalysisResult:
    """Views and prediction for one star, plus the inputs that produced them."""

    light_curve: LightCurve
    views: ViewResult
    prediction: Prediction
    period: float
    t0: float
    duration_hours: float
    source: str
    kic: int | None = None
    koi_name: str | None = None
    nasa_disposition: str | None = None
    extra_warnings: tuple[str, ...] = field(default_factory=tuple)

    @property
    def warnings(self) -> tuple[str, ...]:
        """All data-quality warnings (input notes + preprocessing)."""
        return (*self.light_curve.notes, *self.extra_warnings, *self.views.warnings)


def run_analysis(
    bundle: ModelBundle,
    lc: LightCurve,
    period: float,
    t0: float,
    duration_hours: float,
    *,
    source: str,
    kic: int | None = None,
    koi_name: str | None = None,
    nasa_disposition: str | None = None,
    extra_warnings: tuple[str, ...] = (),
) -> AnalysisResult:
    """Preprocess a light curve and score it."""
    views = make_views(
        lc.time, lc.flux, lc.flux_err, period, t0, duration_hours, model_config=bundle.config
    )
    prediction = predict(bundle, views.global_view, views.local_view)
    return AnalysisResult(
        lc, views, prediction, period, t0, duration_hours, source, kic, koi_name,
        nasa_disposition, extra_warnings,
    )  # fmt: skip


def result_to_json(result: AnalysisResult, *, now: datetime | None = None) -> str:
    """Serialise inputs, score, label, model version, warnings and timestamp."""
    pred = result.prediction
    payload = {
        "timestamp": (now or datetime.now(UTC)).isoformat(),
        "inputs": {
            "source": result.source,
            "kic": result.kic,
            "koi_name": result.koi_name,
            "period_days": result.period,
            "t0": result.t0,
            "duration_hours": result.duration_hours,
            "n_points": len(result.light_curve),
        },
        "prediction": {
            "label": str(pred.label),
            "score": pred.score,
            "score_kind": pred.score_kind,
            "threshold": pred.threshold,
            "inconclusive_band": pred.band,
            "model_version": pred.model_version,
            "demo_mode": pred.is_stub,
        },
        "nasa_archive_disposition": result.nasa_disposition,
        "n_transits_observed": result.views.diagnostics.n_transits_observed,
        "warnings": list(result.warnings),
        "disclaimer": config.DISCLAIMER,
    }
    return json.dumps(payload, indent=2)
