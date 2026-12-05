"""Application service: model/session state and JSON-friendly serialisation of results."""

from __future__ import annotations

import json
import logging
import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from exoscope import __version__, config, plots
from exoscope.config import Label
from exoscope.errors import ExoScopeError
from exoscope.explain import Attribution
from exoscope.inference import (
    AnalysisResult,
    ModelBundle,
    ModelLoadError,
    load_model,
    result_to_json,
)

logger = logging.getLogger(__name__)
MAX_STORED_RESULTS = 16


class ServiceUnavailableError(ExoScopeError):
    """The model could not be loaded, so analyses cannot run."""


@dataclass
class AppState:
    """Process-wide state: the loaded model and a small LRU of recent analyses."""

    bundle: ModelBundle | None = None
    load_error: str | None = None
    results: OrderedDict[str, AnalysisResult] = field(default_factory=OrderedDict)
    attributions: dict[str, Attribution] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def load(self) -> None:
        """(Re)load model artifacts; failures are remembered, never raised."""
        try:
            self.bundle, self.load_error = load_model(), None
        except ModelLoadError as exc:
            logger.error("Model load failed: %s", exc)
            self.bundle, self.load_error = None, str(exc)

    def require_bundle(self) -> ModelBundle:
        """The loaded model, or a user-facing error."""
        if self.bundle is None:
            raise ServiceUnavailableError(self.load_error or "The model is not loaded yet.")
        return self.bundle

    def store(self, result: AnalysisResult) -> str:
        """Remember a result so a later 'explain' request can reuse its views."""
        analysis_id = uuid.uuid4().hex[:12]
        with self.lock:
            self.results[analysis_id] = result
            while len(self.results) > MAX_STORED_RESULTS:
                old, _ = self.results.popitem(last=False)
                self.attributions.pop(old, None)
        return analysis_id

    def get(self, analysis_id: str) -> AnalysisResult:
        """Fetch a stored result."""
        with self.lock:
            result = self.results.get(analysis_id)
        if result is None:
            raise ExoScopeError("That analysis has expired. Please run it again.")
        return result


STATE = AppState()


def fig_json(fig: Any) -> dict[str, Any]:
    """Plotly figure -> plain JSON-compatible dict."""
    return json.loads(fig.to_json())


def estimate_depth_ppm(result: AnalysisResult) -> float | None:
    """Rough transit depth from the flattened data (centre of the folded transit)."""
    diag = result.views.diagnostics
    half = 0.25 * result.duration_hours / 24.0
    inside = np.abs(diag.phase) < half
    outside = np.abs(diag.phase) > 1.0 * result.duration_hours / 24.0
    if inside.sum() < 3 or outside.sum() < 10:
        return None
    depth = 1.0 - float(np.median(diag.flat_flux[inside]) / np.median(diag.flat_flux[outside]))
    return depth * 1e6 if np.isfinite(depth) and depth > 0 else None


def agreement(label: Label, disposition: str | None) -> str | None:
    """Compare the model label with the NASA archive disposition (star-ID mode only)."""
    if not disposition:
        return None
    if label == Label.INCONCLUSIVE:
        return "inconclusive"
    planet_like = disposition.upper() in {"CONFIRMED", "CANDIDATE"}
    fp = disposition.upper() == "FALSE POSITIVE"
    if not (planet_like or fp):
        return None
    return "agrees" if (label == Label.CANDIDATE) == planet_like else "disagrees"


def charts_for(result: AnalysisResult, attribution: Attribution | None) -> dict[str, Any]:
    """The four Plotly figures as JSON."""
    diag = result.views.diagnostics
    lc = result.light_curve
    return {
        "raw": fig_json(plots.raw_lightcurve_fig(lc.time, lc.flux, result.period, result.t0)),
        "flat": fig_json(
            plots.flat_lightcurve_fig(diag.flat_time, diag.flat_flux, result.period, result.t0)
        ),
        "global": fig_json(
            plots.global_view_fig(
                diag.global_phase_axis,
                result.views.global_view,
                result.period,
                None if attribution is None else attribution.global_attr,
            )
        ),
        "local": fig_json(
            plots.local_view_fig(
                diag.local_phase_axis,
                result.views.local_view,
                None if attribution is None else attribution.local_attr,
            )
        ),
    }


def analysis_payload(analysis_id: str, result: AnalysisResult) -> dict[str, Any]:
    """Everything the frontend needs to render one analysis."""
    pred = result.prediction
    depth = estimate_depth_ppm(result)
    return {
        "id": analysis_id,
        "source": result.source,
        "inputs": {
            "kic": result.kic,
            "koi_name": result.koi_name,
            "period_days": result.period,
            "t0": result.t0,
            "duration_hours": result.duration_hours,
            "n_points": len(result.light_curve),
            "span_days": result.light_curve.span_days,
        },
        "prediction": {
            "label": str(pred.label),
            "label_key": {
                Label.CANDIDATE: "candidate",
                Label.FALSE_POSITIVE: "false_positive",
                Label.INCONCLUSIVE: "inconclusive",
            }[pred.label],
            "score": pred.score,
            "score_kind": pred.score_kind,
            "threshold": pred.threshold,
            "band": pred.band,
            "model_version": pred.model_version,
            "is_stub": pred.is_stub,
        },
        "warnings": list(result.warnings),
        "n_transits_observed": result.views.diagnostics.n_transits_observed,
        "nasa_disposition": result.nasa_disposition,
        "agreement": agreement(pred.label, result.nasa_disposition),
        "orbit": {
            "period_days": result.period,
            "duration_hours": result.duration_hours,
            "depth_ppm": depth,
        },
        "charts": charts_for(result, None),
        "disclaimer": config.DISCLAIMER,
        "explain_caption": config.EXPLAIN_CAPTION,
    }


def report_json(result: AnalysisResult) -> str:
    """The downloadable JSON report (same format as the Streamlit app)."""
    return result_to_json(result)


def status_payload() -> dict[str, Any]:
    """Model/app status for the header and banners."""
    bundle = STATE.bundle
    return {
        "app_version": __version__,
        "ready": bundle is not None,
        "error": STATE.load_error,
        "is_stub": bool(bundle and bundle.is_stub),
        "banner": config.STUB_BANNER if (bundle and bundle.is_stub) else None,
        "model_version": bundle.version if bundle else None,
        "threshold": bundle.threshold if bundle else None,
        "band": bundle.band if bundle else None,
        "score_kind": bundle.score_kind if bundle else None,
        "disclaimer": config.DISCLAIMER,
    }
