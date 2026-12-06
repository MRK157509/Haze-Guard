# Yunnan GNSS dataset preparation

The Yunnan University GNSS dataset, Part III, is an external research dataset.
It is not committed to this repository and must be supplied through a local
configurable path.

## Known processed structure

A representative session contains three processed JSON files:

- `observationHH.json`: 1 Hz GNSS observation measurements.
- `pvtSolutionHH.json`: PVT and clock/DOP solution fields.
- `satelliteInfomationHH.json`: satellite use, C/N0, elevation, azimuth, quality,
  and health fields.

In the inspected 12:00 session, `observation12.json`,
`pvtSolution12.json`, and `satelliteInfomation12.json` each contain
`recordTime` plus 3600 one-second records.

The first inspected file uses the `recordTime` key and no explicit label field.
The dataset scripts provide session-level attack intervals, but their meaning
and any licence terms must be verified against the original dataset
documentation before research or release use.

## Session-derived labels

`backend/ml/dataset.py` reconstructs labels for the intervals documented in the
supplied MATLAB `main.m`:

| Session | Label | Inclusive intervals |
| --- | --- | --- |
| 2023-12-21 12:xx | spoofing | 12:32:30--12:37:00; 12:38:41--12:41:20; 12:44:05--12:55:50; 12:57:00--12:59:59 |
| 2023-12-21 12:xx | normal | Every record outside spoofing intervals |
| 2023-12-21 17:xx | jamming | 17:00:20--17:01:26; 17:03:00--17:04:00; 17:06:00--17:07:00 |
| 2023-12-21 17:xx | normal | Every record outside jamming intervals |

The intervals are retained as session-level research labels, not as proof of
physical-world event validation. Other sessions should not be assumed to be
normal or to belong to these classes until verified.

## Resource-safe parsing

`iter_json_array_items()` streams one top-level JSON array using `ijson`, avoiding
whole-file loading for large processed files. The first implementation slice
also verifies:

- dataset record timestamps
- inclusive label interval boundaries
- normal/attack classification
- malformed or out-of-contract record times

## LSTM feature and training contract

The LSTM implementation uses 27 fixed numeric features:

- 10 PVT fields: satellite count, latitude, longitude, height, velocity,
  accuracy, and ground speed.
- 5 GPS satellite aggregates: satellite count, C/N0, elevation, azimuth,
  and pseudorange residual.
- 12 GPS/Galileo/BeiDou observation aggregates: mean and standard deviation
  for C/N0 in the G1/G2, E1/E2, and B1/B2 bands.

The sequence length is configurable and defaults to 60 one-second records.
Training windows advance by a configurable stride and do not split inside a
window. The training CLI requires at least three unique recording sessions and
splits contiguous session groups into train, validation, and test partitions.
It does not use random row/window-level splitting.

The supplied data currently establishes explicit labels only for the 12:00
spoofing session and 17:00 jamming session. It is therefore insufficient to
claim a trained three-class, three-split model; the CLI refuses to produce
evaluation artifacts unless the specified session set provides adequate
session-level coverage.
