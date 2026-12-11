
"""
PROJECT ATLAS - Level 1 Fault-Resilient Mission Controller
Dynamic waypoint planning with IK and swept collision checks.
"""

import sys
import math
import heapq
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "sdk" / "python"))

from atlas_client import AtlasClient


SPEED = 0.5
SAFETY_OFFSET = 0.12


def check(result, action):
    if not result.get("ok"):
        raise RuntimeError(
            f"{action} failed: {result.get('code')} - "
            f"{result.get('message')}"
        )
    return result.get("data", {})


def pose_at(client, position, yaw):
    return client.create_top_down_pose(position, yaw)


def move_linear(client, position, yaw):
    result = client.move_to_pose(
        pose_at(client, position, yaw),
        {"mode": "linear", "speedScale": SPEED}
    )
    check(result, f"Linear move to {position}")


def get_ik(client, position, yaw, seed):
    result = client.solve_ik(
        pose_at(client, position, yaw),
        {"seedJoints": seed}
    )

    if not result.get("ok"):
        return None

    data = result.get("data", {})
    return data.get("joints")


def segment_clear(client, first, second):
    result = client.check_collision({
        "fromJoints": first,
        "toJoints": second
    })

    if not result.get("ok"):
        return False

    return not result["data"]["colliding"]


def point_around_obstacle(obstacle):
    x, y, z = obstacle["position"]

    if obstacle["type"] == "cylinder":
        radius = obstacle["radius"] + SAFETY_OFFSET
        return [
            [
                x + radius * math.cos(2 * math.pi * i / 12),
                y + radius * math.sin(2 * math.pi * i / 12)
            ]
            for i in range(12)
        ]

    sx, sy, sz = obstacle["size"]
    dx = sx / 2 + SAFETY_OFFSET
    dy = sy / 2 + SAFETY_OFFSET

    return [
        [x - dx, y - dy],
        [x - dx, y + dy],
        [x + dx, y - dy],
        [x + dx, y + dy],
        [x, y - dy],
        [x, y + dy],
        [x - dx, y],
        [x + dx, y]
    ]


def plan_route(client, start, goal, yaw, obstacles, cruise_z):
    """
    Build a visibility graph from obstacle perimeter candidates.
    Reject unreachable or colliding IK segments before execution.
    """

    points = [start, goal]

    for obstacle in obstacles:
        for x, y in point_around_obstacle(obstacle):
            points.append([x, y, cruise_z])

    # Solve IK for each candidate, using the current robot configuration.
    current = client.get_joint_positions()
    seed = check(current, "Read current joints")

    joints = []

    for point in points:
        solution = get_ik(client, point, yaw, seed)
        joints.append(solution)

    # Build a graph of collision-free joint-space connections.
    graph = [[] for _ in points]

    for i in range(len(points)):
        if joints[i] is None:
            continue

        for j in range(i + 1, len(points)):
            if joints[j] is None:
                continue

            if segment_clear(client, joints[i], joints[j]):
                distance = math.dist(points[i], points[j])
                graph[i].append((j, distance))
                graph[j].append((i, distance))

    # Dijkstra shortest path.
    distances = [float("inf")] * len(points)
    previous = [None] * len(points)
    distances[0] = 0
    queue = [(0, 0)]

    while queue:
        cost, node = heapq.heappop(queue)

        if cost != distances[node]:
            continue

        if node == 1:
            break

        for neighbor, weight in graph[node]:
            new_cost = cost + weight

            if new_cost < distances[neighbor]:
                distances[neighbor] = new_cost
                previous[neighbor] = node
                heapq.heappush(queue, (new_cost, neighbor))

    if not math.isfinite(distances[1]):
        raise RuntimeError(
            "No collision-free route found. "
            "Try inspecting obstacle geometry and IK reachability."
        )

    route = []
    node = 1

    while node is not None:
        route.append(node)
        node = previous[node]

    route.reverse()

    return [(points[i], joints[i]) for i in route]


def execute_route(client, route):
    for position, joints in route[1:]:
        result = client.move_joints(
            joints,
            {"speedScale": SPEED}
        )
        check(result, f"Move along planned route to {position}")


def run_mission(client: AtlasClient):

    # 1. Read environment.
    env = check(client.scan_environment(), "Environment scan")

    target = next(
        obj for obj in env["objects"]
        if obj["id"] == env["destination"]["targetObjectId"]
    )

    object_position = list(target["position"])
    object_yaw = target["yaw"]
    destination = list(env["destination"]["position"])
    obstacles = env["obstacles"]

    print("Scenario:", env["scenarioId"])
    print("Object:", object_position)
    print("Destination:", destination)
    print("Obstacles:", len(obstacles))

    # 2. Pick up the object.
    approach = [
        object_position[0],
        object_position[1],
        object_position[2] + 0.18
    ]

    move_linear(client, approach, object_yaw)
    move_linear(client, object_position, object_yaw)

    grasp = client.close_gripper()

    if not grasp["ok"] and grasp["code"] == "GRIPPER_SLIP_FAULT":
        print("Gripper slip detected. Recovering...")
        check(client.open_gripper(), "Open gripper for retry")
        grasp = client.close_gripper()

    check(grasp, "Grasp object")

    gripper = check(client.inspect_gripper(), "Inspect gripper")

    if gripper["holdingObjectId"] != target["id"]:
        raise RuntimeError("Object was not successfully grasped.")

    print("Object successfully picked!")

    # 3. Lift.
    lift_z = object_position[2] + 0.25
    lift = [
        object_position[0],
        object_position[1],
        lift_z
    ]

    move_linear(client, lift, object_yaw)

    # 4. Choose a safe transport height.
    # Side routes remain available for tall obstacles.
    cruise_z = max(lift_z, 0.50)

    if cruise_z > 1.05:
        raise RuntimeError("Safe transport height exceeds workspace.")

    start = [lift[0], lift[1], cruise_z]
    goal = [destination[0], destination[1], cruise_z]

    if abs(start[2] - lift[2]) > 1e-6:
        move_linear(client, start, object_yaw)

    # 5. Plan and execute a collision-checked route.
    print("Planning collision-free route...")

    route = plan_route(
        client,
        start,
        goal,
        object_yaw,
        obstacles,
        cruise_z
    )

    print("Route found with", len(route), "waypoints.")

    execute_route(client, route)

    # 6. Approach destination and lower safely.
    destination_approach = [
        destination[0],
        destination[1],
        destination[2] + 0.04
    ]

    move_linear(client, destination_approach, object_yaw)
    move_linear(client, destination, object_yaw)

    # 7. Release and verify.
    check(client.open_gripper(), "Release object")

    status = check(client.get_mission_status(), "Mission verification")

    print("Mission status:", status)

    if not status["success"]:
        raise RuntimeError(
            "Mission incomplete: " + status["reason"]
        )

    print("LEVEL 1 MISSION SUCCESS!")


if __name__ == "__main__":
    atlas = AtlasClient()
    run_mission(atlas)
