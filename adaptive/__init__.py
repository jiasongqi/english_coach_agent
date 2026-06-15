"""
Adaptive Learning Engine module.

Provides difficulty level management, SM-2 spaced repetition scheduling,
and rule-based practice recommendations via an in-memory knowledge graph.
"""

from adaptive.policy import LearningPolicy
from adaptive.engine import AdaptiveEngine, AdaptiveDecision

__all__ = ["AdaptiveEngine", "LearningPolicy", "AdaptiveDecision"]
