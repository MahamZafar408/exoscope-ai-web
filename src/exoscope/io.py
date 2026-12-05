"""Light-curve container, CSV parsing/validation, transit-parameter checks and demo loading.

Uploads are untrusted: they are parsed with pandas only, held in memory and never
written to disk.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

from exoscope import config
from exoscope.errors import ExoScopeError


class CsvValidationError(ExoScopeError):
    """The uploaded CSV cannot be used (message explains why)."""


class InvalidTransitParamsError(ExoScopeError):
    """Period / epoch / duration are not usable for this light curve."""


class DemoDataError(ExoScopeError):
    """A bundled demo star is missing or unreadable."""


@dataclass(frozen=True)
class LightCurve:
    """A cleaned light curve: sorted, finite, time in days."""

    time: np.ndarray
    flux: np.ndarray
    flux_err: np.ndarray | None = None
    notes: tuple[str, ...] = field(default_factory=tuple)

    def __len__(self) -> int:
        return int(self.time.size)

    @property
    def span_days(self) -> float:
        """Time covered by the data, in days."""
        return float(self.time[-1] - self.time[0]) if len(self) else 0.0


def _first_bad_value(raw: pd.Series, coerced: pd.Series) -> tuple[int, object]:
    bad = coerced.isna() & raw.notna()
    pos = int(np.flatnonzero(bad.to_numpy())[0])
    return pos + 2, raw.iloc[pos]  # +2: header line + 1-based rows


def parse_light_curve_csv(data: bytes, *, max_bytes: int = config.MAX_UPLOAD_BYTES) -> LightCurve:
    """Parse and validate an uploaded CSV with columns ``time``, ``flux`` [, ``flux_err``].

    Raises:
        CsvValidationError: with a specific, human-readable message.
    """
    if not data:
        raise CsvValidationError("The file is empty.")
    if len(data) > max_bytes:
        raise CsvValidationError(
            f"The file is {len(data) / 1e6:.1f} MB; the limit is {max_bytes / 1e6:.0f} MB."
        )
    try:
        df = pd.read_csv(
            BytesIO(data),
            nrows=config.MAX_UPLOAD_ROWS + 1,
            skipinitialspace=True,
            encoding="utf-8",
        )
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError, ValueError) as exc:
        raise CsvValidationError(
            "The file could not be read as a UTF-8 CSV with a header row "
            "(expected columns: time, flux, optional flux_err)."
        ) from exc
    if len(df) > config.MAX_UPLOAD_ROWS:
        raise CsvValidationError(f"The file has more than {config.MAX_UPLOAD_ROWS:,} rows.")

    df.columns = [str(c).strip().lower() for c in df.columns]
    if df.columns.duplicated().any():
        raise CsvValidationError("Column names must be unique (case-insensitive).")
    missing = [c for c in ("time", "flux") if c not in df.columns]
    if missing:
        raise CsvValidationError(
            f"Missing required column(s): {', '.join(missing)}. "
            f"Found: {', '.join(df.columns) or 'none'}."
        )

    wanted = ["time", "flux"] + (["flux_err"] if "flux_err" in df.columns else [])
    numeric: dict[str, np.ndarray] = {}
    for col in wanted:
        series = df[col]
        if not pd.api.types.is_numeric_dtype(series):
            coerced = pd.to_numeric(series, errors="coerce")
            if (coerced.isna() & series.notna()).any():
                row, value = _first_bad_value(series, coerced)
                raise CsvValidationError(
                    f"Column '{col}' must be numeric, but row {row} contains {value!r}."
                )
            series = coerced
        numeric[col] = series.to_numpy(dtype=np.float64)

    time, flux = numeric["time"], numeric["flux"]
    flux_err = numeric.get("flux_err")
    notes: list[str] = []

    finite = np.isfinite(time) & np.isfinite(flux)
    n_dropped = int((~finite).sum())
    if n_dropped:
        notes.append(f"Dropped {n_dropped} row(s) with missing or non-finite time/flux.")
    time, flux = time[finite], flux[finite]
    if flux_err is not None:
        flux_err = flux_err[finite]
        if not np.all(np.isfinite(flux_err)) or np.any(flux_err < 0):
            notes.append("flux_err contained invalid values and was ignored.")
            flux_err = None
    if time.size < config.MIN_POINTS:
        raise CsvValidationError(
            f"Only {time.size} usable data points; at least {config.MIN_POINTS} are required."
        )

    order = np.argsort(time, kind="stable")
    if not np.all(order == np.arange(order.size)):
        notes.append("Rows were not sorted by time; they were sorted for you.")
    time, flux = time[order], flux[order]
    if flux_err is not None:
        flux_err = flux_err[order]
    keep = np.concatenate(([True], np.diff(time) > 0))
    if not keep.all():
        notes.append(f"Removed {int((~keep).sum())} row(s) with duplicate timestamps.")
        time, flux = time[keep], flux[keep]
        flux_err = flux_err[keep] if flux_err is not None else None
    if time.size < config.MIN_POINTS:
        raise CsvValidationError(
            f"Only {time.size} usable data points after removing duplicates; "
            f"at least {config.MIN_POINTS} are required."
        )

    span = float(time[-1] - time[0])
    if span < config.MIN_SPAN_DAYS:
        raise CsvValidationError(
            f"The light curve spans only {span:.2f} days; at least "
            f"{config.MIN_SPAN_DAYS:g} days are needed (is time in days?)."
        )
    if span > config.MAX_SPAN_DAYS:
        raise CsvValidationError(
            f"The light curve spans {span:.0f} days, which is implausibly long "
            f"(limit {config.MAX_SPAN_DAYS:g}). Is time in days?"
        )
    if not np.median(flux) > 0:
        raise CsvValidationError(
            "The median flux must be positive. Upload un-normalised or relative flux "
            "(e.g. around 1.0), not data already centred on zero."
        )
    return LightCurve(time=time, flux=flux, flux_err=flux_err, notes=tuple(notes))


def validate_transit_params(
    period: float, t0: float, duration_hours: float, time: np.ndarray
) -> None:
    """Check the ephemeris against the light curve.

    Raises:
        InvalidTransitParamsError: with a specific message.
    """
    for name, value in (("Period", period), ("Epoch t0", t0), ("Duration", duration_hours)):
        if value is None or not np.isfinite(value):
            raise InvalidTransitParamsError(f"{name} must be a finite number.")
    if period <= 0:
        raise InvalidTransitParamsError("Period must be greater than 0 days.")
    if duration_hours <= 0:
        raise InvalidTransitParamsError("Duration must be greater than 0 hours.")
    if duration_hours / 24.0 >= period:
        raise InvalidTransitParamsError(
            "Transit duration must be shorter than the period "
            f"(duration {duration_hours:g} h vs period {period:g} d)."
        )
    tmin, tmax = float(np.min(time)), float(np.max(time))
    span = max(tmax - tmin, 1.0)
    if t0 < tmin - 10 * span or t0 > tmax + 10 * span:
        raise InvalidTransitParamsError(
            f"Epoch t0 = {t0:g} is far outside the data range ({tmin:g} to {tmax:g}). "
            "Use the same time system as the light curve (Kepler: BKJD = BJD - 2454833)."
        )


# ------------------------------------------------------------------------ demo stars
def load_demo_index(path: Path | None = None) -> pd.DataFrame:
    """Read ``demo_index.csv`` (one row per bundled demo star)."""
    path = Path(path or config.DEMO_INDEX_PATH)
    try:
        frame = pd.read_csv(path)
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise DemoDataError(
            "The bundled demo stars are missing. Run `python scripts/make_demo_data.py`."
        ) from exc
    return _normalize_demo_index(frame)


def _normalize_demo_index(frame: pd.DataFrame) -> pd.DataFrame:
    """Accept the app's own index (``demo_id`` column) or the Colab handoff index.

    The Colab ``demo_index.csv`` has ``kepoi_name, kepid, koi_period, koi_time0bk,
    koi_duration_h, nasa_disposition`` and its light curves are ``kic_<kepid>.npz`` (real,
    held-out Kepler stars). It is converted to the app's columns, plus ``file`` and ``real``.
    """
    if "demo_id" in frame.columns:
        return frame
    dur = next((c for c in ("koi_duration_h", "koi_duration_hours", "koi_duration")
                if c in frame.columns), None)  # fmt: skip
    needed = {"kepoi_name", "kepid", "koi_period", "koi_time0bk"}
    if dur is None or not needed <= set(frame.columns):
        raise DemoDataError(
            "demo_index.csv has an unknown format (expected a 'demo_id' column or the Colab "
            "columns kepoi_name, kepid, koi_period, koi_time0bk, koi_duration_h)."
        )
    disp = (
        frame["nasa_disposition"].astype(str)
        if "nasa_disposition" in frame.columns
        else pd.Series("UNKNOWN", index=frame.index)
    )
    names = frame["kepoi_name"].astype(str)
    return pd.DataFrame(
        {
            "demo_id": names.str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True),
            "name": names + " (KIC " + frame["kepid"].astype(int).astype(str) + ")",
            "built_as": disp,
            "period_days": frame["koi_period"].astype(float),
            "t0_bkjd": frame["koi_time0bk"].astype(float),
            "duration_hours": frame[dur].astype(float),
            "description": "Real Kepler light curve, held out from training. "
            "NASA archive disposition: " + disp + ".",
            "file": "kic_" + frame["kepid"].astype(int).astype(str) + ".npz",
            "real": True,
            "nasa_disposition": disp,
            "kepid": frame["kepid"].astype(int),
        }
    )


def load_demo_curve(demo_id: str, demo_dir: Path | None = None) -> LightCurve:
    """Load a bundled demo light curve by id (the id is checked against the index)."""
    demo_dir = Path(demo_dir or config.DEMO_DIR)
    if not re.fullmatch(r"[a-z0-9_]{1,40}", demo_id or ""):
        raise DemoDataError("Unknown demo star.")
    index = load_demo_index(demo_dir / "demo_index.csv")
    if demo_id not in set(index["demo_id"]):
        raise DemoDataError("Unknown demo star.")
    row = index[index["demo_id"] == demo_id].iloc[0]
    fname = str(row["file"]) if "file" in index.columns else f"{demo_id}.npz"
    if not re.fullmatch(r"[A-Za-z0-9_]{1,60}\.npz", fname):
        raise DemoDataError("Unknown demo star.")
    try:
        with np.load(demo_dir / fname, allow_pickle=False) as data:
            err = data["flux_err"] if "flux_err" in data and data["flux_err"].size else None
            return LightCurve(
                time=data["time"].astype(np.float64),
                flux=data["flux"].astype(np.float64),
                flux_err=None if err is None else err.astype(np.float64),
            )
    except (OSError, KeyError, ValueError) as exc:
        raise DemoDataError(f"Demo star '{demo_id}' could not be loaded.") from exc
