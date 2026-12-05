"""Kepler light-curve download from MAST (via lightkurve) with disk cache, timeout and retries."""

from __future__ import annotations

import logging
import os
import tempfile
import time as _time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path

import numpy as np

from exoscope import config
from exoscope.errors import ExoScopeError
from exoscope.io import LightCurve

logger = logging.getLogger(__name__)


class FetchError(ExoScopeError):
    """Light-curve download failed (message is user-facing)."""


class NoDataError(FetchError):
    """MAST has no Kepler long-cadence light curve for this star."""


class FetchTimeoutError(FetchError):
    """MAST did not answer in time."""


def cache_file(kic: int, cache_dir: Path | None = None) -> Path:
    """Path of the cached light curve for a star."""
    return Path(cache_dir or config.get_cache_dir()) / "lightcurves" / f"KIC{int(kic)}.npz"


def load_cached(kic: int, cache_dir: Path | None = None) -> LightCurve | None:
    """Return the cached light curve, or None if absent/corrupt."""
    path = cache_file(kic, cache_dir)
    if not path.exists():
        return None
    try:
        with np.load(path, allow_pickle=False) as data:
            err = data["flux_err"] if data["flux_err"].size else None
            return LightCurve(time=data["time"], flux=data["flux"], flux_err=err)
    except Exception as exc:  # corrupt cache: ignore and re-download
        logger.warning("Ignoring unreadable cache file %s: %s", path, exc)
        return None


def save_cached(kic: int, lc: LightCurve, cache_dir: Path | None = None) -> None:
    """Write a light curve to the cache (atomic replace)."""
    path = cache_file(kic, cache_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    err = lc.flux_err if lc.flux_err is not None else np.empty(0)
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False, suffix=".tmp") as tmp:
        np.savez_compressed(tmp, time=lc.time, flux=lc.flux, flux_err=err)
    os.replace(tmp.name, path)


def _download_kic(kic: int) -> LightCurve:
    """Network call: Kepler long cadence, PDCSAP, stitched. Patched out in tests."""
    import lightkurve as lk  # lazy: slow import

    search = lk.search_lightcurve(f"KIC {kic}", mission="Kepler", author="Kepler", cadence="long")
    if len(search) == 0:
        raise NoDataError(f"MAST has no Kepler long-cadence light curve for KIC {kic}.")
    collection = search.download_all(flux_column="pdcsap_flux")
    if collection is None or len(collection) == 0:
        raise NoDataError(f"No Kepler light curve could be downloaded for KIC {kic}.")
    lc = collection.stitch().remove_nans()
    time = np.asarray(lc.time.value, dtype=np.float64)
    flux = np.asarray(lc.flux.value, dtype=np.float64)
    err = np.asarray(lc.flux_err.value, dtype=np.float64)
    good = np.isfinite(time) & np.isfinite(flux)
    if good.sum() == 0:
        raise NoDataError(f"The light curve for KIC {kic} contains no valid points.")
    time, flux, err = time[good], flux[good], err[good]
    order = np.argsort(time)
    return LightCurve(
        time=time[order],
        flux=flux[order],
        flux_err=err[order] if np.all(np.isfinite(err)) else None,
    )


def fetch_light_curve(
    kic: int,
    *,
    cache_dir: Path | None = None,
    timeout: float | None = None,
    retries: int | None = None,
    use_cache: bool = True,
) -> LightCurve:
    """Get a star's light curve, from disk cache if possible, otherwise from MAST.

    Raises:
        NoDataError: star has no Kepler long-cadence data.
        FetchTimeoutError: MAST did not answer within ``timeout`` seconds (after retries).
        FetchError: any other download failure.
    """
    if use_cache:
        cached = load_cached(kic, cache_dir)
        if cached is not None:
            return cached
    timeout = config.FETCH_TIMEOUT_S if timeout is None else timeout
    retries = config.FETCH_RETRIES if retries is None else retries

    last: Exception | None = None
    for attempt in range(retries + 1):
        pool = ThreadPoolExecutor(max_workers=1)
        future = pool.submit(_download_kic, kic)
        try:
            lc = future.result(timeout=timeout)
        except NoDataError:
            raise
        except FutureTimeout as exc:
            logger.warning("MAST timeout for KIC %s (attempt %d)", kic, attempt + 1)
            last = exc
        except Exception as exc:  # network / astroquery / parsing problems
            logger.warning("MAST error for KIC %s (attempt %d): %s", kic, attempt + 1, exc)
            last = exc
        else:
            save_cached(kic, lc, cache_dir)
            return lc
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        if attempt < retries:
            _time.sleep(min(2**attempt, 5))

    if isinstance(last, FutureTimeout):
        raise FetchTimeoutError(
            f"MAST did not respond within {timeout:.0f} s. Try again later or use a demo star."
        ) from last
    raise FetchError(
        "The light curve could not be downloaded from MAST. Try again later or use a demo star."
    ) from last
