import cv2
import numpy as np


class SegmenterTracker:
    """
    Local color-based segmentation and temporal tracking.

    All geometry is calculated from the cleaned binary mask.
    No bounding-box coordinates are copied from the grounder.
    """

    def __init__(
        self,
        min_area=150,
        max_jump_ratio=0.22,
        min_area_ratio=0.25,
        max_area_ratio=4.0,
        reacquire_frames=2,
    ):
        self.min_area = min_area
        self.max_jump_ratio = max_jump_ratio
        self.min_area_ratio = min_area_ratio
        self.max_area_ratio = max_area_ratio
        self.reacquire_frames = reacquire_frames

        self.previous_centroid = None
        self.previous_area = None
        self.reacquire_candidate = None
        self.reacquire_count = 0
        self.tracking = False

        self.kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (5, 5)
        )

    def clean_mask(self, mask):
        # Remove small isolated noise.
        mask = cv2.morphologyEx(
            mask, cv2.MORPH_OPEN, self.kernel
        )

        # Fill small holes and connect nearby regions.
        mask = cv2.morphologyEx(
            mask, cv2.MORPH_CLOSE, self.kernel
        )

        count, labels, stats, _ = cv2.connectedComponentsWithStats(
            mask, connectivity=8
        )

        if count <= 1:
            return np.zeros_like(mask)

        # Select the largest valid foreground component.
        areas = stats[1:, cv2.CC_STAT_AREA]
        best_label = 1 + int(np.argmax(areas))

        if stats[best_label, cv2.CC_STAT_AREA] < self.min_area:
            return np.zeros_like(mask)

        return np.where(labels == best_label, 255, 0).astype(
            np.uint8
        )

    def geometry(self, mask):
        # Extract actual foreground pixel coordinates.
        ys, xs = np.nonzero(mask)
        area = int(xs.size)

        if area == 0:
            return None

        cx = float(np.mean(xs))
        cy = float(np.mean(ys))

        x, y, w, h = cv2.boundingRect(mask)

        # PCA orientation from binary-mask foreground pixels.
        points = np.column_stack((xs, ys)).astype(np.float64)
        centered = points - np.mean(points, axis=0)

        covariance = np.dot(centered.T, centered) / max(
            len(points) - 1, 1
        )

        eigenvalues, eigenvectors = np.linalg.eigh(covariance)

        if eigenvalues[-1] <= 1e-9:
            angle = 0.0
        else:
            axis = eigenvectors[:, -1]
            angle = float(
                np.degrees(np.arctan2(axis[1], axis[0]))
            )

            # Principal-axis orientation is equivalent modulo 180.
            angle = (angle + 90.0) % 180.0 - 90.0

        return {
            "centroid_px": [round(cx, 2), round(cy, 2)],
            "bbox": [int(x), int(y), int(w), int(h)],
            "orientation_deg": round(angle, 2),
            "area_px": area,
        }

    def lost_result(self, mask):
        self.tracking = False
        self.previous_centroid = None
        self.previous_area = None
        self.reacquire_candidate = None
        self.reacquire_count = 0

        return {
            "status": "LOST",
            "mask": np.zeros_like(mask),
            "centroid_px": None,
            "centroid_norm": None,
            "bbox": None,
            "orientation_deg": None,
            "area_px": 0,
            "area_pct": 0.0,
        }

    def process(self, frame, grounding):
        height, width = frame.shape[:2]

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        lower = np.asarray(
            grounding["hsv_lower"], dtype=np.uint8
        )
        upper = np.asarray(
            grounding["hsv_upper"], dtype=np.uint8
        )

        raw_mask = cv2.inRange(hsv, lower, upper)
        mask = self.clean_mask(raw_mask)

        metrics = self.geometry(mask)

        # No valid object pixels: report LOST, never invent a mask.
        if metrics is None:
            return self.lost_result(mask)

        centroid = metrics["centroid_px"]
        area = metrics["area_px"]

        if self.tracking and self.previous_centroid is not None:
            dx = centroid[0] - self.previous_centroid[0]
            dy = centroid[1] - self.previous_centroid[1]

            jump = float(np.hypot(dx, dy))
            max_jump = self.max_jump_ratio * float(
                np.hypot(width, height)
            )

            area_ratio = area / max(self.previous_area, 1)

            # Reject implausible position or area changes.
            if (
                jump > max_jump
                or area_ratio > self.max_area_ratio
                or area_ratio < self.min_area_ratio
            ):
                return self.lost_result(mask)

        if not self.tracking:
            # Require stable detections before reacquiring.
            if self.reacquire_candidate is not None:
                old_x, old_y = self.reacquire_candidate
                candidate_jump = float(
                    np.hypot(
                        centroid[0] - old_x,
                        centroid[1] - old_y,
                    )
                )

                if candidate_jump <= max(
                    8.0, self.max_jump_ratio * min(width, height)
                ):
                    self.reacquire_count += 1
                else:
                    self.reacquire_count = 1
            else:
                self.reacquire_count = 1

            self.reacquire_candidate = centroid

            if self.reacquire_count < self.reacquire_frames:
                return {
                    "status": "REACQUIRING",
                    "mask": np.zeros_like(mask),
                    "centroid_px": None,
                    "centroid_norm": None,
                    "bbox": None,
                    "orientation_deg": None,
                    "area_px": 0,
                    "area_pct": 0.0,
                }

            status = "TRACKING"
            self.tracking = True
        else:
            status = "TRACKING"

        self.previous_centroid = centroid
        self.previous_area = area
        self.reacquire_candidate = None
        self.reacquire_count = 0

        return {
            "status": status,
            "mask": mask,
            "centroid_px": metrics["centroid_px"],
            "centroid_norm": [
                round(centroid[0] / width, 6),
                round(centroid[1] / height, 6),
            ],
            "bbox": metrics["bbox"],
            "orientation_deg": metrics["orientation_deg"],
            "area_px": area,
            "area_pct": round(
                100.0 * area / (width * height), 4
            ),
        }
