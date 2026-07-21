# FireClaw Showcase Architecture

## Runtime Flow

```text
OperatorCommand
    -> MissionPlanner
    -> RobotProfile selection
    -> MissionPlan[PlanStep]
    -> MissionMemory.query_nearest()
    -> SafetyGate
    -> PlanExecutor
    -> SkillRegistry
    -> DryRunRobotAdapter
    -> append-only audit events
```

## Component Boundaries

| Component | Responsibility | Must not do |
|---|---|---|
| `MissionPlanner` | Parse intent/floor, select an online capable robot, emit typed steps | Call robot hardware |
| `SkillRegistry` | Declare handler, sensors, risk, runtime, and real-robot policy | Decide mission intent |
| `SafetyGate` | Validate robot, sensors, runtime mode, and memory authority | Treat memory as current sensor truth |
| `DryRunRobotAdapter` | Produce deterministic action results | Execute real actions |
| `PlanExecutor` | Run allowed steps in order and stop on failure | Bypass SafetyGate |
| `MissionMemory` | Preserve evidence, resolve identity, retrieve nearby context | Authorize robot action |
| SQLite R*Tree | Narrow possible spatial candidates | Replace exact distance semantics |

## Authority And Projection

`mission-memory.jsonl` is append-only authority. Observation, operator
resolution, safety decision, and skill execution events remain available for
audit. `mission-memory.sqlite` is a rebuildable projection used for spatial
candidate lookup.

The R*Tree stores uncertainty-expanded bounds. Candidate entities are then
evaluated with exact conservative distance:

```text
distance_to_uncertainty = max(0, center_distance - uncertainty_radius)
```

Queries are isolated by mission, coordinate frame, and floor. The SQLite index
can be deleted and rebuilt from JSONL without losing authoritative evidence.

## Safety Invariants

1. A natural-language command is input to planning, not direct actuation.
2. An unavailable robot, missing skill, missing sensor, or real runtime blocks.
3. Memory must explicitly return `can_authorize_action=false`.
4. Cross-robot victim context requires operator confirmation before dispatch.
5. Operator confirmation does not remove live sensor revalidation.
6. The public adapter cannot call hardware.
7. Every accepted skill transition is appended to the audit log.

## Demo Data Flow

The demo records two victim observations from `robot-A` and `robot-B`. Their
uncertainty regions overlap and aliases match, so FireClaw emits an identity
proposal with `automatic_merge=false`. A simulated operator appends a merge
resolution. The resulting entity retains both evidence IDs.

When the operator later says `Go to the second floor and rescue people`, the
nearest query supplies that entity to the planner. SafetyGate first returns
`require_confirmation`. After operator
confirmation, the dry-run robot navigates, searches with live sensor
revalidation, assesses, reports, and returns to the safe zone.
