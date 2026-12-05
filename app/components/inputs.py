"""Sidebar input widgets. ``render_inputs`` returns an ``AnalysisRequest`` when the user
clicks an Analyze button, otherwise ``None``."""

from __future__ import annotations

from dataclasses import dataclass, field

import streamlit as st

from components.common import cached_fetch, cached_lookup, show_error
from exoscope.io import (
    LightCurve,
    load_demo_curve,
    load_demo_index,
    parse_light_curve_csv,
)
from exoscope.koi import KoiEntry, parse_kic_id
from exoscope.preprocess import estimate_period_bls


@dataclass(frozen=True)
class AnalysisRequest:
    """Everything the Analyze page needs to run one analysis."""

    light_curve: LightCurve
    period: float
    t0: float
    duration_hours: float
    source: str
    kic: int | None = None
    koi_name: str | None = None
    nasa_disposition: str | None = None
    note: str | None = None
    extra_warnings: tuple[str, ...] = field(default_factory=tuple)


def _manual_params(prefix: str) -> tuple[float | None, float | None, float | None]:
    period = st.number_input("Period (days)", value=None, min_value=0.0, format="%.6f",
                             key=f"{prefix}_period")  # fmt: skip
    t0 = st.number_input("Epoch t0 (same time system as the data; Kepler: BKJD)", value=None,
                         format="%.6f", key=f"{prefix}_t0")  # fmt: skip
    dur = st.number_input("Duration (hours)", value=None, min_value=0.0, format="%.4f",
                          key=f"{prefix}_dur")  # fmt: skip
    return period, t0, dur


def _missing(period: float | None, t0: float | None, dur: float | None) -> bool:
    if period is None or t0 is None or dur is None:
        st.warning("Enter the period, epoch and duration first.")
        return True
    return False


def _star_tab() -> AnalysisRequest | None:
    request: AnalysisRequest | None = None
    try:
        demo = load_demo_index()
    except Exception as exc:  # noqa: BLE001
        show_error(exc)
        demo = None

    if demo is not None and len(demo):
        names = dict(zip(demo["demo_id"], demo["name"], strict=True))
        choice = st.selectbox(
            "Try a demo star (instant, offline)",
            ["—", *names],
            format_func=lambda k: "—" if k == "—" else names[k],
            key="demo_choice",
        )
        if choice != "—":
            row = demo[demo["demo_id"] == choice].iloc[0]
            is_real = bool(row.get("real", False))
            st.caption(
                row["description"]
                if is_real
                else f"Synthetic light curve, not a real star. {row['description']}"
            )
            if st.button("Analyze demo star", type="primary", key="go_demo"):
                try:
                    lc = load_demo_curve(choice)
                    request = AnalysisRequest(
                        lc, float(row["period_days"]), float(row["t0_bkjd"]),
                        float(row["duration_hours"]), f"Demo: {row['name']}",
                        note=None if is_real else f"Synthetic star built as: {row['built_as']}.",
                    )  # fmt: skip
                except Exception as exc:  # noqa: BLE001
                    show_error(exc)
            return request
        st.divider()

    kic_text = st.text_input("Kepler star ID (KIC)", placeholder="e.g. 11904151", key="kic_text")
    entries: list[KoiEntry] = []
    kic: int | None = None
    manual = False
    if kic_text.strip():
        try:
            kic = parse_kic_id(kic_text)
            with st.spinner("Looking up the KOI table…"):
                entries = cached_lookup(kic)
            if not entries:
                st.warning(
                    f"KIC {kic} is not in the KOI table. This tool needs a known period and "
                    "epoch, so enter them manually below."
                )
                manual = True
        except Exception as exc:  # noqa: BLE001
            show_error(exc)
            manual = kic is not None  # table problem: allow manual entry
            kic = kic if manual else None

    chosen: KoiEntry | None = None
    if entries:
        chosen = st.selectbox("KOI", entries, format_func=lambda e: e.describe(), key="koi_pick")
        manual = st.checkbox("Enter transit parameters manually instead", key="star_manual")
    period = t0 = dur = None
    if manual:
        period, t0, dur = _manual_params("star")
    elif chosen is not None:
        period, t0, dur = chosen.period_days, chosen.epoch_bkjd, chosen.duration_hours

    if kic is not None and st.button("Fetch light curve & analyze", type="primary", key="go_star"):
        if _missing(period, t0, dur):
            return None
        try:
            with st.spinner(
                "Downloading the Kepler light curve from MAST. This can take 30–90 seconds "
                "the first time (cached afterwards)…"
            ):
                lc = cached_fetch(kic)
            use_koi = chosen is not None and not manual
            request = AnalysisRequest(
                lc, float(period), float(t0), float(dur), f"Kepler KIC {kic}", kic=kic,  # type: ignore[arg-type]
                koi_name=chosen.koi_name if use_koi and chosen else None,
                nasa_disposition=chosen.disposition if use_koi and chosen else None,
            )  # fmt: skip
        except Exception as exc:  # noqa: BLE001
            show_error(exc)
    return request


def _apply_bls() -> None:
    p, t0, d = st.session_state["bls_result"]
    st.session_state["csv_period"], st.session_state["csv_t0"], st.session_state["csv_dur"] = (
        p, t0, d,
    )  # fmt: skip


def _csv_tab() -> AnalysisRequest | None:
    st.caption("CSV columns: `time` (days), `flux`, optional `flux_err`. Max 10 MB.")
    up = st.file_uploader("Light-curve CSV", type=["csv"], key="csv_file")
    if up is None:
        return None
    try:
        lc = parse_light_curve_csv(up.getvalue())
    except Exception as exc:  # noqa: BLE001
        show_error(exc)
        return None
    st.success(f"{len(lc):,} points over {lc.span_days:.1f} days.")
    for note in lc.notes:
        st.info(note)

    period, t0, dur = _manual_params("csv")
    with st.expander("Estimate period with BLS (experimental)"):
        st.caption("Box-least-squares search. May lock onto harmonics or systematics.")
        if st.button("Run BLS", key="run_bls"):
            try:
                with st.spinner("Searching periods…"):
                    st.session_state["bls_result"] = estimate_period_bls(lc.time, lc.flux)
            except Exception as exc:  # noqa: BLE001
                show_error(exc)
        if "bls_result" in st.session_state:
            p, e, d = st.session_state["bls_result"]
            st.info(f"Suggestion: P = {p:.4f} d, t0 = {e:.4f}, duration = {d:.2f} h")
            st.button("Use suggestion", on_click=_apply_bls, key="use_bls")

    if st.button("Analyze uploaded light curve", type="primary", key="go_csv"):
        if _missing(period, t0, dur):
            return None
        return AnalysisRequest(lc, float(period), float(t0), float(dur),  # type: ignore[arg-type]
                               f"Uploaded CSV: {up.name}")  # fmt: skip
    return None


def render_inputs() -> AnalysisRequest | None:
    """Draw the sidebar and return a request if an Analyze button was pressed."""
    st.sidebar.header("Input")
    tab_star, tab_csv = st.sidebar.tabs(["Kepler star ID", "Upload CSV"])
    with tab_star:
        a = _star_tab()
    with tab_csv:
        b = _csv_tab()
    return a or b
