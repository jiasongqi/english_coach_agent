"""Tests for L1 choice-mode fast path."""

import yaml

from tools.choice_fastpath import (
    build_choices,
    initial_coach_greeting,
    try_choice_fast_turn,
    try_similarity_fast_turn,
)
from tools.scene_variator import variate_scene


def _load_coffee_scene():
    with open("scenes/coffee_shop_l1.yaml", encoding="utf-8") as f:
        return variate_scene(yaml.safe_load(f))


def _load_scene(scene_id: str):
    with open(f"scenes/{scene_id}.yaml", encoding="utf-8") as f:
        return variate_scene(yaml.safe_load(f))


def test_initial_greeting_from_script():
    scene = _load_coffee_scene()
    greeting = initial_coach_greeting(scene)
    assert greeting == scene["dialogue_script"][0]["text"]
    assert "pizza" not in greeting.lower()


def _assert_choices_visibly_distinct(choices):
    from difflib import SequenceMatcher
    from tools.choice_fastpath import normalize_text, _canonical

    texts = [c["text"] for c in choices]
    assert len(texts) == 3
    assert len({_canonical(t) for t in texts}) == 3, f"near-duplicate choices: {texts}"
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            ratio = SequenceMatcher(
                None, normalize_text(texts[i]), normalize_text(texts[j])
            ).ratio()
            assert ratio < 0.86, f"too similar ({ratio:.2f}): {texts[i]!r} vs {texts[j]!r}"


def test_build_choices_matches_scene():
    scene = _load_coffee_scene()
    step = scene["progression"][0]["id"]
    choices = build_choices(scene, step)
    assert choices is not None
    assert len(choices) == 3
    expected = scene["dialogue_script"][1]["expected"]
    assert any(c["text"] == expected for c in choices)
    _assert_choices_visibly_distinct(choices)


def test_build_choices_yes_no_step_distinct():
    scene = _load_coffee_scene()
    step = scene["progression"][1]["id"]  # add_food: "Yes, a {drink_1} please."
    choices = build_choices(scene, step)
    assert choices is not None
    texts = [c["text"] for c in choices]
    expected = scene["dialogue_script"][3]["expected"]
    assert expected in texts
    _assert_choices_visibly_distinct(choices)


def test_build_choices_restaurant_not_near_duplicate():
    """Regression: 'I'd like' vs 'I like' looked identical to learners."""
    scene = _load_scene("restaurant_l1")
    for step in scene["progression"]:
        choices = build_choices(scene, step["id"])
        assert choices is not None
        _assert_choices_visibly_distinct(choices)
    # First-step distractors must not be the subtle I'd→I like trap
    step0 = scene["progression"][0]["id"]
    expected = scene["dialogue_script"][1]["expected"]
    subtle = expected.replace("I'd like", "I like").replace("I would like", "I like")
    texts = [c["text"] for c in build_choices(scene, step0)]
    assert subtle not in texts or subtle == expected


def test_fast_turn_correct_answer():
    scene = _load_coffee_scene()
    context = {
        "mode": "choice",
        "level": "L1",
        "current_step": scene["progression"][0]["id"],
        "required_words": scene["required_words"],
        "required_patterns": scene["required_patterns"],
        "scene_complete": False,
    }
    expected = scene["dialogue_script"][1]["expected"]
    result = try_choice_fast_turn(scene, context, expected)
    assert result is not None
    eval_result, coach_reply = result
    assert eval_result.pass_ is True
    assert coach_reply == scene["dialogue_script"][2]["text"]


def _l2_context(scene: dict, step_idx: int = 0) -> dict:
    return {
        "mode": scene.get("mode", "free"),
        "level": scene["level"],
        "current_step": scene["progression"][step_idx]["id"],
        "required_words": scene["required_words"],
        "required_patterns": scene["required_patterns"],
        "scene_complete": False,
    }


def test_similarity_fast_turn_exact_match_l2_free_mode():
    scene = _load_scene("job_interview_l2")
    context = _l2_context(scene)
    expected = scene["dialogue_script"][1]["expected"]
    result = try_similarity_fast_turn(scene, context, expected)
    assert result is not None
    eval_result, coach_reply = result
    assert eval_result.pass_ is True
    assert coach_reply == scene["dialogue_script"][2]["text"]


def test_similarity_fast_turn_near_paraphrase_matches():
    scene = _load_scene("job_interview_l2")
    context = _l2_context(scene)
    # Close paraphrase of the scripted expected line — should still be a fuzzy match.
    near = "I have experience in teaching, I worked at a language school for 3 years."
    result = try_similarity_fast_turn(scene, context, near)
    assert result is not None
    assert result[0].pass_ is True


def test_similarity_fast_turn_keyword_and_pattern_match():
    scene = _load_scene("negotiation_l3")
    context = _l2_context(scene)
    # Different wording, but contains the required pattern head + required word.
    user_input = "We can offer you a much lower price if the order is bigger."
    result = try_similarity_fast_turn(scene, context, user_input)
    assert result is not None
    assert result[0].pass_ is True


def test_similarity_fast_turn_returns_none_when_ambiguous():
    scene = _load_scene("job_interview_l2")
    context = _l2_context(scene)
    # Off-topic / unrelated answer — must NOT be graded locally; defer to LLM.
    result = try_similarity_fast_turn(scene, context, "I like pizza and video games.")
    assert result is None


def test_similarity_fast_turn_returns_none_on_empty_input():
    scene = _load_scene("job_interview_l2")
    context = _l2_context(scene)
    assert try_similarity_fast_turn(scene, context, "   ") is None
