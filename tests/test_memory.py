from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fireclaw_memory import MissionMemory, Observation, Pose


def observation(
    event_id: str,
    robot_id: str,
    tracker_id: str,
    *,
    x: float = 10.0,
    y: float = 5.0,
    floor: str = "2",
) -> Observation:
    return Observation(
        event_id=event_id,
        robot_id=robot_id,
        entity_kind="victim",
        alias="victim-alpha",
        tracker_namespace="thermal-camera",
        tracker_id=tracker_id,
        observed_at="2026-07-20T10:00:00Z",
        pose=Pose("building-map", floor, x, y, 1.0),
        confidence=0.8,
        summary="possible person",
    )


class MissionMemoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.memory = MissionMemory(Path(self.temporary.name), mission_id="mission-1")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_cross_robot_match_is_proposed_but_never_automatic(self) -> None:
        self.memory.record_observation(observation("obs-a", "robot-A", "track-1"))
        self.memory.record_observation(
            observation("obs-b", "robot-B", "track-2", x=10.5, y=5.2)
        )

        proposals = self.memory.identity_proposals(entity_kind="victim")

        self.assertEqual(len(proposals), 1)
        self.assertFalse(proposals[0]["automatic_merge"])
        self.assertTrue(proposals[0]["operator_confirmation_required"])
        self.assertEqual(len(self.memory.list_entities()), 2)

    def test_operator_merge_preserves_both_evidence_records(self) -> None:
        self.memory.record_observation(observation("obs-a", "robot-A", "track-1"))
        self.memory.record_observation(
            observation("obs-b", "robot-B", "track-2", x=10.5, y=5.2)
        )
        proposal = self.memory.identity_proposals(entity_kind="victim")[0]

        self.memory.confirm_merge(
            proposal["entity_ids"], operator_id="operator-1", reason="confirmed"
        )

        entities = self.memory.list_entities(entity_kind="victim")
        self.assertEqual(len(entities), 1)
        self.assertEqual(set(entities[0].evidence_event_ids), {"obs-a", "obs-b"})
        self.assertEqual(len(self.memory.audit_events()), 3)

    def test_nearest_results_cannot_authorize_action(self) -> None:
        self.memory.record_observation(observation("obs-a", "robot-A", "track-1"))

        result = self.memory.query_nearest(
            frame_id="building-map",
            floor="2",
            x=10.0,
            y=5.0,
            max_distance_m=2.0,
        )

        self.assertEqual(result["candidate_backend"], "sqlite_rtree")
        self.assertEqual(result["count"], 1)
        self.assertFalse(result["safety"]["can_authorize_action"])
        self.assertTrue(result["safety"]["requires_current_state_revalidation"])

    def test_query_does_not_cross_floors(self) -> None:
        self.memory.record_observation(
            observation("obs-floor-3", "robot-A", "track-1", floor="3")
        )

        result = self.memory.query_nearest(
            frame_id="building-map",
            floor="2",
            x=10.0,
            y=5.0,
            max_distance_m=100.0,
        )

        self.assertEqual(result["count"], 0)

    def test_index_rebuilds_from_append_only_authority(self) -> None:
        self.memory.record_observation(observation("obs-a", "robot-A", "track-1"))
        self.memory.index_path.unlink()

        reloaded = MissionMemory(self.memory.root, mission_id="mission-1")
        result = reloaded.query_nearest(
            frame_id="building-map",
            floor="2",
            x=10.0,
            y=5.0,
            max_distance_m=2.0,
        )

        self.assertEqual(result["count"], 1)


if __name__ == "__main__":
    unittest.main()
