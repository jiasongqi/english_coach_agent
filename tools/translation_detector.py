"""TranslationDetector — detects Chinese-English translation patterns.

Extended from 3 hardcoded patterns to 20+ patterns with regex support,
confidence scoring, and detailed feedback for the frontend.

Categories:
  1. Grammar patterns  — "I very like" → "I really like"
  2. Word order        — "I yesterday went" → "I went yesterday"
  3. Collocation       — "open the light" → "turn on the light"
  4. Literal translation — "eat medicine" → "take medicine"
  5. Missing articles  — "I am teacher" → "I am a teacher"
  6. Verb tense        — "I go yesterday" → "I went yesterday"
"""

import re
from typing import Dict, List, Tuple


class TranslationDetector:
    """Detects and categorizes translationese patterns in user input."""

    def __init__(self):
        self.patterns: List[Tuple[re.Pattern, str, str, str, float]] = self._build_patterns()

    # ---- public API ----

    def detect(self, text: str) -> Dict:
        """Detect translationese patterns in user input.

        Args:
            text: raw user input string

        Returns:
            dict with:
                has_translation_tone: bool
                pattern: str — matched pattern text
                suggestion: str — corrected version
                category: str — pattern category (grammar/word_order/collocation/...)
                confidence: float — 0.0~1.0
                all_matches: list of all detected patterns (may be multiple)
                correction_summary: str — human-readable summary of all issues
        """
        if not text or not text.strip():
            return {
                "has_translation_tone": False,
                "pattern": None,
                "suggestion": None,
                "category": None,
                "confidence": 0.0,
                "all_matches": [],
                "correction_summary": "",
            }

        text_lower = text.lower()
        matches = []
        corrected_text = text

        for pattern_regex, match_text, suggestion, category, confidence in self.patterns:
            if pattern_regex.search(text_lower):
                matches.append({
                    "pattern": match_text,
                    "suggestion": suggestion,
                    "category": category,
                    "confidence": confidence,
                })
                # Apply correction to the text
                if match_text in corrected_text:
                    corrected_text = corrected_text.replace(match_text, suggestion, 1)

        if matches:
            # Sort by confidence (most certain first)
            matches.sort(key=lambda m: m["confidence"], reverse=True)

            # Build correction summary
            categories = set(m["category"] for m in matches)
            category_names = {
                "grammar": "语法习惯",
                "word_order": "语序",
                "collocation": "固定搭配",
                "literal": "直译",
                "articles": "冠词缺失",
                "tense": "时态",
            }
            cat_labels = [category_names.get(c, c) for c in categories]
            summary = f"发现 {len(matches)} 处{'、'.join(cat_labels)}问题"

            return {
                "has_translation_tone": True,
                "pattern": matches[0]["pattern"],
                "suggestion": matches[0]["suggestion"],
                "category": matches[0]["category"],
                "confidence": matches[0]["confidence"],
                "all_matches": matches,
                "correction_summary": summary,
                "corrected_text": corrected_text,
            }

        return {
            "has_translation_tone": False,
            "pattern": None,
            "suggestion": None,
            "category": None,
            "confidence": 0.0,
            "all_matches": [],
            "correction_summary": "",
            "corrected_text": text,
        }

    def get_all_patterns(self) -> List[dict]:
        """Return all registered patterns for display/debugging."""
        return [
            {
                "pattern": match_text,
                "suggestion": suggestion,
                "category": category,
            }
            for _, match_text, suggestion, category, _ in self.patterns
        ]

    # ---- internal ----

    def _build_patterns(self) -> List[Tuple[re.Pattern, str, str, str, float]]:
        """Build all detection patterns.

        Each pattern is (regex, match_text, suggestion, category, confidence).
        """
        patterns = []

        # === Grammar patterns ===
        grammar_rules = [
            (r"\bi very like\b", "i very like", "I really like", 0.95),
            (r"\bi very much like\b", "i very much like", "I really like", 0.95),
            (r"\bi very want\b", "i very want", "I really want", 0.95),
            (r"\bi very miss\b", "i very miss", "I really miss", 0.95),
            (r"\bi very need\b", "i very need", "I really need", 0.95),
            (r"\bi am agree\b", "i am agree", "I agree", 0.90),
            (r"\bi am not agree\b", "i am not agree", "I disagree", 0.90),
            (r"\bhe very like\b", "he very like", "he really likes", 0.90),
            (r"\bshe very want\b", "she very want", "she really wants", 0.90),
            (r"\bmore better\b", "more better", "better", 0.85),
            (r"\bmore easy\b", "more easy", "easier", 0.85),
            (r"\bmore fast\b", "more fast", "faster", 0.85),
            (r"\bi want eat\b", "i want eat", "I want to eat", 0.95),
            (r"\bi want go\b", "i want go", "I want to go", 0.95),
            (r"\bi want buy\b", "i want buy", "I want to buy", 0.95),
        ]
        for regex_str, match, sugg, conf in grammar_rules:
            patterns.append((re.compile(regex_str), match, sugg, "grammar", conf))

        # === Word order patterns ===
        word_order_rules = [
            (r"\bi (yesterday|today|tomorrow|now|then) (go|went|come|came|do|did|say|said)\b",
             "word_order_time", "verb-before-time", "word_order", 0.90),
            (r"\bi (go|went) (to|) (yesterday|today|tomorrow|last week)\b",
             "go yesterday", "went yesterday", "word_order", 0.90),
            (r"\bi (come|came) (yesterday|today|tomorrow)\b",
             "come yesterday", "came yesterday", "word_order", 0.85),
        ]
        for regex_str, match, sugg, cat, conf in word_order_rules:
            patterns.append((re.compile(regex_str), match, sugg, cat, conf))

        # === Collocation patterns ===
        collocation_rules = [
            (r"\bopen the (light|lights|tv|television|computer)\b",
             "open the light", "turn on the light", "collocation", 0.95),
            (r"\bclose the (light|lights|tv|television|computer)\b",
             "close the light", "turn off the light", "collocation", 0.95),
            (r"\bopen (air conditioner|ac|aircon)\b",
             "open air conditioner", "turn on the AC", "collocation", 0.90),
            (r"\bclose (air conditioner|ac|aircon)\b",
             "close air conditioner", "turn off the AC", "collocation", 0.90),
            (r"\bmake (a|the|my) homework\b",
             "make homework", "do homework", "collocation", 0.90),
            (r"\bmake (a|an) (mistake|error)\b",
             None, None, None, 0.0),  # "make a mistake" is correct — no false positive
            (r"\blearn knowledge\b",
             "learn knowledge", "gain knowledge / learn", "collocation", 0.90),
            (r"\bplay (the|) (phone|computer|internet)\b",
             "play phone", "use the phone", "collocation", 0.85),
            (r"\bride (a|the|my) car\b",
             "ride car", "drive a car / take a car", "collocation", 0.85),
        ]
        for regex_str, match, sugg, cat, conf in collocation_rules:
            if match is not None:  # skip disabled patterns
                patterns.append((re.compile(regex_str), match, sugg, cat, conf))

        # === Literal translation patterns ===
        literal_rules = [
            (r"\beat (medicine|pill|drug|tablet)\b",
             "eat medicine", "take medicine", "literal", 0.95),
            (r"\bsee (a|the) (book|movie|tv|film)\b",
             "see book", "read a book", "literal", 0.85),
            (r"\bwatch (a|the) (book|newspaper)\b",
             "watch book", "read a book", "literal", 0.85),
            (r"\blisten (a|the) (class|lesson|speech|teacher)\b",
             "listen the class", "listen to the teacher / attend the class", "literal", 0.85),
            (r"\bfeel (myself|yourself) (happy|sad|tired|good|bad)\b",
             "feel myself happy", "feel happy", "literal", 0.80),
            (r"\b(give|gave) (me|you|him|her) to know\b",
             "give me to know", "let me know", "literal", 0.95),
        ]
        for regex_str, match, sugg, cat, conf in literal_rules:
            patterns.append((re.compile(regex_str), match, sugg, cat, conf))

        # === Missing articles ===
        articles_rules = [
            (r"\bi am (student|teacher|doctor|engineer|worker|manager)\b",
             "i am student", "I am a student", "articles", 0.85),
            (r"\bhe is (student|teacher|doctor|engineer|worker|manager)\b",
             "he is student", "he is a student", "articles", 0.85),
            (r"\bshe is (student|teacher|doctor|engineer|worker|manager)\b",
             "she is student", "she is a student", "articles", 0.85),
        ]
        for regex_str, match, sugg, cat, conf in articles_rules:
            patterns.append((re.compile(regex_str), match, sugg, cat, conf))

        # === Verb tense patterns ===
        tense_rules = [
            (r"\b(i|he|she|we|they) (go|come|eat|see|do|make|take|give) (yesterday|last|later|ago|before)\b",
             "go yesterday", "went yesterday", "tense", 0.90),
            (r"\b(i|he|she|we|they) (have|has) (go|went|come|came) (yesterday|last)\b",
             "have go yesterday", "went yesterday", "tense", 0.90),
            (r"\bi (am|is|are) (go|come|eat|see) (to|ing|)\b",
             "i am go", "I am going", "tense", 0.85),
        ]
        for regex_str, match, sugg, cat, conf in tense_rules:
            patterns.append((re.compile(regex_str), match, sugg, cat, conf))

        return patterns
