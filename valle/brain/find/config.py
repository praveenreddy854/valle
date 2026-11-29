from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class FindConfig:
    pi_ws_url: str = "ws://rpi.local:8080/brain/find"
    camera_url: str = "http://rpi.local:8081/stream.mjpg"

    detector_model: str = "google/owlv2-base-patch16-ensemble"
    detector_device: str = "auto"
    score_threshold: float = 0.10
    max_results: int = 5

    reconnect_seconds: float = 3.0

    seek_found_score: float = 0.20
    seek_default_max_seconds: float = 60.0
    # Per-action drive duration during seek. Set close to the Pi's
    # VALLE_MAX_DURATION_SECONDS (default 5s) so motors run continuously
    # while we re-send each tick. The Pi's per-command timer is the
    # safety net if the brain dies mid-seek.
    seek_pulse_seconds: float = 4.0

    # Map-guided seek (VALLE_SEEK_MODE=map): spin-scan at waypoints and let the
    # vision LLM choose the next heading from the persistent room map.
    seek_mode: str = "map"
    # Pivot pulse that turns the car roughly 90 degrees. Tune per floor/battery.
    seek_quarter_turn_seconds: float = 0.6
    # Longest forward leg between waypoints.
    seek_leg_seconds: float = 6.0
    seek_planner_effort: str = "low"
    # Household objects auto-labelled in scan views and the live world view.
    annotate_labels: tuple[str, ...] = (
        "chair", "table", "sofa", "bed", "door", "stairs", "shoe", "bag",
        "toy", "ball", "cable", "plant", "pet bowl", "laundry basket",
    )
    annotate_score: float = 0.25

    @classmethod
    def from_env(cls) -> "FindConfig":
        return cls(
            pi_ws_url=os.getenv("VALLE_PI_WS_URL", cls.pi_ws_url),
            camera_url=os.getenv("VALLE_CAMERA_URL", cls.camera_url),
            detector_model=os.getenv("VALLE_DETECTOR_MODEL", cls.detector_model),
            detector_device=os.getenv("VALLE_DETECTOR_DEVICE", cls.detector_device),
            score_threshold=_env_float("VALLE_SCORE_THRESHOLD", cls.score_threshold),
            max_results=_env_int("VALLE_MAX_RESULTS", cls.max_results),
            reconnect_seconds=_env_float(
                "VALLE_RECONNECT_SECONDS", cls.reconnect_seconds
            ),
            seek_found_score=_env_float(
                "VALLE_SEEK_FOUND_SCORE", cls.seek_found_score
            ),
            seek_default_max_seconds=_env_float(
                "VALLE_SEEK_DEFAULT_MAX_SECONDS", cls.seek_default_max_seconds
            ),
            seek_pulse_seconds=_env_float(
                "VALLE_SEEK_PULSE_SECONDS", cls.seek_pulse_seconds
            ),
            seek_mode=os.getenv("VALLE_SEEK_MODE", cls.seek_mode).strip().lower(),
            seek_quarter_turn_seconds=_env_float(
                "VALLE_SEEK_QUARTER_TURN_SECONDS", cls.seek_quarter_turn_seconds
            ),
            seek_leg_seconds=_env_float("VALLE_SEEK_LEG_SECONDS", cls.seek_leg_seconds),
            seek_planner_effort=os.getenv(
                "VALLE_SEEK_PLANNER_EFFORT", cls.seek_planner_effort
            ).strip().lower(),
            annotate_labels=tuple(
                x.strip()
                for x in os.getenv("VALLE_ANNOTATE_LABELS", ",".join(cls.annotate_labels)).split(",")
                if x.strip()
            ),
            annotate_score=_env_float("VALLE_ANNOTATE_SCORE", cls.annotate_score),
        )


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number") from exc


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
