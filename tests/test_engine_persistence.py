"""Tests for AdaptiveEngine save_state and load_state methods.

Validates: Requirements 8.1, 8.2, 8.3, 8.4
"""

import logging
import pytest
from datetime import date
from unittest.mock import MagicMock

import numpy as np

from adaptive.engine import AdaptiveEngine
from adaptive.scheduler import ReviewItem, ReviewHistory
from adaptive.knowledge_graph import KnowledgeGraph, KnowledgeNode, NodeType
from adaptive.ef_adjuster import EFAdjuster


class FakeMemoryAgent:
    """A fake memory agent that stores JSON data in a dict."""

    def __init__(self):
        self.store = {}

    def _save_json(self, filename, data):
        self.store[filename] = data

    def _load_json(self, filename):
        return self.store.get(filename, {})


class TestSaveState:
    """Tests for AdaptiveEngine.save_state()."""

    def test_save_state_writes_schedule_and_graph(self):
        """save_state persists both adaptive_schedule.json and knowledge_graph.json."""
        engine = AdaptiveEngine()
        engine.review_items = [
            ReviewItem(
                item_id="vocab:hello",
                item_type="vocabulary",
                easiness_factor=2.5,
                interval=6,
                repetition_count=2,
                next_review_date=date(2025, 3, 15),
                last_quality=4,
            )
        ]
        engine.review_history = [
            ReviewHistory(
                item_id="vocab:hello",
                quality=4,
                interval_used=1,
                easiness_factor=2.5,
                passed=True,
            )
        ]
        engine.session_errors = {"vocab:hello": 2}
        engine.translationese_errors = {"make a phone": 1}

        memory = FakeMemoryAgent()
        engine.save_state(memory)

        assert "adaptive_schedule.json" in memory.store
        assert "knowledge_graph.json" in memory.store

    def test_save_state_date_iso_format(self):
        """next_review_date is serialized as ISO format string."""
        engine = AdaptiveEngine()
        engine.review_items = [
            ReviewItem(
                item_id="vocab:test",
                item_type="vocabulary",
                easiness_factor=2.5,
                interval=1,
                repetition_count=0,
                next_review_date=date(2025, 7, 4),
                last_quality=3,
            )
        ]

        memory = FakeMemoryAgent()
        engine.save_state(memory)

        saved_items = memory.store["adaptive_schedule.json"]["review_items"]
        assert saved_items[0]["next_review_date"] == "2025-07-04"

    def test_save_state_includes_ef_model(self):
        """save_state includes ef_model from ef_adjuster.save_model()."""
        engine = AdaptiveEngine()
        engine.ef_adjuster.trained = True
        engine.ef_adjuster.weights = np.array([0.1, -0.05, 0.2, 0.01])

        memory = FakeMemoryAgent()
        engine.save_state(memory)

        ef_model = memory.store["adaptive_schedule.json"]["ef_model"]
        assert ef_model["trained"] is True
        assert ef_model["weights"] is not None

    def test_save_state_includes_session_and_translationese_errors(self):
        """save_state includes session_errors and translationese_errors."""
        engine = AdaptiveEngine()
        engine.session_errors = {"vocab:cat": 5, "pattern:past_tense": 3}
        engine.translationese_errors = {"open the light": 2}

        memory = FakeMemoryAgent()
        engine.save_state(memory)

        data = memory.store["adaptive_schedule.json"]
        assert data["session_errors"] == {"vocab:cat": 5, "pattern:past_tense": 3}
        assert data["translationese_errors"] == {"open the light": 2}

    def test_save_state_graph_serialization(self):
        """save_state serializes the knowledge graph via to_dict()."""
        engine = AdaptiveEngine()
        node = KnowledgeNode(
            node_id="vocab:apple",
            node_type=NodeType.VOCABULARY,
            label="apple",
            mastery_score=0.7,
            difficulty_level=2,
        )
        engine.graph.add_node(node)

        memory = FakeMemoryAgent()
        engine.save_state(memory)

        graph_data = memory.store["knowledge_graph.json"]
        assert "vocab:apple" in graph_data["nodes"]
        assert graph_data["nodes"]["vocab:apple"]["label"] == "apple"


class TestLoadState:
    """Tests for AdaptiveEngine.load_state()."""

    def test_load_state_round_trip(self):
        """save_state followed by load_state restores the same state."""
        engine = AdaptiveEngine()
        engine.review_items = [
            ReviewItem(
                item_id="vocab:world",
                item_type="vocabulary",
                easiness_factor=2.6,
                interval=6,
                repetition_count=2,
                next_review_date=date(2025, 6, 20),
                last_quality=4,
            )
        ]
        engine.review_history = [
            ReviewHistory(
                item_id="vocab:world",
                quality=4,
                interval_used=6,
                easiness_factor=2.5,
                passed=True,
            )
        ]
        engine.session_errors = {"vocab:world": 1}
        engine.translationese_errors = {"give a try": 3}

        # Add a graph node
        node = KnowledgeNode(
            node_id="vocab:world",
            node_type=NodeType.VOCABULARY,
            label="world",
            mastery_score=0.6,
            difficulty_level=2,
        )
        engine.graph.add_node(node)

        memory = FakeMemoryAgent()
        engine.save_state(memory)

        # Load into a fresh engine
        engine2 = AdaptiveEngine()
        engine2.load_state(memory)

        # Verify review_items restored
        assert len(engine2.review_items) == 1
        assert engine2.review_items[0].item_id == "vocab:world"
        assert engine2.review_items[0].next_review_date == date(2025, 6, 20)
        assert engine2.review_items[0].easiness_factor == 2.6

        # Verify review_history restored
        assert len(engine2.review_history) == 1
        assert engine2.review_history[0].item_id == "vocab:world"
        assert engine2.review_history[0].passed is True

        # Verify error dicts restored
        assert engine2.session_errors == {"vocab:world": 1}
        assert engine2.translationese_errors == {"give a try": 3}

        # Verify graph restored
        assert "vocab:world" in engine2.graph.nodes
        assert engine2.graph.nodes["vocab:world"].label == "world"

    def test_load_state_missing_file_uses_defaults(self, caplog):
        """When files don't exist (empty dict returned), keep defaults and log warning."""
        engine = AdaptiveEngine()
        memory = FakeMemoryAgent()  # empty store

        with caplog.at_level(logging.WARNING):
            engine.load_state(memory)

        assert engine.review_items == []
        assert engine.review_history == []
        assert engine.session_errors == {}
        assert engine.translationese_errors == {}
        assert "not found" in caplog.text

    def test_load_state_corrupted_schedule_uses_defaults(self, caplog):
        """On corrupted schedule data, keep defaults and log warning."""
        engine = AdaptiveEngine()
        memory = FakeMemoryAgent()
        # Corrupted: missing required keys
        memory.store["adaptive_schedule.json"] = {
            "review_items": [{"bad_key": "bad_value"}],
        }

        with caplog.at_level(logging.WARNING):
            engine.load_state(memory)

        assert engine.review_items == []
        assert "Corrupted" in caplog.text

    def test_load_state_corrupted_graph_uses_defaults(self, caplog):
        """On corrupted graph data, keep defaults and log warning."""
        engine = AdaptiveEngine()
        memory = FakeMemoryAgent()
        # Valid schedule, corrupted graph
        memory.store["adaptive_schedule.json"] = {
            "review_items": [],
            "review_history": [],
            "ef_model": {"weights": None, "trained": False, "history_count": 0},
            "session_errors": {},
            "translationese_errors": {},
        }
        memory.store["knowledge_graph.json"] = {
            "nodes": {"bad": {"node_type": "invalid_type"}},
        }

        with caplog.at_level(logging.WARNING):
            engine.load_state(memory)

        # Schedule loaded fine
        assert engine.review_items == []
        # Graph fell back to defaults
        assert len(engine.graph.nodes) == 0
        assert "Corrupted knowledge_graph.json" in caplog.text

    def test_load_state_restores_ef_adjuster(self):
        """load_state restores the EFAdjuster model state and wires it to the scheduler."""
        engine = AdaptiveEngine()
        engine.ef_adjuster.trained = True
        engine.ef_adjuster.weights = np.array([0.1, -0.05, 0.2, 0.01])

        memory = FakeMemoryAgent()
        engine.save_state(memory)

        engine2 = AdaptiveEngine()
        engine2.load_state(memory)

        assert engine2.ef_adjuster.trained is True
        assert engine2.ef_adjuster.weights is not None
        assert np.allclose(engine2.ef_adjuster.weights, [0.1, -0.05, 0.2, 0.01])
        # Verify scheduler uses the restored adjuster
        assert engine2.scheduler.ef_adjuster is engine2.ef_adjuster

    def test_load_state_date_parsing(self):
        """load_state correctly parses ISO date strings back to date objects."""
        engine = AdaptiveEngine()
        memory = FakeMemoryAgent()
        memory.store["adaptive_schedule.json"] = {
            "review_items": [
                {
                    "item_id": "vocab:test",
                    "item_type": "vocabulary",
                    "easiness_factor": 2.5,
                    "interval": 1,
                    "repetition_count": 0,
                    "next_review_date": "2025-12-25",
                    "last_quality": 3,
                }
            ],
            "review_history": [],
            "ef_model": {"weights": None, "trained": False, "history_count": 0},
            "session_errors": {},
            "translationese_errors": {},
        }

        engine.load_state(memory)

        assert engine.review_items[0].next_review_date == date(2025, 12, 25)
        assert isinstance(engine.review_items[0].next_review_date, date)
