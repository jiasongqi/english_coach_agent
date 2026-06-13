from typing import Dict

class TranslationDetector:
    """Translation tone detector - detects Chinese-to-English translation patterns"""

    def __init__(self):
        self.patterns = {
            "i very like": "i really like",
            "i go to yesterday": "i went yesterday",
            "i want eat": "i would like to eat",
        }

    def detect(self, text: str) -> Dict:
        text_lower = text.lower()
        for pattern, correction in self.patterns.items():
            if pattern in text_lower:
                return {
                    "has_translation_tone": True,
                    "pattern": pattern,
                    "suggestion": correction
                }
        return {"has_translation_tone": False, "pattern": None, "suggestion": None}
