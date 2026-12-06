"""PyTorch LSTM architecture and artifact loading."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

import json
import numpy as np
import torch
from torch import nn


class TemporalLSTM(nn.Module):
    def __init__(self, input_size: int, hidden_size: int, num_classes: int) -> None:
        super().__init__()
        self.lstm = nn.LSTM(input_size=input_size, hidden_size=hidden_size, batch_first=True)
        self.output = nn.Linear(hidden_size, num_classes)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        _outputs, (hidden, _cell) = self.lstm(inputs)
        return self.output(hidden[-1])


@dataclass(frozen=True)
class ArtifactMetadata:
    feature_names: tuple[str, ...]
    label_names: tuple[str, ...]
    sequence_length: int
    mean: tuple[float, ...]
    scale: tuple[float, ...]
    model_version: str


class LstmArtifact:
    """Load a versioned LSTM artifact and perform deterministic inference."""

    def __init__(self, artifact_dir: str | Path) -> None:
        self._artifact_dir = Path(artifact_dir)
        metadata_path = self._artifact_dir / "metadata.json"
        if not metadata_path.exists():
            raise FileNotFoundError(f"Missing LSTM metadata: {metadata_path}")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        self.metadata = ArtifactMetadata(
            feature_names=tuple(metadata["feature_names"]),
            label_names=tuple(metadata["label_names"]),
            sequence_length=int(metadata["sequence_length"]),
            mean=tuple(float(value) for value in metadata["mean"]),
            scale=tuple(float(value) for value in metadata["scale"]),
            model_version=str(metadata["model_version"]),
        )
        if len(self.metadata.mean) != len(self.metadata.feature_names):
            raise ValueError("LSTM mean length does not match feature names")
        if len(self.metadata.scale) != len(self.metadata.feature_names):
            raise ValueError("LSTM scale length does not match feature names")

        model_path = self._artifact_dir / "model.pt"
        if not model_path.exists():
            raise FileNotFoundError(f"Missing LSTM model: {model_path}")
        self.model = TemporalLSTM(
            input_size=len(self.metadata.feature_names),
            hidden_size=int(metadata["hidden_size"]),
            num_classes=len(self.metadata.label_names),
        )
        state = torch.load(model_path, map_location="cpu", weights_only=True)
        self.model.load_state_dict(state)
        self.model.eval()

    def predict(self, feature_rows: np.ndarray) -> Mapping[str, object]:
        rows = np.asarray(feature_rows[-self.metadata.sequence_length:], dtype=np.float32)
        if rows.ndim != 2 or rows.shape[0] != self.metadata.sequence_length:
            raise ValueError("LSTM inference requires a complete feature window")
        if rows.shape[1] != len(self.metadata.feature_names):
            raise ValueError("LSTM inference feature width mismatch")

        mean = np.asarray(self.metadata.mean, dtype=np.float32)
        scale = np.asarray(self.metadata.scale, dtype=np.float32)
        scaled = (rows - mean) / np.where(scale > 1e-12, scale, 1.0)
        inputs = torch.from_numpy(scaled).unsqueeze(0)
        with torch.no_grad():
            probabilities = torch.softmax(self.model(inputs), dim=1).cpu().numpy()[0]
        index = int(np.argmax(probabilities))
        confidence = 1.0 + 9.0 * float(probabilities[index])
        return {
            "status": "ready",
            "label": self.metadata.label_names[index],
            "confidence": round(min(10.0, max(1.0, confidence)), 2),
            "model_version": self.metadata.model_version,
            "calibrated": False,
        }
