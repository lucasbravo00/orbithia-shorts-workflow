// Text helpers shared by captions, hooks and end cards.

// Lowercase, strip accents and punctuation: "¿Información?" -> "informacion".
export const normalizeWord = (word: string): string =>
  word
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9ñ]/g, "");

// Splits a phrase into normalized words, dropping empty tokens.
export const normalizeWords = (phrase: string): string[] =>
  phrase.split(/\s+/).map(normalizeWord).filter((word) => word.length > 0);

// Returns, for each word in `words`, whether it belongs to one of the keyword
// phrases. Phrases match as consecutive words ("sin sonido").
export const markKeywords = (words: string[], keywords: string[]): boolean[] => {
  const normalized = words.map(normalizeWord);
  const marks = normalized.map(() => false);
  for (const keyword of keywords) {
    const phrase = normalizeWords(keyword);
    if (phrase.length === 0) {
      continue;
    }
    for (let start = 0; start + phrase.length <= normalized.length; start++) {
      const matches = phrase.every((word, offset) => normalized[start + offset] === word);
      if (matches) {
        for (let offset = 0; offset < phrase.length; offset++) {
          marks[start + offset] = true;
        }
      }
    }
  }
  return marks;
};

// Uppercase that keeps Spanish accents and ¿¡ marks.
export const toDisplayCase = (text: string): string => text.toLocaleUpperCase("es");
