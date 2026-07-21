# Build Week Scope And Codex Collaboration

## Official Submission Period

July 13, 2026 at 9:00 AM Pacific Time through July 21, 2026 at 5:00 PM
Pacific Time.

## Scope Boundary

FireClaw existed before Build Week as a Python-first research framework for
firefighting robot agents. The existing framework established the product
context into which the submitted extension was added.

| Capability | Before Build Week | Built during Build Week |
|---|:---:|:---:|
| Natural-language rescue command parsing | Yes | No |
| Mission planning and task decomposition | Yes | No |
| Capability-based robot assignment | Yes | No |
| Typed skill registry | Yes | No |
| Dry-run robot adapter | Yes | No |
| SafetyGate | Yes | No |
| Execution monitoring and audit concepts | Yes | No |
| Simulator/real-hardware separation | Yes | No |
| Structured Entity Memory | No | Yes |
| Robot-namespaced tracker identity | No | Yes |
| Cross-robot victim identity proposals | No | Yes |
| Operator-confirmed append-only resolution | No | Yes |
| Uncertainty-aware nearest retrieval | No | Yes |
| SQLite Entity projection and R*Tree candidates | No | Yes |
| Memory no-action-authority contract | No | Yes |
| Memory-to-SafetyGate showcase integration | No | Yes |
| Independent judging package, demos, and focused tests | No | Yes |

The compact implementations of the pre-existing contracts in `runtime.py` are
included so judges can run the complete product without the private development
workspace. They demonstrate prior capabilities and are not claimed as the
competition-period innovation.

## Meaningful Build Week Extension

The submitted new work addresses unreliable memory in multi-robot rescue:

- observations become structured victim evidence;
- tracker identity is scoped by robot and tracker namespace;
- compatible cross-robot sightings remain separate until an operator confirms;
- resolutions append to history instead of mutating source evidence;
- current entities preserve evidence IDs and source robot IDs;
- spatial retrieval respects coordinate frame, floor, and uncertainty radius;
- SQLite R*Tree is only a candidate accelerator;
- exact conservative distance remains authoritative;
- retrieval explicitly denies action authority and requires current sensor
  revalidation;
- SafetyGate verifies that contract before dispatch.

## Codex And GPT-5.6 Collaboration

Codex was used throughout the extension for architecture inspection,
implementation, code review, focused tests, performance diagnosis, demo design,
documentation, and verification.

Codex materially accelerated:

- tracing existing mission-memory and SafetyGate boundaries;
- implementing Entity projection and identity-proposal behavior;
- implementing SQLite R*Tree candidate retrieval;
- finding and correcting a poor SQLite join order during performance checks;
- adding deterministic safety, fallback, and index-rebuild tests;
- connecting the new memory contract to the existing agent workflow;
- producing a standalone repository that judges can run without ROS or hardware;
- drafting the README, Devpost answers, project image, and video script.

The human developer retained control of consequential decisions:

- defining the firefighting-robot use case and target users;
- deciding that memory is evidence rather than action authority;
- prohibiting automatic victim/hazard identity merges;
- requiring operator confirmation and live sensor revalidation;
- requiring strict simulator/real-hardware separation;
- determining the research claim and prior-work/new-work boundary;
- reviewing and accepting the final submission behavior.

## Evidence

The entrant must provide the `/feedback` Codex Session ID from the thread where
the majority of the functionality was built. Dated session history and commit
history should be retained because the official rules require evidence for
meaningful extensions to a pre-existing project.

No session ID is embedded here because it must come from the actual Codex
`/feedback` command and must not be fabricated.
