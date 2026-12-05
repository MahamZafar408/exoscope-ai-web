import numpy as np
import pandas as pd
import pytest

from exoscope import koi
from exoscope.koi import InvalidKicIdError, KoiTableUnavailableError, lookup_kic, parse_kic_id


@pytest.fixture
def table() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "kepid": [100, 200, 200, 300],
            "kepoi_name": ["K00100.01", "K00200.02", "K00200.01", "K00300.01"],
            "kepler_name": ["Kepler-1 b", None, "Kepler-2 b", np.nan],
            "koi_disposition": ["CONFIRMED", "CANDIDATE", "CONFIRMED", "FALSE POSITIVE"],
            "koi_period": [3.5, 10.0, 5.0, np.nan],
            "koi_time0bk": [131.0, 140.0, 135.0, 120.0],
            "koi_duration": [2.5, 4.0, 3.0, 2.0],
        }
    )


def test_single(table):
    (e,) = lookup_kic(100, table)
    assert e.koi_name == "K00100.01" and e.kepler_name == "Kepler-1 b"
    assert e.disposition == "CONFIRMED" and e.duration_hours == 2.5
    assert "P = 3.5000 d" in e.describe()


def test_multiple_sorted(table):
    entries = lookup_kic(200, table)
    assert [e.koi_name for e in entries] == ["K00200.01", "K00200.02"]
    assert entries[1].kepler_name is None


def test_missing_star_and_unusable_rows(table):
    assert lookup_kic(999, table) == []
    assert lookup_kic(300, table) == []  # NaN period row is skipped


@pytest.mark.parametrize("text", ["abc", "", "-5", "0", "1.5", "1234567890", "12 34"])
def test_bad_kic(text):
    with pytest.raises(InvalidKicIdError):
        parse_kic_id(text)


def test_good_kic():
    assert parse_kic_id(" 11904151 ") == 11904151


def test_table_missing_without_download(tmp_path):
    with pytest.raises(KoiTableUnavailableError):
        koi.load_koi_table(tmp_path / "none.csv", download_if_missing=False)


def test_download_failure_is_friendly(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise OSError("offline")

    monkeypatch.setattr(koi.urllib.request, "urlopen", boom)
    with pytest.raises(KoiTableUnavailableError, match="could not be downloaded"):
        koi.download_koi_table(tmp_path / "t.csv")


def test_load_from_cached_file(tmp_path, table):
    path = tmp_path / "t.csv"
    table.to_csv(path, index=False)
    assert len(koi.load_koi_table(path)) == 4
