"""Generate the bundled *synthetic* demo light curves (data/demo/*.npz + demo_index.csv).

These are NOT real Kepler stars. They are simulated Kepler-like long-cadence curves
(4 quarters with gaps, slow variability, Gaussian noise) used to try the app offline.

Usage:  python scripts/make_demo_data.py
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "data" / "demo"
CADENCE = 29.4 / 1440.0  # days (Kepler long cadence)


def _time_axis() -> np.ndarray:
    """Four ~90-day quarters separated by ~3-day gaps, BKJD-like times."""
    chunks, start = [], 131.5
    for _ in range(4):
        chunks.append(np.arange(start, start + 89.0, CADENCE))
        start += 92.0
    return np.concatenate(chunks)


def _trapezoid(phase_days: np.ndarray, duration: float, depth: float) -> np.ndarray:
    """Flat-bottomed transit with ingress/egress of 15% of the duration each."""
    ing = 0.15 * duration
    x = np.abs(phase_days)
    out = np.zeros_like(x)
    half = duration / 2
    flat = x <= half - ing
    slope = (x > half - ing) & (x < half)
    out[flat] = -depth
    out[slope] = -depth * (half - x[slope]) / ing
    return out


def _vshape(phase_days: np.ndarray, duration: float, depth: float) -> np.ndarray:
    x = np.abs(phase_days)
    half = duration / 2
    return np.where(x < half, -depth * (1 - x / half), 0.0)


def _fold(t: np.ndarray, period: float, t0: float) -> np.ndarray:
    return np.mod(t - t0 + 0.5 * period, period) - 0.5 * period


def _star(
    rng: np.random.Generator,
    kind: str,
    period: float,
    t0: float,
    dur_h: float,
    depth: float,
    noise: float,
    variability: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    t = _time_axis()
    dur = dur_h / 24.0
    flux = np.ones_like(t)
    # slow stellar variability + per-quarter offsets
    flux += variability * np.sin(2 * np.pi * t / rng.uniform(8, 25) + rng.uniform(0, 6.28))
    flux += variability * 0.5 * np.sin(2 * np.pi * t / rng.uniform(1.5, 4) + rng.uniform(0, 6.28))
    q = np.floor((t - t[0]) / 92.0).astype(int)
    flux += rng.normal(0, 0.0003, 4)[np.clip(q, 0, 3)]
    ph = _fold(t, period, t0)
    if kind == "planet":
        flux += _trapezoid(ph, dur, depth)
    elif kind == "eclipsing_binary":
        flux += _vshape(ph, dur, depth)
        flux += _vshape(_fold(t, period, t0 + period / 2), dur, depth * 0.6)
    elif kind == "systematics":
        # sparse, irregular dips unrelated to the claimed ephemeris
        for c in rng.uniform(t[0], t[-1], 6):
            flux += _trapezoid(t - c, dur * rng.uniform(0.8, 1.6), depth * rng.uniform(0.3, 1.2))
    err = np.full_like(t, noise)
    flux += rng.normal(0, noise, t.size)
    return t, flux, err


# demo_id, display name, kind, period, t0, duration_h, depth, noise, variability, description
STARS = [
    (
        "demo_01",
        "Synthetic 01: hot Jupiter-like",
        "planet",
        3.52,
        134.2,
        3.0,
        0.011,
        4e-4,
        8e-4,
        "Deep, flat-bottomed transit every 3.52 d.",
    ),
    (
        "demo_02",
        "Synthetic 02: Neptune-like",
        "planet",
        7.81,
        137.0,
        4.2,
        0.0035,
        4e-4,
        1.2e-3,
        "Medium-depth transit every 7.8 d.",
    ),
    (
        "demo_03",
        "Synthetic 03: super-Earth-like",
        "planet",
        12.4,
        140.3,
        5.1,
        0.0014,
        3.5e-4,
        6e-4,
        "Shallow transit every 12.4 d.",
    ),
    (
        "demo_04",
        "Synthetic 04: short-period small planet",
        "planet",
        1.9,
        132.1,
        2.0,
        0.0018,
        4e-4,
        5e-4,
        "Shallow, short transit every 1.9 d.",
    ),
    (
        "demo_05",
        "Synthetic 05: noisy Jupiter-like",
        "planet",
        5.3,
        135.5,
        3.6,
        0.007,
        1.2e-3,
        1.5e-3,
        "Deep transit in a noisy, variable star.",
    ),
    (
        "demo_06",
        "Synthetic 06: long-period giant",
        "planet",
        21.7,
        150.0,
        6.5,
        0.009,
        4e-4,
        6e-4,
        "Long-period giant: about 16 transits in the data set.",
    ),
    (
        "demo_07",
        "Synthetic 07: eclipsing-binary-like",
        "eclipsing_binary",
        4.6,
        133.7,
        3.4,
        0.09,
        6e-4,
        8e-4,
        "Deep V-shaped eclipses plus a secondary eclipse.",
    ),
    (
        "demo_08",
        "Synthetic 08: grazing eclipsing-binary-like",
        "eclipsing_binary",
        9.2,
        139.1,
        5.5,
        0.04,
        5e-4,
        1e-3,
        "V-shaped eclipses with a visible secondary.",
    ),
    (
        "demo_09",
        "Synthetic 09: no transit (variable star)",
        "none",
        6.1,
        136.4,
        3.0,
        0.0,
        5e-4,
        3e-3,
        "Stellar variability only; the given ephemeris has no transit.",
    ),
    (
        "demo_10",
        "Synthetic 10: systematics-like dips",
        "systematics",
        8.4,
        138.8,
        3.0,
        0.004,
        5e-4,
        1e-3,
        "Irregular dips that do not follow the given period.",
    ),
]


def main() -> None:
    """Write all demo light curves and the index."""
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "demo_index.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["demo_id", "name", "built_as", "period_days", "t0_bkjd",
                         "duration_hours", "description"])  # fmt: skip
        for i, (did, name, kind, period, t0, dur, depth, noise, var, desc) in enumerate(STARS):
            rng = np.random.default_rng(1000 + i)
            t, f, e = _star(rng, kind, period, t0, dur, depth, noise, var)
            np.savez_compressed(
                OUT / f"{did}.npz",
                time=t.astype(np.float64),
                flux=f.astype(np.float32),
                flux_err=e.astype(np.float32),
            )
            writer.writerow([did, name, kind, period, t0, dur, desc])
    print(f"Wrote {len(STARS)} synthetic demo stars to {OUT}")


if __name__ == "__main__":
    main()
