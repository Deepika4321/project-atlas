import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np

from candidate.vision.grounder import VisionGrounder
from candidate.vision.segmenter_tracker import SegmenterTracker

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def empty_result(width, height):
    return {
        "mask": np.zeros((height, width), dtype=np.uint8),
        "status": "LOST",
        "centroid_px": None,
        "centroid_norm": None,
        "bbox": None,
        "orientation_deg": None,
        "area_px": 0,
        "area_pct": 0.0,
    }


def annotate(frame, result, fps):
    output = frame.copy()
    mask = result["mask"]

    if np.any(mask):
        overlay = output.copy()
        overlay[mask > 0] = (0, 255, 0)
        output = cv2.addWeighted(output, 0.65, overlay, 0.35, 0)

        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        cv2.drawContours(output, contours, -1, (0, 255, 255), 2)

        cx, cy = map(int, result["centroid_px"])

        cv2.drawMarker(
            output, (cx, cy), (0, 0, 255),
            cv2.MARKER_CROSS, 18, 2
        )

        angle = np.radians(result["orientation_deg"])
        dx = int(50 * np.cos(angle))
        dy = int(50 * np.sin(angle))

        cv2.arrowedLine(
            output,
            (cx - dx, cy - dy),
            (cx + dx, cy + dy),
            (255, 0, 0), 2, tipLength=0.2
        )

    status = result["status"]

    cv2.putText(
        output, f"STATUS: {status}", (15, 30),
        cv2.FONT_HERSHEY_SIMPLEX, 0.8,
        (0, 255, 0) if status == "TRACKING" else (0, 0, 255), 2
    )

    cv2.putText(
        output, f"FPS: {fps:.1f}", (15, 62),
        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2
    )

    return output


def video_frames(source, camera=False):
    cap = cv2.VideoCapture(int(source) if camera else str(source))

    if not cap.isOpened():
        raise RuntimeError(f"Cannot open source: {source}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0:
        fps = 30.0

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            yield frame, fps
    finally:
        cap.release()


def directory_frames(directory):
    folder = Path(directory)

    if not folder.is_dir():
        raise RuntimeError(f"Image directory not found: {folder}")

    files = sorted(
        p for p in folder.iterdir()
        if p.suffix.lower() in IMAGE_EXTENSIONS
    )

    if not files:
        raise RuntimeError("No supported images found in frame directory.")

    for path in files:
        frame = cv2.imread(str(path))
        if frame is not None:
            yield frame, 30.0


def process_frames(frames, prompt, mode, save_video=True, preview=False):
    OUT.mkdir(parents=True, exist_ok=True)

    grounder = VisionGrounder(mode=mode)
    tracker = SegmenterTracker()

    writer = None
    log_path = OUT / "tracks.jsonl"
    grounding = None
    frame_idx = 0
    last_grounding_request = -10**9
    start_time = time.perf_counter()

    try:
        with log_path.open("w", encoding="utf-8") as log:
            for frame, source_fps in frames:
                height, width = frame.shape[:2]

                if writer is None and save_video:
                    writer = cv2.VideoWriter(
                        str(OUT / "annotated.mp4"),
                        cv2.VideoWriter_fourcc(*"mp4v"),
                        source_fps,
                        (width, height)
                    )

                    if not writer.isOpened():
                        raise RuntimeError("Could not create annotated.mp4")

                frame_start = time.perf_counter()

                # Poll background VLM result without waiting.
                new_grounding, sync_age, api_error = grounder.poll()

                if new_grounding is not None:
                    grounding = new_grounding

                # Initial grounding uses the first actual frame.
                # Refresh after prolonged LOST or every 150 frames.
                lost_refresh = (
                    grounding is not None
                    and tracker.previous_centroid is None
                    and frame_idx - last_grounding_request >= 30
                )

                periodic_refresh = (
                    frame_idx > 0
                    and frame_idx % 150 == 0
                )

                if (
                    grounder.future is None
                    and frame_idx - last_grounding_request >= 30
                    and (
                        grounding is None
                        or lost_refresh
                        or periodic_refresh
                    )
                ):
                    grounder.request(prompt, frame.copy())
                    last_grounding_request = frame_idx

                if grounding is None:
                    result = empty_result(width, height)
                else:
                    result = tracker.process(frame, grounding)

                elapsed = max(time.perf_counter() - frame_start, 1e-9)
                fps = 1.0 / elapsed

                record = {
                    "frame_idx": frame_idx,
                    "timestamp_ms": round(
                        frame_idx * 1000.0 / source_fps, 2
                    ),
                    "status": result["status"],
                    "centroid_px": result["centroid_px"],
                    "centroid_norm": result["centroid_norm"],
                    "bbox": result["bbox"],
                    "orientation_deg": result["orientation_deg"],
                    "area_px": result["area_px"],
                    "area_pct": result["area_pct"],
                    "fps_instant": round(fps, 2),
                    "vlm_sync_age_ms": (
                        round(sync_age, 2)
                        if sync_age is not None else None
                    ),
                }

                log.write(json.dumps(record) + "\n")

                annotated = annotate(frame, result, fps)

                if writer is not None:
                    writer.write(annotated)

                if preview:
                    cv2.imshow("ATLAS Vision Tracking", annotated)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break

                if api_error:
                    print("Grounding API error:", api_error)

                frame_idx += 1

    finally:
        if writer is not None:
            writer.release()

        grounder.close()
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass

    total_time = time.perf_counter() - start_time

    print("\nProcessing complete.")
    print("Frames:", frame_idx)
    print("End-to-end average FPS:", round(frame_idx / max(total_time, 1e-9), 2))
    print("Tracks:", log_path)

    if save_video:
        print("Video:", OUT / "annotated.mp4")


def main():
    parser = argparse.ArgumentParser(
        description="ATLAS Vision Object Tracking"
    )

    parser.add_argument("--prompt", required=True)
    parser.add_argument("--video")
    parser.add_argument(
        "--live",
        choices=["camera", "frame_dir", "stream"]
    )
    parser.add_argument("--input")
    parser.add_argument(
        "--mode",
        choices=["offline", "live"],
        default="offline"
    )

    args = parser.parse_args()

    if bool(args.video) == bool(args.live):
        parser.error("Provide exactly one of --video or --live.")

    if args.video:
        frames = video_frames(args.video)
        process_frames(frames, args.prompt, args.mode)

    elif args.live == "camera":
        camera_id = args.input if args.input is not None else "0"
        frames = video_frames(camera_id, camera=True)
        process_frames(
            frames, args.prompt, args.mode,
            save_video=True, preview=False
        )

    elif args.live == "frame_dir":
        if not args.input:
            parser.error("--live frame_dir requires --input <folder>")

        frames = directory_frames(args.input)
        process_frames(frames, args.prompt, args.mode)

    elif args.live == "stream":
        if not args.input:
            parser.error("--live stream requires --input <stream URL>")

        frames = video_frames(args.input)
        process_frames(
            frames, args.prompt, args.mode,
            save_video=True, preview=False
        )


if __name__ == "__main__":
    main()


