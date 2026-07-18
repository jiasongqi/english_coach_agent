"""Rule-based helpers for L1 choice-mode scenes (no LLM required)."""

from __future__ import annotations

import random
import re
from difflib import SequenceMatcher
from typing import Any, Optional

from models.schema import EvaluationResult

# Similarity fast-path: only claim a confident PASS here; anything ambiguous
# (including likely fails) falls through to the LLM so we never mis-grade.
_SIMILARITY_PASS_THRESHOLD = 0.72


# Reject near-duplicates like "I'd like" vs "I like" or "Thank you" vs "Thank you."
_DISTRACTOR_SIMILARITY_THRESHOLD = 0.86


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _canonical(text: str) -> str:
    """Normalize for uniqueness: ignore case, spacing, and punctuation."""
    return re.sub(r"[^\w\s]", "", normalize_text(text))


def _too_similar(a: str, b: str, threshold: float = _DISTRACTOR_SIMILARITY_THRESHOLD) -> bool:
    if _canonical(a) == _canonical(b):
        return True
    return SequenceMatcher(None, normalize_text(a), normalize_text(b)).ratio() >= threshold


def _pattern_distractors(text: str) -> list[str]:
    """Grammar / politeness mistake distractors — prefer visibly different edits."""
    # Order matters: prefer high-visibility mistakes first.
    # Avoid "I'd like" → "I like" alone (looks identical at a glance).
    rules = [
        ("I'd like", "I want"),
        ("I would like", "I want"),
        ("I'll take", "I take"),
        ("I'm going to", "I go to"),
        ("I am a", "I a"),
        ("I am", "I"),
        ("My name is", "My name"),
        ("Here is my", "Here my"),
        ("Where is the", "Where the"),
        ("Do you have", "You have"),
        ("How much is", "How many is"),
        ("What time do you", "What time you"),
        ("Yes,", "No,"),
        ("Yes", "No"),
        ("Thank you very much", "Thanks you very much"),
        ("Thank you!", "You welcome!"),
        ("Thank you.", "You welcome."),
        ("Thank you", "You welcome"),
        ("Great, thank you", "Great, you welcome"),
    ]
    out: list[str] = []
    for old, new in rules:
        if old.lower() in text.lower():
            result = re.sub(re.escape(old), new, text, count=1, flags=re.IGNORECASE)
            if not _too_similar(result, text):
                out.append(result)
    return out


def _vocab_distractors(text: str, scene_data: dict) -> list[str]:
    """Wrong word / item distractors."""
    wrong_words = {
        "pizza": "rice", "juice": "water", "burger": "noodle",
        "sandwich": "salad", "lemonade": "soda",
        "latte": "tea", "muffin": "bagel", "cappuccino": "soda",
        "americano": "tea", "croissant": "muffin", "cookie": "muffin",
        "apple": "banana", "milk": "coffee", "price": "money",
        "large": "small", "medium": "large", "small": "large",
        "london": "paris", "passport": "ticket", "pool": "sauna",
        "monthly": "yearly", "breakfast": "dinner", "sunday": "monday",
        "train station": "bus stop", "membership": "ticket",
    }
    out: list[str] = []
    lower = text.lower()
    for correct, wrong in wrong_words.items():
        if correct in lower:
            result = re.sub(re.escape(correct), wrong, text, count=1, flags=re.IGNORECASE)
            if not _too_similar(result, text):
                out.append(result)

    for pool in scene_data.get("variations", {}).values():
        groups = pool if isinstance(pool, list) else [pool]
        for group in groups:
            items = group if isinstance(group, list) else [group]
            for word in items:
                word_s = str(word)
                if word_s.lower() not in lower:
                    continue
                for alt in items:
                    alt_s = str(alt)
                    if alt_s.lower() == word_s.lower():
                        continue
                    result = re.sub(
                        re.escape(word_s), alt_s, text, count=1, flags=re.IGNORECASE
                    )
                    if not _too_similar(result, text):
                        out.append(result)
    return out


def _extra_distractors(text: str) -> list[str]:
    """Fallback wrong answers when pattern/vocab rules do not apply."""
    extras: list[str] = []
    if text.lower().startswith("yes"):
        extras.append("No, thanks.")
        extras.append("Maybe later.")
    if "thank" in text.lower():
        extras.append("You're welcome!")
        extras.append("No problem.")
    # Drop politeness — only if the result is clearly shorter/different.
    if "please" in text.lower():
        stripped = re.sub(r",?\s*please\.?", "", text, flags=re.IGNORECASE).strip()
        if stripped and not _too_similar(stripped, text):
            extras.append(stripped)
    # Common L1 translationese opener ( visibly different)
    if not text.lower().startswith("i want"):
        extras.append(f"I want {text[0].lower()}{text[1:]}" if text else "I want that")
    # Stock wrong replies — always visibly different from any scripted line
    extras.extend([
        "I don't know.",
        "Can you repeat that?",
        "Sorry, I speak Chinese.",
    ])
    return extras


def _unique_distractors(expected: str, scene_data: dict) -> list[str]:
    """Collect up to two clearly distinct wrong answers."""
    distractors: list[str] = []

    candidates = (
        *_pattern_distractors(expected),
        *_vocab_distractors(expected, scene_data),
        *_extra_distractors(expected),
    )
    for candidate in candidates:
        if not candidate or not candidate.strip():
            continue
        if _too_similar(candidate, expected):
            continue
        if any(_too_similar(candidate, d) for d in distractors):
            continue
        distractors.append(candidate)
        if len(distractors) == 2:
            break

    # Last-resort fillers that cannot collide with the expected line
    fillers = [
        "I don't understand.",
        "That is wrong.",
        "Please say it again.",
    ]
    for filler in fillers:
        if len(distractors) >= 2:
            break
        if _too_similar(filler, expected):
            continue
        if any(_too_similar(filler, d) for d in distractors):
            continue
        distractors.append(filler)

    return distractors


def build_choices(scene_data: dict, current_step: str) -> Optional[list[dict]]:
    """Build shuffled A/B/C choices for the current progression step."""
    if scene_data.get("mode") != "choice":
        return None

    progression = scene_data.get("progression", [])
    dialogue = scene_data.get("dialogue_script", [])

    step_idx = 0
    for i, step in enumerate(progression):
        if step.get("id") == current_step:
            step_idx = i
            break

    expected_idx = step_idx * 2 + 1
    if expected_idx >= len(dialogue):
        return None

    expected = dialogue[expected_idx].get("expected", "")
    if not expected:
        return None

    wrongs = _unique_distractors(expected, scene_data)
    if len(wrongs) < 2:
        return None
    choices = [
        {"label": "A", "text": expected},
        {"label": "B", "text": wrongs[0]},
        {"label": "C", "text": wrongs[1]},
    ]
    random.shuffle(choices)
    for i, choice in enumerate(choices):
        choice["label"] = chr(65 + i)
    return choices


def initial_coach_greeting(scene_data: dict) -> str:
    """First coach line from the (already variated) scene script."""
    dialogue = scene_data.get("dialogue_script", [])
    if dialogue and dialogue[0].get("role") == "coach":
        return dialogue[0].get("text", "")
    return f"Hello! Let's practice — {scene_data.get('name', 'English')}."


def try_choice_fast_turn(
    scene_data: dict,
    context: dict,
    user_input: str,
) -> Optional[tuple[EvaluationResult, str]]:
    """Evaluate + next coach line from script without LLM (L1 choice mode)."""
    if scene_data.get("mode") != "choice":
        return None
    if context.get("level", "L1") != "L1":
        return None

    progression = scene_data.get("progression", [])
    dialogue = scene_data.get("dialogue_script", [])
    if not progression or not dialogue:
        return None

    current_step = context.get("current_step", "")
    step_idx = 0
    for i, step in enumerate(progression):
        if step.get("id") == current_step:
            step_idx = i
            break

    expected_idx = step_idx * 2 + 1
    coach_next_idx = step_idx * 2 + 2
    if expected_idx >= len(dialogue):
        return None

    expected = dialogue[expected_idx].get("expected", "")
    if not expected:
        return None

    passed = normalize_text(user_input) == normalize_text(expected)
    if not passed:
        # Lenient: correct pattern + required word present
        norm_input = normalize_text(user_input)
        if "i'd like" in norm_input or "i would like" in norm_input:
            for word in context.get("required_words", []):
                if isinstance(word, str) and word and word.lower() in norm_input:
                    passed = normalize_text(expected) in norm_input or word.lower() in norm_input
                    if passed:
                        break

    next_step = current_step
    scene_complete = context.get("scene_complete", False)
    if passed:
        if step_idx + 1 < len(progression):
            next_step = progression[step_idx + 1]["id"]
        else:
            scene_complete = True

    if passed and coach_next_idx < len(dialogue):
        coach_reply = dialogue[coach_next_idx].get("text", "Good job!")
    elif passed and scene_complete:
        coach_reply = "Great job! ✨ You finished this scene."
    else:
        coach_reply = f"Not quite — try: \"{expected}\""

    mastery_updates: dict = {}
    if passed:
        for word in context.get("required_words", []):
            if isinstance(word, str) and word and not word.startswith("{"):
                mastery_updates.setdefault("vocabulary", {})[word] = 0.08
        for pattern in context.get("required_patterns", []):
            if isinstance(pattern, str) and pattern:
                mastery_updates.setdefault("patterns", {})[pattern] = 0.05

    eval_result = EvaluationResult(
        pass_=passed,
        mistakes=[] if passed else ["pattern_error"],
        translationese=False,
        improvement_point="" if passed else f'Say: "{expected}"',
        grammar_score=0.85 if passed else 0.4,
        vocab_score=0.85 if passed else 0.4,
        fluency_score=0.8 if passed else 0.45,
        current_step=next_step if passed else current_step,
        scene_complete=scene_complete if passed else False,
        mastery_updates=mastery_updates,
    )
    return eval_result, coach_reply


def _step_requirements(scene_data: dict, step_idx: int) -> tuple[list, list]:
    """Per-step required words/patterns, falling back to scene-level requirements."""
    progression = scene_data.get("progression", [])
    if step_idx >= len(progression):
        return [], []
    step = progression[step_idx]
    words = step.get("required_words") or scene_data.get("required_words", [])
    patterns = step.get("required_patterns") or scene_data.get("required_patterns", [])
    return words, patterns


def _resolve_concrete_words(words: list) -> list[str]:
    """Drop unresolved `{template}` placeholders (should already be variated, but be safe)."""
    return [w for w in words if isinstance(w, str) and w and not w.startswith("{")]


def _contains_all_words(text: str, terms: list[str]) -> bool:
    norm = text.lower()
    return all(str(t).lower() in norm for t in terms)


def _contains_any_pattern_head(text: str, patterns: list[str]) -> bool:
    """A pattern like "I'd like ..." or "My strength is ..." — match on its literal head phrase."""
    if not patterns:
        return True
    norm = text.lower()
    for p in patterns:
        head = re.split(r"\.\.\.|\{", str(p))[0].strip().rstrip(",").lower()
        if head and head in norm:
            return True
    return False


def try_similarity_fast_turn(
    scene_data: dict,
    context: dict,
    user_input: str,
) -> Optional[tuple[EvaluationResult, str]]:
    """High-confidence rule-based grading for ANY level/mode — no LLM call.

    Only returns a result when the learner's answer is a close match to the
    scripted `expected` line (fuzzy similarity) or clearly contains the
    current step's required words + pattern. Anything ambiguous (including
    likely fails) returns None so the caller falls back to the LLM — we
    never guess a "fail" here, to avoid mis-grading a valid answer.
    """
    if not user_input.strip():
        return None

    progression = scene_data.get("progression", [])
    dialogue = scene_data.get("dialogue_script", [])
    if not progression or not dialogue:
        return None

    current_step = context.get("current_step", "")
    step_idx = 0
    for i, step in enumerate(progression):
        if step.get("id") == current_step:
            step_idx = i
            break

    expected_idx = step_idx * 2 + 1
    coach_next_idx = step_idx * 2 + 2
    if expected_idx >= len(dialogue):
        return None

    expected = dialogue[expected_idx].get("expected", "")
    if not expected:
        return None

    norm_input = normalize_text(user_input)
    norm_expected = normalize_text(expected)
    ratio = SequenceMatcher(None, norm_input, norm_expected).ratio()

    words, patterns = _step_requirements(scene_data, step_idx)
    words = _resolve_concrete_words(words)
    keyword_match = bool(words) and _contains_all_words(user_input, words) and (
        _contains_any_pattern_head(user_input, patterns)
    )

    if ratio < _SIMILARITY_PASS_THRESHOLD and not keyword_match:
        return None

    next_step = current_step
    scene_complete = context.get("scene_complete", False)
    if step_idx + 1 < len(progression):
        next_step = progression[step_idx + 1]["id"]
    else:
        scene_complete = True

    if coach_next_idx < len(dialogue):
        coach_reply = dialogue[coach_next_idx].get("text", "Good job!")
    else:
        coach_reply = "Great job! ✨ You finished this scene."

    mastery_updates: dict = {}
    for word in context.get("required_words", []):
        if isinstance(word, str) and word and not word.startswith("{"):
            mastery_updates.setdefault("vocabulary", {})[word] = 0.08
    for pattern in context.get("required_patterns", []):
        if isinstance(pattern, str) and pattern:
            mastery_updates.setdefault("patterns", {})[pattern] = 0.05

    eval_result = EvaluationResult(
        pass_=True,
        mistakes=[],
        translationese=False,
        improvement_point="",
        grammar_score=0.8,
        vocab_score=0.8,
        fluency_score=0.75,
        current_step=next_step,
        scene_complete=scene_complete,
        mastery_updates=mastery_updates,
    )
    return eval_result, coach_reply
