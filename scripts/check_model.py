"""Diagnose the trained model files: python scripts/check_model.py [model_dir]

Checks (and says plainly what is wrong): config.json, model.pt vs the architecture in
src/exoscope/model.py (strict load, shapes), a forward pass, metrics.json and the KOI table.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import torch  # noqa: E402

from exoscope import config  # noqa: E402
from exoscope.inference import model_kwargs, normalize_metrics  # noqa: E402
from exoscope.model import TwoBranchCNN  # noqa: E402


def main() -> int:
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else config.DEFAULT_MODEL_DIR
    ok = True
    print("model dir:", d)
    for name in ("model.pt", "config.json", "metrics.json"):
        print(f"  {name:13s}", "found" if (d / name).exists() else "MISSING")
    cfg = json.loads((d / "config.json").read_text())
    kw = model_kwargs(cfg)
    print("architecture kwargs from config.json:", kw)
    model = TwoBranchCNN(int(cfg["global_bins"]), int(cfg["local_bins"]), **kw)
    state = torch.load(d / "model.pt", map_location="cpu", weights_only=True)
    result = model.load_state_dict(state, strict=False)
    if result.missing_keys or result.unexpected_keys:
        ok = False
        print(
            "MISMATCH  missing:", result.missing_keys[:6], "unexpected:", result.unexpected_keys[:6]
        )
        for k, v in state.items():
            mine = model.state_dict().get(k)
            if mine is not None and mine.shape != v.shape:
                print(f"  shape differs {k}: file {tuple(v.shape)} vs code {tuple(mine.shape)}")
    else:
        print("weights load strictly: OK")
    model.eval()
    with torch.no_grad():
        p = model.predict_proba(
            torch.zeros(1, 1, cfg["global_bins"]), torch.zeros(1, 1, cfg["local_bins"])
        )
    print("forward pass OK, score on a flat curve:", round(float(p[0]), 4))
    print("threshold:", cfg.get("threshold"), "| band:", cfg.get("inconclusive_band"))
    m = (
        normalize_metrics(json.loads((d / "metrics.json").read_text()))
        if (d / "metrics.json").exists()
        else None
    )
    print(
        "metrics for Model Card:",
        {k: m[k] for k in ("pr_auc", "precision", "recall") if m and k in m},
    )
    koi = [p for p in (config.KOI_TABLE_PATH, config.KOI_TABLE_COLAB_PATH) if p.exists()]
    print("KOI table:", koi[0] if koi else "missing (the app will try to download it)")
    print("\nRESULT:", "all good" if ok else "PROBLEM FOUND (see above)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
