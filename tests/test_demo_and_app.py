from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from exoscope import config
from exoscope.inference import load_model, run_analysis
from exoscope.io import load_demo_curve, load_demo_index

ROOT = Path(__file__).resolve().parents[1]


def test_all_demo_stars_produce_clean_views():
    index = load_demo_index()
    assert len(index) == 10
    bundle = load_model()
    for row in index.itertuples():
        lc = load_demo_curve(row.demo_id)
        res = run_analysis(
            bundle, lc, row.period_days, row.t0_bkjd, row.duration_hours, source=row.demo_id
        )
        assert res.views.global_view.shape == (2001,)
        assert res.views.local_view.shape == (201,)
        assert np.isfinite(res.views.global_view).all()


def test_shipped_real_demo_stars_run_through_the_trained_model(monkeypatch):
    """The real Kepler stars in data/demo work end to end with the shipped model."""
    if not (config.DEFAULT_MODEL_DIR / "model.pt").exists():
        pytest.skip("no trained model.pt in models/best_model")
    real_dir = config.ROOT_DIR / "data" / "demo"
    monkeypatch.setattr(config, "DEMO_DIR", real_dir)
    monkeypatch.setattr(config, "DEMO_INDEX_PATH", real_dir / "demo_index.csv")
    bundle = load_model(config.DEFAULT_MODEL_DIR)
    assert not bundle.is_stub
    index = load_demo_index()
    assert len(index) >= 1
    for row in index.itertuples():
        lc = load_demo_curve(row.demo_id)
        res = run_analysis(
            bundle, lc, row.period_days, row.t0_bkjd, row.duration_hours, source=row.demo_id
        )
        assert np.isfinite(res.views.global_view).all()
        assert 0.0 <= res.prediction.score <= 1.0 and not res.prediction.is_stub


def _app(page: str) -> AppTest:
    return AppTest.from_file(str(ROOT / page), default_timeout=60)


def test_main_page_shows_non_dismissible_stub_banner():
    at = _app("app/streamlit_app.py").run()
    assert not at.exception
    assert any(config.STUB_BANNER in e.value for e in at.error)


def test_demo_star_end_to_end_in_ui():
    at = _app("app/streamlit_app.py").run()
    at.sidebar.selectbox(key="demo_choice").select("demo_01").run()
    at.sidebar.button(key="go_demo").click().run()
    assert not at.exception
    labels = [m.label for m in at.metric]
    assert "Model score" in labels
    assert any(b.label == "Explain this prediction" and b.disabled for b in at.button)


@pytest.mark.parametrize("page", ["app/pages/1_Model_Card.py", "app/pages/2_Limitations.py"])
def test_pages_load_without_trained_model(page):
    at = _app(page).run()
    assert not at.exception


def test_explain_flow_with_random_init_model(tmp_path, monkeypatch):
    import json

    import streamlit as st
    import torch

    from exoscope.model import TwoBranchCNN

    torch.save(TwoBranchCNN().state_dict(), tmp_path / "model.pt")
    (tmp_path / "config.json").write_text(json.dumps({"version": "random-init"}))
    monkeypatch.setenv("EXOSCOPE_MODEL_DIR", str(tmp_path))
    st.cache_resource.clear()
    try:
        at = _app("app/streamlit_app.py").run()
        assert not any(config.STUB_BANNER in e.value for e in at.error)
        at.sidebar.selectbox(key="demo_choice").select("demo_01").run()
        at.sidebar.button(key="go_demo").click().run()
        explain_btn = next(b for b in at.button if b.label == "Explain this prediction")
        assert not explain_btn.disabled
        explain_btn.click().run()
        assert not at.exception
        assert any("Highlights regions" in c.value for c in at.caption)
    finally:
        monkeypatch.delenv("EXOSCOPE_MODEL_DIR")
        st.cache_resource.clear()
