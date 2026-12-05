"""Shared fixtures. No test touches the network."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from exoscope import config
from exoscope.io import LightCurve

ROOT = Path(__file__).resolve().parents[1]


def synthetic_curve(
    period: float = 5.0,
    t0: float = 2.0,
    duration_h: float = 3.0,
    depth: float = 0.01,
    span: float = 120.0,
    noise: float = 3e-4,
    seed: int = 0,
) -> LightCurve:
    """A clean box-transit light curve at Kepler long cadence."""
    rng = np.random.default_rng(seed)
    t = np.arange(0.0, span, 29.4 / 1440.0)
    flux = 1.0 + 0.001 * np.sin(2 * np.pi * t / 11.0) + rng.normal(0, noise, t.size)
    phase = np.mod(t - t0 + 0.5 * period, period) - 0.5 * period
    flux[np.abs(phase) < duration_h / 48.0] -= depth
    return LightCurve(time=t, flux=flux, flux_err=np.full_like(t, noise))


@pytest.fixture(scope="session")
def curve() -> LightCurve:
    return synthetic_curve()


@pytest.fixture(scope="session", autouse=True)
def _synthetic_demo_stars(tmp_path_factory: pytest.TempPathFactory):
    """Point the demo-star loaders at the synthetic demo set for the whole test run.

    The tests were written against the simulated stars (demo_01 ... demo_10). The repo's
    data/demo folder now ships real Kepler stars instead, so the simulated set is regenerated
    into a temp folder with scripts/make_demo_data.py. Tests of the shipped real stars point
    config back at data/demo themselves.
    """
    target = tmp_path_factory.mktemp("synthetic_demo")
    spec = importlib.util.spec_from_file_location(
        "make_demo_data", ROOT / "scripts" / "make_demo_data.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.OUT = target
    module.main()
    patch = pytest.MonkeyPatch()
    patch.setattr(config, "DEMO_DIR", target)
    patch.setattr(config, "DEMO_INDEX_PATH", target / "demo_index.csv")
    yield
    patch.undo()


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Default to "no trained model" (placeholder mode), whatever is in models/best_model.

    Tests that need a model build one in a temp folder; tests of the shipped model load
    config.DEFAULT_MODEL_DIR explicitly.
    """
    empty = tmp_path / "no_model"
    empty.mkdir()
    monkeypatch.delenv("EXOSCOPE_MODEL_MODE", raising=False)
    monkeypatch.setenv("EXOSCOPE_MODEL_DIR", str(empty))


def csv_bytes(lc: LightCurve, *, header: str = "time,flux,flux_err") -> bytes:
    rows = [header] + [
        f"{float(t)!r},{float(f)!r},{float(e)!r}"
        for t, f, e in zip(lc.time, lc.flux, lc.flux_err, strict=True)
    ]
    return "\n".join(rows).encode()
