"""NLP nâng cao — tokenize, n-gram, stopword, keyword (TF), readability, Levenshtein,
Jaccard, cosine bag-of-words, entity regex, spell-suggest. Thuần stdlib, offline.
"""

from __future__ import annotations

import collections
import difflib
import math
import re
from .registry import Tool

STOP_EN = {"the", "a", "an", "and", "or", "but", "is", "are", "of", "to", "in",
           "for", "on", "with", "as", "by", "at", "this", "that", "it", "be"}
STOP_VI = {"và", "là", "của", "có", "cho", "các", "một", "những", "được", "khi",
           "này", "đó", "với", "ở", "thì", "mà", "để", "trong", "ra", "đã"}
STOP = STOP_EN | STOP_VI


def _words(text):
    return re.findall(r"\w+", (text or "").lower(), re.UNICODE)


def register_nlp(registry) -> None:
    add = registry.add
    S = {"type": "string"}
    I = {"type": "integer"}

    def T(name, desc, props, fn, required=None):
        add(Tool(name, desc, {"type": "object", "properties": props,
                              "required": required if required is not None else list(props)}, fn))

    T("tokenize_sentences", "Tách văn bản thành câu.", {"text": S},
      lambda text: {"sentences": [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]})
    T("tokenize_words", "Tách thành từ.", {"text": S}, lambda text: {"words": _words(text)})

    def ngrams(text, n=2):
        w = _words(text)
        grams = [" ".join(w[i:i + n]) for i in range(len(w) - n + 1)]
        return {"ngrams": grams}
    T("ngrams", "Sinh n-gram từ văn bản.", {"text": S, "n": I}, ngrams, required=["text"])

    def remove_stopwords(text):
        return {"result": " ".join(w for w in _words(text) if w not in STOP)}
    T("remove_stopwords", "Bỏ stopword (Anh + Việt).", {"text": S}, remove_stopwords)

    def keywords(text, top=8):
        w = [x for x in _words(text) if x not in STOP and len(x) > 2]
        return {"keywords": [k for k, _ in collections.Counter(w).most_common(top)]}
    T("keywords", "Trích từ khóa theo tần suất (bỏ stopword).", {"text": S, "top": I},
      keywords, required=["text"])

    def lexical_diversity(text):
        w = _words(text)
        return {"diversity": round(len(set(w)) / len(w), 3) if w else 0.0,
                "unique": len(set(w)), "total": len(w)}
    T("lexical_diversity", "Độ đa dạng từ vựng (unique/total).", {"text": S}, lexical_diversity)

    def _syllables_en(word):
        word = word.lower()
        groups = re.findall(r"[aeiouy]+", word)
        n = len(groups)
        if word.endswith("e"):
            n = max(1, n - 1)
        return max(1, n)

    def readability(text):
        sents = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
        words = _words(text)
        if not sents or not words:
            return {"error": "văn bản rỗng"}
        syl = sum(_syllables_en(w) for w in words)
        wps = len(words) / len(sents)
        spw = syl / len(words)
        flesch = 206.835 - 1.015 * wps - 84.6 * spw
        return {"flesch": round(flesch, 1), "words_per_sentence": round(wps, 1),
                "syllables_per_word": round(spw, 2),
                "level": "dễ" if flesch >= 60 else "trung bình" if flesch >= 30 else "khó"}
    T("readability", "Điểm dễ đọc Flesch (xấp xỉ).", {"text": S}, readability)

    def levenshtein(a, b):
        m, n = len(a), len(b)
        dp = list(range(n + 1))
        for i in range(1, m + 1):
            prev, dp[0] = dp[0], i
            for j in range(1, n + 1):
                cur = dp[j]
                dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + (a[i - 1] != b[j - 1]))
                prev = cur
        return {"distance": dp[n]}
    T("levenshtein", "Khoảng cách chỉnh sửa giữa hai chuỗi.", {"a": S, "b": S}, levenshtein)

    def jaccard(a, b):
        sa, sb = set(_words(a)), set(_words(b))
        if not (sa | sb):
            return {"similarity": 0.0}
        return {"similarity": round(len(sa & sb) / len(sa | sb), 3)}
    T("jaccard_similarity", "Độ tương đồng Jaccard giữa hai văn bản.", {"a": S, "b": S}, jaccard)

    def cosine_text(a, b):
        ca, cb = collections.Counter(_words(a)), collections.Counter(_words(b))
        common = set(ca) & set(cb)
        dot = sum(ca[w] * cb[w] for w in common)
        na = math.sqrt(sum(v * v for v in ca.values()))
        nb = math.sqrt(sum(v * v for v in cb.values()))
        return {"cosine": round(dot / (na * nb), 3) if na and nb else 0.0}
    T("cosine_similarity_text", "Cosine bag-of-words giữa hai văn bản.", {"a": S, "b": S}, cosine_text)

    def extract_entities(text):
        return {"numbers": re.findall(r"\b\d[\d,.]*\b", text),
                "dates": re.findall(r"\b\d{1,4}[-/]\d{1,2}[-/]\d{1,4}\b", text),
                "capitalized": re.findall(r"\b[A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+)*", text),
                "hashtags": re.findall(r"#\w+", text)}
    T("extract_entities", "Trích số, ngày, danh từ riêng, hashtag.", {"text": S}, extract_entities)

    def spell_suggest(word, vocabulary):
        cands = difflib.get_close_matches(word.lower(),
                                          [v.lower() for v in vocabulary], n=3, cutoff=0.6)
        return {"suggestions": cands}
    T("spell_suggest", "Gợi ý sửa chính tả dựa trên từ điển cho trước.",
      {"word": S, "vocabulary": {"type": "array"}}, spell_suggest)

    def acronym(text):
        words = [w for w in re.findall(r"[A-Za-zÀ-ỹ]+", text) if w]
        return {"acronym": "".join(w[0].upper() for w in words)}
    T("acronym", "Tạo từ viết tắt từ chữ cái đầu các từ.", {"text": S}, acronym)
