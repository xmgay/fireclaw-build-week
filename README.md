# FireClaw

**A safety-aware embodied-agent framework for firefighting robots.**

![Two firefighting robots contributing uncertain victim observations to an operator-confirmed mission-memory record](assets/fireclaw-mission-memory-cover.png)

FireClaw turns an operator command such as `Go to the second floor and rescue
people` into a typed, safety-gated robot plan. It selects a
capable robot, checks sensors and runtime mode, executes only through a dry-run
adapter in this public showcase, records an audit trail, and uses cross-robot
mission memory without allowing memory to authorize physical action.

The repository includes a compact standalone export of FireClaw's pre-existing
agent workflow plus the mission-memory extension built during OpenAI Build Week.
The boundary is documented in [BUILD_WEEK.md](BUILD_WEEK.md).

## Run In 60 Seconds

Python 3.10+ is recommended. No API key, network, ROS, simulator, cloud service,
or robot hardware is required.

```bash
python3 demo.py
python3 run_tests.py
```

The default demo runs the complete product workflow. Two focused modes are also
available:

```bash
python3 demo.py full --json
python3 demo.py memory --json
```

## Complete Workflow

```text
OPERATOR: Go to the second floor and rescue people
        |
        v
MissionAgent -> intent + floor -> capable online robot -> 5 typed skills
        |                                      |
        |                                      v
        |                              DryRunRobotAdapter
        v
Build Week Mission Memory -> victim evidence from robot-A + robot-B
        |
        v
SafetyGate -> REQUIRE_CONFIRMATION -> operator confirms -> ALLOW
        |                                              |
        |                                              v
        +-----------------------> live sensor revalidation
                                                       |
                                                       v
                                           append-only execution audit
```

The five executed skills are:

1. `navigate_to_floor`
2. `search_for_victims`
3. `assess_victim`
4. `report_status`
5. `return_to_safe_zone`

The planner ignores offline or incapable robots. The SafetyGate blocks missing
sensors and all real-hardware execution in this showcase. When retrieved memory
contains a cross-robot victim identity, dispatch requires operator confirmation,
and the victim search still performs live sensor revalidation.

## Build Week Extension

The new mission-memory layer addresses a failure mode specific to embodied
agents: a remembered victim may be stale, spatially uncertain, or accidentally
merged with another robot's local track.

- Observations are retained in append-only JSONL authority.
- Robot-local tracker IDs are namespaced by robot.
- Similar cross-robot sightings create proposals, never automatic victim merges.
- Operator confirmation appends a resolution event without rewriting evidence.
- SQLite R*Tree narrows spatial candidates.
- Exact conservative distance makes the final retrieval decision.
- Every result returns `advisory_only=true`,
  `requires_revalidation=true`, and `can_authorize_action=false`.

The key invariant is enforced twice: the memory response denies action authority,
and the SafetyGate rejects memory that lacks that explicit contract.

## Pre-Existing Versus New

| Capability | Submission status |
|---|---|
| Operator command parsing | Pre-existing FireClaw capability |
| Mission planning and fleet assignment | Pre-existing FireClaw capability |
| Typed skill registry and dry-run robot adapter | Pre-existing FireClaw capability |
| SafetyGate and execution monitoring | Pre-existing FireClaw capability |
| Simulation versus real-hardware separation | Pre-existing FireClaw capability |
| Structured Entity Memory | Built during Build Week |
| Cross-robot identity proposal and operator resolution | Built during Build Week |
| Conservative nearest-memory retrieval | Built during Build Week |
| SQLite R*Tree candidate acceleration | Built during Build Week |
| Memory-to-SafetyGate integration and standalone judging package | Built during Build Week |

The pre-existing components are included to demonstrate a coherent product, but
they are not claimed as competition-period work.

## Install As A CLI

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/fireclaw-showcase full
.venv/bin/fireclaw-showcase memory
```

On Windows, use `.venv\\Scripts\\python` and
`.venv\\Scripts\\fireclaw-showcase`.

Supported platforms: Linux, macOS, and Windows with Python 3.10+ and an SQLite
build containing the R*Tree extension. The code fails with an actionable error
when R*Tree is unavailable.

## Safety Contract

- Natural-language commands are never direct actuator commands.
- The selected robot must be enabled, online, capable, and above the battery
  threshold.
- Every skill declares required sensors, risk, runtime, and real-robot policy.
- The public showcase is dry-run only and reports `real_robot_calls=0`.
- Memory cannot satisfy live sensor preconditions or authorize an action.
- Cross-robot victim identity requires explicit operator confirmation.
- Every safety and skill transition is appended to the mission audit log.

This is a research and developer showcase, not production-certified emergency
software and not a real-robot controller.

## Architecture And Judging

- [ARCHITECTURE.md](ARCHITECTURE.md): component boundaries, event flow, and
  safety invariants.
- [BUILD_WEEK.md](BUILD_WEEK.md): dated prior-work/new-work boundary and Codex
  collaboration.
- [JUDGING_GUIDE.md](JUDGING_GUIDE.md): fastest test path and judging-criteria
  mapping.
- [SUBMISSION.md](SUBMISSION.md): ready-to-paste Devpost copy and video script.

## How Codex And GPT-5.6 Were Used

Codex was the primary engineering collaborator for the Build Week extension. It
inspected existing FireClaw boundaries, implemented and reviewed Entity Memory
and spatial projection, generated focused tests, diagnosed R*Tree query
performance, integrated memory with the SafetyGate showcase, and prepared this
independent repository and submission package.

The human developer defined the firefighting-robot problem, chose the product
and research direction, required operator-confirmed identity, specified that
memory can never authorize action, preserved simulator/real-hardware separation,
and reviewed the final behavior. More detail is in [BUILD_WEEK.md](BUILD_WEEK.md).
The required `/feedback` Codex Session ID must be added to Devpost by the entrant.

## Verification

```bash
python3 demo.py full
python3 demo.py memory
python3 run_tests.py
python3 -m compileall -q src tests demo.py run_tests.py
```

Expected result: both demos end in `PASS`, and all 11 tests pass.

## Repository Contents

- `src/fireclaw_memory/runtime.py`: compact Planner, fleet selection, typed
  skills, SafetyGate, dry-run adapter, and execution monitor;
- `src/fireclaw_memory/store.py`: Build Week append-only Entity Memory and
  SQLite R*Tree projection;
- `tests/`: 11 deterministic runtime and memory safety tests;
- `demo.py`: zero-install complete and memory-only demos;
- `run_tests.py`: zero-install standard-library test runner;
- `assets/`: original Devpost cover image;
- submission and architecture documents listed above.

## License

MIT. See [LICENSE](LICENSE).
