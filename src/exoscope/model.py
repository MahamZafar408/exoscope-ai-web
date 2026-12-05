"""TwoBranchCNN: parallel 1D CNN branches over the global and local views.

This is the architecture that was trained in Colab (Phase 4b). The layer ORDER and INDEXES
matter: ``model.pt`` stores weights under names such as ``global_branch.4.weight`` and
``head.1.weight``, so the module must be built exactly like this to load them.

    block i   = Conv1d -> BatchNorm1d -> ReLU -> MaxPool1d(2)      (4 layers, indexes 4i..4i+3)
    channels  = min(base_channels * 2**i, max_channels)            (16, 32, 64, 64, 64)
    head      = Dropout -> Linear -> ReLU -> Dropout -> Linear(1)  (Linear layers at 1 and 4)

Defaults below equal the values stored in ``models/best_model/config.json`` -> ``"model"``.
"""

from __future__ import annotations

import torch
from torch import nn

from exoscope import config


def _conv_branch(
    n_blocks: int, base_channels: int, max_channels: int, kernel: int
) -> nn.Sequential:
    """Stacked Conv1d + BatchNorm + ReLU + MaxPool blocks (channels capped at max_channels)."""
    layers: list[nn.Module] = []
    in_ch = 1
    for i in range(n_blocks):
        out_ch = min(base_channels * 2**i, max_channels)
        layers += [
            nn.Conv1d(in_ch, out_ch, kernel_size=kernel, padding=kernel // 2),
            nn.BatchNorm1d(out_ch),
            nn.ReLU(),
            nn.MaxPool1d(kernel_size=2, stride=2),
        ]
        in_ch = out_ch
    return nn.Sequential(*layers)


class TwoBranchCNN(nn.Module):
    """Global branch (5 blocks) and local branch (2 blocks), then a small MLP head.

    Inputs have shape ``(batch, 1, length)``; ``forward`` returns logits ``(batch,)``.
    """

    def __init__(
        self,
        global_bins: int = config.GLOBAL_BINS,
        local_bins: int = config.LOCAL_BINS,
        *,
        global_blocks: int = 5,
        local_blocks: int = 2,
        base_channels: int = 16,
        max_channels: int = 64,
        kernel_size: int = 5,
        hidden: int = 64,
        dropout: float = 0.5,
    ) -> None:
        super().__init__()
        self.global_bins, self.local_bins = global_bins, local_bins
        self.global_branch = _conv_branch(global_blocks, base_channels, max_channels, kernel_size)
        self.local_branch = _conv_branch(local_blocks, base_channels, max_channels, kernel_size)
        with torch.no_grad():
            was_training = self.training
            self.eval()  # BatchNorm cannot run on a single sample in train mode
            g_dim = self.global_branch(torch.zeros(1, 1, global_bins)).numel()
            l_dim = self.local_branch(torch.zeros(1, 1, local_bins)).numel()
            self.train(was_training)
        self.head = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(g_dim + l_dim, hidden),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden, 1),
        )

    def forward(self, global_x: torch.Tensor, local_x: torch.Tensor) -> torch.Tensor:
        """Return logits with shape ``(batch,)``."""
        g = self.global_branch(global_x).flatten(1)
        loc = self.local_branch(local_x).flatten(1)
        return self.head(torch.cat([g, loc], dim=1)).squeeze(-1)

    @torch.no_grad()
    def predict_proba(self, global_x: torch.Tensor, local_x: torch.Tensor) -> torch.Tensor:
        """Sigmoid of the logits, shape ``(batch,)``. Call ``eval()`` first."""
        return torch.sigmoid(self.forward(global_x, local_x))
