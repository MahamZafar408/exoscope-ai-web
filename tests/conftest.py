"""Shared fixtures. No test touches the network."""

from __future__ import annotations

import numpy as np
import pytest

from exoscope.io import LightCurve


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


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EXOSCOPE_MODEL_MODE", raising=False)
    monkeypatch.delenv("EXOSCOPE_MODEL_DIR", raising=False)


def csv_bytes(lc: LightCurve, *, header: str = "time,flux,flux_err") -> bytes:
    rows = [header] + [
        f"{float(t)!r},{float(f)!r},{float(e)!r}"
        for t, f, e in zip(lc.time, lc.flux, lc.flux_err, strict=True)
    ]
    return "\n".join(rows).encode()
