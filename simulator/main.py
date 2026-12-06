"""Command-line entry point for the HazeGuard GNSS software simulator."""

from __future__ import annotations

import itertools
import logging
import time
from datetime import datetime, timedelta, timezone

from .config import SimulatorSettings, parse_settings
from .generator import SimulationGenerator
from .publisher import MqttObservationPublisher


def historical_demo_times(count: int, now: datetime | None = None) -> list[datetime]:
    """Return bounded sample timestamps spread over the preceding six months."""
    if count <= 0:
        return []
    current_time = now or datetime.now(timezone.utc)
    history_start = current_time - timedelta(days=180)
    return [
        history_start + timedelta(days=180 * index / count)
        for index in range(count)
    ]


def run(settings: SimulatorSettings) -> int:
    """Run until interrupted, duration expires, or the requested count is published."""
    generator = SimulationGenerator(seed=settings.seed)
    publisher = MqttObservationPublisher(settings)
    started_at = time.monotonic()
    published_count = 0
    nodes = itertools.cycle(settings.node_ids)
    try:
        publisher.connect()
        logging.info("Simulator started: nodes=%s scenario=%s", ",".join(settings.node_ids), settings.scenario)
        if settings.history_events:
            history_times = iter(historical_demo_times(settings.history_events))
            history_generator = SimulationGenerator(
                seed=settings.seed,
                clock=lambda: next(history_times),
            )
            history_scenarios = ("normal", "spoofing", "jamming")
            for index in range(settings.history_events):
                node_id = settings.node_ids[index % len(settings.node_ids)]
                scenario = history_scenarios[index % len(history_scenarios)]
                observation = history_generator.generate(node_id, scenario)
                if not publisher.publish(observation):
                    raise ConnectionError("Could not publish the historical demo event batch")
            logging.info(
                "Published %d historical demo events across the previous six months",
                settings.history_events,
            )
        while True:
            if settings.duration_seconds is not None and time.monotonic() - started_at >= settings.duration_seconds:
                logging.info("Simulator duration reached")
                break
            if settings.max_observations is not None and published_count >= settings.max_observations:
                logging.info("Simulator published requested observation count")
                break
            node_id = next(nodes)
            observation = generator.generate(node_id, settings.scenario)
            if publisher.publish(observation):
                published_count += 1
            time.sleep(settings.interval_seconds)
    except KeyboardInterrupt:
        logging.info("Simulator stopped by Ctrl+C")
    except ConnectionError as exc:
        logging.error("Simulator could not start: %s", exc)
        return 1
    finally:
        publisher.close()
    return 0


def main() -> int:
    """Parse configuration and configure concise console diagnostics."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    return run(parse_settings())


if __name__ == "__main__":
    raise SystemExit(main())
