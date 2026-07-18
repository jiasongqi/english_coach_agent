from dataclasses import dataclass, field
from typing import List, Dict, Optional
from pydantic import BaseModel, Field


class EvalOutput(BaseModel):
    """Pydantic model for structured evaluator output — validates LLM JSON."""
    pass_: bool = Field(alias="pass", default=False)
    mistakes: List[str] = Field(default_factory=list)
    translationese: bool = False
    improvement_point: str = "Please try again."
    grammar_score: float = Field(ge=0.0, le=1.0, default=0.3)
    vocab_score: float = Field(ge=0.0, le=1.0, default=0.3)
    fluency_score: float = Field(ge=0.0, le=1.0, default=0.3)
    current_step: str = ""
    scene_complete: bool = False
    mastery_updates: Dict = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class TurnCombinedOutput(EvalOutput):
    """Single LLM call: evaluation + coach reply together."""

    coach_reply: str = "Let's keep practicing!"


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
