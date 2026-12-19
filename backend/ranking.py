import re
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from rank_bm25 import BM25Okapi

from .models import Reference


class Search(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(min_length=1, max_length=2000)
    mode: Literal["semantic", "bm25", "hybrid"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=100, strict=True)
    candidate_limit: int = Field(default=50, ge=1, le=500)
    rrf_k: int = Field(default=60, ge=1, le=1000)
    diversity: int = Field(default=2, ge=1, le=100)

    @model_validator(mode="after")
    def check_limit(self):
        if self.candidate_limit < self.top_k:
            raise ValueError("candidate_limit must cover top_k")
        return self


class Hit(BaseModel):
    case_id: str
    document_id: str
    chunk_id: str
    filename: str
    original_excerpt: str
    references: list[Reference]
    rank: int
    semantic_similarity: float | None
    bm25_score: float | None
    hybrid_score: float | None


def tokens(text):
    result = []
    for word in re.findall(r"\w+(?:[-:/.,]\w+)*", text.casefold()):
        result.append(word)
        if re.search(r"[-:/.,_]", word):
            result.extend(re.findall(r"[^\W_]+", word))
    return result


class Lexical:
    def __init__(self, texts):
        self.ids = list(texts)
        self.words = [tokens(text) or [""] for text in texts.values()]
        self.index = BM25Okapi(self.words)

    def rank(self, query, limit):
        terms = tokens(query)
        ids = {t for t in terms if re.search(r"\d", t)}
        scores = self.index.get_scores(terms)
        # Exact numeric and alphanumeric tokens take precedence over partial matches.
        rows = [(len(ids.intersection(words)), float(score), uid)
                for uid, score, words in zip(self.ids, scores, self.words)
                if score > 0 or ids.intersection(words)]
        rows.sort(key=lambda row: (-row[0], -row[1], row[2]))
        return {uid: score for _, score, uid in rows[:limit]}


def fuse(rankings, k):
    scores = Counter()
    for ranking in rankings:
        for rank, key in enumerate(dict.fromkeys(ranking), 1):
            scores[key] += 1 / (k + rank)
    return dict(scores.most_common())


def diverse(order, chunks, cap):
    counts = Counter()
    preferred, deferred = [], []
    for key in dict.fromkeys(order):
        doc = chunks[key].document_id
        (preferred if counts[doc] < cap else deferred).append(key)
        counts[doc] += 1
    return preferred + deferred
