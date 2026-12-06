"""Tests for fail-safe LSTM artifact loading and temporal inference."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from ml.features import FEATURE_NAMES
from ml.inference import ObservationInferenceEngine
from ml.lstm import LstmArtifact, TemporalLSTM


class LstmInferenceTests(unittest.TestCase):
    def test_missing_artifact_is_explicit_and_not_normal(self) -> None:
        engine = ObservationInferenceEngine("/definitely/missing/hazeguard-model")
        result = engine.predict({"node_id": "node-01", "metadata": {"gnss_features": {}}})
        self.assertEqual(result["status"], "unavailable")
        self.assertNotIn("label", result)

    def test_missing_feature_names_are_explicit_inference_errors(self) -> None:
        engine = ObservationInferenceEngine.__new__(ObservationInferenceEngine)
        engine._artifact_error = None
        engine._logger = __import__("logging").getLogger("test")
        engine._windows = __import__("collections").defaultdict(
            __import__("collections").deque
        )
        engine._artifact = SimpleNamespace(
            metadata=SimpleNamespace(
                sequence_length=2,
                model_version="test-model",
            )
        )
        result = engine.predict({
            "node_id": "node-01",
            "metadata": {"gnss_features": {"lat": 18.6}},
        })
        self.assertEqual(result["status"], "inference_error")
        self.assertEqual(result["reason"], "invalid_or_missing_features")

    def test_complete_window_returns_versioned_model_prediction(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            artifact_dir = Path(directory)
            model = TemporalLSTM(
                input_size=len(FEATURE_NAMES),
                hidden_size=4,
                num_classes=3,
            )
            torch.save(model.state_dict(), artifact_dir / "model.pt")
            (artifact_dir / "metadata.json").write_text(
                json.dumps({
                    "feature_names": list(FEATURE_NAMES),
                    "label_names": ["jamming", "normal", "spoofing"],
                    "sequence_length": 2,
                    "hidden_size": 4,
                    "mean": [0.0] * len(FEATURE_NAMES),
                    "scale": [1.0] * len(FEATURE_NAMES),
                    "model_version": "test-lstm-v1",
                }),
                encoding="utf-8",
            )
            artifact = LstmArtifact(artifact_dir)
            result = artifact.predict(np.zeros((2, len(FEATURE_NAMES)), dtype=np.float32))

        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["model_version"], "test-lstm-v1")
        self.assertIn(result["label"], ("jamming", "normal", "spoofing"))
        self.assertGreaterEqual(result["confidence"], 1)
        self.assertLessEqual(result["confidence"], 10)
        self.assertFalse(result["calibrated"])


if __name__ == "__main__":
    unittest.main()
