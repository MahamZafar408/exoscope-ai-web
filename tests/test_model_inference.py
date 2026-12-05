import json

import numpy as np
import pytest
import torch

from exoscope.config import Label
from exoscope.inference import (
    ModelLoadError,
    apply_calibration,
    label_for_score,
    load_model,
    predict,
    result_to_json,
    run_analysis,
    stub_score,
)
from exoscope.model import TwoBranchCNN


def test_forward_shapes():
    m = TwoBranchCNN().eval()
    g, loc = torch.randn(4, 1, 2001), torch.randn(4, 1, 201)
    assert m(g, loc).shape == (4,)
    p = m.predict_proba(g, loc)
    assert p.shape == (4,) and ((p >= 0) & (p <= 1)).all()


def test_branch_depths():
    m = TwoBranchCNN()
    assert sum(isinstance(x, torch.nn.Conv1d) for x in m.global_branch) == 5
    assert sum(isinstance(x, torch.nn.Conv1d) for x in m.local_branch) == 2
    assert [x.out_channels for x in m.global_branch if isinstance(x, torch.nn.Conv1d)] == [
        16, 32, 64, 64, 64,
    ]  # fmt: skip
    assert sum(isinstance(x, torch.nn.BatchNorm1d) for x in m.global_branch) == 5


def test_state_dict_layout_matches_colab_checkpoint():
    keys = set(TwoBranchCNN().state_dict())
    assert {"global_branch.0.weight", "global_branch.1.running_mean", "global_branch.16.weight",
            "local_branch.4.weight", "head.1.weight", "head.4.bias"} <= keys  # fmt: skip
    assert TwoBranchCNN().state_dict()["head.1.weight"].shape == (64, 5568)


def test_shipped_model_loads_strictly():
    """The real Colab weights in models/best_model must load into this architecture."""
    from exoscope import config

    if not (config.DEFAULT_MODEL_DIR / "model.pt").exists():
        pytest.skip("no trained model.pt in models/best_model")
    b = load_model(config.DEFAULT_MODEL_DIR)
    assert not b.is_stub and b.model is not None
    p = predict(b, np.zeros(2001, np.float32), np.zeros(201, np.float32))
    assert 0.0 <= p.score <= 1.0


def test_colab_metrics_are_flattened():
    from exoscope.inference import normalize_metrics

    m = normalize_metrics({"test": {"pr_auc": 0.9, "planet_precision": 0.8, "planet_recall": 0.7,
                                    "confusion_matrix": [[1, 2], [3, 4]]},
                           "split_sizes": {"train": 10, "val": 2, "test": 3}})  # fmt: skip
    assert m["precision"] == 0.8 and m["recall"] == 0.7 and m["n_train"] == 10


@pytest.mark.parametrize(
    ("score", "label"),
    [
        (0.0, Label.FALSE_POSITIVE),
        (0.4, Label.FALSE_POSITIVE),  # edge: threshold - band
        (0.41, Label.INCONCLUSIVE),
        (0.5, Label.INCONCLUSIVE),
        (0.59, Label.INCONCLUSIVE),
        (0.6, Label.CANDIDATE),  # edge: threshold + band
        (1.0, Label.CANDIDATE),
    ],
)
def test_label_edges(score, label):
    assert label_for_score(score, 0.5, 0.1) == label


def test_label_zero_band():
    assert label_for_score(0.5, 0.5, 0.0) == Label.CANDIDATE


def test_stub_fallback_when_no_weights(tmp_path):
    b = load_model(tmp_path)
    assert b.is_stub and b.model is None and b.score_kind == "Model score"
    p = predict(b, np.zeros(2001, np.float32), np.zeros(201, np.float32))
    assert p.is_stub and 0 <= p.score <= 1


def test_stub_forced_by_env(tmp_path, monkeypatch):
    torch.save(TwoBranchCNN().state_dict(), tmp_path / "model.pt")
    assert not load_model(tmp_path).is_stub
    monkeypatch.setenv("EXOSCOPE_MODEL_MODE", "stub")
    assert load_model(tmp_path).is_stub


def test_stub_is_deterministic(curve):
    b = load_model()
    r1 = run_analysis(b, curve, 5.0, 2.0, 3.0, source="t")
    r2 = run_analysis(b, curve, 5.0, 2.0, 3.0, source="t")
    assert r1.prediction.score == r2.prediction.score
    assert stub_score(r1.views.global_view, r1.views.local_view) == r1.prediction.score


def test_real_model_loading_and_config(tmp_path):
    torch.manual_seed(0)
    torch.save(TwoBranchCNN().state_dict(), tmp_path / "model.pt")
    (tmp_path / "config.json").write_text(
        json.dumps({"threshold": 0.3, "inconclusive_band": 0.05, "version": "v9"})
    )
    b = load_model(tmp_path)
    assert not b.is_stub and b.version == "v9" and b.threshold == 0.3
    g = np.random.randn(2001).astype(np.float32)
    loc = np.random.randn(201).astype(np.float32)
    p = predict(b, g, loc)
    assert p.model_version == "v9" and p.threshold == 0.3


def test_corrupt_weights_raise(tmp_path):
    (tmp_path / "model.pt").write_bytes(b"not a model")
    with pytest.raises(ModelLoadError):
        load_model(tmp_path)


def test_wrong_view_shape_rejected():
    b = load_model()
    with pytest.raises(ModelLoadError, match="shapes"):
        predict(b, np.zeros(10, np.float32), np.zeros(201, np.float32))


def test_calibration_changes_label_and_kind(tmp_path):
    torch.save(TwoBranchCNN().state_dict(), tmp_path / "model.pt")
    (tmp_path / "calibration.json").write_text(
        json.dumps({"method": "isotonic", "x": [0, 1], "y": [0.0, 0.0]})
    )
    b = load_model(tmp_path)
    assert b.score_kind == "Calibrated score"
    p = predict(b, np.zeros(2001, np.float32), np.zeros(201, np.float32))
    assert p.score == 0.0 and p.label == Label.FALSE_POSITIVE


def test_platt_and_bad_calibration():
    assert apply_calibration(0.5, {"method": "platt", "coef": 1.0, "intercept": 0.0}) == (
        pytest.approx(0.5)
    )
    assert apply_calibration(0.5, None) == 0.5
    with pytest.raises(ModelLoadError):
        apply_calibration(0.5, {"method": "magic"})


def test_end_to_end_json(curve):
    b = load_model()
    res = run_analysis(b, curve, 5.0, 2.0, 3.0, source="Test", kic=1, nasa_disposition="CANDIDATE")
    assert res.views.global_view.shape == (2001,)
    assert res.prediction.label == Label.CANDIDATE
    data = json.loads(result_to_json(res))
    assert data["prediction"]["demo_mode"] is True
    assert data["nasa_archive_disposition"] == "CANDIDATE"
    assert "not confirmation" in data["disclaimer"]
    assert {"timestamp", "inputs", "warnings"} <= data.keys()
