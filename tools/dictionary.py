"""Dictionary Tool — English lookup + Chinese gloss + example sentences.

Sources (no API key required):
- Free Dictionary API — phonetic, POS, English definition, example sentences
- Youdao suggest API — Chinese gloss + related everyday phrases
- MyMemory — translate English example sentences into Chinese (best-effort)
"""

from __future__ import annotations

import json
import logging
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Optional

logger = logging.getLogger(__name__)

FREE_DICT_URL = "https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
YOUDAO_SUGGEST_URL = "https://dict.youdao.com/suggest?q={word}&num=6&doctype=json"
MYMEMORY_URL = "https://api.mymemory.translated.net/get?q={text}&langpair=en|zh-CN"

_UA = {"User-Agent": "EnglishCoachAgent/1.0"}
_MAX_EXAMPLES = 3


@dataclass
class ExampleSentence:
    """One bilingual example / scenario sentence."""
    en: str
    zh: str = ""


@dataclass
class WordDefinition:
    """A word definition with phonetics, Chinese gloss, and examples."""
    word: str
    phonetic: str          # e.g. "/pɪˈtsə/"
    part_of_speech: str    # e.g. "noun"
    definition: str        # English definition
    translation: str       # Chinese gloss, e.g. "n. 羊角面包"
    example: str           # first English example (back-compat)
    synonyms: list[str]
    examples: list[ExampleSentence] = field(default_factory=list)


def _http_get_json(url: str, timeout: float = 5.0):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch_free_dict(word: str) -> Optional[dict]:
    try:
        data = _http_get_json(FREE_DICT_URL.format(word=urllib.parse.quote(word.lower())))
        if data and isinstance(data, list):
            return data[0]
    except Exception as e:
        logger.debug("Free Dictionary failed for '%s': %s", word, e)
    return None


def _fetch_youdao(word: str) -> tuple[str, list[ExampleSentence]]:
    """Return (chinese_gloss, related_phrase_examples)."""
    translation = ""
    phrases: list[ExampleSentence] = []
    try:
        data = _http_get_json(
            YOUDAO_SUGGEST_URL.format(word=urllib.parse.quote(word.lower()))
        )
        entries = (data.get("data") or {}).get("entries") or []
        for entry in entries:
            text = (entry.get("entry") or "").strip()
            explain = (entry.get("explain") or "").strip()
            if not text or not explain:
                continue
            if text.lower() == word.lower() and not translation:
                translation = explain
            elif " " in text or "-" in text:
                # Multi-word phrases ≈ everyday scenarios
                phrases.append(ExampleSentence(en=text, zh=explain))
            if translation and len(phrases) >= _MAX_EXAMPLES:
                break
    except Exception as e:
        logger.debug("Youdao suggest failed for '%s': %s", word, e)
    return translation, phrases


def _translate_zh(text: str) -> str:
    if not text or not text.strip():
        return ""
    try:
        data = _http_get_json(
            MYMEMORY_URL.format(text=urllib.parse.quote(text[:200])),
            timeout=4.0,
        )
        zh = (data.get("responseData") or {}).get("translatedText") or ""
        # MyMemory sometimes echoes the English source on failure
        if zh and zh.strip().lower() != text.strip().lower():
            return zh.strip()
    except Exception as e:
        logger.debug("MyMemory translate failed: %s", e)
    return ""


def _collect_en_examples(entry: dict) -> list[str]:
    examples: list[str] = []
    seen: set[str] = set()
    for meaning in entry.get("meanings") or []:
        for d in meaning.get("definitions") or []:
            ex = (d.get("example") or "").strip()
            if not ex:
                continue
            key = ex.lower()
            if key in seen:
                continue
            seen.add(key)
            examples.append(ex)
            if len(examples) >= _MAX_EXAMPLES:
                return examples
    return examples


def _build_from_free_dict(entry: dict, word: str) -> tuple[str, str, str, str, list[str], list[str]]:
    phonetic = entry.get("phonetic", "") or ""
    if not phonetic:
        for p in entry.get("phonetics") or []:
            if p.get("text"):
                phonetic = p["text"]
                break

    meanings = entry.get("meanings") or []
    part_of_speech = ""
    definition = ""
    synonyms: list[str] = []
    if meanings:
        first = meanings[0]
        part_of_speech = first.get("partOfSpeech", "") or ""
        defs = first.get("definitions") or []
        if defs:
            definition = defs[0].get("definition", "") or ""
        synonyms = (first.get("synonyms") or [])[:3]

    en_examples = _collect_en_examples(entry)
    return (
        entry.get("word", word),
        phonetic,
        part_of_speech,
        definition,
        synonyms,
        en_examples,
    )


@lru_cache(maxsize=256)
def lookup_word(word: str) -> Optional[WordDefinition]:
    """Look up a word with Chinese gloss and bilingual examples.

    Results are cached in-process (common taps are cheap on repeat).
    """
    cleaned = re.sub(r"[^a-zA-Z'-]", "", (word or "").strip())
    if not cleaned:
        return None

    free_entry = None
    translation = ""
    phrase_examples: list[ExampleSentence] = []

    # Parallel: Free Dictionary + Youdao
    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_free = pool.submit(_fetch_free_dict, cleaned)
        fut_yd = pool.submit(_fetch_youdao, cleaned)
        free_entry = fut_free.result()
        translation, phrase_examples = fut_yd.result()

    if not free_entry and not translation:
        return None

    if free_entry:
        w, phonetic, pos, definition, synonyms, en_examples = _build_from_free_dict(
            free_entry, cleaned
        )
    else:
        w, phonetic, pos, definition, synonyms, en_examples = (
            cleaned, "", "", "", [], []
        )

    # Prefer Free Dict sentence examples; fill with Youdao phrases
    examples: list[ExampleSentence] = [ExampleSentence(en=ex) for ex in en_examples]
    for phrase in phrase_examples:
        if len(examples) >= _MAX_EXAMPLES:
            break
        if all(phrase.en.lower() != e.en.lower() for e in examples):
            examples.append(phrase)

    # Translate English-only examples to Chinese (best-effort, parallel)
    need_zh = [e for e in examples if e.en and not e.zh]
    if need_zh:
        with ThreadPoolExecutor(max_workers=min(3, len(need_zh))) as pool:
            futs = {pool.submit(_translate_zh, e.en): e for e in need_zh}
            for fut in as_completed(futs):
                futs[fut].zh = fut.result() or ""

    first_example = examples[0].en if examples else ""

    return WordDefinition(
        word=w,
        phonetic=phonetic,
        part_of_speech=pos,
        definition=definition,
        translation=translation,
        example=first_example,
        synonyms=synonyms,
        examples=examples[:_MAX_EXAMPLES],
    )


def format_for_coach(word: str) -> str:
    """Look up a word and format the result for coach prompt injection."""
    result = lookup_word(word)
    if not result:
        return ""

    parts = [f"📖 {result.word} {result.phonetic} ({result.part_of_speech})"]
    if result.translation:
        parts.append(f"   中文: {result.translation}")
    if result.definition:
        parts.append(f"   定义: {result.definition}")
    for ex in result.examples[:2]:
        line = f"   例句: {ex.en}"
        if ex.zh:
            line += f" / {ex.zh}"
        parts.append(line)
    if result.synonyms:
        parts.append(f"   同义词: {', '.join(result.synonyms)}")
    return "\n".join(parts)


def batch_lookup(words: list[str]) -> str:
    """Look up multiple words and return formatted results."""
    results = []
    for w in words[:5]:  # limit to 5 words to avoid slow lookups
        formatted = format_for_coach(w)
        if formatted:
            results.append(formatted)
    return "\n".join(results) if results else ""
