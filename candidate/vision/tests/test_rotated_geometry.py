import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import cv2
import numpy as np

from candidate.vision.grounder import offline_ground
from candidate.vision.segmenter_tracker import SegmenterTracker

frame = np.zeros((480, 640, 3), dtype=np.uint8)

rectangle = ((320, 240), (140, 50), 30)
corners = cv2.boxPoints(rectangle).astype(np.int32)
cv2.fillConvexPoly(frame, corners, (0, 0, 255))

grounding = offline_ground("Track the red object")
tracker = SegmenterTracker()

tracker.process(frame, grounding)
result = tracker.process(frame, grounding)

mask = result["mask"]
ys, xs = np.where(mask > 0)

assert len(xs) > 0, "Mask is empty"

expected_centroid = [float(xs.mean()), float(ys.mean())]
expected_area = len(xs)

assert result["status"] == "TRACKING"
assert np.allclose(result["centroid_px"], expected_centroid, atol=0.01)
assert result["area_px"] == expected_area

points = np.column_stack((xs, ys)).astype(np.float64)
centered = points - points.mean(axis=0)
covariance = np.cov(centered, rowvar=False)

eigenvalues, eigenvectors = np.linalg.eigh(covariance)
major_axis = eigenvectors[:, np.argmax(eigenvalues)]

expected_angle = np.degrees(
    np.arctan2(major_axis[1], major_axis[0])
)

actual_angle = result["orientation_deg"]
angle_error = abs((actual_angle - expected_angle + 90) % 180 - 90)

assert angle_error < 1.0, (
    f"Angle mismatch: actual={actual_angle}, expected={expected_angle}"
)

print("ROTATED GEOMETRY TEST PASSED")
print("Status:", result["status"])
print("Centroid:", result["centroid_px"])
print("Area:", result["area_px"])
print("Orientation:", actual_angle)
print("Expected orientation:", round(expected_angle, 2))
print("Angular error:", round(angle_error, 3))
