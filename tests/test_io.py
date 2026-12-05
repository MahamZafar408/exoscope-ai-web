import numpy as np
import pytest

from conftest import csv_bytes, synthetic_curve
from exoscope.io import (
    CsvValidationError,
    InvalidTransitParamsError,
    load_demo_curve,
    load_demo_index,
    parse_light_curve_csv,
    validate_transit_params,
)


def test_good_csv(curve):
    lc = parse_light_curve_csv(csv_bytes(curve))
    assert len(lc) == len(curve)
    assert lc.flux_err is not None


def test_case_insensitive_columns_without_err(curve):
    data = "\n".join(
        ["Time, FLUX"] + [f"{t},{f}" for t, f in zip(curve.time, curve.flux, strict=True)]
    )
    assert len(parse_light_curve_csv(data.encode())) == len(curve)


def test_unsorted_and_duplicates_are_fixed():
    lc = synthetic_curve(span=60)
    t, f = lc.time.copy(), lc.flux.copy()
    t[[10, 20]] = t[[20, 10]]
    t[30] = t[31]
    data = "\n".join(["time,flux"] + [f"{a},{b}" for a, b in zip(t, f, strict=True)]).encode()
    out = parse_light_curve_csv(data)
    assert np.all(np.diff(out.time) > 0)
    assert any("sorted" in n for n in out.notes)
    assert any("duplicate" in n for n in out.notes)


@pytest.mark.parametrize(
    ("data", "fragment"),
    [
        (b"", "empty"),
        (b"time,flux\n", "at least 1000"),
        (b"a,b\n1,2\n", "Missing required"),
        (b"time,flux,TIME\n1,2,3\n", "unique"),
        (b"\xff\xfe\x00bad", "UTF-8"),
    ],
)
def test_bad_files(data, fragment):
    with pytest.raises(CsvValidationError, match=fragment):
        parse_light_curve_csv(data)


def test_non_numeric_names_row(curve):
    lines = csv_bytes(curve).decode().split("\n")
    lines[5] = "abc,1.0,0.1"
    with pytest.raises(CsvValidationError, match=r"row 6.*'abc'"):
        parse_light_curve_csv("\n".join(lines).encode())


def test_size_limit(curve):
    with pytest.raises(CsvValidationError, match="limit is"):
        parse_light_curve_csv(csv_bytes(curve), max_bytes=1000)


def test_too_few_points():
    data = "\n".join(["time,flux"] + [f"{i},1.0" for i in range(500)]).encode()
    with pytest.raises(CsvValidationError, match="at least 1000"):
        parse_light_curve_csv(data)


def test_time_span_too_short():
    data = "\n".join(["time,flux"] + [f"{i * 0.0005},1.0" for i in range(1500)]).encode()
    with pytest.raises(CsvValidationError, match="spans only"):
        parse_light_curve_csv(data)


def test_zero_centred_flux_rejected():
    lc = synthetic_curve(span=60)
    data = "\n".join(
        ["time,flux"] + [f"{t},{f - 5}" for t, f in zip(lc.time, lc.flux, strict=True)]
    ).encode()
    with pytest.raises(CsvValidationError, match="median flux"):
        parse_light_curve_csv(data)


@pytest.mark.parametrize(
    ("p", "t0", "d", "fragment"),
    [
        (-1, 2, 3, "Period"),
        (5, 2, 0, "Duration"),
        (1, 2, 30, "shorter than the period"),
        (5, 1e9, 3, "far outside"),
        (float("nan"), 2, 3, "finite"),
    ],
)
def test_bad_transit_params(p, t0, d, fragment):
    with pytest.raises(InvalidTransitParamsError, match=fragment):
        validate_transit_params(p, t0, d, np.linspace(0, 100, 50))


def test_demo_loader_rejects_unknown_ids():
    assert len(load_demo_index()) == 10
    for bad in ("../x", "nope", ""):
        with pytest.raises(Exception, match="Unknown demo"):
            load_demo_curve(bad)
