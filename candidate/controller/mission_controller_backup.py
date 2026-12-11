
"""
PROJECT ATLAS - Level 1 Mission Controller
Python implementation
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "sdk" / "python"))

from atlas_client import AtlasClient


def check(result, action):
    if not result["ok"]:
        raise RuntimeError(
            f"{action} failed: {result['code']} - {result['message']}"
        )


def move_to(client, position, yaw=0.0):
    pose = client.create_top_down_pose(position, yaw)
    result = client.move_to_pose(
        pose,
        {"mode": "linear", "speedScale": 0.5}
    )
    check(result, f"Move to {position}")


def run_mission(client: AtlasClient):

    # 1. Read environment dynamically
    env = client.scan_environment()["data"]

    objects = env["objects"]
    destination = env["destination"]

    target = next(
        obj for obj in objects
        if obj["id"] == destination["targetObjectId"]
    )

    object_position = target["position"]
    object_yaw = target["yaw"]

    destination_position = destination["position"]

    print("Scenario:", env["scenarioId"])
    print("Object:", object_position)
    print("Destination:", destination_position)

    # 2. Move above the object
    approach_position = [
        object_position[0],
        object_position[1],
        object_position[2] + 0.18
    ]

    move_to(client, approach_position, object_yaw)

    # 3. Descend to object center
    move_to(client, object_position, object_yaw)

    # 4. Grasp with fault recovery
    grasp = client.close_gripper()

    if not grasp["ok"] and grasp["code"] == "GRIPPER_SLIP_FAULT":

        print("Gripper slip detected. Retrying...")

        client.open_gripper()

        grasp = client.close_gripper()

    check(grasp, "Gripper grasp")

    gripper = client.inspect_gripper()["data"]

    if gripper["holdingObjectId"] != target["id"]:
        raise RuntimeError("Object was not successfully grasped.")

    print("Object successfully picked!")

    # 5. Lift the object
    lift_position = [
        object_position[0],
        object_position[1],
        object_position[2] + 0.25
    ]

    move_to(client, lift_position, object_yaw)

    # 6. Move above destination
    destination_approach = [
        destination_position[0],
        destination_position[1],
        destination_position[2] + 0.18
    ]

    move_to(client, destination_approach, object_yaw)

    # 7. Descend to destination center
    move_to(client, destination_position, object_yaw)

    # 8. Release object
    release = client.open_gripper()
    check(release, "Object release")

    # 9. Verify mission
    status = client.get_mission_status()["data"]

    print("Mission status:", status)

    if not status["success"]:
        raise RuntimeError(
            "Mission incomplete: " + status["reason"]
        )

    print("LEVEL 1 MISSION SUCCESS!")


if __name__ == "__main__":
    atlas = AtlasClient()
    run_mission(atlas)
