"""Model Card page: reads config.json and metrics.json from the model folder."""

from __future__ import annotations

import streamlit as st

from components.common import load_bundle_or_stop, stub_banner
from exoscope import plots

st.set_page_config(page_title="Model Card · ExoScope AI", layout="wide")
st.title("Model Card")
bundle = load_bundle_or_stop()
stub_banner(bundle)

cfg, metrics = bundle.config, bundle.metrics
if bundle.is_stub and not metrics:
    st.info("No trained model loaded.")
    st.stop()


def _fmt(value: object) -> str:
    return f"{value:.3f}" if isinstance(value, int | float) else "n/a"


st.subheader("Overview")
c1, c2, c3 = st.columns(3)
c1.metric("Version", bundle.version)
c2.metric("Threshold", f"{bundle.threshold:.2f}")
c3.metric("Inconclusive band", f"± {bundle.band:.2f}")
st.markdown(f"**Trained on:** {cfg.get('trained_on') or 'not recorded in config.json'}")
if metrics and metrics.get("dataset"):
    st.markdown(f"**Dataset:** {metrics['dataset']}")
st.markdown(f"**Split strategy:** {(metrics or {}).get('split_strategy') or 'not recorded'}")
if cfg.get("trained_at") or (metrics or {}).get("trained_at"):
    st.markdown(f"**Training date:** {cfg.get('trained_at') or metrics['trained_at']}")
st.markdown(f"**Score type:** {bundle.score_kind}")

if not metrics:
    st.warning("No trained model loaded: metrics.json is missing.")
    st.stop()

st.subheader("Test-set metrics")
m1, m2, m3 = st.columns(3)
m1.metric("PR-AUC", _fmt(metrics.get("pr_auc")))
m2.metric("Planet precision", _fmt(metrics.get("precision")))
m3.metric("Planet recall", _fmt(metrics.get("recall")))
extra = {k: metrics.get(k) for k in ("roc_auc", "f1")}
st.caption(" · ".join(f"{k.upper().replace('_', '-')}: {_fmt(v)}" for k, v in extra.items()))
sizes = [f"{k[2:]}: {metrics[k]:,}" for k in ("n_train", "n_val", "n_test") if k in metrics]
if sizes:
    st.caption("Samples: " + " · ".join(sizes))

left, right = st.columns(2)
if metrics.get("confusion_matrix"):
    left.plotly_chart(plots.confusion_matrix_fig(metrics["confusion_matrix"]), width="stretch")
roc, pr = metrics.get("roc_curve"), metrics.get("pr_curve")
if roc:
    fig = plots.curve_fig(
        roc["fpr"], roc["tpr"], "ROC curve", "False positive rate", "True positive rate", True
    )
    right.plotly_chart(fig, width="stretch")
if pr:
    st.plotly_chart(plots.curve_fig(pr["recall"], pr["precision"], "Precision-recall curve",
                                    "Recall", "Precision"), width="stretch")  # fmt: skip
