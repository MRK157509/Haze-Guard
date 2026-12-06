"""Tests for resource-aware Yunnan dataset label preparation."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ml.dataset import iter_record_labels, session_label
from ml.train_lstm import session_split


class DatasetLabelTests(unittest.TestCase):
    def test_spoofing_intervals_are_labelled_inclusively(self) -> None:
        self.assertEqual(session_label(21, 12, "2023-12-21 12:32:30"), "spoofing")
        self.assertEqual(session_label(21, 12, "2023-12-21 12:37:00"), "spoofing")
        self.assertEqual(session_label(21, 12, "2023-12-21 12:37:01"), "normal")

    def test_jamming_intervals_are_labelled_inclusively(self) -> None:
        self.assertEqual(session_label(21, 17, "2023-12-21 17:01:26"), "jamming")
        self.assertEqual(session_label(21, 17, "2023-12-21 17:01:27"), "normal")

    def test_unlabelled_session_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            session_label(21, 13, "2023-12-21 13:00:00")

    def test_record_label_iteration_uses_top_level_record_times(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observation12.json"
            path.write_text(
                json.dumps({
                    "recordTime": [
                        "2023-12-21 12:32:29",
                        "2023-12-21 12:32:30",
                        "2023-12-21 12:37:01",
                    ],
                    "cn0_G1": [[1, 2], [2, 3], [3, 4]],
                }),
                encoding="utf-8",
            )
            labels = list(iter_record_labels(path, 21, 12))

        self.assertEqual(labels, [
            ("2023-12-21 12:32:29", "normal"),
            ("2023-12-21 12:32:30", "spoofing"),
            ("2023-12-21 12:37:01", "normal"),
        ])

    def test_training_split_requires_three_recording_sessions(self) -> None:
        with self.assertRaises(ValueError):
            session_split([(21, 12), (21, 17)])

    def test_training_split_is_contiguous_by_session(self) -> None:
        train, validation, test = session_split([(21, 12), (21, 13), (21, 14), (21, 17), (21, 18)])
        self.assertEqual(train, [(21, 12), (21, 13), (21, 14)])
        self.assertEqual(validation, [(21, 17)])
        self.assertEqual(test, [(21, 18)])


if __name__ == "__main__":
    unittest.main()
