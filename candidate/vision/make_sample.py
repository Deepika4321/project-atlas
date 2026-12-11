import cv2
import numpy as np
from pathlib import Path

output = Path("candidate/vision/sample.mp4")
output.parent.mkdir(parents=True, exist_ok=True)

width, height = 640, 480
fps = 30
total_frames = 150

writer = cv2.VideoWriter(
    str(output),
    cv2.VideoWriter_fourcc(*"mp4v"),
    fps,
    (width, height)
)

if not writer.isOpened():
    raise RuntimeError("Could not create sample video")

for i in range(total_frames):
    frame = np.zeros((height, width, 3), dtype=np.uint8)

    # Object is absent between frames 65 and 89.
    if not (65 <= i < 90):
        x = 100 + min(i, 64) * 2 if i < 65 else 228 + (i - 90) * 2
        x = min(x, width - 100)

        cv2.rectangle(
            frame,
            (x, 190),
            (x + 69, 239),
            (0, 0, 255),
            -1
        )

    writer.write(frame)

writer.release()
print("Sample video created:", output)
print("Resolution: 640x480 | FPS: 30 | Frames:", total_frames)
