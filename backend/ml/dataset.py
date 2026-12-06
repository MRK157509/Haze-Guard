"""Resource-aware loading and label preparation for the Yunnan GNSS dataset."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterator


ATTACK_WINDOWS: dict[tuple[int, int], tuple[tuple[str, str, str], ...]] = {
    (21, 12): (
        ("spoofing", "2023-12-21 12:32:30", "2023-12-21 12:37:00"),
        ("spoofing", "2023-12-21 12:38:41", "2023-12-21 12:41:20"),
        ("spoofing", "2023-12-21 12:44:05", "2023-12-21 12:55:50"),
        ("spoofing", "2023-12-21 12:57:00", "2023-12-21 12:59:59"),
    ),
    (21, 17): (
        ("jamming", "2023-12-21 17:00:20", "2023-12-21 17:01:26"),
        ("jamming", "2023-12-21 17:03:00", "2023-12-21 17:04:00"),
        ("jamming", "2023-12-21 17:06:00", "2023-12-21 17:07:00"),
    ),
}


def session_label(day: int, hour: int, record_time: str) -> str:
    """Return the session-derived label for one dataset record time."""
    timestamp = datetime.strptime(record_time, "%Y-%m-%d %H:%M:%S")
    for label, start_text, end_text in ATTACK_WINDOWS.get((day, hour), ()):
        start = datetime.strptime(start_text, "%Y-%m-%d %H:%M:%S")
        end = datetime.strptime(end_text, "%Y-%m-%d %H:%M:%S")
        if start <= timestamp <= end:
            return label
    if (day, hour) in ATTACK_WINDOWS:
        return "normal"
    raise ValueError("No label intervals are defined for this dataset session")


def iter_json_array_items(path: str | Path, key: str) -> Iterator[object]:
    """Iterate one top-level JSON array without loading the full file."""
    try:
        import ijson
    except ImportError as exc:  # pragma: no cover - deployment dependency
        raise RuntimeError("ijson must be installed to inspect dataset JSON files") from exc

    dataset_path = Path(path)
    with dataset_path.open("rb") as source:
        for item in ijson.items(source, key):
            yield item


def iter_record_labels(path: str | Path, day: int, hour: int) -> Iterator[tuple[str, str]]:
    """Yield (record_time, label) pairs from a processed observation file."""
    for record_time in iter_json_array_items(path, "recordTime.item"):
        if not isinstance(record_time, str):
            raise ValueError("recordTime entries must be strings")
        yield record_time, session_label(day, hour, record_time)



