"""Scene Variator — randomizes scene elements for replay freshness.

When a user replays the same scene, the variator replaces placeholder
tokens in dialogue_script and required_words with randomly selected
alternatives from the scene's `variations` pool.

YAML format:
    variations:
      food:
        - [pizza, burger, sandwich]
        - [juice, water, lemonade]
      greeting:
        - "Hello! Can I help you?"
        - "Hi there! What would you like?"
        - "Welcome! Ready to order?"

Dialogue script uses {food_0}, {food_1}, {greeting} etc. as placeholders.
"""

import copy
import random
import re
from typing import Any


def variate_scene(scene_data: dict) -> dict:
    """Apply random variations to a scene definition.

    If the scene has a `variations` section, picks random values from
    each pool and substitutes placeholders in dialogue_script,
    required_words, and required_patterns.

    Returns a new dict (does not mutate the original).
    """
    variations = scene_data.get("variations")
    if not variations:
        return scene_data

    result = copy.deepcopy(scene_data)

    # Build substitution map: pick one random item from each pool
    subs: dict[str, str] = {}
    for key, pool in variations.items():
        if not pool:
            continue
        chosen = random.choice(pool)
        if isinstance(chosen, list):
            # List of alternatives (e.g., food items) — assign by index
            for i, item in enumerate(chosen):
                subs[f"{key}_{i}"] = str(item)
                # Also register as bare key for the first item
                if i == 0:
                    subs[key] = str(item)
        else:
            # Single value (e.g., greeting text)
            subs[key] = str(chosen)

    if not subs:
        return result

    # Build regex pattern for all placeholders
    pattern = re.compile(r"\{(" + "|".join(re.escape(k) for k in subs) + r")\}")

    def _substitute(text: str) -> str:
        return pattern.sub(lambda m: subs.get(m.group(1), m.group(0)), text)

    # Substitute in dialogue_script
    for line in result.get("dialogue_script", []):
        if "text" in line:
            line["text"] = _substitute(line["text"])
        if "expected" in line:
            line["expected"] = _substitute(line["expected"])

    # Substitute in required_words
    result["required_words"] = [
        _substitute(w) for w in result.get("required_words", [])
    ]

    # Substitute in required_patterns
    result["required_patterns"] = [
        _substitute(p) for p in result.get("required_patterns", [])
    ]

    # Substitute in progression required_words
    for step in result.get("progression", []):
        if "required_words" in step:
            step["required_words"] = [
                _substitute(w) for w in step["required_words"]
            ]
        if "required_patterns" in step:
            step["required_patterns"] = [
                _substitute(p) for p in step["required_patterns"]
            ]

    # Remove the variations section from output (not needed at runtime)
    result.pop("variations", None)

    return result
