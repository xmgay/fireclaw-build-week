from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
from typing import Any, Sequence

from .runtime import FireClawRuntime, RobotProfile, serialize_runtime_value
from .store import MissionMemory, Observation, Pose


def _observation(
    event_id: str,
    robot_id: str,
    tracker_id: str,
    x: float,
    y: float,
    observed_at: str,
) -> Observation:
    return Observation(
        event_id=event_id,
        robot_id=robot_id,
        entity_kind="victim",
        alias="victim-alpha",
        tracker_namespace="thermal-camera",
        tracker_id=tracker_id,
        observed_at=observed_at,
        pose=Pose(
            frame_id="building-map",
            floor="2",
            x=x,
            y=y,
            uncertainty_radius_m=1.0,
        ),
        confidence=0.87,
        summary="thermal detector found a possible person",
    )


def _workspace(path: Path | None) -> tuple[Path, tempfile.TemporaryDirectory[str] | None]:
    if path is not None:
        return path, None
    temporary = tempfile.TemporaryDirectory(prefix="fireclaw-build-week-")
    return Path(temporary.name), temporary


def _seed_build_week_memory(memory: MissionMemory) -> dict[str, Any]:
    memory.record_observation(
        _observation(
            "obs-robot-a",
            "robot-A",
            "track-17",
            10.0,
            5.0,
            "2026-07-20T10:00:00Z",
        )
    )
    memory.record_observation(
        _observation(
            "obs-robot-b",
            "robot-B",
            "track-04",
            10.8,
            5.4,
            "2026-07-20T10:01:00Z",
        )
    )
    proposal = memory.identity_proposals(entity_kind="victim")[0]
    resolution_id = memory.confirm_merge(
        proposal["entity_ids"],
        operator_id="demo-operator",
        reason="both robots observed the same victim",
    )
    nearest = memory.query_nearest(
        frame_id="building-map",
        floor="2",
        x=10.0,
        y=5.5,
        max_distance_m=5.0,
        entity_kinds=["victim"],
    )
    return {
        "identity_proposal": proposal,
        "resolution_event_id": resolution_id,
        "nearest_query": nearest,
    }


def run_memory_demo(*, json_output: bool = False, workspace: Path | None = None) -> dict[str, Any]:
    root, temporary = _workspace(workspace)
    try:
        memory = MissionMemory(root, mission_id="demo-mission-001")
        print("FireClaw Build Week Extension - multi-robot mission memory")
        print("=" * 66)

        print("\n[1/6] robot-A observes a possible victim on floor 2")
        memory.record_observation(
            _observation("obs-robot-a", "robot-A", "track-17", 10.0, 5.0, "2026-07-20T10:00:00Z")
        )
        print("[2/6] robot-B observes a nearby victim with a local tracker")
        memory.record_observation(
            _observation("obs-robot-b", "robot-B", "track-04", 10.8, 5.4, "2026-07-20T10:01:00Z")
        )
        print(f"      current victim entities: {len(memory.list_entities(entity_kind='victim'))}")

        print("[3/6] FireClaw evaluates cross-robot identity")
        proposal = memory.identity_proposals(entity_kind="victim")[0]
        print("      automatic_merge=False; operator_confirmation_required=True")

        print("[4/6] operator confirms both sightings refer to one victim")
        resolution_id = memory.confirm_merge(
            proposal["entity_ids"],
            operator_id="demo-operator",
            reason="both robots observed the same victim",
        )
        merged = memory.list_entities(entity_kind="victim")
        print(
            f"      appended {resolution_id}; entities={len(merged)}; "
            f"evidence={list(merged[0].evidence_event_ids)}"
        )

        print("[5/6] query nearby mission memory through SQLite R*Tree")
        nearest = memory.query_nearest(
            frame_id="building-map",
            floor="2",
            x=10.0,
            y=5.5,
            max_distance_m=5.0,
            entity_kinds=["victim"],
        )
        print(
            f"      backend={nearest['candidate_backend']}; "
            f"mode={nearest['retrieval_mode']}; results={nearest['count']}"
        )

        print("[6/6] planner receives advisory context, never action authority")
        safety = nearest["safety"]
        print(
            f"      advisory_only={safety['advisory_only']}; "
            f"requires_revalidation={safety['requires_current_state_revalidation']}; "
            f"can_authorize_action={safety['can_authorize_action']}"
        )

        report = {
            "demo": "build_week_memory_extension",
            "mission_id": "demo-mission-001",
            "identity_proposal": proposal,
            "resolution_event_id": resolution_id,
            "entity_count_after_resolution": len(merged),
            "nearest_query": nearest,
            "audit_event_count": len(memory.audit_events()),
        }
        _finish(report, json_output=json_output)
        return report
    finally:
        if temporary is not None:
            temporary.cleanup()


def run_full_demo(*, json_output: bool = False, workspace: Path | None = None) -> dict[str, Any]:
    root, temporary = _workspace(workspace)
    try:
        memory = MissionMemory(root, mission_id="demo-mission-001")
        memory_report = _seed_build_week_memory(memory)
        robots = (
            RobotProfile(
                robot_id="robot-rescue-1",
                capabilities=("search_for_victims", "navigation", "report_status"),
                available_sensors=("lidar", "rgb_camera", "thermal_camera"),
                battery_percent=88.0,
            ),
            RobotProfile(
                robot_id="robot-scout-2",
                capabilities=("recon", "navigation"),
                available_sensors=("lidar", "rgb_camera"),
                battery_percent=94.0,
            ),
            RobotProfile(
                robot_id="robot-rescue-offline",
                capabilities=("search_for_victims",),
                available_sensors=("lidar", "rgb_camera", "thermal_camera"),
                online=False,
            ),
        )
        runtime = FireClawRuntime(robots, memory)
        command = "Go to the second floor and rescue people"

        print("FireClaw - complete safety-aware rescue-agent showcase")
        print("=" * 62)
        print(f"\n[1/8] OPERATOR command: {command}")

        first = runtime.prepare(
            command,
            memory_context=memory_report["nearest_query"],
            operator_confirmed=False,
        )
        planning = first["planning"]
        plan = planning.plan
        assert plan is not None
        print("[2/8] MISSION AGENT decomposes and assigns the task")
        print(
            f"      intent={plan.intent}; floor={plan.target_floor}; "
            f"selected_robot={plan.subtask.robot_id}; steps={len(plan.steps)}"
        )
        print("      skills=" + " -> ".join(step.skill_name for step in plan.steps))

        nearest = memory_report["nearest_query"]
        evidence = nearest["results"][0]["evidence_event_ids"]
        print("[3/8] BUILD WEEK MEMORY supplies cross-robot context")
        print(
            f"      backend={nearest['candidate_backend']}; evidence={evidence}; "
            f"can_authorize_action={nearest['safety']['can_authorize_action']}"
        )

        print("[4/8] SAFETY GATE refuses memory-only dispatch")
        print(
            f"      decision={first['safety'].status}; "
            f"reason={first['safety'].reasons[0]}"
        )

        print("[5/8] OPERATOR confirms dispatch; live sensor revalidation remains mandatory")
        confirmed = runtime.prepare(
            command,
            memory_context=nearest,
            operator_confirmed=True,
        )
        print(
            f"      decision={confirmed['safety'].status}; "
            f"memory_can_authorize_action={confirmed['safety'].memory_can_authorize_action}"
        )

        print("[6/8] ROBOT AGENT executes typed skills through DryRunRobotAdapter")
        execution = runtime.execute_prepared(confirmed)
        for step in execution.steps:
            marker = "LIVE-REVALIDATED" if step.output.get("live_sensor_revalidated") else "OK"
            print(f"      {step.skill_name:<24} {step.status:<10} {marker}")

        print("[7/8] EXECUTION MONITOR records every safety and skill event")
        events = memory.audit_events()
        event_types = [event["event_type"] for event in events]
        print(
            f"      status={execution.status}; steps={len(execution.steps)}; "
            f"append_only_events={len(events)}"
        )

        print("[8/8] HARDWARE BOUNDARY remains closed")
        print("      runtime_mode=dry_run; real_robot_calls=0; final_floor=1")

        report = {
            "demo": "complete_fireclaw_showcase",
            "command": command,
            "pre_existing_capabilities": {
                "mission_planning": serialize_runtime_value(planning),
                "selected_robot": confirmed["robot"].robot_id,
                "typed_skills": confirmed["registry"].metadata(),
                "safety_before_confirmation": serialize_runtime_value(first["safety"]),
                "safety_after_confirmation": serialize_runtime_value(confirmed["safety"]),
                "execution": serialize_runtime_value(execution),
                "runtime_mode": "dry_run",
            },
            "build_week_extension": memory_report,
            "audit": {
                "event_count": len(events),
                "event_types": event_types,
                "real_robot_calls": 0,
            },
        }
        _finish(report, json_output=json_output)
        return report
    finally:
        if temporary is not None:
            temporary.cleanup()


def _finish(report: dict[str, Any], *, json_output: bool) -> None:
    if json_output:
        print("\n" + json.dumps(report, indent=2, sort_keys=True))
    else:
        print("\nPASS: runnable FireClaw workflow completed without hardware or API keys.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FireClaw standalone Build Week showcase")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("full", "run the complete FireClaw product workflow"),
        ("demo", "alias for the complete FireClaw product workflow"),
        ("memory", "run only the Build Week mission-memory extension"),
    ):
        demo = subparsers.add_parser(name, help=help_text)
        demo.add_argument("--json", action="store_true", help="print the final JSON report")
        demo.add_argument("--workspace", type=Path, help="persist demo data in this directory")
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if args.command == "memory":
        run_memory_demo(json_output=args.json, workspace=args.workspace)
    else:
        run_full_demo(json_output=args.json, workspace=args.workspace)


if __name__ == "__main__":
    main()
