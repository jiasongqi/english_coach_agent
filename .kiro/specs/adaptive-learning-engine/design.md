# Design Document: Adaptive Learning Engine

## Overview

The Adaptive Learning Engine is a pure, deterministic Python module (`adaptive/`) that plugs into the existing Orchestrator pipeline between the Evaluator and Coach steps. It provides three capabilities: difficulty level management via mastery thresholds, spaced repetition scheduling via an SM-2 algorithm variant, and rule-based practice recommendations via a lightweight in-memory knowledge graph.

The engine has no LLM dependency — all decisions are computed from evaluation scores, error counts, and graph traversal. A lightweight ML adjustment layer (`EFAdjuster`) sits on top of the SM-2 formula to personalize the easiness factor based on historical performance patterns, combining the predictability of SM-2 with data-driven adaptation. This makes behavior reproducible, testable, and fast (< 50ms per call).

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Orchestrator                              │
│                                                                 │
│  user_input ──► TranslationDetector ──► Evaluator ──► adapt() ──► Coach
│                                                                 │
│                         ┌──────────────────────┐                │
│                         │   adaptive/          │                │
│                         │  ┌────────────────┐  │                │
│                         │  │ LearningPolicy │  │                │
│                         │  └────────────────┘  │                │
│                         │  ┌────────────────┐  │                │
│                         │  │ SM2Scheduler   │  │                │
│                         │  └────────────────┘  │                │
│                         │  ┌────────────────┐  │                │
│                         │  │ KnowledgeGraph │  │                │
│                         │  └────────────────┘  │                │
│                         │  ┌────────────────┐  │                │
│                         │  │ RecommendEngine│  │                │
│                         │  └────────────────┘  │                │
│                         │  ┌────────────────┐  │                │
│                         │  │ AdaptiveEngine │◄─┼── entry point  │
│                         │  └────────────────┘  │                │
│                         └──────────────────────┘                │
│                                   │                             │
│                                   ▼                             │
│                            Memory_Agent (JSON persistence)       │
└─────────────────────────────────────────────────────────────────┘
```

## Module Structure

```
adaptive/
├── __init__.py           # Exports AdaptiveEngine, LearningPolicy, AdaptiveDecision
├── policy.py             # LearningPolicy dataclass + validation
├── scheduler.py          # SM2Scheduler — interval & EF computation + ML adjustment
├── ef_adjuster.py        # EFAdjuster — lightweight ML layer for easiness factor tuning
├── knowledge_graph.py    # KnowledgeGraph — in-memory node/edge store + traversal
├── recommender.py        # RecommendationEngine — threshold rules + graph context
└── engine.py             # AdaptiveEngine — facade coordinating all components
```

## Data Models

All data models are Python dataclasses defined in `adaptive/policy.py` and `adaptive/engine.py`.

```python
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import date
from enum import Enum


# --- adaptive/policy.py ---

@dataclass
class LearningPolicy:
    """Configurable thresholds and SM-2 parameters with sensible defaults."""
    promotion_threshold: float = 0.8
    demotion_threshold: float = 0.3
    initial_easiness: float = 2.5
    minimum_interval: int = 1        # days
    maximum_interval: int = 60       # days

    def __post_init__(self):
        if self.promotion_threshold <= self.demotion_threshold:
            raise ValueError(
                f"Invalid field 'promotion_threshold': must be greater than "
                f"demotion_threshold ({self.demotion_threshold}), got {self.promotion_threshold}"
            )
        if self.initial_easiness < 1.3:
            raise ValueError(
                f"Invalid field 'initial_easiness': must be >= 1.3, got {self.initial_easiness}"
            )
        if self.minimum_interval < 1:
            raise ValueError(
                f"Invalid field 'minimum_interval': must be >= 1, got {self.minimum_interval}"
            )
        if self.maximum_interval < self.minimum_interval:
            raise ValueError(
                f"Invalid field 'maximum_interval': must be >= minimum_interval "
                f"({self.minimum_interval}), got {self.maximum_interval}"
            )

    @classmethod
    def from_override(cls, overrides: Dict) -> "LearningPolicy":
        """Create a LearningPolicy by merging overrides onto defaults."""
        defaults = {
            "promotion_threshold": 0.8,
            "demotion_threshold": 0.3,
            "initial_easiness": 2.5,
            "minimum_interval": 1,
            "maximum_interval": 60,
        }
        defaults.update(overrides)
        return cls(**defaults)


# --- adaptive/scheduler.py ---

@dataclass
class ReviewItem:
    """A single item in the spaced repetition schedule."""
    item_id: str
    item_type: str              # "vocabulary" | "pattern" | "scene"
    easiness_factor: float      # >= 1.3
    interval: int               # days until next review
    repetition_count: int       # number of successful consecutive reviews
    next_review_date: date
    last_quality: int           # 0-5 quality score from last review


# --- adaptive/knowledge_graph.py ---

class NodeType(Enum):
    VOCABULARY = "vocabulary"
    PATTERN = "pattern"
    SCENE = "scene"


@dataclass
class KnowledgeNode:
    """A node in the knowledge graph."""
    node_id: str
    node_type: NodeType
    label: str                  # human-readable label (the word, pattern text, or scene name)
    mastery_score: float = 0.5  # 0.0 - 1.0
    difficulty_level: int = 1   # 1 (basic) to 5 (advanced)


@dataclass
class KnowledgeEdge:
    """A bidirectional association between two nodes."""
    source_id: str
    target_id: str
    weight: float = 1.0         # association strength


# --- adaptive/engine.py ---

@dataclass
class DifficultyChange:
    """Event emitted when an item's difficulty level changes."""
    item_id: str
    previous_level: int
    new_level: int
    triggering_score: float
    change_type: str            # "promotion" | "demotion" | "mastered" | "remediation"


@dataclass
class Recommendation:
    """A practice recommendation with context."""
    target_item_id: str
    target_item_type: str       # "vocabulary" | "pattern" | "scene"
    reason: str                 # e.g., "error_threshold_exceeded"
    error_count: int
    related_items: List[str]    # item_ids from 1-hop graph traversal
    suggestion: Optional[str] = None  # natural English alternative for translationese


@dataclass
class AdaptiveDecision:
    """The output of AdaptiveEngine.adapt() — consumed by the Orchestrator."""
    difficulty_changes: List[DifficultyChange] = field(default_factory=list)
    pending_reviews: List[ReviewItem] = field(default_factory=list)
    recommendations: List[Recommendation] = field(default_factory=list)
    updated_mastery: Dict[str, float] = field(default_factory=dict)
```

## Components and Interfaces

| Component | Module | Responsibility | Interface |
|-----------|--------|---------------|-----------|
| LearningPolicy | `adaptive/policy.py` | Configurable thresholds and SM-2 parameters | `LearningPolicy(...)`, `LearningPolicy.from_override(dict)` |
| SM2Scheduler | `adaptive/scheduler.py` | Spaced repetition interval computation | `compute_next_review(ReviewItem, int) → ReviewItem`, `get_pending_reviews(List, date) → List` |
| EFAdjuster | `adaptive/ef_adjuster.py` | ML-based easiness factor personalization | `adjust_ef(item_id, base_ef, history) → float`, `train(history_data)`, `save_model()`, `load_model()` |
| KnowledgeGraph | `adaptive/knowledge_graph.py` | In-memory graph store with BFS traversal | `add_node(KnowledgeNode)`, `add_edge(str, str, float)`, `get_neighbors(str, int) → Set`, `load_scene(SceneDefinition)`, `to_dict() → Dict`, `from_dict(Dict) → KnowledgeGraph` |
| RecommendationEngine | `adaptive/recommender.py` | Error-threshold rules + graph-based context | `generate_recommendations(...) → List[Recommendation]` |
| AdaptiveEngine | `adaptive/engine.py` | Facade coordinating all adaptive components | `adapt(EvaluationResult, Dict) → AdaptiveDecision`, `reset_session_errors()` |

### Interface Contracts

**AdaptiveEngine.adapt()** — called by Orchestrator each turn:
- Input: `EvaluationResult` (from Evaluator), `Dict[str, float]` (current mastery state)
- Output: `AdaptiveDecision` (difficulty_changes, pending_reviews, recommendations, updated_mastery)
- Side effects: Updates internal review schedule and session error counters

**Memory_Agent integration**:
- Save: `memory_agent._save_json("adaptive_schedule.json", schedule_data)`
- Save: `memory_agent._save_json("knowledge_graph.json", graph.to_dict())`
- Load: `memory_agent._load_json("adaptive_schedule.json")`
- Load: `memory_agent._load_json("knowledge_graph.json")`

## Component Design

### EFAdjuster (`adaptive/ef_adjuster.py`)

Lightweight ML layer that personalizes the SM-2 easiness factor based on historical performance patterns. Uses a simple linear regression model (scikit-learn or pure numpy) trained on the user's review history.

```python
import numpy as np
from typing import List, Dict, Optional


@dataclass
class ReviewHistory:
    """A single review event for ML training."""
    item_id: str
    quality: int                # 0-5
    interval_used: int          # days since last review
    easiness_factor: float      # EF at time of review
    passed: bool                # whether quality >= 3


class EFAdjuster:
    """
    Lightweight ML adjustment layer for SM-2 easiness factor.
    
    Strategy: SM-2 computes a base EF using its formula. EFAdjuster then
    applies a learned offset based on:
    - Item difficulty pattern (avg quality for this item type)
    - User's retention curve (how quality degrades with interval length)
    - Error momentum (recent error streak for this item)
    
    The adjustment is bounded to ±0.3 to prevent wild swings.
    Falls back to SM-2 pure formula when insufficient data (< 10 reviews).
    """
    MIN_TRAINING_SAMPLES = 10
    MAX_ADJUSTMENT = 0.3

    def __init__(self):
        self.weights: Optional[np.ndarray] = None  # [w_avg_quality, w_interval_ratio, w_error_momentum, bias]
        self.history: List[ReviewHistory] = []
        self.trained = False

    def adjust_ef(self, item_id: str, base_ef: float, item_history: List[ReviewHistory]) -> float:
        """
        Apply ML adjustment to the SM-2 base easiness factor.
        
        Returns adjusted EF, clamped to [1.3, base_ef ± MAX_ADJUSTMENT].
        Falls back to base_ef if model is not trained or insufficient data.
        """
        if not self.trained or len(item_history) < 3:
            return base_ef

        features = self._extract_features(item_history)
        adjustment = float(np.dot(self.weights[:3], features) + self.weights[3])
        adjustment = max(-self.MAX_ADJUSTMENT, min(self.MAX_ADJUSTMENT, adjustment))
        
        adjusted_ef = base_ef + adjustment
        return max(1.3, adjusted_ef)

    def train(self, all_history: List[ReviewHistory]) -> None:
        """
        Train the linear model on accumulated review history.
        
        Uses ordinary least squares to learn the relationship between
        review features and the optimal EF adjustment (target = actual_quality / 5 - 0.5).
        """
        if len(all_history) < self.MIN_TRAINING_SAMPLES:
            return

        X = []
        y = []
        
        # Group history by item
        item_histories: Dict[str, List[ReviewHistory]] = {}
        for h in all_history:
            item_histories.setdefault(h.item_id, []).append(h)

        for item_id, hist in item_histories.items():
            for i in range(3, len(hist)):
                features = self._extract_features(hist[:i])
                # Target: how much the actual outcome deviated from expected
                target = (hist[i].quality / 5.0) - 0.5
                X.append(features)
                y.append(target)

        if len(X) < self.MIN_TRAINING_SAMPLES:
            return

        X_arr = np.array(X)
        y_arr = np.array(y)
        
        # Add bias column
        X_bias = np.column_stack([X_arr, np.ones(len(X_arr))])
        
        # OLS: weights = (X^T X)^-1 X^T y
        try:
            self.weights = np.linalg.lstsq(X_bias, y_arr, rcond=None)[0]
            self.trained = True
        except np.linalg.LinAlgError:
            self.trained = False

    def _extract_features(self, history: List[ReviewHistory]) -> List[float]:
        """Extract 3 features from item history."""
        if not history:
            return [0.0, 0.0, 0.0]
        
        # Feature 1: Average quality (normalized to 0-1)
        avg_quality = sum(h.quality for h in history) / (len(history) * 5.0)
        
        # Feature 2: Interval ratio (last interval / avg interval, captures retention curve)
        intervals = [h.interval_used for h in history if h.interval_used > 0]
        if len(intervals) >= 2:
            interval_ratio = intervals[-1] / (sum(intervals) / len(intervals))
        else:
            interval_ratio = 1.0
        
        # Feature 3: Error momentum (fraction of failures in last 3 reviews)
        recent = history[-3:]
        error_momentum = sum(1 for h in recent if not h.passed) / len(recent)
        
        return [avg_quality, interval_ratio, error_momentum]

    def save_model(self) -> Dict:
        """Serialize model state for persistence."""
        return {
            "weights": self.weights.tolist() if self.weights is not None else None,
            "trained": self.trained,
            "history_count": len(self.history),
        }

    @classmethod
    def load_model(cls, data: Dict) -> "EFAdjuster":
        """Deserialize model state."""
        adjuster = cls()
        if data.get("weights") is not None:
            adjuster.weights = np.array(data["weights"])
            adjuster.trained = data.get("trained", False)
        return adjuster
```

### SM2Scheduler (`adaptive/scheduler.py`)

Implements the SuperMemo-2 spaced repetition algorithm with configurable bounds and ML-adjusted easiness factor.

```python
class SM2Scheduler:
    def __init__(self, policy: LearningPolicy, ef_adjuster: Optional["EFAdjuster"] = None):
        self.policy = policy
        self.ef_adjuster = ef_adjuster

    def compute_next_review(self, item: ReviewItem, quality: int, item_history: List["ReviewHistory"] = None) -> ReviewItem:
        """
        Compute updated ReviewItem after a practice event.

        Args:
            item: Current review state for the item.
            quality: Evaluation quality score (0-5).
                     Mapped from EvaluationResult scores:
                     avg_score >= 0.9 → 5, >= 0.7 → 4, >= 0.5 → 3, >= 0.3 → 2, else → 1
            item_history: Optional review history for ML-based EF adjustment.

        Returns:
            Updated ReviewItem with new interval, EF, and next_review_date.
        """
        ef = item.easiness_factor

        if quality < 3:
            # Reset interval, keep EF
            new_interval = 1
            new_repetition = 0
        else:
            # Update EF using SM-2 formula (base)
            ef = ef + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
            ef = max(ef, 1.3)

            # Apply ML adjustment if available
            if self.ef_adjuster and item_history:
                ef = self.ef_adjuster.adjust_ef(item.item_id, ef, item_history)

            # Compute interval
            if item.repetition_count == 0:
                new_interval = 1
            elif item.repetition_count == 1:
                new_interval = 6
            else:
                new_interval = round(item.interval * ef)

            new_repetition = item.repetition_count + 1

        # Clamp interval to policy bounds
        new_interval = max(self.policy.minimum_interval, min(new_interval, self.policy.maximum_interval))

        from datetime import date, timedelta
        next_date = date.today() + timedelta(days=new_interval)

        return ReviewItem(
            item_id=item.item_id,
            item_type=item.item_type,
            easiness_factor=ef,
            interval=new_interval,
            repetition_count=new_repetition,
            next_review_date=next_date,
            last_quality=quality,
        )

    def get_pending_reviews(self, items: List[ReviewItem], as_of: date) -> List[ReviewItem]:
        """Return all items whose next_review_date is at or before as_of."""
        return [item for item in items if item.next_review_date <= as_of]
```

### KnowledgeGraph (`adaptive/knowledge_graph.py`)

Lightweight in-memory graph using adjacency list representation.

```python
from typing import Set

class KnowledgeGraph:
    def __init__(self):
        self.nodes: Dict[str, KnowledgeNode] = {}
        self.edges: Dict[str, Dict[str, float]] = {}  # adjacency: node_id -> {neighbor_id: weight}

    def add_node(self, node: KnowledgeNode) -> None:
        """Add or update a node."""
        self.nodes[node.node_id] = node
        if node.node_id not in self.edges:
            self.edges[node.node_id] = {}

    def add_edge(self, source_id: str, target_id: str, weight: float = 1.0) -> None:
        """Add or update a bidirectional edge. No duplicates created."""
        self.edges.setdefault(source_id, {})[target_id] = weight
        self.edges.setdefault(target_id, {})[source_id] = weight

    def get_neighbors(self, node_id: str, max_hops: int = 1) -> Set[str]:
        """BFS traversal returning all node_ids within max_hops from source."""
        visited: Set[str] = set()
        frontier = {node_id}
        for _ in range(max_hops):
            next_frontier: Set[str] = set()
            for nid in frontier:
                for neighbor in self.edges.get(nid, {}):
                    if neighbor not in visited and neighbor != node_id:
                        next_frontier.add(neighbor)
            visited.update(next_frontier)
            frontier = next_frontier
        return visited

    def load_scene(self, scene: "SceneDefinition") -> None:
        """Extract vocabulary and pattern nodes from a scene definition, creating edges."""
        scene_node = KnowledgeNode(
            node_id=f"scene:{scene.scene_id}",
            node_type=NodeType.SCENE,
            label=scene.name,
        )
        self.add_node(scene_node)

        for word in scene.required_words:
            vocab_node = KnowledgeNode(
                node_id=f"vocab:{word}",
                node_type=NodeType.VOCABULARY,
                label=word,
            )
            self.add_node(vocab_node)
            self.add_edge(scene_node.node_id, vocab_node.node_id)

        for pattern in scene.required_patterns:
            pattern_node = KnowledgeNode(
                node_id=f"pattern:{pattern}",
                node_type=NodeType.PATTERN,
                label=pattern,
            )
            self.add_node(pattern_node)
            self.add_edge(scene_node.node_id, pattern_node.node_id)

    def to_dict(self) -> Dict:
        """Serialize graph to JSON-compatible dict."""
        return {
            "nodes": {nid: {"node_id": n.node_id, "node_type": n.node_type.value,
                            "label": n.label, "mastery_score": n.mastery_score,
                            "difficulty_level": n.difficulty_level}
                      for nid, n in self.nodes.items()},
            "edges": self.edges,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "KnowledgeGraph":
        """Deserialize graph from JSON-compatible dict."""
        graph = cls()
        for nid, ndata in data.get("nodes", {}).items():
            graph.add_node(KnowledgeNode(
                node_id=ndata["node_id"],
                node_type=NodeType(ndata["node_type"]),
                label=ndata["label"],
                mastery_score=ndata.get("mastery_score", 0.5),
                difficulty_level=ndata.get("difficulty_level", 1),
            ))
        for source_id, neighbors in data.get("edges", {}).items():
            for target_id, weight in neighbors.items():
                graph.edges.setdefault(source_id, {})[target_id] = weight
        return graph
```

### RecommendationEngine (`adaptive/recommender.py`)

Rule-based engine using error thresholds and graph context.

```python
class RecommendationEngine:
    VOCAB_ERROR_THRESHOLD = 3
    PATTERN_ERROR_THRESHOLD = 2
    TRANSLATIONESE_THRESHOLD = 2
    MAX_RECOMMENDATIONS = 3

    def __init__(self, graph: KnowledgeGraph, policy: LearningPolicy):
        self.graph = graph
        self.policy = policy

    def generate_recommendations(
        self,
        session_errors: Dict[str, int],          # {item_id: error_count}
        translationese_errors: Dict[str, int],   # {pattern: occurrence_count}
        mastery_scores: Dict[str, float],        # {item_id: score}
        current_scene_items: List[str],          # item_ids in current scene
        next_scene_id: Optional[str] = None,
    ) -> List[Recommendation]:
        """Generate up to MAX_RECOMMENDATIONS ranked by error frequency."""
        candidates: List[Recommendation] = []

        # Rule 1: Vocabulary items exceeding error threshold
        for item_id, count in session_errors.items():
            if item_id.startswith("vocab:") and count > self.VOCAB_ERROR_THRESHOLD:
                related = list(self.graph.get_neighbors(item_id, max_hops=1))
                candidates.append(Recommendation(
                    target_item_id=item_id,
                    target_item_type="vocabulary",
                    reason="error_threshold_exceeded",
                    error_count=count,
                    related_items=related,
                ))

        # Rule 2: Pattern items exceeding error threshold
        for item_id, count in session_errors.items():
            if item_id.startswith("pattern:") and count > self.PATTERN_ERROR_THRESHOLD:
                related = list(self.graph.get_neighbors(item_id, max_hops=1))
                candidates.append(Recommendation(
                    target_item_id=item_id,
                    target_item_type="pattern",
                    reason="error_threshold_exceeded",
                    error_count=count,
                    related_items=related,
                ))

        # Rule 3: Translationese patterns exceeding threshold
        for pattern, count in translationese_errors.items():
            if count > self.TRANSLATIONESE_THRESHOLD:
                item_id = f"pattern:{pattern}"
                related = list(self.graph.get_neighbors(item_id, max_hops=1))
                candidates.append(Recommendation(
                    target_item_id=item_id,
                    target_item_type="pattern",
                    reason="translationese_pattern",
                    error_count=count,
                    related_items=related,
                    suggestion=None,  # filled by TranslationDetector suggestion
                ))

        # Sort by error frequency descending, cap at MAX
        candidates.sort(key=lambda r: r.error_count, reverse=True)
        result = candidates[:self.MAX_RECOMMENDATIONS]

        # Rule 4: Scene promotion — only if no error-based recommendations
        if not result and next_scene_id:
            all_mastered = all(
                mastery_scores.get(item_id, 0.0) > self.policy.promotion_threshold
                for item_id in current_scene_items
            )
            if all_mastered:
                result.append(Recommendation(
                    target_item_id=next_scene_id,
                    target_item_type="scene",
                    reason="scene_promotion",
                    error_count=0,
                    related_items=[],
                ))

        return result
```

### AdaptiveEngine (`adaptive/engine.py`)

Facade coordinating all components. Single entry point for the Orchestrator.

```python
from datetime import date
from models.schema import EvaluationResult


class AdaptiveEngine:
    MIN_DIFFICULTY = 1
    MAX_DIFFICULTY = 5

    def __init__(self, policy: Optional[LearningPolicy] = None):
        self.policy = policy or LearningPolicy()
        self.ef_adjuster = EFAdjuster()
        self.scheduler = SM2Scheduler(self.policy, self.ef_adjuster)
        self.graph = KnowledgeGraph()
        self.recommender = RecommendationEngine(self.graph, self.policy)
        self.review_items: List[ReviewItem] = []
        self.review_history: List[ReviewHistory] = []  # accumulated for ML training
        self.session_errors: Dict[str, int] = {}
        self.translationese_errors: Dict[str, int] = {}

    def adapt(self, eval_result: EvaluationResult, mastery_state: Dict[str, float]) -> AdaptiveDecision:
        """
        Core adaptive loop. Called by Orchestrator after Evaluator, before Coach.

        1. Update mastery scores from evaluation
        2. Check promotion/demotion thresholds
        3. Update spaced repetition schedule
        4. Generate recommendations
        5. Return AdaptiveDecision
        """
        difficulty_changes: List[DifficultyChange] = []
        updated_mastery = dict(mastery_state)

        # Step 1: Apply mastery deltas from evaluation
        for category, items in eval_result.mastery_updates.items():
            for item_key, delta in items.items():
                item_id = f"{category}:{item_key}" if ":" not in item_key else item_key
                old_score = updated_mastery.get(item_id, 0.5)
                new_score = max(0.0, min(1.0, old_score + delta))
                updated_mastery[item_id] = round(new_score, 3)

        # Step 2: Track session errors
        for mistake in eval_result.mistakes:
            self.session_errors[mistake] = self.session_errors.get(mistake, 0) + 1

        # Step 3: Check difficulty thresholds
        for item_id, score in updated_mastery.items():
            node = self.graph.nodes.get(item_id)
            if node is None:
                continue

            if score >= self.policy.promotion_threshold:
                if node.difficulty_level >= self.MAX_DIFFICULTY:
                    difficulty_changes.append(DifficultyChange(
                        item_id=item_id, previous_level=node.difficulty_level,
                        new_level=node.difficulty_level, triggering_score=score,
                        change_type="mastered",
                    ))
                else:
                    old_level = node.difficulty_level
                    node.difficulty_level += 1
                    difficulty_changes.append(DifficultyChange(
                        item_id=item_id, previous_level=old_level,
                        new_level=node.difficulty_level, triggering_score=score,
                        change_type="promotion",
                    ))
            elif score <= self.policy.demotion_threshold:
                if node.difficulty_level <= self.MIN_DIFFICULTY:
                    difficulty_changes.append(DifficultyChange(
                        item_id=item_id, previous_level=node.difficulty_level,
                        new_level=node.difficulty_level, triggering_score=score,
                        change_type="remediation",
                    ))
                else:
                    old_level = node.difficulty_level
                    node.difficulty_level -= 1
                    difficulty_changes.append(DifficultyChange(
                        item_id=item_id, previous_level=old_level,
                        new_level=node.difficulty_level, triggering_score=score,
                        change_type="demotion",
                    ))

        # Step 4: Update spaced repetition schedule (SM-2 + ML hybrid)
        quality = self._score_to_quality(eval_result)
        for item_id in updated_mastery:
            matching = [r for r in self.review_items if r.item_id == item_id]
            if matching:
                # Get item-specific history for ML adjustment
                item_history = [h for h in self.review_history if h.item_id == item_id]
                updated = self.scheduler.compute_next_review(matching[0], quality, item_history)
                self.review_items = [r if r.item_id != item_id else updated for r in self.review_items]
                
                # Record review event for ML training
                self.review_history.append(ReviewHistory(
                    item_id=item_id,
                    quality=quality,
                    interval_used=matching[0].interval,
                    easiness_factor=matching[0].easiness_factor,
                    passed=quality >= 3,
                ))

        # Retrain ML model periodically (every 20 new reviews)
        if len(self.review_history) % 20 == 0 and len(self.review_history) >= EFAdjuster.MIN_TRAINING_SAMPLES:
            self.ef_adjuster.train(self.review_history)

        pending_reviews = self.scheduler.get_pending_reviews(self.review_items, date.today())

        # Step 5: Generate recommendations
        current_scene_items = [nid for nid, n in self.graph.nodes.items()
                               if n.node_type != NodeType.SCENE]
        recommendations = self.recommender.generate_recommendations(
            session_errors=self.session_errors,
            translationese_errors=self.translationese_errors,
            mastery_scores=updated_mastery,
            current_scene_items=current_scene_items,
        )

        return AdaptiveDecision(
            difficulty_changes=difficulty_changes,
            pending_reviews=pending_reviews,
            recommendations=recommendations,
            updated_mastery=updated_mastery,
        )

    def _score_to_quality(self, eval_result: EvaluationResult) -> int:
        """Map average evaluation score to SM-2 quality (0-5)."""
        avg = (eval_result.grammar_score + eval_result.vocab_score + eval_result.fluency_score) / 3
        if avg >= 0.9:
            return 5
        elif avg >= 0.7:
            return 4
        elif avg >= 0.5:
            return 3
        elif avg >= 0.3:
            return 2
        else:
            return 1

    def reset_session_errors(self):
        """Reset per-session error counters (called at session start)."""
        self.session_errors = {}
        self.translationese_errors = {}
```

## Orchestrator Integration

The Orchestrator's `run()` method is modified to call `adapt()` between the Evaluator and Coach steps:

```python
# In orchestrator.py — modified run() method

def run(self, user_input: str) -> str:
    # ... existing input validation ...

    # Step 1: TranslationDetector (before evaluation)
    translation_result = self.translation_detector.detect(user_input)
    if translation_result["has_translation_tone"]:
        self.adaptive_engine.translationese_errors[translation_result["pattern"]] = (
            self.adaptive_engine.translationese_errors.get(translation_result["pattern"], 0) + 1
        )

    # Step 2: Evaluator
    eval_result = self.evaluator.reply(user_input, state=state)

    # Step 3: Adaptive Engine (NEW)
    mastery_state = self._build_mastery_state()
    adaptive_decision = self.adaptive_engine.adapt(eval_result, mastery_state)

    # Step 4: Persist via Memory_Agent
    self.memory.reply(user_input, eval_result=eval_result, state=state)
    self._persist_adaptive_state(adaptive_decision)

    # Step 5: Coach (with adaptive context)
    coach_state = {
        **self.context,
        "pending_reviews": [r.item_id for r in adaptive_decision.pending_reviews],
        "recommendations": [
            {"item": r.target_item_id, "reason": r.reason}
            for r in adaptive_decision.recommendations
        ],
        "dialogue_history": history_str,
    }

    # Prioritize reviews over new progression
    if adaptive_decision.pending_reviews:
        coach_state["priority"] = "review"

    return self.coach.reply(user_input, state=coach_state)
```

## Sequence Diagram: Adaptive Loop Execution

```
User          Orchestrator    TranslationDetector   Evaluator    AdaptiveEngine   MemoryAgent   Coach
 │                 │                   │                │              │              │           │
 │─── input ──────►│                   │                │              │              │           │
 │                 │── detect(input) ──►│                │              │              │           │
 │                 │◄── detection_result│                │              │              │           │
 │                 │                   │                │              │              │           │
 │                 │── reply(input, state) ────────────►│              │              │           │
 │                 │◄── EvaluationResult ───────────────│              │              │           │
 │                 │                   │                │              │              │           │
 │                 │── adapt(eval_result, mastery) ────────────────────►│              │           │
 │                 │   │  update mastery scores                        │              │           │
 │                 │   │  check promotion/demotion thresholds          │              │           │
 │                 │   │  compute_next_review() for SM-2               │              │           │
 │                 │   │  get_pending_reviews()                        │              │           │
 │                 │   │  generate_recommendations()                   │              │           │
 │                 │◄── AdaptiveDecision ──────────────────────────────│              │           │
 │                 │                   │                │              │              │           │
 │                 │── persist(adaptive_state) ───────────────────────────────────────►│           │
 │                 │◄── ok ──────────────────────────────────────────────────────────│           │
 │                 │                   │                │              │              │           │
 │                 │── reply(input, coach_state + recommendations) ──────────────────────────────►│
 │                 │◄── coach_response ─────────────────────────────────────────────────────────│
 │◄── response ───│                   │                │              │              │           │
```

## Data Persistence Format

The AdaptiveEngine state is stored through Memory_Agent as JSON files in `memory/`:

**`memory/adaptive_schedule.json`**:
```json
{
  "review_items": [
    {
      "item_id": "vocab:pizza",
      "item_type": "vocabulary",
      "easiness_factor": 2.5,
      "interval": 6,
      "repetition_count": 2,
      "next_review_date": "2025-01-20",
      "last_quality": 4
    }
  ],
  "review_history": [
    {
      "item_id": "vocab:pizza",
      "quality": 4,
      "interval_used": 3,
      "easiness_factor": 2.5,
      "passed": true
    }
  ],
  "ef_model": {
    "weights": [0.12, -0.08, -0.15, 0.02],
    "trained": true,
    "history_count": 45
  },
  "session_errors": {},
  "translationese_errors": {}
}
```

**`memory/knowledge_graph.json`**:
```json
{
  "nodes": {
    "vocab:pizza": {"node_id": "vocab:pizza", "node_type": "vocabulary", "label": "pizza", "mastery_score": 0.7, "difficulty_level": 1},
    "pattern:I'd like ...": {"node_id": "pattern:I'd like ...", "node_type": "pattern", "label": "I'd like ...", "mastery_score": 0.6, "difficulty_level": 1},
    "scene:restaurant_l1": {"node_id": "scene:restaurant_l1", "node_type": "scene", "label": "Fast Food Ordering", "mastery_score": 0.5, "difficulty_level": 1}
  },
  "edges": {
    "scene:restaurant_l1": {"vocab:pizza": 1.0, "pattern:I'd like ...": 1.0},
    "vocab:pizza": {"scene:restaurant_l1": 1.0},
    "pattern:I'd like ...": {"scene:restaurant_l1": 1.0}
  }
}
```

## Error Handling

| Scenario | Behavior |
|----------|----------|
| Missing persistence file | Initialize with empty defaults, log warning via `logging.warning()` |
| Corrupted JSON | Initialize with empty defaults, log warning with file path and parse error |
| Invalid LearningPolicy override | Raise `ValueError` with field name and constraint description |
| Unknown node_id in mastery update | Skip silently (item not yet in graph) |
| Division/overflow in SM-2 | Clamped by min/max interval bounds |

## Performance Considerations

- Knowledge graph uses `dict`-based adjacency list: O(1) node lookup, O(degree) neighbor traversal.
- BFS traversal is bounded by `max_hops` (typically 1), limiting expansion.
- All computations are arithmetic + dict lookups — no I/O in the hot path.
- Typical workload of 500 items: < 50ms on commodity hardware.
- Persistence I/O is deferred to after the adapt() call returns.

## Testing Strategy

### Unit Tests
- **LearningPolicy**: Verify defaults, override merging, and validation error messages.
- **SM2Scheduler**: Verify formula outputs for specific quality/interval combinations.
- **KnowledgeGraph**: Verify node/edge CRUD, scene loading with concrete YAML data.
- **RecommendationEngine**: Verify threshold logic with concrete error counts.
- **AdaptiveEngine.adapt()**: End-to-end test with a known EvaluationResult and mastery state.

### Property-Based Tests
- 20 properties covering all deterministic logic (see Correctness Properties below).
- Minimum 100 iterations per property using Hypothesis (Python PBT library).
- Generators produce random LearningPolicy params, ReviewItems, KnowledgeGraphs, error histories, EvaluationResults, and ReviewHistory sequences.

### Integration Tests
- Orchestrator pipeline ordering: verify TranslationDetector → Evaluator → adapt() → Coach call sequence.
- Memory_Agent persistence: verify save/load cycle with real file I/O.
- TranslationDetector wiring: verify detection results flow into translationese_errors.

### Performance Tests
- Benchmark `adapt()` with 500 tracked items, assert < 50ms.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Policy override preserves unspecified defaults

*For any* subset of LearningPolicy fields provided as overrides, `LearningPolicy.from_override()` shall produce a policy where every overridden field matches the provided value and every non-overridden field equals its documented default.

**Validates: Requirements 1.2**

### Property 2: Policy validation rejects invalid configurations

*For any* pair of (promotion_threshold, demotion_threshold) values where promotion_threshold ≤ demotion_threshold, constructing a LearningPolicy shall raise a ValueError whose message identifies the invalid field.

**Validates: Requirements 1.3, 1.4**

### Property 3: Difficulty adjustment correctness

*For any* knowledge item with a mastery score at or above promotion_threshold (and not at max level), the adapt() call shall produce a DifficultyChange with change_type "promotion" and new_level = previous_level + 1. Symmetrically, *for any* item with mastery score at or below demotion_threshold (and not at min level), the result shall contain a DifficultyChange with change_type "demotion" and new_level = previous_level − 1.

**Validates: Requirements 2.1, 2.2, 2.5**

### Property 4: SM-2 interval computation

*For any* ReviewItem and quality score ≥ 3 with repetition_count ≥ 2, the SM2Scheduler shall produce a new interval equal to `round(previous_interval * easiness_factor)` (before clamping). *For any* quality score < 3, the interval shall reset to 1 regardless of previous state.

**Validates: Requirements 3.1, 3.2**

### Property 5: SM-2 easiness factor update

*For any* ReviewItem and quality score ≥ 3, the SM2Scheduler shall produce an updated easiness_factor equal to `EF + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))`, clamped to a minimum of 1.3.

**Validates: Requirements 3.3, 3.4**

### Property 6: SM-2 bounds invariant

*For any* sequence of quality scores applied to a ReviewItem, the resulting interval shall always satisfy `minimum_interval ≤ interval ≤ maximum_interval` and the easiness_factor shall always satisfy `easiness_factor ≥ 1.3`.

**Validates: Requirements 3.4, 3.5, 3.6**

### Property 7: Pending reviews due-date filtering

*For any* set of ReviewItems and a reference date, `get_pending_reviews()` shall return exactly those items whose `next_review_date ≤ reference_date` and exclude all items whose `next_review_date > reference_date`.

**Validates: Requirements 3.7**

### Property 8: Knowledge graph bidirectionality

*For any* edge added between nodes A and B, traversing from A shall include B in neighbors and traversing from B shall include A in neighbors.

**Validates: Requirements 4.2**

### Property 9: Knowledge graph no-duplicate edges

*For any* pair of nodes (A, B), adding an edge between them N times (N ≥ 1) shall result in exactly one edge entry from A to B and one from B to A (with the latest weight value).

**Validates: Requirements 4.4**

### Property 10: Knowledge graph scene extraction

*For any* SceneDefinition with `required_words` list W and `required_patterns` list P, calling `load_scene()` shall produce a graph containing exactly |W| vocabulary nodes, |P| pattern nodes, and 1 scene node, with edges connecting the scene to every vocabulary and pattern node.

**Validates: Requirements 4.3**

### Property 11: Knowledge graph traversal correctness

*For any* connected graph, source node S, and hop distance H, `get_neighbors(S, H)` shall return exactly the set of nodes reachable from S in at most H hops (excluding S itself).

**Validates: Requirements 4.5**

### Property 12: Error-threshold recommendation generation

*For any* session error history, a recommendation shall be generated for a vocabulary item if and only if its error count exceeds 3, for a pattern item if and only if its error count exceeds 2, and for a translationese pattern if and only if its occurrence count exceeds 2.

**Validates: Requirements 5.1, 5.2, 6.3**

### Property 13: Recommendation context includes 1-hop neighbors

*For any* recommendation generated for an item X present in the knowledge graph, the recommendation's `related_items` list shall contain exactly the set of nodes within 1 hop of X.

**Validates: Requirements 5.3**

### Property 14: Recommendation output shape

*For any* set of candidates exceeding error thresholds, the returned recommendations list shall be sorted by error_count descending and contain at most 3 items.

**Validates: Requirements 5.4, 5.5**

### Property 15: Scene promotion recommendation

*For any* scene where all tracked items have mastery_score exceeding promotion_threshold and a next scene exists, the recommendation engine shall include a scene-promotion recommendation.

**Validates: Requirements 5.6**

### Property 16: AdaptiveDecision structure completeness

*For any* valid EvaluationResult and mastery state, `adapt()` shall return an AdaptiveDecision containing all four fields (difficulty_changes, pending_reviews, recommendations, updated_mastery) as non-None values.

**Validates: Requirements 7.3**

### Property 17: State persistence round-trip

*For any* adaptive state (review_items list + session_errors + translationese_errors), serializing to JSON and deserializing shall produce an equivalent state.

**Validates: Requirements 8.2**

### Property 18: Knowledge graph serialization round-trip

*For any* valid KnowledgeGraph instance, `KnowledgeGraph.from_dict(graph.to_dict())` shall produce a graph with identical nodes and edges.

**Validates: Requirements 8.4**

### Property 19: ML adjustment bounded invariant

*For any* EFAdjuster output, the adjustment applied to the base easiness factor shall be bounded to ±0.3, and the final adjusted EF shall always be ≥ 1.3. When the model is untrained or item history has fewer than 3 entries, the adjustment shall be exactly 0 (return base_ef unchanged).

**Validates: Requirements 3.4, 3.5**

### Property 20: ML fallback to pure SM-2

*For any* ReviewItem processed when EFAdjuster has fewer than MIN_TRAINING_SAMPLES (10) review history entries, the SM2Scheduler shall produce results identical to the pure SM-2 formula without ML adjustment.

**Validates: Requirements 3.1, 3.3**
