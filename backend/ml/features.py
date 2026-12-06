"""Fixed feature extraction for Yunnan GNSS temporal records."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

import numpy as np

from ml.dataset import iter_json_array_items


PVT_FEATURES = (
    "pvt.numSV",
    "pvt.lat",
    "pvt.lon",
    "pvt.height",
    "pvt.velN",
    "pvt.velE",
    "pvt.velD",
    "pvt.hAcc",
    "pvt.vAcc",
    "pvt.gSpeed",
)

SATELLITE_FEATURES = (
    "satellite.numSvs",
    "satellite.cno.mean",
    "satellite.elevation.mean",
    "satellite.azimuth.mean",
    "satellite.prRes.mean",
)

OBSERVATION_FEATURES = (
    "observation.cn0.G1.mean",
    "observation.cn0.G1.std",
    "observation.cn0.G2.mean",
    "observation.cn0.G2.std",
    "observation.cn0.E1.mean",
    "observation.cn0.E1.std",
    "observation.cn0.E2.mean",
    "observation.cn0.E2.std",
    "observation.cn0.B1.mean",
    "observation.cn0.B1.std",
    "observation.cn0.B2.mean",
    "observation.cn0.B2.std",
)

FEATURE_NAMES = PVT_FEATURES + SATELLITE_FEATURES + OBSERVATION_FEATURES


def _series(path: Path, key: str) -> list[Any]:
    return list(iter_json_array_items(path, f"{key}.item"))


def _numeric(values: Iterable[Any]) -> np.ndarray:
    return np.asarray([float(value) if value is not None else np.nan for value in values], dtype=np.float32)


def _aggregate_series(values: list[Any]) -> tuple[np.ndarray, np.ndarray]:
    means: list[float] = []
    stds: list[float] = []
    for row in values:
        if isinstance(row, list):
            finite = [float(value) for value in row if isinstance(value, (int, float)) and np.isfinite(value) and value != 0]
        else:
            finite = []
        means.append(float(np.mean(finite)) if finite else 0.0)
        stds.append(float(np.std(finite)) if finite else 0.0)
    return np.asarray(means, dtype=np.float32), np.asarray(stds, dtype=np.float32)


def extract_session_features(processed_root: Path, day: int, hour: int) -> tuple[np.ndarray, np.ndarray]:
    """Load one 1 Hz session and return (T, feature_count) and timestamps."""
    session_dir = processed_root / str(day) / "Processed data"
    if not session_dir.exists():
        session_dir = processed_root

    pvt_path = session_dir / f"pvtSolution{hour}.json"
    sat_path = session_dir / f"satelliteInfomation{hour}.json"
    obs_path = session_dir / f"observation{hour}.json"

    pvt = np.column_stack([
        _numeric(_series(pvt_path, key))
        for key in (
            "numSV", "lat", "lon", "height", "velN", "velE",
            "velD", "hAcc", "vAcc", "gSpeed",
        )
    ])

    sat_num = _numeric(_series(sat_path, "numSvs"))
    sat_cno = _aggregate_series(_series(sat_path, "cno_G"))
    sat_elev = _aggregate_series(_series(sat_path, "elev_G"))
    sat_azim = _aggregate_series(_series(sat_path, "azim_G"))
    sat_prres = _aggregate_series(_series(sat_path, "prRes_G"))

    sat = np.column_stack([
        sat_num,
        sat_cno[0],
        sat_elev[0],
        sat_azim[0],
        sat_prres[0],
    ])

    obs_columns: list[np.ndarray] = []
    for key in ("cn0_G1", "cn0_G2", "cn0_E1", "cn0_E2", "cn0_B1", "cn0_B2"):
        means, stds = _aggregate_series(_series(obs_path, key))
        obs_columns.extend((means, stds))
    observations = np.column_stack(obs_columns)

    record_times = list(iter_json_array_items(pvt_path, "recordTime.item"))
    length = min(pvt.shape[0], sat.shape[0], observations.shape[0], len(record_times))
    features = np.column_stack((pvt[:length], sat[:length], observations[:length])).astype(np.float32)
    features = np.nan_to_num(features, nan=0.0, posinf=0.0, neginf=0.0)
    return features, np.asarray(record_times[:length], dtype=object)

