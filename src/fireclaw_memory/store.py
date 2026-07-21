from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class Pose:
    frame_id: str
    floor: str
    x: float
    y: float
    uncertainty_radius_m: float = 0.0

    def __post_init__(self) -> None:
        if not self.frame_id or not self.floor:
            raise ValueError("frame_id and floor are required")
        if self.uncertainty_radius_m < 0:
            raise ValueError("uncertainty_radius_m must be non-negative")


@dataclass(frozen=True)
class Observation:
    event_id: str
    robot_id: str
    entity_kind: str
    alias: str
    tracker_namespace: str
    tracker_id: str
    observed_at: str
    pose: Pose
    confidence: float
    summary: str

    def __post_init__(self) -> None:
        if not self.event_id or not self.robot_id:
            raise ValueError("event_id and robot_id are required")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")
        datetime.fromisoformat(self.observed_at.replace("Z", "+00:00"))


@dataclass(frozen=True)
class Entity:
    entity_id: str
    entity_kind: str
    alias: str
    evidence_event_ids: tuple[str, ...]
    source_robot_ids: tuple[str, ...]
    pose: Pose
    observed_at: str
    confidence: float


class MissionMemory:
    """Append-only JSONL memory with a rebuildable SQLite R*Tree projection."""

    def __init__(self, root: str | Path, *, mission_id: str) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.mission_id = mission_id
        self.events_path = self.root / "mission-memory.jsonl"
        self.index_path = self.root / "mission-memory.sqlite"
        self._initialize_index()
        self._ensure_projection_current()

    def record_observation(self, observation: Observation) -> str:
        events = self._events()
        if any(event.get("event_id") == observation.event_id for event in events):
            raise ValueError(f"duplicate event_id: {observation.event_id}")
        event = {
            "schema_version": 1,
            "event_type": "observation",
            "mission_id": self.mission_id,
            **asdict(observation),
        }
        self._append(event)
        self._index_observation(event)
        return observation.event_id

    def record_audit_event(
        self,
        event_type: str,
        payload: dict[str, Any],
        *,
        source_id: str,
        evidence_event_ids: Iterable[str] = (),
    ) -> str:
        if not event_type or not source_id:
            raise ValueError("event_type and source_id are required")
        event_id = f"audit-{self._event_count() + 1:04d}"
        self._append(
            {
                "schema_version": 1,
                "event_type": event_type,
                "event_id": event_id,
                "mission_id": self.mission_id,
                "source_id": source_id,
                "payload": payload,
                "evidence_event_ids": list(dict.fromkeys(evidence_event_ids)),
                "recorded_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self._update_meta()
        return event_id

    def list_entities(self, *, entity_kind: str | None = None) -> list[Entity]:
        entities, _ = self._project_entities()
        values = list(entities.values())
        if entity_kind is not None:
            values = [entity for entity in values if entity.entity_kind == entity_kind]
        return sorted(values, key=lambda entity: entity.entity_id)

    def identity_proposals(
        self,
        *,
        entity_kind: str,
        max_center_distance_m: float = 3.0,
    ) -> list[dict[str, Any]]:
        entities = self.list_entities(entity_kind=entity_kind)
        proposals: list[dict[str, Any]] = []
        for left_index, left in enumerate(entities):
            for right in entities[left_index + 1 :]:
                if set(left.source_robot_ids) & set(right.source_robot_ids):
                    continue
                if left.alias.casefold() != right.alias.casefold():
                    continue
                if left.pose.frame_id != right.pose.frame_id or left.pose.floor != right.pose.floor:
                    continue
                center_distance = math.hypot(
                    left.pose.x - right.pose.x,
                    left.pose.y - right.pose.y,
                )
                uncertainty_overlap_distance = max(
                    0.0,
                    center_distance
                    - left.pose.uncertainty_radius_m
                    - right.pose.uncertainty_radius_m,
                )
                if uncertainty_overlap_distance > max_center_distance_m:
                    continue
                entity_ids = tuple(sorted((left.entity_id, right.entity_id)))
                proposals.append(
                    {
                        "proposal_id": "proposal:" + ":".join(entity_ids),
                        "entity_ids": list(entity_ids),
                        "entity_kind": entity_kind,
                        "center_distance_m": round(center_distance, 3),
                        "distance_to_uncertainty_m": round(uncertainty_overlap_distance, 3),
                        "evidence_event_ids": sorted(
                            set(left.evidence_event_ids + right.evidence_event_ids)
                        ),
                        "automatic_merge": False,
                        "operator_confirmation_required": True,
                    }
                )
        return proposals

    def confirm_merge(
        self,
        entity_ids: Iterable[str],
        *,
        operator_id: str,
        reason: str,
    ) -> str:
        unique_ids = sorted(set(entity_ids))
        known_ids = {entity.entity_id for entity in self.list_entities()}
        if len(unique_ids) < 2:
            raise ValueError("at least two entity_ids are required")
        if not set(unique_ids).issubset(known_ids):
            raise ValueError("all entity_ids must exist in the current projection")
        if not operator_id or not reason:
            raise ValueError("operator_id and reason are required")
        event_id = f"resolution-{self._event_count() + 1:04d}"
        self._append(
            {
                "schema_version": 1,
                "event_type": "entity_resolution",
                "event_id": event_id,
                "mission_id": self.mission_id,
                "action": "merge",
                "entity_ids": unique_ids,
                "target_entity_id": unique_ids[0],
                "operator_id": operator_id,
                "reason": reason,
                "recorded_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self._update_meta()
        return event_id

    def query_nearest(
        self,
        *,
        frame_id: str,
        floor: str,
        x: float,
        y: float,
        max_distance_m: float,
        entity_kinds: Iterable[str] | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        if max_distance_m < 0:
            raise ValueError("max_distance_m must be non-negative")
        if limit < 1 or limit > 100:
            raise ValueError("limit must be between 1 and 100")
        self._ensure_projection_current()
        kinds = set(entity_kinds or ())
        entities, event_to_entity = self._project_entities()
        with sqlite3.connect(self.index_path) as connection:
            rows = connection.execute(
                """
                SELECT records.event_id
                FROM spatial_rtree AS bounds
                JOIN spatial_records AS records ON records.spatial_id = bounds.spatial_id
                WHERE records.mission_id = ?
                  AND records.frame_id = ?
                  AND records.floor = ?
                  AND bounds.max_x >= ? AND bounds.min_x <= ?
                  AND bounds.max_y >= ? AND bounds.min_y <= ?
                """,
                (
                    self.mission_id,
                    frame_id,
                    floor,
                    x - max_distance_m,
                    x + max_distance_m,
                    y - max_distance_m,
                    y + max_distance_m,
                ),
            ).fetchall()
        candidate_entity_ids = {
            event_to_entity[event_id]
            for (event_id,) in rows
            if event_id in event_to_entity
        }
        results: list[dict[str, Any]] = []
        for entity_id in candidate_entity_ids:
            entity = entities[entity_id]
            if kinds and entity.entity_kind not in kinds:
                continue
            center_distance = math.hypot(entity.pose.x - x, entity.pose.y - y)
            conservative_distance = max(
                0.0,
                center_distance - entity.pose.uncertainty_radius_m,
            )
            if conservative_distance > max_distance_m:
                continue
            results.append(
                {
                    "memory_type": "entity",
                    "entity_id": entity.entity_id,
                    "entity_kind": entity.entity_kind,
                    "alias": entity.alias,
                    "distance_m": round(center_distance, 3),
                    "distance_to_uncertainty_m": round(conservative_distance, 3),
                    "evidence_event_ids": list(entity.evidence_event_ids),
                    "source_robot_ids": list(entity.source_robot_ids),
                    "advisory_only": True,
                    "requires_revalidation": True,
                    "can_authorize_action": False,
                }
            )
        results.sort(key=lambda item: (item["distance_to_uncertainty_m"], item["entity_id"]))
        selected = results[:limit]
        return {
            "mission_id": self.mission_id,
            "retrieval_mode": "exact_conservative_spatial_nearest",
            "candidate_backend": "sqlite_rtree",
            "count": len(selected),
            "results": selected,
            "safety": {
                "advisory_only": True,
                "requires_current_state_revalidation": True,
                "can_authorize_action": False,
            },
        }

    def audit_events(self) -> list[dict[str, Any]]:
        return self._events()

    def _project_entities(self) -> tuple[dict[str, Entity], dict[str, str]]:
        observations = [
            event for event in self._events() if event.get("event_type") == "observation"
        ]
        parent: dict[str, str] = {}

        def find(entity_id: str) -> str:
            parent.setdefault(entity_id, entity_id)
            if parent[entity_id] != entity_id:
                parent[entity_id] = find(parent[entity_id])
            return parent[entity_id]

        def merge(left: str, right: str, target: str | None = None) -> None:
            left_root, right_root = find(left), find(right)
            if left_root == right_root:
                return
            preferred = find(target) if target and target in parent else min(left_root, right_root)
            other = right_root if preferred == left_root else left_root
            parent[other] = preferred

        event_initial_entity: dict[str, str] = {}
        tracker_owner: dict[tuple[str, str, str], str] = {}
        for event in observations:
            initial_id = f"entity:{event['event_id']}"
            parent[initial_id] = initial_id
            event_initial_entity[event["event_id"]] = initial_id
            tracker_key = (
                event["robot_id"],
                event["tracker_namespace"],
                event["tracker_id"],
            )
            previous = tracker_owner.setdefault(tracker_key, initial_id)
            merge(initial_id, previous)

        for event in self._events():
            if event.get("event_type") != "entity_resolution" or event.get("action") != "merge":
                continue
            ids = [entity_id for entity_id in event["entity_ids"] if entity_id in parent]
            if len(ids) >= 2:
                for entity_id in ids[1:]:
                    merge(ids[0], entity_id, event.get("target_entity_id"))

        grouped: dict[str, list[dict[str, Any]]] = {}
        event_to_entity: dict[str, str] = {}
        for event in observations:
            entity_id = find(event_initial_entity[event["event_id"]])
            grouped.setdefault(entity_id, []).append(event)
            event_to_entity[event["event_id"]] = entity_id

        entities: dict[str, Entity] = {}
        for entity_id, evidence in grouped.items():
            evidence.sort(key=lambda event: (event["observed_at"], event["event_id"]))
            latest = evidence[-1]
            entities[entity_id] = Entity(
                entity_id=entity_id,
                entity_kind=latest["entity_kind"],
                alias=latest["alias"],
                evidence_event_ids=tuple(event["event_id"] for event in evidence),
                source_robot_ids=tuple(sorted({event["robot_id"] for event in evidence})),
                pose=Pose(**latest["pose"]),
                observed_at=latest["observed_at"],
                confidence=max(float(event["confidence"]) for event in evidence),
            )
        return entities, event_to_entity

    def _initialize_index(self) -> None:
        with sqlite3.connect(self.index_path) as connection:
            try:
                connection.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS spatial_rtree USING rtree(
                        spatial_id, min_x, max_x, min_y, max_y
                    )
                    """
                )
            except sqlite3.OperationalError as error:
                raise RuntimeError(
                    "SQLite R*Tree support is required; use a Python build with ENABLE_RTREE"
                ) from error
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS spatial_records(
                    spatial_id INTEGER PRIMARY KEY,
                    event_id TEXT NOT NULL UNIQUE,
                    mission_id TEXT NOT NULL,
                    frame_id TEXT NOT NULL,
                    floor TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS projection_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )

    def _ensure_projection_current(self) -> None:
        with sqlite3.connect(self.index_path) as connection:
            row = connection.execute(
                "SELECT value FROM projection_meta WHERE key = 'event_count'"
            ).fetchone()
        if row is None or int(row[0]) != self._event_count():
            self._rebuild_projection()

    def _rebuild_projection(self) -> None:
        with sqlite3.connect(self.index_path) as connection:
            connection.execute("DELETE FROM spatial_rtree")
            connection.execute("DELETE FROM spatial_records")
        for event in self._events():
            if event.get("event_type") == "observation":
                self._index_observation(event, update_meta=False)
        self._update_meta()

    def _index_observation(self, event: dict[str, Any], *, update_meta: bool = True) -> None:
        pose = event["pose"]
        uncertainty = float(pose["uncertainty_radius_m"])
        with sqlite3.connect(self.index_path) as connection:
            cursor = connection.execute(
                """
                INSERT INTO spatial_records(event_id, mission_id, frame_id, floor)
                VALUES (?, ?, ?, ?)
                """,
                (event["event_id"], self.mission_id, pose["frame_id"], pose["floor"]),
            )
            spatial_id = cursor.lastrowid
            connection.execute(
                "INSERT INTO spatial_rtree VALUES (?, ?, ?, ?, ?)",
                (
                    spatial_id,
                    float(pose["x"]) - uncertainty,
                    float(pose["x"]) + uncertainty,
                    float(pose["y"]) - uncertainty,
                    float(pose["y"]) + uncertainty,
                ),
            )
        if update_meta:
            self._update_meta()

    def _append(self, event: dict[str, Any]) -> None:
        with self.events_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=True, sort_keys=True) + "\n")

    def _events(self) -> list[dict[str, Any]]:
        if not self.events_path.exists():
            return []
        with self.events_path.open("r", encoding="utf-8") as stream:
            return [json.loads(line) for line in stream if line.strip()]

    def _event_count(self) -> int:
        return len(self._events())

    def _update_meta(self) -> None:
        with sqlite3.connect(self.index_path) as connection:
            connection.execute(
                """
                INSERT INTO projection_meta(key, value) VALUES ('event_count', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (str(self._event_count()),),
            )
