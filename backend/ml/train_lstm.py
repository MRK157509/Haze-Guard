"""Train and evaluate a session-separated PyTorch LSTM from processed GNSS JSON."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path
from typing import Iterable

import numpy as np
import torch
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.preprocessing import StandardScaler
from torch import nn

from ml.dataset import session_label
from ml.features import FEATURE_NAMES, extract_session_features
from ml.lstm import TemporalLSTM


def session_split(session_ids: list[tuple[int, int]]) -> tuple[list[tuple[int, int]], list[tuple[int, int]], list[tuple[int, int]]]:
    """Split unique recording sessions, never individual adjacent rows."""
    unique = sorted(set(session_ids))
    if len(unique) < 3:
        raise ValueError(
            "At least three labelled recording sessions are required "
            "for train/validation/test session separation"
        )
    train_end = max(1, int(len(unique) * 0.60))
    validation_end = max(train_end + 1, int(len(unique) * 0.80))
    if validation_end >= len(unique):
        raise ValueError("Not enough recording sessions for three non-empty splits")
    return unique[:train_end], unique[train_end:validation_end], unique[validation_end:]


def build_windows(
    processed_root: Path,
    session_ids: Iterable[tuple[int, int]],
    sequence_length: int,
    stride: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build (window, label, session) arrays from complete temporal sequences."""
    windows: list[np.ndarray] = []
    labels: list[str] = []
    sessions: list[str] = []

    for day, hour in session_ids:
        features, timestamps = extract_session_features(processed_root, day, hour)
        sequence_labels = np.asarray(
            [session_label(day, hour, str(timestamp)) for timestamp in timestamps],
            dtype=object,
        )
        for start in range(0, features.shape[0] - sequence_length + 1, stride):
            end = start + sequence_length
            segment_labels = sequence_labels[start:end]
            counts = {name: int(np.sum(segment_labels == name)) for name in ("normal", "spoofing", "jamming")}
            label = max(counts, key=counts.get)
            if counts[label] == 0:
                continue
            windows.append(features[start:end])
            labels.append(label)
            sessions.append(f"{day}:{hour}")

    if not windows:
        raise ValueError("No complete temporal windows were produced")
    return np.asarray(windows, dtype=np.float32), np.asarray(labels, dtype=object), np.asarray(sessions, dtype=object)


def train(args: argparse.Namespace) -> int:
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)

    processed_root = Path(args.dataset_root).expanduser().resolve()
    sessions = [
        tuple(int(value) for value in session_text.split(":", maxsplit=1))
        for session_text in args.sessions
    ]
    train_sessions, validation_sessions, test_sessions = session_split(sessions)

    train_x, train_y, _ = build_windows(processed_root, train_sessions, args.sequence_length, args.stride)
    validation_x, validation_y, _ = build_windows(processed_root, validation_sessions, args.sequence_length, args.stride)
    test_x, test_y, test_session_ids = build_windows(processed_root, test_sessions, args.sequence_length, args.stride)

    label_names = tuple(sorted(set(np.concatenate((train_y, validation_y, test_y)).tolist())))
    if set(label_names) != {"normal", "spoofing", "jamming"}:
        raise ValueError(
            "Session split must contain normal, spoofing, and jamming labels "
            "in the training corpus"
        )
    label_to_index = {name: index for index, name in enumerate(label_names)}

    scaler = StandardScaler()
    flat_train = train_x.reshape(-1, len(FEATURE_NAMES))
    scaler.fit(flat_train)
    train_scaled = (train_x - scaler.mean_.astype(np.float32)) / np.sqrt(scaler.var_).astype(np.float32)
    validation_scaled = (validation_x - scaler.mean_.astype(np.float32)) / np.sqrt(scaler.var_).astype(np.float32)
    test_scaled = (test_x - scaler.mean_.astype(np.float32)) / np.sqrt(scaler.var_).astype(np.float32)

    model = TemporalLSTM(
        input_size=len(FEATURE_NAMES),
        hidden_size=args.hidden_size,
        num_classes=len(label_names),
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=args.learning_rate)
    class_counts = np.bincount(
        [label_to_index[label] for label in train_y],
        minlength=len(label_names),
    )
    weights = torch.from_numpy(
        (sum(class_counts) / np.maximum(class_counts, 1)).astype(np.float32)
    )
    loss_function = nn.CrossEntropyLoss(weight=weights)

    train_tensor = torch.from_numpy(train_scaled.astype(np.float32))
    train_targets = torch.tensor([label_to_index[label] for label in train_y], dtype=torch.long)

    model.train()
    for _epoch in range(args.epochs):
        optimizer.zero_grad()
        logits = model(train_tensor)
        loss = loss_function(logits, train_targets)
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        validation_predictions = torch.argmax(
            model(torch.from_numpy(validation_scaled.astype(np.float32))),
            dim=1,
        ).cpu().numpy()
        test_predictions = torch.argmax(
            model(torch.from_numpy(test_scaled.astype(np.float32))),
            dim=1,
        ).cpu().numpy()

    validation_targets = np.asarray([label_to_index[label] for label in validation_y])
    test_targets = np.asarray([label_to_index[label] for label in test_y])
    inverse_labels = np.asarray(label_names)
    report = classification_report(
        test_targets,
        test_predictions,
        labels=list(range(len(label_names))),
        target_names=list(label_names),
        zero_division=0,
        output_dict=True,
    )

    artifact_dir = Path(args.artifact_dir).expanduser().resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), artifact_dir / "model.pt")
    metadata = {
        "feature_names": list(FEATURE_NAMES),
        "label_names": list(label_names),
        "sequence_length": args.sequence_length,
        "hidden_size": args.hidden_size,
        "mean": scaler.mean_.astype(float).tolist(),
        "scale": np.sqrt(scaler.var_).astype(float).tolist(),
        "model_version": args.model_version,
        "dataset_root": str(processed_root),
        "sessions": {
            "train": [f"{day}:{hour}" for day, hour in train_sessions],
            "validation": [f"{day}:{hour}" for day, hour in validation_sessions],
            "test": [f"{day}:{hour}" for day, hour in test_sessions],
        },
        "split_method": "contiguous_session-level split; no random row/window splitting",
        "validation_accuracy": float(np.mean(validation_predictions == validation_targets)),
        "test_accuracy": float(np.mean(test_predictions == test_targets)),
        "test_class_distribution": {
            name: int(np.sum(test_y == name)) for name in label_names
        },
        "test_confusion_matrix": confusion_matrix(
            test_targets,
            test_predictions,
            labels=list(range(len(label_names))),
        ).tolist(),
        "test_classification_report": report,
        "test_sessions": sorted(set(test_session_ids.tolist())),
        "confidence_calibrated": False,
    }
    model_bytes = (artifact_dir / "model.pt").read_bytes()
    metadata["model_sha256"] = hashlib.sha256(model_bytes).hexdigest()
    (artifact_dir / "metadata.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(metadata, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Train a session-separated HazeGuard LSTM")
    parser.add_argument("--dataset-root", required=True)
    parser.add_argument("--artifact-dir", required=True)
    parser.add_argument("--sessions", nargs="+", required=True, help="Recording sessions as DAY:HOUR")
    parser.add_argument("--sequence-length", type=int, default=60)
    parser.add_argument("--stride", type=int, default=30)
    parser.add_argument("--hidden-size", type=int, default=64)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--learning-rate", type=float, default=0.001)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--model-version", default="lstm-yunnan-v1")
    args = parser.parse_args()
    return train(args)


if __name__ == "__main__":
    raise SystemExit(main())
