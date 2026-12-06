"""Fail-safe temporal inference for MQTT observations."""

from __future__ import annotations

import logging
from collections import defaultdict, deque
from pathlib import Path
from typing import Mapping

import numpy as np

from ml.features import FEATURE_NAMES
from ml.lstm import LstmArtifact


class ObservationInferenceEngine:
    """Maintain per-node temporal windows and apply a versioned LSTM artifact."""

    def __init__(self, artifact_dir: str | Path | None = None, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger(__name__)
        self._artifact: LstmArtifact | None = None
        self._windows: dict[str, deque[np.ndarray]] = defaultdict(deque)
        self._artifact_error: str | None = None
        if artifact_dir is not None:
            try:
                self._artifact = LstmArtifact(artifact_dir)
            except (FileNotFoundError, ValueError, KeyError, RuntimeError) as exc:
                self._artifact_error = str(exc)
                self._logger.error("LSTM artifact unavailable: %s", exc)

    @property
    def status(self) -> dict[str, object]:
        if self._artifact is not None:
            return {"status": "ready", "model_version": self._artifact.metadata.model_version}
        return {"status": "unavailable", "reason": self._artifact_error or "artifact_not_configured"}

    def predict(self, observation: Mapping[str, object]) -> dict[str, object]:
        if self._artifact is None:
            return self.status

        metadata = observation.get("metadata")
        if not isinstance(metadata, Mapping):
            return {"status": "inference_error", "reason": "missing_metadata"}
        feature_map = metadata.get("gnss_features")
        if not isinstance(feature_map, Mapping):
            return {"status": "inference_error", "reason": "missing_feature_window"}

        try:
            row = np.asarray(
                [float(feature_map[name]) for name in FEATURE_NAMES],
                dtype=np.float32,
            )
        except (KeyError, TypeError, ValueError, OverflowError):
            return {"status": "inference_error", "reason": "invalid_or_missing_features"}

        node_id = str(observation["node_id"])
        window = self._windows[node_id]
        window.append(row)
        while len(window) > self._artifact.metadata.sequence_length:
            window.popleft()
        if len(window) < self._artifact.metadata.sequence_length:
            return {
                "status": "insufficient_window",
                "reason": "collecting_temporal_window",
                "model_version": self._artifact.metadata.model_version,
            }

        try:
            return dict(self._artifact.predict(np.asarray(window, dtype=np.float32)))
        except (ValueError, RuntimeError) as exc:
            self._logger.exception("LSTM inference failed")
            return {"status": "inference_error", "reason": str(exc)}
