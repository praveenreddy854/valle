"""Live "world view" for the portal: camera + depth heat-map + labelled objects.

Valle has one camera and no odometry, so this shows what it actually senses:
relative depth (red = close), the left/center/right clearance the reflex uses,
and auto-labelled household objects. Frames are processed as fast as the
models allow (a few per second on a laptop GPU), not at camera rate.
"""
from __future__ import annotations

import time
from typing import Any, Callable, Iterator

import cv2
import numpy as np

from .policy import StripLayout, reduce_to_strips


def annotate_frame(
    image: np.ndarray,
    depth: np.ndarray,
    detections: list[dict[str, Any]],
    layout: StripLayout,
    blocked_threshold: float,
) -> np.ndarray:
    """Blend a depth heat-map, clearance bars and object boxes onto the frame."""
    height, width = image.shape[:2]
    heat = cv2.applyColorMap(
        (cv2.resize(depth, (width, height)) * 255).astype(np.uint8), cv2.COLORMAP_JET
    )
    out = cv2.addWeighted(image, 0.6, heat, 0.4, 0)

    strips = reduce_to_strips(depth, layout)
    bounds = (
        ("L", strips.left, 0, int(layout.left_strip_end * width)),
        ("C", strips.center, int(layout.left_strip_end * width), int(layout.right_strip_start * width)),
        ("R", strips.right, int(layout.right_strip_start * width), width),
    )
    for name, value, x0, x1 in bounds:
        color = (0, 0, 255) if value >= blocked_threshold else (0, 200, 0)
        cv2.rectangle(out, (x0 + 2, height - 14), (x1 - 2, height - 2), color, -1)
        cv2.putText(out, f"{name} {value:.2f}", (x0 + 6, height - 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

    for d in detections:
        box = d.get("box") or {}
        p0 = (int(box.get("xmin", 0)), int(box.get("ymin", 0)))
        p1 = (int(box.get("xmax", 0)), int(box.get("ymax", 0)))
        cv2.rectangle(out, p0, p1, (255, 255, 0), 2)
        cv2.putText(out, f"{d['label']} {float(d['score']):.2f}", (p0[0], max(12, p0[1] - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1, cv2.LINE_AA)
    return out


def best_per_label(detections: list[dict[str, Any]], min_score: float) -> list[dict[str, Any]]:
    """Keep detections above ``min_score``; OWLv2 repeats boxes, so cap 3 per label."""
    kept: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    for d in sorted(detections, key=lambda d: -float(d.get("score", 0.0))):
        if float(d.get("score", 0.0)) < min_score or counts.get(d["label"], 0) >= 3:
            continue
        counts[d["label"]] = counts.get(d["label"], 0) + 1
        kept.append(d)
    return kept


def mjpeg_stream(
    frames: Any,
    process: Callable[[np.ndarray], np.ndarray],
    *,
    max_seconds: float,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> Iterator[bytes]:
    """Yield multipart JPEG parts of processed frames until ``max_seconds``."""
    frames.start()
    try:
        end = clock() + max_seconds
        while clock() < end:
            frame = frames.latest()
            if frame is None:
                sleep(0.1)
                continue
            ok, jpeg = cv2.imencode(".jpg", process(frame.image))
            if ok:
                yield (b"--FRAME\r\nContent-Type: image/jpeg\r\n\r\n"
                       + jpeg.tobytes() + b"\r\n")
    finally:
        frames.stop()
