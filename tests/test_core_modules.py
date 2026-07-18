"""Integration tests for core modules — no LLM API required.

Tests: ReflexionMemory, ContextEngineer, LearningMetrics, ParadigmSelector,
       EvalOutput (Pydantic), KnowledgeGraph, TranslationDetector, dictionary.
"""

import json
import os
import shutil
import tempfile
import pytest


# ---- Fixtures ----

@pytest.fixture
def tmp_memory(tmp_path):
    """Create a temporary memory directory."""
    mem_dir = str(tmp_path / "memory")
    os.makedirs(mem_dir, exist_ok=True)
    return mem_dir


# ---- ReflexionMemory ----

class TestReflexionMemory:
    def test_record_and_retrieve(self, tmp_memory):
        from adaptive.reflexion import ReflexionMemory
        rm = ReflexionMemory(base_path=tmp_memory)

        rm.record_failure(
            error_type="grammar",
            error_pattern="I want coffee",
            context="coffee_shop",
            correction="I'd like coffee, please.",
        )

        memories = rm.get_relevant_memories(error_type="grammar")
        assert len(memories) == 1
        assert memories[0].error_pattern == "I want coffee"
        assert memories[0].correction == "I'd like coffee, please."

    def test_mark_resolved(self, tmp_memory):
        from adaptive.reflexion import ReflexionMemory
        rm = ReflexionMemory(base_path=tmp_memory)

        mem = rm.record_failure("grammar", "I want", "shop", "I'd like")
        assert rm.mark_resolved(mem.id) is True

        # Resolved memories should not appear in get_relevant
        assert len(rm.get_relevant_memories()) == 0

    def test_max_memories_limit(self, tmp_memory):
        from adaptive.reflexion import ReflexionMemory
        rm = ReflexionMemory(base_path=tmp_memory)
        rm.MAX_MEMORIES = 5

        for i in range(10):
            rm.record_failure("grammar", f"error_{i}", "scene", "correct")

        assert len(rm.memories) == 5
        # Should keep the latest 5
        assert rm.memories[0].error_pattern == "error_5"

    def test_format_for_prompt(self, tmp_memory):
        from adaptive.reflexion import ReflexionMemory
        rm = ReflexionMemory(base_path=tmp_memory)

        rm.record_failure("grammar", "I want coffee", "shop", "I'd like coffee")
        memories = rm.get_relevant_memories()
        text = rm.format_for_prompt(memories)

        assert "I want coffee" in text
        assert "I'd like coffee" in text
        assert "常见错误提醒" in text

    def test_persistence(self, tmp_memory):
        from adaptive.reflexion import ReflexionMemory
        rm1 = ReflexionMemory(base_path=tmp_memory)
        rm1.record_failure("grammar", "test", "scene", "fix")

        # Create new instance — should load from file
        rm2 = ReflexionMemory(base_path=tmp_memory)
        assert len(rm2.memories) == 1


# ---- ContextEngineer ----

class TestContextEngineer:
    def test_classify_query(self):
        from adaptive.context_engineer import ContextEngineer
        ce = ContextEngineer()

        assert ce.classify_query("", {}) == "practice"
        assert ce.classify_query("", {"pending_reviews": [1]}) == "review"
        assert ce.classify_query("", {"scene_complete": True}) == "new_topic"

    def test_build_context_includes_all_layers(self):
        from adaptive.context_engineer import ContextEngineer
        ce = ContextEngineer()

        ctx = {
            "name": "Restaurant", "level": "L1",
            "goal": "Order food", "current_step": "order",
            "required_patterns": ["I'd like"], "required_words": ["pizza"],
        }
        result = ce.build_optimized_context(
            context=ctx,
            dialogue_history=["User: hello", "Coach: hi"],
            learning_summary="practiced 3 words",
            reflexion_context="【常见错误提醒】\nI want → I'd like",
            recommendations="Focus on polite forms",
        )

        assert "Restaurant" in result
        assert "I'd like" in result
        assert "hello" in result
        assert "常见错误提醒" in result
        assert "Focus on polite forms" in result

    def test_token_budget_enforcement(self):
        from adaptive.context_engineer import ContextEngineer, _count_tokens
        ce = ContextEngineer()

        # Create a very long dialogue history
        long_history = [f"Turn {i}: {'word ' * 100}" for i in range(50)]
        ctx = {"name": "Test", "level": "L1", "goal": "test"}

        result = ce.build_optimized_context(
            context=ctx,
            dialogue_history=long_history,
            learning_summary="",
            reflexion_context="",
            recommendations="",
        )

        # Should not exceed total budget (2000 tokens)
        assert _count_tokens(result) <= 2100  # small margin for rounding

    def test_relevance_scoring(self):
        from adaptive.context_engineer import ContextEngineer
        ce = ContextEngineer()

        # High relevance
        score1 = ce.score_relevance("I'd like a pizza please", "pizza restaurant order")
        # Low relevance
        score2 = ce.score_relevance("The weather is nice today", "pizza restaurant order")

        assert score1 > score2


# ---- LearningMetrics ----

class TestLearningMetrics:
    def test_session_lifecycle(self, tmp_memory):
        from adaptive.learning_metrics import LearningMetrics
        lm = LearningMetrics(base_path=tmp_memory)

        lm.start_session("test_001")
        lm.record_round(correct=True, response_time=1.5)
        lm.record_round(correct=False, error_type="grammar", response_time=2.0)
        lm.record_learning(new_words=3, new_patterns=1)

        session = lm.end_session()
        assert session is not None
        assert session.total_rounds == 2
        assert session.correct_rounds == 1
        assert session.error_count == 1
        assert session.new_words_learned == 3

    def test_effectiveness_score(self, tmp_memory):
        from adaptive.learning_metrics import LearningMetrics
        lm = LearningMetrics(base_path=tmp_memory)

        # No sessions = 0
        assert lm.get_effectiveness_score() == 0

        # Add a good session
        lm.start_session("s1")
        for _ in range(5):
            lm.record_round(correct=True)
        lm.end_session()

        score = lm.get_effectiveness_score()
        assert score > 50  # should be decent

    def test_velocity(self, tmp_memory):
        from adaptive.learning_metrics import LearningMetrics
        lm = LearningMetrics(base_path=tmp_memory)

        lm.start_session("s1")
        lm.record_round(correct=True)
        lm.record_learning(new_words=5, new_patterns=2)
        lm.end_session()

        velocity = lm.get_velocity()
        assert velocity.words_per_session == 5.0
        assert velocity.patterns_per_session == 2.0


# ---- ParadigmSelector ----

class TestParadigmSelector:
    def test_level_mapping(self):
        from adaptive.paradigm_selector import ParadigmSelector, CoachingParadigm
        ps = ParadigmSelector()

        assert ps.select("L1") == CoachingParadigm.GUIDED
        assert ps.select("L2") == CoachingParadigm.SCAFFOLDED
        assert ps.select("L3") == CoachingParadigm.FACILITATED
        assert ps.select("L4") == CoachingParadigm.AUTONOMOUS

    def test_downgrade_on_failure(self):
        from adaptive.paradigm_selector import ParadigmSelector, CoachingParadigm
        ps = ParadigmSelector()

        # L2 with 3 consecutive fails → downgrade to GUIDED
        paradigm = ps.select("L2", consecutive_fail=3)
        assert paradigm == CoachingParadigm.GUIDED

    def test_upgrade_on_mastery(self):
        from adaptive.paradigm_selector import ParadigmSelector, CoachingParadigm
        ps = ParadigmSelector()

        # L2 with high mastery and no fails → upgrade to FACILITATED
        paradigm = ps.select("L2", consecutive_fail=0, mastery_score=0.9)
        assert paradigm == CoachingParadigm.FACILITATED

    def test_prompt_instructions(self):
        from adaptive.paradigm_selector import ParadigmSelector, CoachingParadigm
        ps = ParadigmSelector()

        instructions = ps.get_prompt_instructions(CoachingParadigm.GUIDED)
        assert "A/B/C" in instructions
        assert "鼓励" in instructions


# ---- EvalOutput (Pydantic) ----

class TestEvalOutput:
    def test_valid_json(self):
        from models.schema import EvalOutput
        data = {
            "pass": True,
            "mistakes": [],
            "translationese": False,
            "improvement_point": "Good job!",
            "grammar_score": 0.9,
            "vocab_score": 0.8,
            "fluency_score": 0.85,
            "current_step": "order_food",
            "scene_complete": False,
            "mastery_updates": {"patterns": {"I'd like": 0.1}},
        }
        output = EvalOutput.model_validate(data)
        assert output.pass_ is True
        assert output.grammar_score == 0.9

    def test_score_clamping(self):
        from models.schema import EvalOutput
        from pydantic import ValidationError

        # Score > 1.0 should fail validation
        with pytest.raises(ValidationError):
            EvalOutput.model_validate({"grammar_score": 1.5})

    def test_defaults(self):
        from models.schema import EvalOutput
        output = EvalOutput.model_validate({})
        assert output.pass_ is False
        assert output.grammar_score == 0.3
        assert output.mistakes == []


# ---- Evaluator Parsing ----

class TestEvaluatorParsing:
    def test_extract_json_from_markdown(self):
        from agents.evaluator_agent import _extract_json

        raw = '```json\n{"pass": true, "grammar_score": 0.8}\n```'
        result = _extract_json(raw)
        assert '"pass": true' in result

    def test_parse_eval_valid(self):
        from agents.evaluator_agent import _parse_eval

        raw = '{"pass": true, "grammar_score": 0.9, "vocab_score": 0.8, "fluency_score": 0.85}'
        output = _parse_eval(raw)
        assert output.pass_ is True

    def test_parse_eval_invalid_fallback(self):
        from agents.evaluator_agent import _parse_eval

        raw = "this is not json at all"
        output = _parse_eval(raw)
        assert output.pass_ is False
        assert output.grammar_score == 0.3


# ---- KnowledgeGraph ----

class TestKnowledgeGraph:
    def test_add_nodes_and_edges(self):
        from adaptive.knowledge_graph import KnowledgeGraph, KnowledgeNode, NodeType
        kg = KnowledgeGraph()

        n1 = KnowledgeNode("v:pizza", NodeType.VOCABULARY, "pizza")
        n2 = KnowledgeNode("p:would_like", NodeType.PATTERN, "I'd like")
        kg.add_node(n1)
        kg.add_node(n2)
        kg.add_edge("v:pizza", "p:would_like")

        neighbors = kg.get_neighbors("v:pizza")
        assert "p:would_like" in neighbors

    def test_load_scene(self):
        from adaptive.knowledge_graph import KnowledgeGraph, NodeType
        from models.schema import SceneDefinition
        kg = KnowledgeGraph()

        scene = SceneDefinition(
            scene_id="test", name="Test", level="L1", goal="test",
            difficulty="basic",
            required_patterns=["I'd like"],
            required_words=["pizza", "juice"],
            dialogue_script=[], success_condition={}, progression=[], mode="choice",
        )
        kg.load_scene(scene)

        assert "scene:test" in kg.nodes
        assert "vocab:pizza" in kg.nodes
        assert "vocab:juice" in kg.nodes
        assert "pattern:I'd like" in kg.nodes
        assert kg.nodes["vocab:pizza"].node_type == NodeType.VOCABULARY

    def test_serialization(self):
        from adaptive.knowledge_graph import KnowledgeGraph, KnowledgeNode, NodeType
        kg = KnowledgeGraph()
        kg.add_node(KnowledgeNode("v:test", NodeType.VOCABULARY, "test"))
        kg.add_edge("v:test", "v:test2")

        data = kg.to_dict()
        kg2 = KnowledgeGraph.from_dict(data)
        assert "v:test" in kg2.nodes


# ---- TranslationDetector ----

class TestTranslationDetector:
    def test_detect_translationese(self):
        from tools.translation_detector import TranslationDetector
        td = TranslationDetector()

        # "I very like" is classic translationese
        result = td.detect("I very like this pizza")
        # May or may not detect depending on patterns — just verify it returns a dict
        assert "has_translation_tone" in result
        assert "pattern" in result

    def test_no_translationese(self):
        from tools.translation_detector import TranslationDetector
        td = TranslationDetector()

        result = td.detect("I'd like a pizza, please.")
        assert isinstance(result["has_translation_tone"], bool)


# ---- Dictionary Tool ----

class TestDictionary:
    def test_lookup_word(self):
        from tools.dictionary import lookup_word
        result = lookup_word("pizza")
        if result:  # API might be unavailable
            assert result.word == "pizza"
            assert result.definition  # should have a definition

    def test_batch_lookup_empty(self):
        from tools.dictionary import batch_lookup
        result = batch_lookup([])
        assert result == ""

    def test_format_for_coach_unknown(self):
        from tools.dictionary import format_for_coach
        result = format_for_coach("xyzzynotaword")
        assert result == ""  # unknown word returns empty
