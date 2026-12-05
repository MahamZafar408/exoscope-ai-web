import threading

import pytest

from exoscope import fetch
from exoscope.fetch import FetchError, FetchTimeoutError, NoDataError


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr(fetch._time, "sleep", lambda s: None)


def test_downloads_then_uses_cache(curve, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(fetch, "_download_kic", lambda kic: calls.append(kic) or curve)
    a = fetch.fetch_light_curve(42, cache_dir=tmp_path)
    b = fetch.fetch_light_curve(42, cache_dir=tmp_path)
    assert calls == [42] and len(a) == len(b) == len(curve)


def test_retries_then_succeeds(curve, tmp_path, monkeypatch):
    state = {"n": 0}

    def flaky(kic):
        state["n"] += 1
        if state["n"] < 3:
            raise ConnectionError("down")
        return curve

    monkeypatch.setattr(fetch, "_download_kic", flaky)
    assert len(fetch.fetch_light_curve(1, cache_dir=tmp_path, retries=2)) == len(curve)
    assert state["n"] == 3


def test_persistent_failure(tmp_path, monkeypatch):
    def down(kic):
        raise ConnectionError("down")

    monkeypatch.setattr(fetch, "_download_kic", down)
    with pytest.raises(FetchError, match="could not be downloaded"):
        fetch.fetch_light_curve(1, cache_dir=tmp_path, retries=1)


def test_no_data_is_not_retried(tmp_path, monkeypatch):
    calls = []

    def none(kic):
        calls.append(1)
        raise NoDataError("no data")

    monkeypatch.setattr(fetch, "_download_kic", none)
    with pytest.raises(NoDataError):
        fetch.fetch_light_curve(1, cache_dir=tmp_path, retries=3)
    assert len(calls) == 1


def test_timeout(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "_download_kic", lambda kic: threading.Event().wait(1.0))
    with pytest.raises(FetchTimeoutError, match="did not respond"):
        fetch.fetch_light_curve(1, cache_dir=tmp_path, timeout=0.05, retries=0)


def test_corrupt_cache_is_ignored(curve, tmp_path, monkeypatch):
    path = fetch.cache_file(7, tmp_path)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"garbage")
    monkeypatch.setattr(fetch, "_download_kic", lambda kic: curve)
    assert len(fetch.fetch_light_curve(7, cache_dir=tmp_path)) == len(curve)
