"""KOI (Kepler Object of Interest) table lookup by KIC ID.

Only the columns in ``config.KOI_COLUMNS`` are requested or read. Archive score and
false-positive-flag columns are deliberately never used anywhere in this project.
"""

from __future__ import annotations

import logging
import os
import re
import tempfile
import urllib.parse
import urllib.request
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

from exoscope import config
from exoscope.errors import ExoScopeError

logger = logging.getLogger(__name__)


class KoiTableUnavailableError(ExoScopeError):
    """The KOI table is missing and could not be downloaded."""


class InvalidKicIdError(ExoScopeError):
    """The text entered is not a valid KIC ID."""


@dataclass(frozen=True)
class KoiEntry:
    """One KOI row: ephemeris plus the NASA archive disposition."""

    kepid: int
    koi_name: str
    kepler_name: str | None
    disposition: str
    period_days: float
    epoch_bkjd: float
    duration_hours: float

    def describe(self) -> str:
        """Short one-line description for pickers."""
        return (
            f"{self.koi_name} · P = {self.period_days:.4f} d · "
            f"duration = {self.duration_hours:.2f} h"
        )


def parse_kic_id(text: str) -> int:
    """Validate user input as a positive integer KIC ID."""
    cleaned = (text or "").strip()
    if not re.fullmatch(r"\d{1,9}", cleaned) or int(cleaned) <= 0:
        raise InvalidKicIdError("A KIC ID must be a positive whole number, e.g. 11904151.")
    return int(cleaned)


def download_koi_table(dest: Path | None = None, *, timeout: float | None = None) -> Path:
    """Download the cumulative KOI table (selected columns only) from the NASA Exoplanet Archive."""
    dest = Path(dest or config.KOI_TABLE_PATH)
    query = f"select {','.join(config.KOI_COLUMNS)} from cumulative"
    url = f"{config.KOI_TAP_URL}?{urllib.parse.urlencode({'query': query, 'format': 'csv'})}"
    request = urllib.request.Request(url, headers={"User-Agent": "exoscope-ai/0.1"})  # noqa: S310
    try:
        with urllib.request.urlopen(  # noqa: S310
            request, timeout=timeout or config.KOI_DOWNLOAD_TIMEOUT_S
        ) as resp:
            payload = resp.read()
        frame = pd.read_csv(BytesIO(payload))
    except Exception as exc:  # network, HTTP, parse: all reported the same way to the user
        logger.warning("KOI table download failed: %s", exc)
        raise KoiTableUnavailableError(
            "The KOI table could not be downloaded from the NASA Exoplanet Archive. "
            "Check your connection, enter the transit parameters manually, or try a demo star."
        ) from exc
    missing = [c for c in config.KOI_COLUMNS if c not in frame.columns]
    if missing or len(frame) < 1000:
        logger.warning("Unexpected KOI table (missing=%s, rows=%d)", missing, len(frame))
        raise KoiTableUnavailableError(
            "The KOI table downloaded from the archive looked incomplete."
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("wb", dir=dest.parent, delete=False, suffix=".tmp") as tmp:
        tmp.write(frame[list(config.KOI_COLUMNS)].to_csv(index=False).encode())
    os.replace(tmp.name, dest)
    return dest


@lru_cache(maxsize=4)
def _read_table(path: str, mtime: float) -> pd.DataFrame:  # noqa: ARG001 (mtime busts the cache)
    frame = pd.read_csv(path, usecols=lambda c: c in config.KOI_COLUMNS)
    if "kepler_name" not in frame.columns:  # the Colab table has no planet names; optional
        frame["kepler_name"] = np.nan
    missing = [c for c in config.KOI_COLUMNS if c not in frame.columns]
    if missing:
        raise KoiTableUnavailableError(
            f"The KOI table file is missing column(s): {', '.join(missing)}. "
            "Delete it to re-download."
        )
    return frame


def load_koi_table(path: Path | None = None, *, download_if_missing: bool = True) -> pd.DataFrame:
    """Load the cached KOI table, downloading it first if needed."""
    path = Path(path or config.KOI_TABLE_PATH)
    if not path.exists() and path == config.KOI_TABLE_PATH and config.KOI_TABLE_COLAB_PATH.exists():
        path = config.KOI_TABLE_COLAB_PATH  # table shipped with the Colab handoff bundle
    if not path.exists():
        if not download_if_missing:
            raise KoiTableUnavailableError("The KOI table has not been downloaded yet.")
        download_koi_table(path)
    try:
        return _read_table(str(path), path.stat().st_mtime)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
        raise KoiTableUnavailableError(
            "The cached KOI table is unreadable; delete it to re-download."
        ) from exc


def lookup_kic(kic: int, table: pd.DataFrame | None = None) -> list[KoiEntry]:
    """Return all usable KOIs for a star (empty list if the star is not a KOI)."""
    frame = table if table is not None else load_koi_table()
    rows = frame[frame["kepid"] == kic]
    entries: list[KoiEntry] = []
    for row in rows.itertuples(index=False):
        period, epoch, duration = row.koi_period, row.koi_time0bk, row.koi_duration
        if not (np.isfinite(period) and np.isfinite(epoch) and np.isfinite(duration)):
            continue
        if period <= 0 or duration <= 0:
            continue
        kepler_name = row.kepler_name if isinstance(row.kepler_name, str) else None
        entries.append(
            KoiEntry(
                kepid=int(row.kepid),
                koi_name=str(row.kepoi_name),
                kepler_name=kepler_name,
                disposition=str(row.koi_disposition),
                period_days=float(period),
                epoch_bkjd=float(epoch),
                duration_hours=float(duration),
            )
        )
    return sorted(entries, key=lambda e: e.koi_name)
