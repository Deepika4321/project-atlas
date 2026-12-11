import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "out" / "tracks.jsonl"

assert LOG.exists(), f"Tracking log not found: {LOG}"

with LOG.open(encoding="utf-8") as file:
    records = [json.loads(line) for line in file if line.strip()]

assert len(records) > 0, "Tracking log is empty"

required_fields = {
    "frame_idx",
    "timestamp_ms",
    "status",
    "centroid_px",
    "centroid_norm",
    "bbox",
    "orientation_deg",
    "area_px",
    "area_pct",
    "fps_instant",
    "vlm_sync_age_ms",
}

for index, record in enumerate(records):
    missing = required_fields - record.keys()
    assert not missing, (
        f"Frame {index} is missing fields: {sorted(missing)}"
    )

    assert record["status"] in {
        "LOST", "REACQUIRING", "TRACKING"
    }, f"Unexpected status at frame {index}"

    assert record["area_px"] >= 0

statuses = [record["status"] for record in records]
lost = [r for r in records if r["status"] == "LOST"]
reacquiring = [r for r in records if r["status"] == "REACQUIRING"]

assert all(r["area_px"] == 0 for r in lost), (
    "LOST frames must have area_px = 0"
)

assert all(r["centroid_px"] is None for r in lost), (
    "LOST frames must have centroid_px = None"
)

assert "TRACKING" in statuses, "No TRACKING frames found"
assert lost, "No LOST frames found"
assert reacquiring, "No REACQUIRING frames found"

reacquired = any(
    statuses[i] == "LOST"
    and statuses[i + 1] == "REACQUIRING"
    and statuses[i + 2] == "TRACKING"
    for i in range(len(statuses) - 2)
)

assert reacquired, (
    "LOST -> REACQUIRING -> TRACKING transition missing"
)

print("TRACKING LOG TEST PASSED")
print("Total frames:", len(records))
print("LOST frames:", len(lost))
print("REACQUIRING frames:", len(reacquiring))
print("All required fields: VERIFIED")
print("LOST area and centroid: VERIFIED")
print("LOST -> REACQUIRING -> TRACKING: VERIFIED")
