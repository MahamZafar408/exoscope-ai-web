"""Shared preprocessing: flatten (transit-masked), phase-fold, bin and normalise.

``make_views`` is the single entry point used for serving. Its signature is stable so
the internals can be swapped for the Phase 3 training pipeline without touching the app.
All times are BKJD days; the duration argument is in hours.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

from exoscope import config
from exoscope.errors import ExoScopeError
from exoscope.io import validate_transit_params


class PreprocessError(ExoScopeError):
    """The light curve cannot be turned into model inputs."""


@dataclass(frozen=True)
class Diagnostics:
    """Intermediate products for plotting and data-quality reporting."""

    flat_time: np.ndarray
    flat_flux: np.ndarray
    phase: np.ndarray  # days from mid-transit, in [-P/2, P/2)
    n_transits_observed: int
    warnings: tuple[str, ...] = field(default_factory=tuple)
    global_phase_axis: np.ndarray = field(default_factory=lambda: np.empty(0))  # days
    local_phase_axis: np.ndarray = field(default_factory=lambda: np.empty(0))  # days


@dataclass(frozen=True)
class ViewResult:
    """Model inputs plus diagnostics."""

    global_view: np.ndarray  # float32, (global_bins,)
    local_view: np.ndarray  # float32, (local_bins,)
    diagnostics: Diagnostics

    @property
    def warnings(self) -> tuple[str, ...]:
        """Data-quality warnings."""
        return self.diagnostics.warnings


def fold_phase(time: np.ndarray, period: float, t0: float) -> np.ndarray:
    """Phase in days from the nearest transit centre, in [-period/2, period/2)."""
    return np.mod(time - t0 + 0.5 * period, period) - 0.5 * period


def transit_mask(time: np.ndarray, period: float, t0: float, width_days: float) -> np.ndarray:
    """Boolean mask of points within ``width_days`` (total width) around each transit."""
    return np.abs(fold_phase(time, period, t0)) < 0.5 * width_days


def _odd_window(window_days: float, cadence_days: float) -> int:
    n = max(int(round(window_days / cadence_days)), 5)
    return n if n % 2 == 1 else n + 1


def flatten_light_curve(
    time: np.ndarray,
    flux: np.ndarray,
    period: float,
    t0: float,
    duration_days: float,
    *,
    mask_factor: float = config.MASK_DURATION_FACTOR,
    window_factor: float = config.WINDOW_DURATION_FACTOR,
    window_min_days: float = config.WINDOW_MIN_DAYS,
    window_max_days: float = config.WINDOW_MAX_DAYS,
    max_mask_period_fraction: float = config.MAX_MASK_PERIOD_FRACTION,
) -> np.ndarray:
    """Divide out a Savitzky-Golay trend fitted with the transits masked.

    Mirrors ``lightkurve.LightCurve.flatten(mask=...)``: polyorder 2, odd window of about
    ``window_factor`` x duration (clipped to [``window_min_days``, ``window_max_days``]),
    applied per continuous segment, trend interpolated across the masked transits. The mask is
    ``mask_factor`` x duration wide but never wider than ``max_mask_period_fraction`` of the period.
    """
    norm = flux / np.nanmedian(flux)
    mask_width = min(mask_factor * duration_days, max_mask_period_fraction * period)
    in_transit = transit_mask(time, period, t0, mask_width)
    cadence = float(np.median(np.diff(time)))
    window_days = min(max(window_factor * duration_days, window_min_days), window_max_days)
    window = _odd_window(window_days, cadence)
    trend = np.ones_like(norm)
    breaks = np.flatnonzero(np.diff(time) > config.SEGMENT_BREAK_DAYS) + 1
    for idx in np.split(np.arange(time.size), breaks):
        fit = idx[~in_transit[idx]]
        if fit.size < 8:
            trend[idx] = np.median(norm[fit]) if fit.size else 1.0
            continue
        w = min(window, fit.size if fit.size % 2 == 1 else fit.size - 1)
        smooth = savgol_filter(norm[fit], w, 2, mode="interp") if w > 3 else norm[fit]
        trend[idx] = np.interp(time[idx], time[fit], smooth)
    trend[~np.isfinite(trend) | (trend <= 0)] = 1.0
    return norm / trend


def _upper_outlier_mask(values: np.ndarray, sigma: float, max_iter: int = 5) -> np.ndarray:
    """True for points to KEEP: iteratively drops points more than ``sigma`` std above the median.

    Only the upper side is clipped, so transit dips are never removed (same idea as
    ``lightkurve.remove_outliers(sigma_upper=..., sigma_lower=inf)``).
    """
    keep = np.ones(values.size, dtype=bool)
    for _ in range(max_iter):
        sub = values[keep]
        if sub.size < 10:
            break
        limit = np.median(sub) + sigma * np.std(sub)
        new_keep = keep & (values <= limit)
        if new_keep.sum() == keep.sum():
            break
        keep = new_keep
    return keep


def _median_bin(
    x: np.ndarray, y: np.ndarray, lo: float, hi: float, nbins: int
) -> tuple[np.ndarray, np.ndarray]:
    """Median of ``y`` in ``nbins`` equal bins over [lo, hi); returns (values, counts)."""
    idx = np.floor((x - lo) / (hi - lo) * nbins).astype(np.int64)
    ok = (idx >= 0) & (idx < nbins)
    values = np.full(nbins, np.nan)
    counts = np.zeros(nbins, dtype=np.int64)
    if ok.any():
        grouped = pd.Series(y[ok]).groupby(idx[ok])
        med, cnt = grouped.median(), grouped.size()
        values[med.index.to_numpy()] = med.to_numpy()
        counts[cnt.index.to_numpy()] = cnt.to_numpy()
    return values, counts


def _fill_empty(values: np.ndarray) -> np.ndarray:
    """Linearly interpolate empty (NaN) bins from their neighbours."""
    good = np.isfinite(values)
    if not good.any():
        raise PreprocessError("No data fall inside the folded window; check period and epoch.")
    if good.all():
        return values
    pos = np.arange(values.size)
    return np.interp(pos, pos[good], values[good])


def _count_transits(time: np.ndarray, phase: np.ndarray, period: float, t0: float, dur: float):
    inside = np.abs(phase) < 0.5 * dur
    if not inside.any():
        return 0
    epochs = np.round((time[inside] - t0) / period).astype(np.int64)
    _, counts = np.unique(epochs, return_counts=True)
    return int((counts >= 2).sum())


def _quality_warnings(
    time: np.ndarray,
    phase: np.ndarray,
    period: float,
    duration_days: float,
    n_transits: int,
    n_local: int,
) -> list[str]:
    notes: list[str] = []
    if n_transits < config.MIN_TRANSITS_WARN:
        notes.append(
            f"Only {n_transits} transit(s) observed (fewer than {config.MIN_TRANSITS_WARN}); "
            "the folded signal may be unreliable."
        )
    if duration_days / period > config.MAX_DUTY_CYCLE_WARN:
        notes.append(
            f"Transit duration is {100 * duration_days / period:.0f}% of the period "
            f"(more than {100 * config.MAX_DUTY_CYCLE_WARN:.0f}%); check the ephemeris."
        )
    if time.size < config.LOW_POINT_COUNT:
        notes.append(f"Very low point count ({time.size}).")
    gaps = np.diff(time)
    big = gaps[gaps > config.GAP_THRESHOLD_DAYS]
    span = float(time[-1] - time[0])
    if big.size and span > 0 and big.sum() / span > config.GAP_FRACTION_WARN:
        notes.append(
            f"Large data gaps: {100 * big.sum() / span:.0f}% of the time span has no data."
        )
    cadence = float(np.median(gaps))
    n_coarse = int(np.clip(period / (2 * cadence), 10, 100))
    coarse, _ = _median_bin(phase, np.ones_like(phase), -0.5 * period, 0.5 * period, n_coarse)
    empty = float(np.mean(~np.isfinite(coarse)))
    if empty > config.EMPTY_BIN_FRACTION_WARN:
        notes.append(f"Incomplete phase coverage: {100 * empty:.0f}% of the orbit has no data.")
    if n_local < config.MIN_LOCAL_POINTS:
        notes.append(f"Only {n_local} data points fall in the local transit window.")
    return notes


def resolve_normalization(value: Any) -> dict[str, Any]:
    """Turn ``config.json``'s ``normalization`` into ``{center, scale, eps}``.

    Colab writes a text description ("per-view: subtract median, divide by |min| ..."), older
    app configs write a dict. Both are accepted; anything unknown falls back to the trained
    behaviour (per-view).
    """
    norm = dict(config.DEFAULT_NORMALIZATION)
    if isinstance(value, Mapping):
        norm.update(dict(value))
    elif isinstance(value, str) and "per-view" in value.lower():
        norm["scale"] = "per_view_min_abs"
    if norm["scale"] not in ("per_view_min_abs", "local_min_abs", "none"):
        raise PreprocessError(f"Unknown normalization scale {norm['scale']!r} in config.json.")
    return norm


def resolve_view_settings(cfg: Mapping[str, Any]) -> dict[str, float]:
    """Preprocessing parameters: config.json ``preprocess`` (Colab names) < ``view`` (overrides).

    Colab's ``local_width_durations`` is the TOTAL width, so the half width is half of it.
    """
    pre = dict(cfg.get("preprocess") or {})
    view = dict(cfg.get("view") or {})
    out = {
        "mask_duration_factor": pre.get("mask_duration_factor", config.MASK_DURATION_FACTOR),
        "max_mask_period_fraction": pre.get(
            "max_mask_period_fraction", config.MAX_MASK_PERIOD_FRACTION
        ),
        "window_duration_factor": pre.get(
            "flatten_window_durations", config.WINDOW_DURATION_FACTOR
        ),
        "window_min_days": pre.get("min_flatten_window_days", config.WINDOW_MIN_DAYS),
        "window_max_days": pre.get("max_flatten_window_days", config.WINDOW_MAX_DAYS),
        "outlier_sigma_upper": pre.get("outlier_sigma_upper", config.OUTLIER_SIGMA_UPPER),
        "local_half_width_durations": pre.get(
            "local_width_durations", 2 * config.LOCAL_HALF_WIDTH_DURATIONS
        )
        / 2.0,
    }
    out.update({k: v for k, v in view.items() if k in out})
    return {k: float(v) for k, v in out.items()}


def make_views(
    time: np.ndarray,
    flux: np.ndarray,
    flux_err: np.ndarray | None,
    period: float,
    t0: float,
    duration_hours: float,
    *,
    model_config: Mapping[str, Any] | None = None,
) -> ViewResult:
    """Build the global (2001) and local (201) model inputs for one transit signal.

    Args:
        time: BKJD days.
        flux: flux (any positive scale).
        flux_err: unused by the current binning; kept for a stable signature.
        period: orbital period in days.
        t0: epoch of a transit centre, same time system as ``time``.
        duration_hours: transit duration in hours.
        model_config: contents of the model's ``config.json`` (bin counts, ``normalization``,
            the ``preprocess`` block written by Colab, optional ``view`` overrides). Defaults
            come from ``exoscope.config``.

    Raises:
        InvalidTransitParamsError, PreprocessError: with user-facing messages.
    """
    cfg = dict(model_config or {})
    n_global = int(cfg.get("global_bins", config.GLOBAL_BINS))
    n_local = int(cfg.get("local_bins", config.LOCAL_BINS))
    norm_cfg = resolve_normalization(cfg.get("normalization"))
    view_cfg = resolve_view_settings(cfg)

    time = np.asarray(time, dtype=np.float64)
    flux = np.asarray(flux, dtype=np.float64)
    if time.ndim != 1 or time.shape != flux.shape:
        raise PreprocessError("time and flux must be one-dimensional arrays of equal length.")
    finite = np.isfinite(time) & np.isfinite(flux)
    time, flux = time[finite], flux[finite]
    order = np.argsort(time, kind="stable")
    time, flux = time[order], flux[order]
    keep = np.concatenate(([True], np.diff(time) > 0))
    time, flux = time[keep], flux[keep]
    if time.size < config.MIN_POINTS:
        raise PreprocessError(f"At least {config.MIN_POINTS} finite data points are required.")
    if not np.median(flux) > 0:
        raise PreprocessError("The median flux must be positive.")
    validate_transit_params(period, t0, duration_hours, time)

    duration_days = duration_hours / 24.0
    flat = flatten_light_curve(
        time,
        flux,
        period,
        t0,
        duration_days,
        mask_factor=view_cfg["mask_duration_factor"],
        window_factor=view_cfg["window_duration_factor"],
        window_min_days=view_cfg["window_min_days"],
        window_max_days=view_cfg["window_max_days"],
        max_mask_period_fraction=view_cfg["max_mask_period_fraction"],
    )
    phase = fold_phase(time, period, t0)

    half_days = view_cfg["local_half_width_durations"] * duration_days
    # Upward outliers are excluded from the binned views only (diagnostics keep every point).
    keep = _upper_outlier_mask(flat, view_cfg["outlier_sigma_upper"])
    g_vals, _ = _median_bin(phase[keep], flat[keep], -0.5 * period, 0.5 * period, n_global)
    l_vals, _ = _median_bin(phase[keep], flat[keep], -half_days, half_days, n_local)
    n_in_local = int((np.abs(phase) < half_days).sum())
    g_vals, l_vals = _fill_empty(g_vals), _fill_empty(l_vals)

    eps = float(norm_cfg["eps"])
    if norm_cfg["center"] == "median":
        g_vals = g_vals - np.median(g_vals)
        l_vals = l_vals - np.median(l_vals)
    extra: list[str] = []
    scale = norm_cfg["scale"]
    if scale == "per_view_min_abs":  # what the trained model saw: each view / its own |min|
        g_depth, l_depth = float(abs(g_vals.min())), float(abs(l_vals.min()))
        if l_depth < eps:
            extra.append("No measurable dip in the local view; scores may be unreliable.")
        g_vals = g_vals / (g_depth if g_depth >= eps else 1.0)
        l_vals = l_vals / (l_depth if l_depth >= eps else 1.0)
    elif scale == "local_min_abs":  # legacy: both views / the local depth
        depth = float(abs(l_vals.min()))
        if depth < eps:
            extra.append("No measurable dip in the local view; scores may be unreliable.")
            depth = 1.0
        g_vals, l_vals = g_vals / depth, l_vals / depth

    n_transits = _count_transits(time, phase, period, t0, duration_days)
    warnings = _quality_warnings(time, phase, period, duration_days, n_transits, n_in_local)
    g_axis = (np.arange(n_global) + 0.5) / n_global * period - 0.5 * period
    l_axis = (np.arange(n_local) + 0.5) / n_local * 2 * half_days - half_days
    diagnostics = Diagnostics(
        flat_time=time,
        flat_flux=flat,
        phase=phase,
        n_transits_observed=n_transits,
        warnings=tuple(warnings + extra),
        global_phase_axis=g_axis,
        local_phase_axis=l_axis,
    )
    view = ViewResult(
        global_view=g_vals.astype(np.float32),
        local_view=l_vals.astype(np.float32),
        diagnostics=diagnostics,
    )
    if not (np.isfinite(view.global_view).all() and np.isfinite(view.local_view).all()):
        raise PreprocessError("Preprocessing produced non-finite values.")
    return view


def estimate_period_bls(time: np.ndarray, flux: np.ndarray) -> tuple[float, float, float]:
    """EXPERIMENTAL: box-least-squares period search; returns (period_d, t0, duration_h).

    The light curve is median-detrended with a long window first. The result is only a
    suggestion: BLS often locks onto harmonics or systematics.
    """
    from astropy.timeseries import BoxLeastSquares

    time = np.asarray(time, dtype=np.float64)
    flux = np.asarray(flux, dtype=np.float64) / np.nanmedian(flux)
    span = float(time[-1] - time[0])
    cadence = float(np.median(np.diff(time)))
    window = _odd_window(1.5, cadence)
    trend = np.ones_like(flux)
    breaks = np.flatnonzero(np.diff(time) > config.SEGMENT_BREAK_DAYS) + 1
    for idx in np.split(np.arange(time.size), breaks):
        if idx.size > window:
            trend[idx] = savgol_filter(flux[idx], window, 2, mode="interp")
    detrended = flux / np.where(trend > 0, trend, 1.0)

    # bin to ~30 min to keep the search fast on dense data
    step = max(int(round((30 / 1440) / cadence)), 1)
    n = (time.size // step) * step
    t_b = time[:n].reshape(-1, step).mean(axis=1)
    f_b = detrended[:n].reshape(-1, step).mean(axis=1)

    max_period = min(config.BLS_MAX_PERIOD_DAYS, span / 2)
    if max_period <= config.BLS_MIN_PERIOD_DAYS:
        raise PreprocessError("The light curve is too short for a period search.")
    periods = np.exp(
        np.linspace(np.log(config.BLS_MIN_PERIOD_DAYS), np.log(max_period), config.BLS_N_PERIODS)
    )
    durations = np.array([d for d in config.BLS_DURATIONS_DAYS if d < periods.min()])
    if durations.size == 0:
        durations = np.array([0.04])
    bls = BoxLeastSquares(t_b, f_b)
    result = bls.power(periods, durations)
    best = int(np.argmax(result.power))
    return (
        float(result.period[best]),
        float(result.transit_time[best]),
        float(result.duration[best] * 24.0),
    )
