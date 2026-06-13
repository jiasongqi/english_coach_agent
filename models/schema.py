from dataclasses import dataclass, field
from typing import List, Dict, Optional

@dataclass
class EvaluationResult:
    pass_: bool
    mistakes: List[str]
    translationese: bool
    improvement_point: str
    grammar_score: float
    vocab_score: float
    fluency_score: float
    current_step: str
    scene_complete: bool
    mastery_updates: Dict = field(default_factory=dict)  # {"patterns": {"I'd like": 0.1}, "vocabulary": {"pizza": 0.05}}

@dataclass
class LearningEvent:
    timestamp: str
    scene: str
    step: str
    pattern: Optional[str]
    words: List[str]
    pass_: bool
    mistakes: List[str]

@dataclass
class SceneDefinition:
    scene_id: str
    name: str
    level: str
    goal: str
    difficulty: str
    required_patterns: List[str]
    required_words: List[str]
    dialogue_script: List[Dict]
    success_condition: Dict
    progression: List[Dict]
    mode: str
