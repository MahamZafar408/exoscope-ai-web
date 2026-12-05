"""API tests (FastAPI TestClient). No test touches the network."""

from __future__ import annotations

import json

import pandas as pd
import pytest
import torch
from api import service
from api.main import app
from fastapi.testclient import TestClient

from exoscope.config import Label
from exoscope.fetch import FetchTimeoutError
from exoscope.io import load_demo_curve
from exoscope.model import TwoBranchCNN

KOI_TABLE = pd.DataFrame(
    {
        "kepid": [111, 111, 222],
        "kepoi_name": ["K00111.01", "K00111.02", "K00222.01"],
        "kepler_name": [None, None, None],
        "koi_disposition": ["CONFIRMED", "FALSE POSITIVE", "CANDIDATE"],
        "koi_period": [3.52, 7.0, 5.0],
        "koi_time0bk": [134.2, 135.0, 133.0],
        "koi_duration": [3.0, 3.0, 3.0],
    }
)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    """Client in demo (stub) mode."""
    monkeypatch.setenv("EXOSCOPE_MODEL_MODE", "stub")
    with TestClient(app) as c:
        yield c


@pytest.fixture
def trained_client(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """Client with a random-init 'trained' model and a metrics.json (never a real model)."""
    torch.manual_seed(0)
    torch.save(TwoBranchCNN(2001, 201).state_dict(), tmp_path / "model.pt")
    (tmp_path / "config.json").write_text(json.dumps({"version": "test-random-init"}))
    (tmp_path / "metrics.json").write_text(
        json.dumps(
            {
                "pr_auc": 0.9,
                "precision": 0.8,
                "recall": 0.7,
                "confusion_matrix": [[50, 5], [8, 37]],
                "roc_curve": {"fpr": [0, 0.5, 1], "tpr": [0, 0.8, 1]},
                "pr_curve": {"recall": [0, 0.5, 1], "precision": [1, 0.9, 0.5]},
                "split_strategy": "by KIC ID",
            }
        )
    )
    monkeypatch.setenv("EXOSCOPE_MODEL_DIR", str(tmp_path))
    with TestClient(app) as c:
        yield c


def _analyze_demo(client: TestClient, demo_id: str = "demo_01") -> dict:
    res = client.post("/api/analyze", json={"source": "demo", "demo_id": demo_id})
    assert res.status_code == 200, res.text
    return res.json()


def test_status_in_stub_mode_has_banner(client: TestClient) -> None:
    s = client.get("/api/status").json()
    assert s["is_stub"] is True
    assert s["banner"] == "DEMO MODE: untrained placeholder model. Scores are not meaningful."


def test_status_without_stub_has_no_banner(trained_client: TestClient) -> None:
    s = trained_client.get("/api/status").json()
    assert s["is_stub"] is False and s["banner"] is None


def test_demos_listing(client: TestClient) -> None:
    demos = client.get("/api/demos").json()
    assert len(demos) == 10 and {"id", "name", "kind", "period_days"} <= demos[0].keys()


def test_analyze_demo_payload(client: TestClient) -> None:
    out = _analyze_demo(client)
    assert out["prediction"]["label"] in {str(x) for x in Label}
    assert out["prediction"]["is_stub"] is True
    assert set(out["charts"]) == {"raw", "flat", "global", "local"}
    assert out["orbit"]["period_days"] == pytest.approx(3.52)
    assert "discovered" not in json.dumps(out).lower()


def test_analyze_unknown_demo_is_a_friendly_error(client: TestClient) -> None:
    res = client.post("/api/analyze", json={"source": "demo", "demo_id": "nope"})
    assert res.status_code == 422 and "Unknown demo" in res.json()["detail"]


def test_report_download(client: TestClient) -> None:
    out = _analyze_demo(client)
    res = client.get(f"/api/report/{out['id']}")
    body = res.json()
    assert res.status_code == 200 and body["prediction"]["demo_mode"] is True
    assert client.get("/api/report/doesnotexist").status_code == 422


def test_explain_disabled_in_stub_mode(client: TestClient) -> None:
    out = _analyze_demo(client)
    res = client.post(f"/api/explain/{out['id']}")
    assert res.status_code == 422 and "demo mode" in res.json()["detail"].lower()


def test_explain_with_network_model(trained_client: TestClient) -> None:
    out = _analyze_demo(trained_client)
    res = trained_client.post(f"/api/explain/{out['id']}")
    assert res.status_code == 200
    assert set(res.json()["charts"]) == {"global", "local"}


def test_csv_inspect_good_and_bad(client: TestClient) -> None:
    good = client.get("/api/demos/demo_01/csv").content
    info = client.post("/api/csv/inspect", files={"file": ("a.csv", good)}).json()
    assert info["n_points"] > 10_000
    bad = client.post("/api/csv/inspect", files={"file": ("b.csv", b"a,b\n1,2\n")})
    assert bad.status_code == 422 and "Missing required column" in bad.json()["detail"]
    empty = client.post("/api/csv/inspect", files={"file": ("c.csv", b"")})
    assert empty.status_code == 422


def test_analyze_csv_and_bls(client: TestClient) -> None:
    data = client.get("/api/demos/demo_01/csv").content
    res = client.post(
        "/api/analyze/csv",
        files={"file": ("demo.csv", data)},
        data={"period_days": 3.52, "t0": 134.2, "duration_hours": 3.0},
    )
    assert res.status_code == 200 and res.json()["source"].startswith("Uploaded CSV")
    bls = client.post("/api/bls", files={"file": ("demo.csv", data)}).json()
    assert bls["experimental"] is True
    assert bls["period_days"] == pytest.approx(3.52, rel=0.03)


def test_analyze_csv_rejects_bad_ephemeris(client: TestClient) -> None:
    data = client.get("/api/demos/demo_01/csv").content
    res = client.post(
        "/api/analyze/csv",
        files={"file": ("demo.csv", data)},
        data={"period_days": -1, "t0": 134.2, "duration_hours": 3.0},
    )
    assert res.status_code == 422 and "Period" in res.json()["detail"]


def test_koi_lookup_and_kic_analysis(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("api.main.load_koi_table", lambda: KOI_TABLE)
    monkeypatch.setattr("api.main.fetch_light_curve", lambda kic: load_demo_curve("demo_01"))

    assert len(client.get("/api/koi/111").json()["entries"]) == 2
    assert client.get("/api/koi/999").json()["entries"] == []
    assert client.get("/api/koi/abc").status_code == 422

    several = client.post("/api/analyze", json={"source": "kic", "kic": "111"})
    assert several.status_code == 422 and "several KOIs" in several.json()["detail"]

    picked = client.post(
        "/api/analyze", json={"source": "kic", "kic": "111", "koi_name": "K00111.01"}
    ).json()
    assert picked["nasa_disposition"] == "CONFIRMED"
    assert picked["agreement"] in {"agrees", "disagrees", "inconclusive"}

    unknown = client.post("/api/analyze", json={"source": "kic", "kic": "999"})
    assert unknown.status_code == 422 and "not in the KOI table" in unknown.json()["detail"]

    manual = client.post(
        "/api/analyze",
        json={"source": "kic", "kic": "999", "period_days": 3.52, "t0": 134.2, "duration_hours": 3},
    ).json()
    assert manual["nasa_disposition"] is None and manual["agreement"] is None


def test_mast_timeout_maps_to_504(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("api.main.load_koi_table", lambda: KOI_TABLE)

    def boom(kic: int):
        raise FetchTimeoutError("MAST did not respond.")

    monkeypatch.setattr("api.main.fetch_light_curve", boom)
    res = client.post("/api/analyze", json={"source": "kic", "kic": "222"})
    assert res.status_code == 504 and "MAST" in res.json()["detail"]


def test_model_card_untrained(client: TestClient) -> None:
    card = client.get("/api/model-card").json()
    assert card["trained"] is False and card["metrics"] is None


def test_model_card_shows_only_metrics_file_content(trained_client: TestClient) -> None:
    card = trained_client.get("/api/model-card").json()
    assert card["trained"] is True
    assert card["metrics"]["pr_auc"] == 0.9 and "f1" not in card["metrics"]
    assert set(card["charts"]) == {"confusion", "roc", "pr"}


def test_unknown_api_route_is_json_404(client: TestClient) -> None:
    res = client.get("/api/nothing-here")
    assert res.status_code == 404 and "detail" in res.json()


@pytest.mark.parametrize(
    ("label", "disposition", "expected"),
    [
        (Label.CANDIDATE, "CONFIRMED", "agrees"),
        (Label.CANDIDATE, "CANDIDATE", "agrees"),
        (Label.CANDIDATE, "FALSE POSITIVE", "disagrees"),
        (Label.FALSE_POSITIVE, "FALSE POSITIVE", "agrees"),
        (Label.FALSE_POSITIVE, "CONFIRMED", "disagrees"),
        (Label.INCONCLUSIVE, "CONFIRMED", "inconclusive"),
        (Label.CANDIDATE, None, None),
    ],
)
def test_agreement(label: Label, disposition: str | None, expected: str | None) -> None:
    assert service.agreement(label, disposition) == expected
