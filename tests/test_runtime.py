from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fireclaw_memory import FireClawRuntime, MissionMemory, MissionPlanner, RobotProfile
from fireclaw_memory.runtime import (
    DryRunRobotAdapter,
    SafetyGate,
    create_default_skill_registry,
)
from fireclaw_memory.store import Observation, Pose


def rescue_robot(**overrides) -> RobotProfile:
    values = {
        "robot_id": "robot-1",
        "capabilities": ("search_for_victims", "navigation"),
        "available_sensors": ("lidar", "rgb_camera", "thermal_camera"),
        "battery_percent": 80.0,
    }
    values.update(overrides)
    return RobotProfile(**values)


def memory_observation(event_id: str) -> Observation:
    return Observation(
        event_id=event_id,
        robot_id="robot-memory",
        entity_kind="victim",
        alias="victim-alpha",
        tracker_namespace="thermal-camera",
        tracker_id="track-1",
        observed_at="2026-07-20T10:00:00Z",
        pose=Pose("building-map", "2", 10.0, 5.0, 1.0),
        confidence=0.8,
        summary="possible victim",
    )


class RuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.memory = MissionMemory(Path(self.temporary.name), mission_id="mission-1")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_natural_language_command_becomes_typed_rescue_plan(self) -> None:
        planner = MissionPlanner()
        commands = (
            "Go to the second floor and rescue people",
            "Search for victims on floor 2",
            "Rescue survivors on the 2nd floor",
        )
        results = [planner.plan(command, [rescue_robot()]) for command in commands]
        for result in results:
            self.assertEqual(result.status, "planned")
            self.assertEqual(result.plan.target_floor, 2)

        result = results[0]

        self.assertEqual(result.plan.subtask.robot_id, "robot-1")
        self.assertEqual(
            [step.skill_name for step in result.plan.steps],
            [
                "navigate_to_floor",
                "search_for_victims",
                "assess_victim",
                "report_status",
                "return_to_safe_zone",
            ],
        )

    def test_planner_ignores_offline_robot_and_selects_capable_robot(self) -> None:
        robots = [
            rescue_robot(robot_id="offline", online=False, battery_percent=100.0),
            rescue_robot(robot_id="selected", battery_percent=70.0),
            rescue_robot(robot_id="incapable", capabilities=("recon",), battery_percent=99.0),
        ]

        result = MissionPlanner().plan("Go to the second floor and rescue people", robots)

        self.assertEqual(result.plan.subtask.robot_id, "selected")

    def test_safety_blocks_missing_live_sensor(self) -> None:
        robot = rescue_robot(available_sensors=("lidar", "rgb_camera"))
        planning = MissionPlanner().plan("Go to the second floor and rescue people", [robot])
        registry = create_default_skill_registry(DryRunRobotAdapter(robot))

        decision = SafetyGate().evaluate(
            planning,
            robot,
            registry,
            dry_run=True,
            operator_confirmed=True,
        )

        self.assertEqual(decision.status, "block")
        self.assertIn("thermal_camera", decision.reasons[0])

    def test_memory_requires_confirmation_and_cannot_authorize_action(self) -> None:
        robot = rescue_robot()
        planning = MissionPlanner().plan("Go to the second floor and rescue people", [robot])
        registry = create_default_skill_registry(DryRunRobotAdapter(robot))
        memory_context = {
            "count": 1,
            "results": [{"evidence_event_ids": ["obs-1"]}],
            "safety": {"can_authorize_action": False},
        }

        decision = SafetyGate().evaluate(
            planning,
            robot,
            registry,
            dry_run=True,
            operator_confirmed=False,
            memory_context=memory_context,
        )

        self.assertEqual(decision.status, "require_confirmation")
        self.assertFalse(decision.memory_can_authorize_action)

    def test_real_robot_mode_is_blocked_by_showcase_boundary(self) -> None:
        robot = rescue_robot(mode="ros2", supports_real_execution=True)
        planning = MissionPlanner().plan("Go to the second floor and rescue people", [robot])
        registry = create_default_skill_registry(DryRunRobotAdapter(robot))

        decision = SafetyGate().evaluate(
            planning,
            robot,
            registry,
            dry_run=False,
            operator_confirmed=True,
        )

        self.assertEqual(decision.status, "block")
        self.assertIn("cannot drive real hardware", decision.reasons[0])

    def test_confirmed_full_runtime_executes_and_records_audit(self) -> None:
        self.memory.record_observation(memory_observation("obs-1"))
        memory_context = self.memory.query_nearest(
            frame_id="building-map",
            floor="2",
            x=10.0,
            y=5.0,
            max_distance_m=2.0,
        )
        runtime = FireClawRuntime([rescue_robot()], self.memory)
        prepared = runtime.prepare(
            "Go to the second floor and rescue people",
            memory_context=memory_context,
            operator_confirmed=True,
        )

        execution = runtime.execute_prepared(prepared)

        self.assertEqual(prepared["safety"].status, "allow")
        self.assertEqual(execution.status, "succeeded")
        self.assertEqual(len(execution.steps), 5)
        search = next(step for step in execution.steps if step.skill_name == "search_for_victims")
        self.assertTrue(search.output["live_sensor_revalidated"])
        event_types = [event["event_type"] for event in self.memory.audit_events()]
        self.assertEqual(event_types.count("skill_completed"), 5)
        self.assertIn("safety_decision", event_types)


if __name__ == "__main__":
    unittest.main()
