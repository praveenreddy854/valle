from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from valle.brain.policy import StripLayout
from valle.brain.world_view import annotate_frame, best_per_label, mjpeg_stream

LAYOUT = StripLayout(left_strip_end=0.33, right_strip_start=0.67, top_crop=0.0, bottom_crop=0.0)


class WorldViewTest(unittest.TestCase):
    def test_annotate_frame_keeps_shape_and_draws(self) -> None:
        image = np.zeros((60, 90, 3), np.uint8)
        depth = np.zeros((30, 45), np.float32)
        depth[:, 15:30] = 1.0  # center blocked
        out = annotate_frame(
            image, depth,
            [{"label": "chair", "score": 0.6, "box": {"xmin": 5, "ymin": 5, "xmax": 40, "ymax": 40}}],
            LAYOUT, 0.55,
        )
        self.assertEqual(out.shape, image.shape)
        self.assertGreater(int(out.sum()), 0)
        # Center clearance bar is red (BGR) because it's blocked.
        self.assertGreater(out[-5, 45, 2], 200)

    def test_best_per_label_filters_and_caps(self) -> None:
        dets = [{"label": "chair", "score": s, "box": {}} for s in (0.9, 0.8, 0.7, 0.6)]
        dets.append({"label": "toy", "score": 0.1, "box": {}})
        kept = best_per_label(dets, 0.25)
        self.assertEqual([d["score"] for d in kept], [0.9, 0.8, 0.7])

    def test_mjpeg_stream_yields_parts_and_stops_reader(self) -> None:
        frames = Mock()
        frames.latest.return_value = SimpleNamespace(image=np.zeros((8, 8, 3), np.uint8))
        ticks = iter([0.0, 0.0, 0.5, 2.0])
        parts = list(mjpeg_stream(frames, lambda im: im, max_seconds=1.0, clock=lambda: next(ticks)))
        self.assertEqual(len(parts), 2)
        self.assertTrue(parts[0].startswith(b"--FRAME\r\nContent-Type: image/jpeg"))
        frames.stop.assert_called_once()


class WorldRoutesTest(unittest.TestCase):
    def test_page_and_stream_routes(self) -> None:
        from valle.brain import api

        with patch.object(api.BrainApiServices, "world_stream", return_value=iter([b"x"])) as ws:
            client = api.create_app().test_client()
            page = client.get("/portal/world")
            stream = client.get("/portal/world.mjpg?seconds=5000")
            bad = client.get("/portal/world.mjpg?seconds=abc")
        self.assertIn("Valle World View", page.get_data(as_text=True))
        self.assertEqual(stream.mimetype, "multipart/x-mixed-replace")
        self.assertEqual(ws.call_args.kwargs["max_seconds"], 600.0)
        self.assertEqual(bad.status_code, 400)


if __name__ == "__main__":
    unittest.main()
