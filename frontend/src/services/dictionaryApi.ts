import { apiGet } from './apiClient';

export interface ExampleSentence {
  en: string;
  zh: string;
}

export interface WordDefinition {
  word: string;
  phonetic: string;
  partOfSpeech: string;
  definition: string;
  /** Chinese gloss, e.g. "n. 羊角面包，新月形面包" */
  translation: string;
  /** @deprecated prefer `examples` — kept for older payloads */
  example: string;
  examples: ExampleSentence[];
  synonyms: string[];
}

export async function lookupWord(word: string): Promise<WordDefinition | null> {
  const cleaned = word.replace(/[^a-zA-Z'-]/g, '');
  if (!cleaned) return null;
  try {
    const data = await apiGet<WordDefinition>(`/api/dictionary/${encodeURIComponent(cleaned)}`);
    // Normalize older backends that only return a single `example` string.
    if (!data.examples?.length && data.example) {
      data.examples = [{ en: data.example, zh: '' }];
    }
    if (!data.examples) data.examples = [];
    if (!data.translation) data.translation = '';
    return data;
  } catch {
    return null;
  }
}
