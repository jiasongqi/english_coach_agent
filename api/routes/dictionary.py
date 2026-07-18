"""Dictionary API — word lookup for frontend tap-to-define."""

import os
import sys

from fastapi import APIRouter, HTTPException

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from tools.dictionary import lookup_word

router = APIRouter(prefix="/api/dictionary", tags=["dictionary"])


@router.get("/{word}")
def get_word_definition(word: str):
    """Look up an English word with Chinese gloss and example sentences."""
    cleaned = "".join(c for c in word.strip() if c.isalnum() or c in "-'")
    if not cleaned or len(cleaned) > 64:
        raise HTTPException(status_code=400, detail="Invalid word")

    result = lookup_word(cleaned)
    if not result:
        raise HTTPException(status_code=404, detail="Word not found")

    return {
        "word": result.word,
        "phonetic": result.phonetic,
        "partOfSpeech": result.part_of_speech,
        "definition": result.definition,
        "translation": result.translation,
        "example": result.example,
        "examples": [{"en": e.en, "zh": e.zh} for e in result.examples],
        "synonyms": result.synonyms,
    }
