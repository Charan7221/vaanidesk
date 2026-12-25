"""Text utilities for streaming speech: sentence chunking and script-based language detection."""
from __future__ import annotations

import re
import unicodedata

_SENTENCE_END = re.compile(r"([.!?।॥]+[\"')\]]*)(\s+|$)")
_MARKDOWN = re.compile(r"[*_#`>~]+")


_ABBREVIATIONS = ("dr.", "mr.", "mrs.", "ms.", "st.", "no.", "approx.", "e.g.", "i.e.")


class SentenceChunker:
    """Accumulates streamed LLM tokens and yields speakable chunks as early as possible.

    Emits on sentence punctuation followed by whitespace (so "5.30" or "Dr. Rao" are not
    split); very long clauses are split at commas so the first audio starts quickly.
    """

    def __init__(self, soft_limit: int = 110, min_chars: int = 2):
        self.buf = ""
        self.soft_limit = soft_limit
        self.min_chars = min_chars

    def _boundary(self) -> int | None:
        for m in _SENTENCE_END.finditer(self.buf):
            if not m.group(2):  # punctuation at the very end: wait for more tokens
                return None
            words = self.buf[: m.end(1)].split()
            if words and words[-1].lower() in _ABBREVIATIONS:
                continue
            return m.end()
        return None

    def push(self, delta: str) -> list[str]:
        self.buf += _MARKDOWN.sub("", delta)
        out: list[str] = []
        while True:
            end = self._boundary()
            if end is not None:
                piece, self.buf = self.buf[:end].strip(), self.buf[end:]
                if len(piece) >= self.min_chars:
                    out.append(piece)
                continue
            if len(self.buf) > self.soft_limit:
                cut = self.buf.rfind(", ", 0, self.soft_limit)
                if cut > 20:
                    piece, self.buf = self.buf[: cut + 1].strip(), self.buf[cut + 1:]
                    out.append(piece)
                    continue
            break
        return out

    def flush(self) -> str | None:
        piece, self.buf = self.buf.strip(), ""
        return piece if len(piece) >= self.min_chars else None


def detect_script_language(text: str, default: str = "en-IN") -> str:
    """Pick a TTS language from the script of the text (Telugu, Devanagari or Latin)."""
    te = sum(1 for c in text if "ఀ" <= c <= "౿")
    hi = sum(1 for c in text if "ऀ" <= c <= "ॿ")
    latin = sum(1 for c in text if c.isascii() and c.isalpha())
    if te and te >= hi:
        return "te-IN"
    if hi:
        return "hi-IN"
    if latin:
        return "en-IN"
    return default


# Hindi and Telugu typed in English letters ("mujhe kal appointment chahiye", "naaku repu appointment kavali").
# Strong cues are words that don't occur in English; weak ones are short particles that only count alongside one.
_ROMAN_CUES = {
    "hi-IN": (
        {"mujhe", "mujhko", "mera", "meri", "mere", "humein", "hamein", "aap", "aapka", "aapki", "aapke", "kya", "kyun",
         "kaise", "kaisa", "kab", "kahan", "kidhar", "kitna", "kitne", "kitni", "chahiye", "chaiye", "chahie", "hai", "hain",
         "nahi", "nahin", "haan", "theek", "thik", "karna", "karni", "karo", "kardo", "kar", "kariye", "kijiye", "dijiye",
         "batao", "bataiye", "bataye", "aaj", "kal", "parso", "subah", "shaam", "raat", "baje", "bukhar", "bukhaar",
         "dard", "khansi", "beti", "bachcha", "bacche", "liye", "mein", "abhi", "wala", "wali", "accha", "acha",
         "thoda", "dikhana", "dikhane", "milna", "milega", "milegi", "sakte", "sakta", "sakti", "dhanyavaad", "shukriya"},
        {"ji", "ho", "se", "ko", "ka", "ki", "ke", "na", "toh"},
    ),
    "te-IN": (
        {"naaku", "naku", "nenu", "meeru", "miru", "mee", "meeku", "maku", "kavali", "kaavali", "kavalandi", "undi", "unda",
         "unnaru", "unnara", "unnai", "ledu", "levu", "repu", "ellundi", "ivala", "ivvala", "eeroju", "ninna", "ela", "enti",
         "emiti", "enduku", "eppudu", "ekkada", "entha", "cheyandi", "cheyyandi", "cheppandi", "ivvandi", "chudandi",
         "sare", "avunu", "kaadu", "vaddu", "dhanyavadalu", "bagunnara", "jwaram", "noppi", "daggu", "sayantram",
         "saayantram", "poddunna", "udayam", "ratri", "garu", "garini", "abbayi", "ammayi", "andi", "chesthara",
         "chestara", "cheyagalara", "cheyali", "cheyyali", "kosam", "tho", "ayindi", "kada", "matrame", "baaledu"},
        {"ki", "lo", "ga", "ni", "ra"},
    ),
}


def detect_romanized(text: str) -> str | None:
    """'hi-IN' / 'te-IN' when Latin-script text is clearly Hindi or Telugu written in English letters."""
    if any(ord(c) > 0x7F and c.isalpha() for c in text):  # native script (or other letters): not romanized
        return None
    words = set(re.findall(r"[a-z]+", text.lower()))
    scores = {}
    for lang, (strong, weak) in _ROMAN_CUES.items():
        s, w = len(words & strong), len(words & weak)
        if s >= 2 or (s >= 1 and w >= 1) or (s >= 1 and len(words) <= 2):
            scores[lang] = s * 2 + w
    if not scores:
        return None
    best = max(scores, key=scores.get)
    others = [v for k, v in scores.items() if k != best]
    return best if not others or scores[best] > max(others) else None


_UNFINISHED_ENDINGS = {
    # English
    "for", "to", "and", "or", "but", "on", "at", "the", "a", "an", "with", "in", "of", "my", "is", "want",
    "book", "need", "like", "uh", "um", "so", "because",
    # common Hindi / Telugu connectors
    "और", "के", "की", "को", "लिए", "में", "మరియు", "కోసం", "కి",
}


def looks_unfinished(text: str) -> bool:
    """True when an utterance probably stops mid-sentence (e.g. "I want to book an appointment for")."""
    words = re.sub(r"[.,!?।…]+$", "", text.strip()).split()
    if words and words[-1].lower() in _UNFINISHED_ENDINGS:
        return True
    # A bare greeting ("Namaskaram." / "Hello sir") is almost always followed by the request after a breath.
    # Answering it at once makes the agent talk over the caller (audio evals: 1 in 3 lines were split this way).
    bare = [w.strip(".,!?।…").lower() for w in words]
    if 0 < len(bare) <= 3 and all(w in _GREETINGS for w in bare):
        return True
    # A phone number being read out ("nine. one. two." / "98480 22"): wait for the rest before replying.
    digits = len(re.findall(r"\d", text)) + sum(w.strip(".,").lower() in _DIGIT_WORDS for w in text.split())
    return 0 < digits < 10 and all(re.fullmatch(r"[\d.,+-]+", w) or w.strip(".,").lower() in _DIGIT_WORDS
                                   for w in text.split())


# Not "ji"/"जी" or "good": on their own those are answers ("yes", "good"), which must get a fast reply.
_GREETINGS = {"hello", "hi", "hey", "namaste", "namaskar", "namaskaram", "namasthe", "sir", "madam", "mam", "ma'am", "andi",
              "హలో", "నమస్కారం", "నమస్కారమండి", "నమస్తే", "అండి", "అండీ", "సార్", "मैडम", "नमस्ते", "नमस्कार",
              "हैलो", "हेलो", "सर",
              "ನಮಸ್ಕಾರ"}  # the last one: Telugu "namaskaram" that speech-to-text wrote in Kannada script

_DIGIT_WORDS = {"zero", "oh", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "double", "triple",
                "शून्य", "एक", "दो", "तीन", "चार", "पांच", "पाँच", "छह", "सात", "आठ", "नौ",
                "సున్నా", "ఒకటి", "రెండు", "మూడు", "నాలుగు", "ఐదు", "ఆరు", "ఏడు", "ఎనిమిది", "తొమ్మిది"}


# Indian scripts have parallel Unicode blocks, 0x80 apart (Devanagari 0900, Bengali 0980, Gurmukhi 0A00,
# Gujarati 0A80, Oriya 0B00, Tamil 0B80, Telugu 0C00, Kannada 0C80, Malayalam 0D00): the same letter or sign
# sits at the same offset in each.
_INDIC_START, _INDIC_END, _BLOCK = 0x0900, 0x0D80, 0x80


def tidy_name(name: str) -> str:
    """Clean a spoken name before it is stored: one space between words, and one Indian script.

    The LLM sometimes mixes scripts inside a name (Telugu "కిరణ" + a Hindi virama "्" = "కిరణ्"). Characters
    from another Indian script are moved to the name's main script at the same offset.
    """
    name = " ".join(name.split())
    blocks = [(ord(c) - _INDIC_START) // _BLOCK for c in name if _INDIC_START <= ord(c) < _INDIC_END and c.isalpha()]
    if not blocks:
        return name
    main = max(set(blocks), key=blocks.count)
    out = []
    for c in name:
        cp = ord(c)
        if _INDIC_START <= cp < _INDIC_END and (cp - _INDIC_START) // _BLOCK != main:
            moved = chr(_INDIC_START + main * _BLOCK + (cp - _INDIC_START) % _BLOCK)
            out.append(moved if unicodedata.name(moved, "") else c)
        else:
            out.append(c)
    return "".join(out)
