"""ExoScope AI: main Analyze page."""

from __future__ import annotations

import logging

import streamlit as st

from components.common import load_bundle_or_stop, show_error, stub_banner
from components.inputs import AnalysisRequest, render_inputs
from components.results import render_charts, render_result_card, render_warnings
from exoscope import __version__, config
from exoscope.explain import Attribution, ExplainUnavailableError, explain
from exoscope.inference import AnalysisResult, result_to_json, run_analysis

logger = logging.getLogger(__name__)


def _run(request: AnalysisRequest) -> None:
    bundle = load_bundle_or_stop()
    st.session_state.pop("attribution", None)
    st.session_state.pop("result", None)
    try:
        with st.spinner("Preprocessing and scoring…"):
            st.session_state["result"] = run_analysis(
                bundle, request.light_curve, request.period, request.t0, request.duration_hours,
                source=request.source, kic=request.kic, koi_name=request.koi_name,
                nasa_disposition=request.nasa_disposition,
                extra_warnings=(request.note,) if request.note else (),
            )  # fmt: skip
    except Exception as exc:  # noqa: BLE001
        show_error(exc)


def _intro() -> None:
    st.markdown(
        "Pick a **demo star**, enter a **Kepler KIC ID**, or **upload a CSV** in the sidebar. "
        "ExoScope AI preprocesses the light curve at the known transit period and scores how "
        "planet-like the signal looks."
    )
    st.info("This tool vets *known* transit signals. It does not search for new planets.")


def main() -> None:
    """Render the page."""
    st.set_page_config(page_title="ExoScope AI", page_icon="🔭", layout="wide")
    st.title("🔭 ExoScope AI")
    st.caption("Vetting tool for Kepler planet candidates")
    bundle = load_bundle_or_stop()
    stub_banner(bundle)

    request = render_inputs()
    st.sidebar.divider()
    st.sidebar.caption(f"exoscope v{__version__} · model: {bundle.version}")
    if request is not None:
        _run(request)

    result: AnalysisResult | None = st.session_state.get("result")
    if result is None:
        _intro()
        return

    st.subheader(result.source)
    render_result_card(result)
    render_warnings(result)

    attribution: Attribution | None = st.session_state.get("attribution")
    left, right = st.columns([1, 1])
    with left:
        if st.button(
            "Explain this prediction",
            disabled=bundle.is_stub,
            help="Disabled in demo mode." if bundle.is_stub else None,
        ):
            try:
                with st.spinner("Computing Integrated Gradients…"):
                    attribution = explain(bundle, result.views.global_view, result.views.local_view)
                st.session_state["attribution"] = attribution
            except ExplainUnavailableError as exc:
                st.info(str(exc))
            except Exception as exc:  # noqa: BLE001
                show_error(exc)
        if bundle.is_stub:
            st.caption("Explanations need a trained model; they are disabled in demo mode.")
    with right:
        st.download_button(
            "Download results (JSON)",
            data=result_to_json(result),
            file_name=f"exoscope_{result.kic or 'result'}.json",
            mime="application/json",
        )
    render_charts(result, attribution)
    st.caption(config.DISCLAIMER)


main()
