"""Captum Integrated Gradients over the global and local inputs."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch
from captum.attr import IntegratedGradients

from exoscope import config
from exoscope.errors import ExoScopeError
from exoscope.inference import ModelBundle


class ExplainUnavailableError(ExoScopeError):
    """Explanations cannot be computed (e.g. stub mode)."""


@dataclass(frozen=True)
class Attribution:
    """Signed attributions per input bin (same lengths as the views)."""

    global_attr: np.ndarray
    local_attr: np.ndarray
    convergence_delta: float


def explain(
    bundle: ModelBundle,
    global_view: np.ndarray,
    local_view: np.ndarray,
    *,
    n_steps: int = config.IG_STEPS,
) -> Attribution:
    """Integrated Gradients of the logit with a zero (flat-light-curve) baseline."""
    if bundle.model is None:
        raise ExplainUnavailableError(
            "Explanations are disabled in demo mode: "
            "the placeholder scorer is not a neural network."
        )
    model = bundle.model.eval()
    g = torch.from_numpy(np.ascontiguousarray(global_view, dtype=np.float32))[None, None, :]
    loc = torch.from_numpy(np.ascontiguousarray(local_view, dtype=np.float32))[None, None, :]
    ig = IntegratedGradients(model.forward)
    with torch.enable_grad():
        attrs, delta = ig.attribute(
            (g, loc),
            baselines=(torch.zeros_like(g), torch.zeros_like(loc)),
            n_steps=n_steps,
            return_convergence_delta=True,
        )
    return Attribution(
        global_attr=attrs[0].detach().numpy().reshape(-1),
        local_attr=attrs[1].detach().numpy().reshape(-1),
        convergence_delta=float(delta.abs().mean()),
    )
