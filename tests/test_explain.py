import numpy as np
import pytest
import torch

from exoscope.explain import ExplainUnavailableError, explain
from exoscope.inference import ModelBundle, default_model_config, load_model
from exoscope.model import TwoBranchCNN


def test_stub_mode_refuses():
    with pytest.raises(ExplainUnavailableError):
        explain(load_model(), np.zeros(2001, np.float32), np.zeros(201, np.float32))


def test_attribution_shapes_with_random_model():
    torch.manual_seed(0)
    bundle = ModelBundle(TwoBranchCNN().eval(), default_model_config(), False, "rand")
    g, loc = np.random.randn(2001).astype(np.float32), np.random.randn(201).astype(np.float32)
    a = explain(bundle, g, loc, n_steps=8)
    assert a.global_attr.shape == (2001,) and a.local_attr.shape == (201,)
    assert np.isfinite(a.global_attr).all() and np.isfinite(a.local_attr).all()
