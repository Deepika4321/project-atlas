# Level 3 — Engineering Answers

## 1. Hybrid architecture, sampling and performance

The vision pipeline separates slower language/image grounding from the real-time CPU tracking loop. Grounding requests run in a background worker and the runner polls for completed results. The local tracker performs HSV segmentation, mask cleanup, connected-component selection, temporal checks and geometry extraction.

The 640x480 CPU benchmark measured 500 frames at 109.06 average FPS and 17.002 ms p95 latency. This measures SegmenterTracker.process() only, not the complete pipeline. The sample video achieved 67.92 end-to-end FPS over 150 frames. The frame-directory test achieved 34.63 FPS over 30 frames.

## 2. Mask processing and geometry

The tracker thresholds the HSV image using grounding-provided bounds. Morphological opening removes small isolated noise and closing fills small holes. The largest valid connected component is selected.

Centroid is calculated from foreground pixel coordinates, area is the number of foreground pixels, and orientation is derived from the principal eigenvector of the foreground-pixel covariance matrix. The rotated-rectangle test passed with 0.003 degrees angular error on its synthetic test shape. This is not a general accuracy guarantee for arbitrary objects.

## 3. Failure handling and reacquisition

When no valid component is found, the tracker reports LOST with area_px = 0 and null centroid geometry. Sudden position jumps and implausible area changes are rejected. Stable detections are required across two frames before returning to TRACKING, with REACQUIRING in between.

Automated tests verified object absence, reacquisition, sudden position-jump rejection, small-noise rejection and recovery after a rejected jump. Remaining risks include lighting changes, similarly colored distractors and long occlusions.

## 4. Live API readiness and remaining edge cases

The grounder includes configurable OpenAI-compatible and Gemini REST adapters using VISION_API_URL, VISION_API_KEY, VISION_MODEL and VISION_API_PROVIDER. An evaluator can provide credentials in a local .env file and run the CLI with --mode live using an unseen video, camera or stream input.

Offline mode and local tracking have been tested. A real live-provider request using evaluator credentials has not yet been verified. Remaining edge cases include provider-specific image/JSON compatibility, poor lighting, color ambiguity and long occlusions.
