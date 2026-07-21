# Devpost Submission Copy

Replace the URL placeholders and paste the relevant English sections into
Devpost.

## Category

Developer Tools

## Project Name

FireClaw

## Tagline

A safety-aware embodied-agent framework for firefighting robots.

## Repository URL

[REPOSITORY URL]

## Public YouTube Demo

[YOUTUBE URL]

## Project Image

Upload `assets/fireclaw-mission-memory-cover.png` as the Devpost cover and video
opening frame.

## Short Description

FireClaw turns natural-language rescue commands into typed, safety-gated robot
plans. It selects a capable robot, validates sensors and runtime mode, executes
through isolated robot adapters, records an audit trail, and uses uncertain
cross-robot mission memory without allowing remembered information to authorize
physical action.

## Inspiration

Firefighting robots operate under smoke, heat, degraded communication, and
uncertain localization. A human should be able to say "go to the second floor
and rescue people," but an embodied agent must do much more than produce text:
it must choose a capable robot, construct executable steps, check current state,
keep hardware boundaries explicit, and remain auditable after an incident.

Shared memory creates another risk. An observation from another robot may be
stale or may refer to a different victim. Conventional agent memory optimizes
recall; rescue robotics also needs uncertainty, evidence lineage, reversible
identity decisions, and a hard boundary between context and physical authority.

## What It Does

The complete zero-install demo starts with the operator command `Go to the
second floor and rescue people` and runs this workflow:

1. MissionAgent extracts the rescue intent and target floor.
2. It rejects offline or incapable robots and selects an online rescue robot.
3. It produces five typed skills: navigate, search, assess, report, and return.
4. Build Week Mission Memory retrieves a nearby victim entity backed by
   observations from two robots.
5. SafetyGate refuses memory-only dispatch and requires operator confirmation.
6. After confirmation, the robot still revalidates the victim with live sensors.
7. DryRunRobotAdapter executes the plan without hardware calls.
8. Safety and skill transitions are appended to an auditable mission log.

The memory-only demo also shows that two nearby robot-local victim tracks remain
separate until an operator confirms an identity proposal. The resolution never
rewrites the original evidence.

## How We Built It

FireClaw uses explicit boundaries between planning, skills, safety, robot
adapters, execution monitoring, and memory. Skills declare required sensors,
risk level, dry-run policy, retry semantics, and real-robot allowance. The public
showcase adapter cannot execute real actions.

Mission memory uses append-only JSONL as audit authority and a rebuildable SQLite
projection for spatial lookup. R*Tree only narrows possible candidates; exact
conservative distance makes the final decision. Queries are isolated by mission,
coordinate frame, and floor, and returned entities retain source robot and
evidence event IDs.

The complete showcase uses only the Python standard library. It runs without an
API key, network, ROS, simulator, or hardware and includes 11 deterministic
tests across planning, robot selection, sensors, runtime isolation, identity
resolution, evidence lineage, spatial retrieval, and index rebuild.

## Pre-Existing Project And Build Week Extension

FireClaw existed before Build Week as a research framework with natural-language
command parsing, mission planning, typed skills, robot adapters, SafetyGate,
execution monitoring, and simulation/real-hardware separation. These capabilities
are included to demonstrate a coherent product but are not claimed as
competition-period work.

During Build Week, Codex and GPT-5.6 were used to meaningfully extend FireClaw
with:

- structured Entity Memory for robot observations;
- robot-namespaced tracker identity;
- bounded cross-robot victim identity proposals;
- operator-confirmed append-only resolution;
- evidence-preserving current entity projection;
- uncertainty-aware nearest-memory retrieval;
- SQLite Entity projection and R*Tree candidate acceleration;
- explicit `advisory_only`, `requires_revalidation`, and
  `can_authorize_action=false` contracts;
- integration of memory evidence into the SafetyGate workflow;
- this independent judging package, demos, tests, and English documentation.

`BUILD_WEEK.md` contains the detailed capability-by-capability boundary.

## How We Used Codex And GPT-5.6

Codex was the primary engineering collaborator for the Build Week extension. It
inspected the existing architecture, traced mission-memory and SafetyGate
boundaries, implemented and reviewed Entity Memory and R*Tree retrieval,
generated focused tests, diagnosed spatial query performance, connected memory
to the complete agent workflow, and prepared the standalone submission.

The human developer made the consequential product, research, and safety
decisions: memory cannot authorize physical action; victim and hazard identities
cannot be merged from proximity alone; operator confirmation does not replace
live sensor checks; missing spatial state must fail closed; and simulation must
remain isolated from real hardware.

The Devpost entry includes the `/feedback` Codex Session ID from the main project
thread as timestamped collaboration evidence.

## Challenges

The hardest technical challenge was improving retrieval speed without changing
safety semantics. Spatial indexes can hide uncertainty or introduce false
negatives. FireClaw expands candidate bounds by pose uncertainty, uses R*Tree
only for candidate selection, and performs exact conservative distance afterward.
JSONL remains authority, and SQLite can be rebuilt from it.

The hardest product challenge was defining what remembered information is
allowed to do. Two robots observing similar nearby victims is not enough for an
automatic merge or robot dispatch. FireClaw preserves ambiguity, requires an
operator resolution, and still requires current sensor revalidation.

## Accomplishments

- One-command operator-to-robot workflow with a coherent product narrative.
- Capability-based robot assignment and five typed rescue skills.
- SafetyGate checks for robot availability, battery, sensors, runtime, and
  memory authority.
- Cross-robot victim memory with complete evidence lineage.
- Conservative, floor-scoped SQLite R*Tree retrieval.
- Append-only safety and skill execution audit.
- Explicit dry-run hardware boundary with `real_robot_calls=0`.
- Eleven deterministic tests and no external runtime dependencies.

## What We Learned

Embodied-agent memory is not only a retrieval problem. In a safety-critical
system, the important questions are whether evidence can be audited, whether
uncertainty is preserved, whether identity mistakes remain reversible, and
whether retrieved context is prevented from silently escalating into action.
The agent architecture matters because planning, memory, safety, and actuation
need separately enforceable contracts.

## What's Next

Next steps are simulator evaluation under localization noise and communication
dropout, calibrated identity proposals from perception confidence, ROS1/ROS2
adapter integration, and benchmark comparisons against point-only or generic
memory retrieval. Evaluation will measure task success, retrieval recall,
unsafe-action or near-miss rate, operator load, and p50/p95/p99 latency.

## Testing Instructions

Supported platforms: Linux, macOS, and Windows with Python 3.10+ and SQLite
R*Tree support. No credentials or external services are required.

Fastest path, without installation:

```bash
python3 demo.py
python3 run_tests.py
```

Focused demos:

```bash
python3 demo.py full --json
python3 demo.py memory --json
```

Optional CLI installation:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/fireclaw-showcase full
```

Windows uses `.venv\\Scripts\\python` and
`.venv\\Scripts\\fireclaw-showcase`.

Expected results:

```text
PASS: runnable FireClaw workflow completed without hardware or API keys.
Ran 11 tests
OK
```

## Demo Video Script (2:45 Target)

### 0:00-0:15 - Product

Show the project cover.

"FireClaw is a safety-aware embodied-agent framework for firefighting robots. It
turns a natural-language rescue command into a typed robot plan, while keeping
memory, safety, and physical execution under explicit control."

### 0:15-0:35 - Scope

Show the table in `README.md` or `BUILD_WEEK.md`.

"FireClaw's planner, skills, robot adapters, and SafetyGate existed before Build
Week. During Build Week, Codex and GPT-5.6 helped me add safety-aware cross-robot
Entity Memory, operator-confirmed identity, and SQLite RTree retrieval."

### 0:35-1:45 - Live Complete Demo

Run:

```bash
python3 demo.py
```

"The operator says: go to the second floor and rescue people. MissionAgent
selects an online capable robot and creates five typed skills. Mission Memory
supplies a victim backed by Robot A and Robot B, but can-authorize-action is
false. SafetyGate refuses memory-only dispatch. After operator confirmation,
the robot still performs live sensor revalidation, executes through the dry-run
adapter, records every transition, and returns to the safe zone. There are zero
real robot calls."

### 1:45-2:05 - Build Week Detail

Show the output from `python3 demo.py memory --json` or the relevant source.

"The two robot-local tracks are only an identity proposal. Automatic merge is
false. Operator confirmation appends a resolution event, both evidence IDs are
preserved, and RTree acceleration never replaces exact conservative distance."

### 2:05-2:25 - Tests

Run:

```bash
python3 run_tests.py
```

"Eleven deterministic tests cover planning, robot selection, missing sensors,
real-hardware isolation, no memory action authority, operator-confirmed identity,
cross-floor isolation, evidence lineage, and index rebuild."

### 2:25-2:38 - Codex And GPT-5.6

Show `BUILD_WEEK.md`.

"Codex accelerated architecture inspection, implementation, testing, performance
diagnosis, integration, and submission packaging. I defined and reviewed the
robotics safety policy and the boundary between prior work and new work."

### 2:38-2:45 - Close

"FireClaw gives rescue-agent developers useful shared context without hiding
uncertainty or compromising physical safety."
