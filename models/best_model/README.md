# Model artifacts (from the Colab Phase 6 handoff)

| File | Contents |
|---|---|
| `model.pt` | `state_dict` of `exoscope.model.TwoBranchCNN` (Conv-BatchNorm-ReLU-Pool blocks, channels 16/32/64/64/64 global, 16/32 local, head 5568 -> 64 -> 1) |
| `config.json` | Written by Colab: bins, `threshold`, `inconclusive_band`, `model` (architecture kwargs), `preprocess` (view-building parameters), `normalization` (text) |
| `metrics.json` | Colab format (`test`, `test_ci95`, `split_sizes`, ...). The app flattens it for the Model Card |
| `baseline_metrics.json` | Random-forest baseline, for reference |

The app reads `config.json -> "model"` to build the network and `config.json -> "preprocess"` to build the
views, so replacing these files with a newly trained model needs no code change as long as the layer layout
in `src/exoscope/model.py` is unchanged.

**Do not copy `src/exoscope/*.py` from the Colab handoff over this repo.** `model.py` and `preprocess.py`
here are already adapted; Colab's `explain.py` has a different function signature than the app expects.

Diagnose problems with `python scripts/check_model.py`. Verify that preprocessing matches training with
`python scripts/check_parity.py` (see its docstring).
