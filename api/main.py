"""FastAPI app: JSON API under /api plus the built React frontend at /."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from api import service
from api.service import STATE
from exoscope import config, plots
from exoscope.errors import ExoScopeError
from exoscope.explain import ExplainUnavailableError, explain
from exoscope.fetch import FetchError, FetchTimeoutError, fetch_light_curve
from exoscope.inference import run_analysis
from exoscope.io import (
    LightCurve,
    load_demo_curve,
    load_demo_index,
    parse_light_curve_csv,
)
from exoscope.koi import KoiEntry, load_koi_table, lookup_kic, parse_kic_id
from exoscope.preprocess import estimate_period_bls

logger = logging.getLogger("exoscope.api")
FRONTEND_DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Load the model once at start-up."""
    logging.basicConfig(level=logging.INFO)
    STATE.load()
    yield


app = FastAPI(title="ExoScope AI API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # we lock this to your Vercel URL in Step 7
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.exception_handler(ExoScopeError)
async def _expected_error(_: Request, exc: ExoScopeError) -> JSONResponse:
    if isinstance(exc, FetchTimeoutError):
        status = 504
    elif isinstance(exc, FetchError):
        status = 502
    elif isinstance(exc, service.ServiceUnavailableError):
        status = 503
    else:
        status = 422
    return JSONResponse({"detail": str(exc)}, status_code=status)


@app.exception_handler(Exception)
async def _unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unexpected error", exc_info=exc)
    return JSONResponse(
        {"detail": "Something went wrong while processing this request. Please try again."},
        status_code=500,
    )


def _koi_dict(entry: KoiEntry) -> dict[str, Any]:
    return {
        "koi_name": entry.koi_name,
        "kepler_name": entry.kepler_name,
        "disposition": entry.disposition,
        "period_days": entry.period_days,
        "epoch_bkjd": entry.epoch_bkjd,
        "duration_hours": entry.duration_hours,
    }


def _read_upload(file: UploadFile) -> bytes:
    data = file.file.read(config.MAX_UPLOAD_BYTES + 1)
    return data  # size is validated by parse_light_curve_csv


# ------------------------------------------------------------------------------ status
@app.get("/api/status")
def get_status() -> dict[str, Any]:
    """Model state, threshold and the demo-mode flag."""
    return service.status_payload()


@app.get("/api/demos")
def get_demos() -> list[dict[str, Any]]:
    """The bundled demo stars (real held-out Kepler stars from Colab, or synthetic ones)."""
    frame = load_demo_index()
    return [
        {
            "id": r.demo_id,
            "name": r.name,
            "kind": r.built_as,
            "period_days": float(r.period_days),
            "duration_hours": float(r.duration_hours),
            "description": r.description,
        }
        for r in frame.itertuples(index=False)
    ]


@app.get("/api/demos/{demo_id}/csv")
def get_demo_csv(demo_id: str) -> Response:
    """A demo light curve as an example CSV (so newcomers can try the upload path)."""
    lc = load_demo_curve(demo_id)
    rows = ["time,flux,flux_err"] + [
        f"{t:.6f},{f:.4f},{e:.4f}"
        for t, f, e in zip(
            lc.time,
            lc.flux,
            lc.flux_err if lc.flux_err is not None else np.zeros_like(lc.flux),
            strict=True,
        )
    ]
    return Response(
        "\n".join(rows),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{demo_id}_example.csv"'},
    )


# --------------------------------------------------------------------------------- KOI
@app.get("/api/koi/{kic}")
def get_koi(kic: str) -> dict[str, Any]:
    """KOI rows for a star (downloads the KOI table on first use)."""
    kic_id = parse_kic_id(kic)
    entries = lookup_kic(kic_id, load_koi_table())
    return {"kic": kic_id, "entries": [_koi_dict(e) for e in entries]}


# ----------------------------------------------------------------------------- analyze
class AnalyzeRequest(BaseModel):
    """Analyse a bundled demo star or a Kepler star by KIC ID."""

    source: Literal["demo", "kic"]
    demo_id: str | None = None
    kic: str | None = None
    koi_name: str | None = None
    period_days: float | None = None
    t0: float | None = None
    duration_hours: float | None = None


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest) -> dict[str, Any]:
    """Run preprocessing + scoring for a demo star or a Kepler KIC."""
    bundle = STATE.require_bundle()
    if req.source == "demo":
        frame = load_demo_index()
        rows = frame[frame["demo_id"] == (req.demo_id or "")]
        if rows.empty:
            raise ExoScopeError("Unknown demo star.")
        row = rows.iloc[0]
        real = bool(row.get("real", False))
        result = run_analysis(
            bundle,
            load_demo_curve(str(row["demo_id"])),
            float(row["period_days"]),
            float(row["t0_bkjd"]),
            float(row["duration_hours"]),
            source=f"Demo: {row['name']}",
            kic=int(row["kepid"]) if real else None,
            koi_name=str(row["name"]).split(" ")[0] if real else None,
            nasa_disposition=str(row["nasa_disposition"]) if real else None,
            extra_warnings=()
            if real
            else (f"This is a synthetic star built as: {row['built_as']}.",),
        )
        return service.analysis_payload(STATE.store(result), result)

    kic = parse_kic_id(req.kic or "")
    manual = None not in (req.period_days, req.t0, req.duration_hours)
    chosen: KoiEntry | None = None
    if not manual:
        entries = lookup_kic(kic, load_koi_table())
        if not entries:
            raise ExoScopeError(
                f"KIC {kic} is not in the KOI table. Enter the period, epoch and duration "
                "manually (this tool needs a known transit signal)."
            )
        by_name = {e.koi_name: e for e in entries}
        chosen = by_name.get(req.koi_name or "") or (entries[0] if len(entries) == 1 else None)
        if chosen is None:
            raise ExoScopeError("This star has several KOIs. Please pick one.")
    lc = fetch_light_curve(kic)
    period = req.period_days if manual else chosen.period_days  # type: ignore[union-attr]
    t0 = req.t0 if manual else chosen.epoch_bkjd  # type: ignore[union-attr]
    dur = req.duration_hours if manual else chosen.duration_hours  # type: ignore[union-attr]
    result = run_analysis(
        bundle, lc, float(period), float(t0), float(dur),  # type: ignore[arg-type]
        source=f"Kepler KIC {kic}", kic=kic,
        koi_name=None if manual else chosen.koi_name,  # type: ignore[union-attr]
        nasa_disposition=None if manual else chosen.disposition,  # type: ignore[union-attr]
    )  # fmt: skip
    return service.analysis_payload(STATE.store(result), result)


@app.post("/api/analyze/csv")
def analyze_csv(
    file: Annotated[UploadFile, File()],
    period_days: Annotated[float, Form()],
    t0: Annotated[float, Form()],
    duration_hours: Annotated[float, Form()],
) -> dict[str, Any]:
    """Run an analysis on an uploaded CSV (parsed in memory, never saved)."""
    bundle = STATE.require_bundle()
    lc = parse_light_curve_csv(_read_upload(file))
    name = (file.filename or "upload.csv").replace("\n", " ")[:80]
    result = run_analysis(
        bundle, lc, period_days, t0, duration_hours, source=f"Uploaded CSV: {name}"
    )
    return service.analysis_payload(STATE.store(result), result)


def _lc_summary(lc: LightCurve) -> dict[str, Any]:
    return {
        "n_points": len(lc),
        "span_days": lc.span_days,
        "t_start": float(lc.time[0]),
        "t_end": float(lc.time[-1]),
        "has_flux_err": lc.flux_err is not None,
        "notes": list(lc.notes),
    }


@app.post("/api/csv/inspect")
def inspect_csv(file: Annotated[UploadFile, File()]) -> dict[str, Any]:
    """Validate an upload right away and describe it (errors are specific and readable)."""
    return _lc_summary(parse_light_curve_csv(_read_upload(file)))


@app.post("/api/bls")
def bls(file: Annotated[UploadFile, File()]) -> dict[str, Any]:
    """EXPERIMENTAL box-least-squares period suggestion for an uploaded CSV."""
    lc = parse_light_curve_csv(_read_upload(file))
    period, t0, duration = estimate_period_bls(lc.time, lc.flux)
    return {"period_days": period, "t0": t0, "duration_hours": duration, "experimental": True}


# ------------------------------------------------------------------------ explain/report
@app.post("/api/explain/{analysis_id}")
def explain_analysis(analysis_id: str) -> dict[str, Any]:
    """Integrated Gradients for a stored analysis (computed lazily, on request)."""
    bundle = STATE.require_bundle()
    result = STATE.get(analysis_id)
    try:
        attribution = explain(bundle, result.views.global_view, result.views.local_view)
    except ExplainUnavailableError:
        raise
    STATE.attributions[analysis_id] = attribution
    charts = service.charts_for(result, attribution)
    return {
        "charts": {"global": charts["global"], "local": charts["local"]},
        "convergence_delta": attribution.convergence_delta,
        "caption": config.EXPLAIN_CAPTION,
    }


@app.get("/api/report/{analysis_id}")
def report(analysis_id: str) -> Response:
    """Download the results as JSON."""
    result = STATE.get(analysis_id)
    return Response(
        service.report_json(result),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="exoscope_{analysis_id}.json"'},
    )


# --------------------------------------------------------------------------- model card
@app.get("/api/model-card")
def model_card() -> dict[str, Any]:
    """Model Card content: only what config.json / metrics.json actually contain."""
    bundle = STATE.bundle
    metrics = bundle.metrics if bundle else None
    cfg = bundle.config if bundle else {}
    trained = bool(bundle and not bundle.is_stub and metrics)
    payload: dict[str, Any] = {
        "trained": trained,
        "is_stub": bool(bundle and bundle.is_stub),
        "version": bundle.version if bundle else None,
        "config": {
            k: cfg.get(k)
            for k in ("trained_on", "trained_at", "threshold", "inconclusive_band")
            if k in cfg
        },
        "metrics": None,
        "charts": {},
    }
    if not trained or metrics is None:
        return payload
    keys = (
        "pr_auc", "roc_auc", "precision", "recall", "f1", "confusion_matrix",
        "n_train", "n_val", "n_test", "dataset", "split_strategy", "trained_at",
    )  # fmt: skip
    payload["metrics"] = {k: metrics[k] for k in keys if k in metrics}
    charts: dict[str, Any] = {}
    if "confusion_matrix" in metrics:
        charts["confusion"] = service.fig_json(
            plots.confusion_matrix_fig(metrics["confusion_matrix"])
        )
    roc, pr = metrics.get("roc_curve"), metrics.get("pr_curve")
    if isinstance(roc, dict) and {"fpr", "tpr"} <= roc.keys():
        charts["roc"] = service.fig_json(
            plots.curve_fig(roc["fpr"], roc["tpr"], "ROC curve", "False positive rate",
                            "True positive rate", diagonal=True)
        )  # fmt: skip
    if isinstance(pr, dict) and {"recall", "precision"} <= pr.keys():
        charts["pr"] = service.fig_json(
            plots.curve_fig(pr["recall"], pr["precision"], "Precision-recall curve", "Recall",
                            "Precision")
        )  # fmt: skip
    payload["charts"] = charts
    return payload


@app.api_route("/api/{rest:path}", methods=["GET", "POST"], include_in_schema=False)
def api_not_found(rest: str) -> None:
    """Unknown API routes return JSON 404 instead of the frontend page."""
    raise HTTPException(status_code=404, detail="Unknown API endpoint.")


# ---------------------------------------------------------------------------- frontend
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
else:

    @app.get("/", include_in_schema=False)
    def _no_frontend() -> JSONResponse:
        return JSONResponse(
            {"detail": "Frontend not built. Run `npm install && npm run build` in frontend/."},
            status_code=404,
        )
