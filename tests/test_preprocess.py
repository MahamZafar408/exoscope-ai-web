import numpy as np
import pytest

from conftest import synthetic_curve
from exoscope.io import InvalidTransitParamsError
from exoscope.preprocess import PreprocessError, estimate_period_bls, make_views


def _views(lc, **kw):
    args = {"period": 5.0, "t0": 2.0, "duration_hours": 3.0} | kw
    return make_views(lc.time, lc.flux, lc.flux_err, **args)


def test_shapes_dtype_and_no_nans(curve):
    v = _views(curve)
    assert v.global_view.shape == (2001,) and v.local_view.shape == (201,)
    assert v.global_view.dtype == np.float32
    assert np.isfinite(v.global_view).all() and np.isfinite(v.local_view).all()


def test_transit_is_centred_and_scaled(curve):
    v = _views(curve)
    assert v.local_view.min() == pytest.approx(-1.0, abs=1e-6)
    assert abs(int(np.argmin(v.local_view)) - 100) < 15
    assert abs(float(np.median(v.local_view))) < 0.2


def test_config_overrides_bins(curve):
    v = _views(curve, model_config={"global_bins": 501, "local_bins": 51})
    assert v.global_view.shape == (501,) and v.local_view.shape == (51,)


def test_wrong_ephemeris_gives_flat_looking_local_view(curve):
    right = _views(curve).local_view
    wrong = _views(curve, t0=3.7).local_view
    assert right[95:106].mean() < wrong[95:106].mean() - 0.3


def test_transit_count_and_clean_warnings(curve):
    v = _views(curve)
    assert v.diagnostics.n_transits_observed >= 20
    assert v.warnings == ()


def test_few_transits_warning():
    lc = synthetic_curve(period=40.0, t0=10.0, span=60.0)
    v = make_views(lc.time, lc.flux, None, 40.0, 10.0, 4.0)
    assert any("transit(s) observed" in w for w in v.warnings)


def test_duty_cycle_warning(curve):
    v = _views(curve, duration_hours=40.0)
    assert any("% of the period" in w for w in v.warnings)


def test_gap_warning():
    lc = synthetic_curve(span=200.0)
    keep = (lc.time < 40) | (lc.time > 160)
    v = make_views(lc.time[keep], lc.flux[keep], None, 5.0, 2.0, 3.0)
    assert any("data gaps" in w for w in v.warnings)


def test_low_point_count_warning():
    lc = synthetic_curve(span=40.0)
    sub = slice(None, None, 1)
    t, f = lc.time[sub], lc.flux[sub]
    # thin to < 2000 points while keeping >= 1000
    t, f = t[::1][:1800], f[:1800]
    v = make_views(t, f, None, 5.0, 2.0, 3.0)
    assert any("low point count" in w for w in v.warnings)


def test_invalid_inputs(curve):
    with pytest.raises(InvalidTransitParamsError):
        _views(curve, period=-2)
    with pytest.raises(PreprocessError, match="At least"):
        make_views(curve.time[:200], curve.flux[:200], None, 5.0, 2.0, 3.0)


def test_unsorted_input_is_handled(curve):
    rng = np.random.default_rng(1)
    order = rng.permutation(curve.time.size)
    a = _views(curve).local_view
    b = make_views(curve.time[order], curve.flux[order], None, 5.0, 2.0, 3.0).local_view
    np.testing.assert_allclose(a, b, atol=1e-5)


def test_bls_recovers_period():
    lc = synthetic_curve(period=4.0, t0=1.5, depth=0.01, span=90.0)
    period, _, dur = estimate_period_bls(lc.time, lc.flux)
    assert period == pytest.approx(4.0, rel=0.02) or period == pytest.approx(2.0, rel=0.02)
    assert dur > 0


def test_colab_config_block_and_per_view_normalisation(curve):
    cfg = {
        "normalization": "per-view: subtract median, divide by |min| (see preprocess.py)",
        "preprocess": {"mask_duration_factor": 2.0, "local_width_durations": 4.0,
                       "flatten_window_durations": 3.0, "min_flatten_window_days": 0.75,
                       "max_flatten_window_days": 5.0, "outlier_sigma_upper": 4.0},
    }  # fmt: skip
    v = _views(curve, model_config=cfg)
    assert v.local_view.min() == pytest.approx(-1.0, abs=1e-6)
    assert v.global_view.min() == pytest.approx(-1.0, abs=1e-6)  # each view uses its own |min|
