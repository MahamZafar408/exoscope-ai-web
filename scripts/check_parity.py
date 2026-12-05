"""Check that the app's preprocessing reproduces the views your Colab Phase 3 produced.

        python scripts/check_parity.py --processed test.npz --raw-dir lightcurves
        --index dataset_index.csv

    test.npz           from Drive: ExoScope-AI/data/processed/test.npz
                     (x_global, x_local, kepoi_name)
  lightcurves        from Drive: ExoScope-AI/data/raw/lightcurves     (kic_<id>.npz files)
  dataset_index.csv  from Drive: ExoScope-AI/data/metadata/dataset_index.csv

Prints the correlation and max difference per KOI. Correlation ~1.0 means the app sees the
same inputs as the network did in training. Low values mean preprocess.py differs from Colab's.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exoscope import config  # noqa: E402
from exoscope.preprocess import make_views  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--processed", required=True)
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--index", required=True)
    ap.add_argument("--n", type=int, default=20)
    a = ap.parse_args()
    cfg = json.loads((config.DEFAULT_MODEL_DIR / "config.json").read_text())
    z = np.load(a.processed, allow_pickle=True)
    idx = pd.read_csv(a.index).set_index("kepoi_name")
    names = z["kepoi_name"].astype(str)
    rows = []
    for i in range(min(a.n, len(names))):
        r = idx.loc[names[i]]
        d = np.load(Path(a.raw_dir) / f"kic_{int(r['kepid'])}.npz")
        v = make_views(d["time"], d["flux"], d["flux_err"], r["koi_period"], r["koi_time0bk"],
                       r["koi_duration"], model_config=cfg)  # fmt: skip
        rows.append(
            {
                "kepoi": names[i],
                "corr_local": np.corrcoef(v.local_view, z["x_local"][i])[0, 1],
                "maxdiff_local": np.abs(v.local_view - z["x_local"][i]).max(),
                "corr_global": np.corrcoef(v.global_view, z["x_global"][i])[0, 1],
                "maxdiff_global": np.abs(v.global_view - z["x_global"][i]).max(),
            }
        )
    df = pd.DataFrame(rows)
    print(df.round(3).to_string(index=False))
    print(
        "\nmedian corr  local:",
        round(df.corr_local.median(), 4),
        " global:",
        round(df.corr_global.median(), 4),
    )


if __name__ == "__main__":
    main()
