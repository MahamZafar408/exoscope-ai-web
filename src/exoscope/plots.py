"""Plotly figure builders. No Streamlit code here.

Figures use transparent backgrounds and neutral grid colours so they work in light and
dark themes (Streamlit's theme integration supplies text/background colours).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go

PRIMARY = "#4C9BE8"
ACCENT = "#F28E2B"
MUTED = "rgba(128,128,128,0.55)"
GRID = "rgba(128,128,128,0.25)"
MAX_RAW_POINTS = 60_000


def _base(title: str, xaxis: str, yaxis: str, height: int = 340) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        title={"text": title, "x": 0.01},
        xaxis={"title": xaxis, "gridcolor": GRID, "zeroline": False},
        yaxis={"title": yaxis, "gridcolor": GRID, "zeroline": False},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 60, "r": 20, "t": 50, "b": 50},
        height=height,
        hovermode="x",
        legend={"orientation": "h", "y": 1.12, "x": 1, "xanchor": "right"},
    )
    return fig


def expected_transit_times(time: np.ndarray, period: float, t0: float) -> np.ndarray:
    """Transit centres falling inside the data span."""
    k0 = int(np.ceil((time[0] - t0) / period))
    k1 = int(np.floor((time[-1] - t0) / period))
    return t0 + period * np.arange(k0, k1 + 1)


def _thin(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    if x.size <= MAX_RAW_POINTS:
        return x, y
    step = int(np.ceil(x.size / MAX_RAW_POINTS))
    return x[::step], y[::step]


def raw_lightcurve_fig(time: np.ndarray, flux: np.ndarray, period: float, t0: float) -> go.Figure:
    """Raw light curve with expected transit times marked."""
    fig = _base("Raw light curve", "Time (BKJD days)", "Flux")
    x, y = _thin(time, flux)
    fig.add_trace(go.Scattergl(x=x, y=y, mode="markers", name="Flux",
                               marker={"size": 2, "color": PRIMARY}))  # fmt: skip
    marks = expected_transit_times(time, period, t0)
    if marks.size:
        top = float(np.nanpercentile(flux, 99.5))
        fig.add_trace(go.Scatter(x=marks, y=np.full(marks.size, top), mode="markers",
                                 name="Expected transits", hovertemplate="%{x:.3f}",
                                 marker={"symbol": "triangle-down", "size": 9,
                                         "color": ACCENT}))  # fmt: skip
    return fig


def flat_lightcurve_fig(time: np.ndarray, flat_flux: np.ndarray, period: float, t0: float):
    """Flattened (detrended) light curve."""
    fig = _base("Flattened light curve (transits masked while detrending)",
                "Time (BKJD days)", "Relative flux")  # fmt: skip
    x, y = _thin(time, flat_flux)
    fig.add_trace(go.Scattergl(x=x, y=y, mode="markers", name="Flattened flux",
                               marker={"size": 2, "color": PRIMARY}))  # fmt: skip
    marks = expected_transit_times(time, period, t0)
    if marks.size:
        top = float(np.nanpercentile(flat_flux, 99.5))
        fig.add_trace(go.Scatter(x=marks, y=np.full(marks.size, top), mode="markers",
                                 name="Expected transits", hovertemplate="%{x:.3f}",
                                 marker={"symbol": "triangle-down", "size": 9,
                                         "color": ACCENT}))  # fmt: skip
    return fig


def _view_fig(
    title: str,
    x: np.ndarray,
    view: np.ndarray,
    xlabel: str,
    attribution: np.ndarray | None,
    scatter: tuple[np.ndarray, np.ndarray] | None,
) -> go.Figure:
    fig = _base(title, xlabel, "Normalised flux (median = 0, local depth = -1)")
    if scatter is not None:
        sx, sy = _thin(*scatter)
        fig.add_trace(go.Scattergl(x=sx, y=sy, mode="markers", name="Folded points",
                                   marker={"size": 2, "color": MUTED}))  # fmt: skip
    fig.add_trace(go.Scatter(x=x, y=view, mode="lines", name="Binned view",
                             line={"color": PRIMARY, "width": 2}))  # fmt: skip
    if attribution is not None:
        mag = np.abs(attribution)
        peak = float(mag.max()) or 1.0
        fig.add_trace(go.Bar(x=x, y=mag / peak, name="|Attribution| (IG)", yaxis="y2",
                             marker={"color": ACCENT}, opacity=0.45))  # fmt: skip
        fig.update_layout(yaxis2={"overlaying": "y", "side": "right", "range": [0, 4],
                                  "showgrid": False, "showticklabels": False})  # fmt: skip
    return fig


def global_view_fig(
    phase_axis: np.ndarray,
    view: np.ndarray,
    period: float,
    attribution: np.ndarray | None = None,
) -> go.Figure:
    """Phase-folded global view (phase in units of orbital phase, -0.5 to 0.5)."""
    fig = _view_fig("Global view (phase-folded)", phase_axis / period, view,
                    "Orbital phase", attribution, None)  # fmt: skip
    return fig


def local_view_fig(
    phase_axis: np.ndarray,
    view: np.ndarray,
    attribution: np.ndarray | None = None,
) -> go.Figure:
    """Local view zoomed on the transit (hours from mid-transit)."""
    return _view_fig("Local view (zoom on transit)", phase_axis * 24.0, view,
                     "Hours from mid-transit", attribution, None)  # fmt: skip


def folded_points_fig(
    phase: np.ndarray, flat_flux: np.ndarray, period: float, view_x: np.ndarray, view: np.ndarray
) -> go.Figure:
    """Raw folded points with the binned view on top (global)."""
    return _view_fig("Global view (phase-folded)", view_x / period, view, "Orbital phase",
                     None, (phase / period, flat_flux))  # fmt: skip


def confusion_matrix_fig(matrix: list[list[float]]) -> go.Figure:
    """2x2 confusion matrix [[TN, FP], [FN, TP]]."""
    z = np.asarray(matrix, dtype=float)
    labels = ["False positive", "Planet candidate"]
    fig = go.Figure(go.Heatmap(z=z, x=labels, y=labels, text=z.astype(int), texttemplate="%{text}",
                               colorscale="Blues", showscale=False))  # fmt: skip
    fig.update_layout(title={"text": "Confusion matrix (test set)", "x": 0.01},
                      xaxis_title="Predicted", yaxis_title="Actual",
                      yaxis={"autorange": "reversed"}, height=360,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")  # fmt: skip
    return fig


def curve_fig(x: Any, y: Any, title: str, xlabel: str, ylabel: str, diagonal: bool = False):
    """Generic ROC / PR curve."""
    fig = _base(title, xlabel, ylabel, height=360)
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines", name=title,
                             line={"color": PRIMARY, "width": 2}))  # fmt: skip
    if diagonal:
        fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Chance",
                                 line={"color": MUTED, "dash": "dash"}))  # fmt: skip
    fig.update_xaxes(range=[0, 1])
    fig.update_yaxes(range=[0, 1.02])
    return fig
