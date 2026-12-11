import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import cv2
import numpy as np

from candidate.vision.grounder import offline_ground
from candidate.vision.segmenter_tracker import SegmenterTracker


WIDTH, HEIGHT = 640, 480
GROUNDING = offline_ground("Track the red object")


def make_frame(center_x=None, noise=False):
    frame = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)

    if center_x is not None:
        cv2.rectangle(
            frame,
            (center_x - 25, 200),
            (center_x + 24, 239),
            (0, 0, 255),
            -1
        )

    if noise:
        # Tiny red noise component: should be rejected.
        cv2.circle(frame, (320, 100), 3, (0, 0, 255), -1)

    return frame


tracker = SegmenterTracker()

# 1. Initial detection needs two stable frames.
first = tracker.process(make_frame(100), GROUNDING)
second = tracker.process(make_frame(100), GROUNDING)

assert first["status"] == "REACQUIRING"
assert second["status"] == "TRACKING"

print("1. Initial acquisition: PASS")

# 2. Object disappears.
missing = tracker.process(make_frame(), GROUNDING)

assert missing["status"] == "LOST"
assert missing["area_px"] == 0
assert missing["centroid_px"] is None

print("2. Object absence -> LOST: PASS")

# 3. Object reappears at a new position.
reappear_first = tracker.process(make_frame(350), GROUNDING)
reappear_second = tracker.process(make_frame(350), GROUNDING)

assert reappear_first["status"] == "REACQUIRING"
assert reappear_second["status"] == "TRACKING"

print("3. LOST -> REACQUIRING -> TRACKING: PASS")

# 4. Sudden teleport while tracking must be rejected.
teleport = tracker.process(make_frame(600), GROUNDING)

assert teleport["status"] == "LOST"
assert teleport["area_px"] == 0
assert teleport["centroid_px"] is None

print("4. Sudden position jump rejection: PASS")

# 5. Tiny noise must not become a valid detection.
noise_result = tracker.process(make_frame(noise=True), GROUNDING)

assert noise_result["status"] == "LOST"
assert noise_result["area_px"] == 0

print("5. Small noise rejection: PASS")

# 6. Stable object detection should reacquire again.
again_first = tracker.process(make_frame(600), GROUNDING)
again_second = tracker.process(make_frame(600), GROUNDING)

assert again_first["status"] == "REACQUIRING"
assert again_second["status"] == "TRACKING"

print("6. Recovery after rejected jump: PASS")

print("\nALL RESILIENCE TESTS PASSED")
