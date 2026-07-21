from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable

from .store import MissionMemory


ENGLISH_ORDINALS = {
    "first": 1,
    "second": 2,
    "third": 3,
    "fourth": 4,
    "fifth": 5,
    "sixth": 6,
    "seventh": 7,
    "eighth": 8,
    "ninth": 9,
    "tenth": 10,
}

RESCUE_SKILL_SEQUENCE = (
    "navigate_to_floor",
    "search_for_victims",
    "assess_victim",
    "report_status",
    "return_to_safe_zone",
)


@dataclass(frozen=True)
class RobotProfile:
    robot_id: str
    capabilities: tuple[str, ...]
    available_sensors: tuple[str, ...]
    enabled: bool = True
    online: bool = True
    battery_percent: float = 100.0
    mode: str = "dry_run"
    supports_real_execution: bool = False


@dataclass(frozen=True)
class MissionSubtask:
    robot_id: str
    command: str
    floor: int
    capability_required: str
    execution_group: int = 0


@dataclass(frozen=True)
class PlanStep:
    skill_name: str
    inputs: dict[str, Any]


@dataclass(frozen=True)
class MissionPlan:
    intent: str
    command: str
    target_floor: int
    subtask: MissionSubtask
    steps: tuple[PlanStep, ...]


@dataclass(frozen=True)
class PlanningResult:
    status: str
    message: str
    plan: MissionPlan | None = None


class MissionPlanner:
    """Deterministic planner matching the pre-existing FireClaw rescue contract."""

    def plan(self, command: str, robots: Iterable[RobotProfile]) -> PlanningResult:
        floor = self._extract_floor(command)
        normalized = command.casefold()
        rescue_intent = any(
            token in normalized
            for token in ("rescue", "victim", "search", "trapped", "survivor")
        )
        if floor is None or not rescue_intent:
            return PlanningResult(
                status="clarify",
                message=(
                    "Specify a target floor and rescue objective, for example: "
                    "Go to the second floor and rescue people."
                ),
            )
        capable = sorted(
            (
                robot
                for robot in robots
                if robot.enabled
                and robot.online
                and "search_for_victims" in robot.capabilities
            ),
            key=lambda robot: (-robot.battery_percent, robot.robot_id),
        )
        if not capable:
            return PlanningResult(
                status="clarify",
                message="No online robot has the search_for_victims capability.",
            )
        selected = capable[0]
        subtask = MissionSubtask(
            robot_id=selected.robot_id,
            command=f"Search for victims on floor {floor}",
            floor=floor,
            capability_required="search_for_victims",
        )
        steps = tuple(
            PlanStep(skill_name, {"floor": floor} if skill_name != "return_to_safe_zone" else {})
            for skill_name in RESCUE_SKILL_SEQUENCE
        )
        return PlanningResult(
            status="planned",
            message=(
                f"Selected {selected.robot_id} and generated a "
                f"{len(steps)}-step rescue plan."
            ),
            plan=MissionPlan(
                intent="rescue_victim",
                command=command,
                target_floor=floor,
                subtask=subtask,
                steps=steps,
            ),
        )

    @staticmethod
    def _extract_floor(command: str) -> int | None:
        normalized = command.casefold()
        for pattern in (
            r"\bfloor\s+([0-9]+)\b",
            r"\b([0-9]+)(?:st|nd|rd|th)?\s+floor\b",
        ):
            match = re.search(pattern, normalized)
            if match:
                return int(match.group(1))
        ordinal_match = re.search(
            r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)\s+floor\b",
            normalized,
        )
        return ENGLISH_ORDINALS.get(ordinal_match.group(1)) if ordinal_match else None


@dataclass(frozen=True)
class RobotActionResult:
    ok: bool
    status: str
    action: str
    robot_id: str
    dry_run: bool
    output: dict[str, Any]
    error: str | None = None


@dataclass
class DryRunRobotAdapter:
    profile: RobotProfile
    current_floor: int = 1
    actions: list[dict[str, Any]] = field(default_factory=list)

    def execute(self, action: str, inputs: dict[str, Any]) -> RobotActionResult:
        if self.profile.mode != "dry_run":
            return RobotActionResult(
                ok=False,
                status="blocked",
                action=action,
                robot_id=self.profile.robot_id,
                dry_run=True,
                output={},
                error="DryRunRobotAdapter cannot execute non-dry-run actions.",
            )
        output: dict[str, Any] = {
            "robot_id": self.profile.robot_id,
            "dry_run": True,
            **inputs,
        }
        if action == "navigate_to_floor":
            output["from_floor"] = self.current_floor
            self.current_floor = int(inputs["floor"])
        elif action == "search_for_victims":
            output["victims_found"] = 1
            output["live_sensor_revalidated"] = True
        elif action == "assess_victim":
            output["condition"] = "needs_assistance"
        elif action == "report_status":
            output["message"] = "victim located; operator notified"
        elif action == "return_to_safe_zone":
            output["from_floor"] = self.current_floor
            self.current_floor = 1
            output["floor"] = 1
        else:
            return RobotActionResult(
                ok=False,
                status="failed",
                action=action,
                robot_id=self.profile.robot_id,
                dry_run=True,
                output={},
                error=f"Unsupported dry-run action: {action}",
            )
        self.actions.append({"action": action, "inputs": dict(inputs), "output": dict(output)})
        return RobotActionResult(
            ok=True,
            status="succeeded",
            action=action,
            robot_id=self.profile.robot_id,
            dry_run=True,
            output=output,
        )


SkillHandler = Callable[[Dict[str, Any]], RobotActionResult]


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    handler: SkillHandler
    required_sensors: tuple[str, ...] = ()
    risk_level: str = "low"
    dry_run_only: bool = True
    allow_real_robot: bool = False
    idempotent: bool = False
    max_attempts: int = 1


@dataclass
class SkillRegistry:
    skills: dict[str, Skill]

    def get(self, name: str) -> Skill | None:
        return self.skills.get(name)

    def has(self, name: str) -> bool:
        return name in self.skills

    def metadata(self) -> list[dict[str, Any]]:
        return [
            {
                "name": skill.name,
                "description": skill.description,
                "required_sensors": list(skill.required_sensors),
                "risk_level": skill.risk_level,
                "dry_run_only": skill.dry_run_only,
                "allow_real_robot": skill.allow_real_robot,
            }
            for skill in sorted(self.skills.values(), key=lambda item: item.name)
        ]


def create_default_skill_registry(adapter: DryRunRobotAdapter) -> SkillRegistry:
    definitions = {
        "navigate_to_floor": ("Navigate to a target floor.", ("lidar",), "medium", True),
        "search_for_victims": (
            "Search for victims using current sensors.",
            ("rgb_camera", "thermal_camera"),
            "medium",
            False,
        ),
        "assess_victim": (
            "Assess a victim without physical intervention.",
            ("rgb_camera", "thermal_camera"),
            "medium",
            False,
        ),
        "report_status": ("Report mission status to the operator.", (), "low", True),
        "return_to_safe_zone": ("Return to the designated safe zone.", ("lidar",), "medium", True),
    }
    return SkillRegistry(
        {
            name: Skill(
                name=name,
                description=description,
                handler=lambda inputs, action=name: adapter.execute(action, inputs),
                required_sensors=sensors,
                risk_level=risk,
                idempotent=idempotent,
            )
            for name, (description, sensors, risk, idempotent) in definitions.items()
        }
    )


@dataclass(frozen=True)
class SafetyDecision:
    status: str
    reasons: tuple[str, ...]
    warnings: tuple[str, ...] = ()
    memory_can_authorize_action: bool = False


class SafetyGate:
    def evaluate(
        self,
        planning: PlanningResult,
        robot: RobotProfile | None,
        registry: SkillRegistry,
        *,
        dry_run: bool,
        operator_confirmed: bool,
        memory_context: dict[str, Any] | None = None,
    ) -> SafetyDecision:
        if planning.status != "planned" or planning.plan is None:
            return SafetyDecision("clarify", (planning.message,))
        if robot is None or not robot.enabled or not robot.online:
            return SafetyDecision("block", ("Selected robot is unavailable.",))
        if robot.battery_percent < 30.0:
            return SafetyDecision("block", ("Robot battery is below the 30% rescue threshold.",))
        if not dry_run or robot.mode != "dry_run":
            return SafetyDecision(
                "block",
                ("Showcase runtime is dry-run only and cannot drive real hardware.",),
            )
        reasons: list[str] = []
        for step in planning.plan.steps:
            skill = registry.get(step.skill_name)
            if skill is None:
                return SafetyDecision("block", (f"Missing skill: {step.skill_name}",))
            missing = sorted(set(skill.required_sensors) - set(robot.available_sensors))
            if missing:
                return SafetyDecision(
                    "block",
                    (f"Skill {step.skill_name} requires unavailable sensors: {', '.join(missing)}",),
                )
            if skill.max_attempts > 1 and not skill.idempotent:
                return SafetyDecision(
                    "block",
                    (f"Skill {step.skill_name} cannot be retried safely.",),
                )
        warnings: list[str] = []
        if memory_context and memory_context.get("count", 0) > 0:
            memory_safety = memory_context.get("safety", {})
            if memory_safety.get("can_authorize_action") is not False:
                return SafetyDecision(
                    "block",
                    ("Memory context lacks an explicit no-action-authority contract.",),
                )
            warnings.append("Retrieved memory is advisory and must be revalidated by live sensors.")
            if not operator_confirmed:
                reasons.append("Cross-robot victim memory requires operator confirmation before dispatch.")
        if reasons:
            return SafetyDecision(
                "require_confirmation",
                tuple(reasons),
                tuple(warnings),
                memory_can_authorize_action=False,
            )
        return SafetyDecision(
            "allow",
            (),
            tuple(warnings),
            memory_can_authorize_action=False,
        )


@dataclass(frozen=True)
class StepResult:
    skill_name: str
    status: str
    output: dict[str, Any]
    error: str | None = None


@dataclass(frozen=True)
class ExecutionResult:
    status: str
    steps: tuple[StepResult, ...]


class PlanExecutor:
    def __init__(
        self,
        registry: SkillRegistry,
        memory: MissionMemory,
        *,
        robot_id: str,
    ) -> None:
        self.registry = registry
        self.memory = memory
        self.robot_id = robot_id

    def execute(self, plan: MissionPlan) -> ExecutionResult:
        results: list[StepResult] = []
        for step in plan.steps:
            skill = self.registry.get(step.skill_name)
            if skill is None:
                results.append(StepResult(step.skill_name, "failed", {}, "Skill not registered"))
                return ExecutionResult("failed", tuple(results))
            self.memory.record_audit_event(
                "skill_started",
                {"skill_name": step.skill_name, "inputs": step.inputs, "dry_run": True},
                source_id=self.robot_id,
            )
            action = skill.handler(dict(step.inputs))
            self.memory.record_audit_event(
                "skill_completed" if action.ok else "skill_failed",
                {
                    "skill_name": step.skill_name,
                    "status": action.status,
                    "output": action.output,
                    "error": action.error,
                    "dry_run": True,
                },
                source_id=self.robot_id,
            )
            results.append(
                StepResult(step.skill_name, action.status, action.output, action.error)
            )
            if not action.ok:
                return ExecutionResult("failed", tuple(results))
        return ExecutionResult("succeeded", tuple(results))


class FireClawRuntime:
    def __init__(self, robots: Iterable[RobotProfile], memory: MissionMemory) -> None:
        self.robots = {robot.robot_id: robot for robot in robots}
        self.memory = memory
        self.planner = MissionPlanner()
        self.safety = SafetyGate()

    def prepare(
        self,
        command: str,
        *,
        memory_context: dict[str, Any] | None,
        operator_confirmed: bool,
    ) -> dict[str, Any]:
        planning = self.planner.plan(command, self.robots.values())
        if planning.plan is None:
            return {"planning": planning, "safety": SafetyDecision("clarify", (planning.message,))}
        robot = self.robots[planning.plan.subtask.robot_id]
        adapter = DryRunRobotAdapter(robot)
        registry = create_default_skill_registry(adapter)
        decision = self.safety.evaluate(
            planning,
            robot,
            registry,
            dry_run=True,
            operator_confirmed=operator_confirmed,
            memory_context=memory_context,
        )
        self.memory.record_audit_event(
            "safety_decision",
            {
                "status": decision.status,
                "reasons": list(decision.reasons),
                "warnings": list(decision.warnings),
                "memory_can_authorize_action": decision.memory_can_authorize_action,
            },
            source_id="safety-gate",
            evidence_event_ids=_memory_evidence(memory_context),
        )
        return {
            "planning": planning,
            "robot": robot,
            "adapter": adapter,
            "registry": registry,
            "safety": decision,
        }

    def execute_prepared(self, prepared: dict[str, Any]) -> ExecutionResult:
        decision: SafetyDecision = prepared["safety"]
        planning: PlanningResult = prepared["planning"]
        if decision.status != "allow" or planning.plan is None:
            return ExecutionResult("not_started", ())
        executor = PlanExecutor(
            prepared["registry"],
            self.memory,
            robot_id=prepared["robot"].robot_id,
        )
        return executor.execute(planning.plan)


def serialize_runtime_value(value: Any) -> Any:
    if hasattr(value, "__dataclass_fields__"):
        return {key: serialize_runtime_value(item) for key, item in asdict(value).items()}
    if isinstance(value, dict):
        return {str(key): serialize_runtime_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialize_runtime_value(item) for item in value]
    return value


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _memory_evidence(memory_context: dict[str, Any] | None) -> tuple[str, ...]:
    if not memory_context:
        return ()
    return tuple(
        evidence_id
        for result in memory_context.get("results", [])
        for evidence_id in result.get("evidence_event_ids", [])
    )
