"""Tests for ActivityWatch-inspired heartbeat merging and AFK active-time intersection."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhriti.timeutil import intersect_active, merge_heartbeats


class TestActiveSpans(unittest.TestCase):
    def test_merge_heartbeats_within_pulsetime(self):
        events = [
            {"at": 0, "key": "vscode"},
            {"at": 60, "key": "vscode"},
            {"at": 150, "key": "vscode"},   # 90s gap <= 120s pulsetime -> merges
            {"at": 400, "key": "vscode"},   # 250s gap > 120s -> new span
            {"at": 410, "key": "youtube"},  # different key -> new span
        ]
        spans = merge_heartbeats(events, pulsetime=120.0)
        self.assertEqual(len(spans), 3)
        self.assertEqual((spans[0]["at"], spans[0]["end"], spans[0]["beats"]), (0.0, 150.0, 3))
        self.assertEqual((spans[1]["key"], spans[1]["beats"]), ("vscode", 1))
        self.assertEqual(spans[2]["key"], "youtube")

    def test_intersect_active_excludes_idle_editor_time(self):
        # Editor open for 2 hours (0..7200), but user was only active 0..600 and 3600..3900
        spans = [{"at": 0, "end": 7200, "key": "vscode"}]
        active = [{"at": 0, "end": 600}, {"at": 3600, "end": 3900}]
        self.assertEqual(intersect_active(spans, active), 900.0)
