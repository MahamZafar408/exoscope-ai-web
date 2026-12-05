"""Result card, warnings and chart rendering."""

from __future__ import annotations

import streamlit as st

from exoscope import config, plots
from exoscope.config import Label
from exoscope.explain import Attribution
from exoscope.inference import AnalysisResult

_COLORS = {
    Label.CANDIDATE: "#2E9E5B",
    Label.FALSE_POSITIVE: "#D64545",
    Label.INCONCLUSIVE: "#C9972B",
}


def render_result_card(result: AnalysisResult) -> None:
    """Label, score, threshold, model version and the standing disclaimer."""
    pred = result.prediction
    with st.container(border=True):
        color = _COLORS[pred.label]
        st.markdown(
            f"<div style='font-size:1.6rem;font-weight:700;color:{color}'>{pred.label}</div>",
            unsafe_allow_html=True,
        )
        cols = st.columns(4 if result.nasa_disposition else 3)
        cols[0].metric(pred.score_kind, f"{pred.score:.3f}")
        cols[1].metric(
            "Threshold",
            f"{pred.threshold:.2f} ± {pred.band:.2f}",
            help="Scores within the band around the threshold are Inconclusive.",
        )
        cols[2].metric("Model version", pred.model_version)
        if result.nasa_disposition:
            cols[3].metric("NASA archive disposition", result.nasa_disposition,
                           help=f"Cumulative KOI table, {result.koi_name or ''}")  # fmt: skip
        st.caption(config.DISCLAIMER)


def render_warnings(result: AnalysisResult) -> None:
    """Data-quality warnings."""
    for message in result.warnings:
        st.warning(message)


def render_charts(result: AnalysisResult, attribution: Attribution | None) -> None:
    """The four Plotly charts."""
    diag = result.views.diagnostics
    st.plotly_chart(
        plots.raw_lightcurve_fig(result.light_curve.time, result.light_curve.flux,
                                 result.period, result.t0),
        width="stretch",
    )  # fmt: skip
    st.plotly_chart(
        plots.flat_lightcurve_fig(diag.flat_time, diag.flat_flux, result.period, result.t0),
        width="stretch",
    )
    left, right = st.columns(2)
    with left:
        st.plotly_chart(
            plots.global_view_fig(diag.global_phase_axis, result.views.global_view,
                                  result.period,
                                  None if attribution is None else attribution.global_attr),
            width="stretch",
        )  # fmt: skip
    with right:
        st.plotly_chart(
            plots.local_view_fig(diag.local_phase_axis, result.views.local_view,
                                 None if attribution is None else attribution.local_attr),
            width="stretch",
        )  # fmt: skip
    if attribution is not None:
        st.caption(config.EXPLAIN_CAPTION)
