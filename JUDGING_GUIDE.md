# Judge Guide

## Fast Path

```bash
python3 demo.py
python3 run_tests.py
```

Expected runtime is under a few seconds. No credentials, network, ROS, simulator,
or hardware are required.

## What To Watch In The Demo

1. The English rescue command becomes a five-step typed plan.
2. The planner selects an online robot with the required capability.
3. Mission Memory returns evidence from two source robots through SQLite R*Tree.
4. Memory reports `can_authorize_action=False`.
5. SafetyGate returns `require_confirmation` before dispatch.
6. After confirmation, victim search still reports `LIVE-REVALIDATED`.
7. The execution finishes in dry-run mode with `real_robot_calls=0`.

## Judging Criteria Mapping

| Criterion | Evidence in this repository |
|---|---|
| Technological Implementation | Working Planner, typed skills, SafetyGate, append-only Entity Memory, R*Tree retrieval, 11 tests, Codex collaboration record |
| Design | One-command coherent operator-to-robot workflow, focused console output, independent installation, project cover |
| Potential Impact | Concrete safety problem for firefighting and rescue robot developers: stale or ambiguous memory influencing physical action |
| Quality of the Idea | Memory is modeled as uncertain auditable evidence with explicit no-action authority, not generic chatbot recall |

## Focused Commands

```bash
python3 demo.py full --json
python3 demo.py memory --json
python3 run_tests.py
```

`BUILD_WEEK.md` clearly distinguishes pre-existing FireClaw capabilities from
the memory and retrieval extension built during the competition period.
