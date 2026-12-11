import sys
import time
import json
import platform
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import cv2
import numpy as np

from candidate.vision.grounder import offline_ground
from candidate.vision.segmenter_tracker import SegmenterTracker

WIDTH, HEIGHT = 640, 480
WARMUP = 30
ITERATIONS = 500

frame = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
cv2.rectangle(frame, (200, 180), (320, 260), (0, 0, 255), -1)

grounding = offline_ground("Track the red object")
tracker = SegmenterTracker()
latencies = []

for i in range(WARMUP + ITERATIONS):
    start = time.perf_counter()
    result = tracker.process(frame, grounding)
    elapsed_ms = (time.perf_counter() - start) * 1000

    if i >= WARMUP:
        latencies.append(elapsed_ms)

assert result["status"] == "TRACKING"

latencies = np.array(latencies)
average_latency = float(np.mean(latencies))
p95_latency = float(np.percentile(latencies, 95))
average_fps = 1000.0 / average_latency

report = {
    "resolution": f"{WIDTH}x{HEIGHT}",
    "warmup_frames": WARMUP,
    "measured_frames": ITERATIONS,
    "average_latency_ms": round(average_latency, 3),
    "p95_latency_ms": round(p95_latency, 3),
    "average_fps": round(average_fps, 2),
    "minimum_required_fps": 15,
    "result": "PASS" if average_fps >= 15 else "FAIL",
    "benchmark_scope": "SegmenterTracker.process only",
    "python_version": platform.python_version(),
    "opencv_version": cv2.__version__,
    "numpy_version": np.__version__
}

out_dir = ROOT / "candidate" / "vision" / "out"
out_dir.mkdir(parents=True, exist_ok=True)

report_path = out_dir / "benchmark.json"
report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

print(json.dumps(report, indent=2))
print("\nBenchmark report saved:", report_path)
