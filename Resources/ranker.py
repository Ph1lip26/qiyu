"""离线中文全文与语义混合排序。

纯函数模块：不读写文件、不访问网络、不修改入参。
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

__all__ = ["rank"]

_MAX_TEXT_LENGTH = 240
_MAX_HITS_PER_DOC = 3

_LITERAL_BASE = 2.0
_LITERAL_TF_FACTOR = 0.06
_EXPANSION_COVERAGE_FACTOR = 0.25
_EXPANSION_TF_FACTOR = 0.02
_MAX_TF_COUNT = 4

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+|[\u3400-\u4dbf\u4e00-\u9fff]+")
_ENGLISH_WORD_RE = re.compile(r"[A-Za-z0-9]+")

Term = tuple[str, str]
Span = tuple[int, int]


def _extract_terms(text: str) -> list[Term]:
    """提取中文二元词（单字查询保留单字）与小写英文/数字词，按首次出现去重。"""
    terms: list[Term] = []
    seen: set[Term] = set()

    for match in _TOKEN_RE.finditer(text):
        chunk = match.group(0)
        if chunk[0].isascii():
            candidates = [("en", chunk.lower())]
        elif len(chunk) == 1:
            candidates = [("han", chunk)]
        else:
            candidates = [("han", chunk[i : i + 2]) for i in range(len(chunk) - 1)]

        for term in candidates:
            if term not in seen:
                seen.add(term)
                terms.append(term)

    return terms


def _term_weight(term: Term) -> float:
    kind, token = term
    if kind == "han" and len(token) == 1:
        return 0.5
    return 1.0


def _prepare_expansions(
    expansions: Iterable[str] | str | None,
    literal_terms: list[Term],
) -> list[Term]:
    if expansions is None:
        phrases: Iterable[str] = ()
    elif isinstance(expansions, str):
        phrases = (expansions,)
    else:
        phrases = expansions

    seen = set(literal_terms)
    terms: list[Term] = []
    for phrase in phrases:
        if not isinstance(phrase, str):
            raise TypeError("expansions must contain only strings")
        for term in _extract_terms(phrase):
            if term not in seen:
                seen.add(term)
                terms.append(term)
    return terms


def _english_index(line: str) -> dict[str, list[Span]]:
    index: dict[str, list[Span]] = {}
    for match in _ENGLISH_WORD_RE.finditer(line):
        word = match.group(0).lower()
        index.setdefault(word, []).append((match.start(), match.end()))
    return index


def _find_spans(line: str, english: dict[str, list[Span]], term: Term) -> list[Span]:
    kind, token = term
    if kind == "en":
        return english.get(token, [])

    spans: list[Span] = []
    start = 0
    while True:
        position = line.find(token, start)
        if position < 0:
            break
        spans.append((position, position + len(token)))
        start = position + 1
    return spans


def _score_line(
    line: str,
    literal_weights: dict[Term, float],
    literal_total: float,
    expansion_weights: dict[Term, float],
    expansion_total: float,
    needs_english: bool,
) -> tuple[float, dict[Term, list[Span]], dict[Term, list[Span]]] | None:
    english = _english_index(line) if needs_english else {}

    literal_hits: dict[Term, list[Span]] = {}
    literal_covered = 0.0
    literal_extra = 0.0
    for term, weight in literal_weights.items():
        spans = _find_spans(line, english, term)
        if spans:
            literal_hits[term] = spans
            literal_covered += weight
            literal_extra += weight * (min(len(spans), _MAX_TF_COUNT) - 1)

    expansion_hits: dict[Term, list[Span]] = {}
    expansion_covered = 0.0
    expansion_extra = 0.0
    for term, weight in expansion_weights.items():
        spans = _find_spans(line, english, term)
        if spans:
            expansion_hits[term] = spans
            expansion_covered += weight
            expansion_extra += weight * (min(len(spans), _MAX_TF_COUNT) - 1)

    if not literal_hits and not expansion_hits:
        return None

    expansion_bonus = 0.0
    if expansion_total > 0.0 and expansion_covered > 0.0:
        expansion_bonus = (
            _EXPANSION_COVERAGE_FACTOR * (expansion_covered / expansion_total)
            + _EXPANSION_TF_FACTOR * (expansion_extra / expansion_total)
        )

    if literal_covered > 0.0:
        score = (
            _LITERAL_BASE
            + literal_covered / literal_total
            + _LITERAL_TF_FACTOR * (literal_extra / literal_total)
            + expansion_bonus
        )
    else:
        score = expansion_bonus

    return score, literal_hits, expansion_hits


def _excerpt(
    line: str,
    literal_hits: dict[Term, list[Span]],
    expansion_hits: dict[Term, list[Span]],
) -> str:
    """短行原样返回；长行在命中附近截取不超过 240 字符的原文片段。"""
    if len(line) <= _MAX_TEXT_LENGTH:
        return line

    spans: list[tuple[int, int, Term, bool, float]] = []
    for term, positions in literal_hits.items():
        weight = _term_weight(term)
        for start, end in positions:
            spans.append((start, end, term, True, weight))
    for term, positions in expansion_hits.items():
        weight = _term_weight(term)
        for start, end in positions:
            spans.append((start, end, term, False, weight))

    max_start = len(line) - _MAX_TEXT_LENGTH
    if not spans:
        return line[:_MAX_TEXT_LENGTH]

    if len(spans)>96:
        return line[min(max_start,max(0,spans[0][0]-80)):][:240]
    candidates = {0, max_start}
    for start, end, _term, _is_literal, _weight in spans:
        width = end - start
        if width >= _MAX_TEXT_LENGTH:
            candidates.add(min(max(start, 0), max_start))
            continue
        centered = start - (_MAX_TEXT_LENGTH - width) // 2
        candidates.add(min(max(centered, 0), max_start))
        candidates.add(min(max(start, 0), max_start))
        candidates.add(min(max(end - _MAX_TEXT_LENGTH, 0), max_start))

    def window_priority(window_start: int) -> tuple[float, float, int]:
        window_end = window_start + _MAX_TEXT_LENGTH
        literal_terms: set[Term] = set()
        expansion_terms: set[Term] = set()
        literal_score = 0.0
        expansion_score = 0.0
        for start, end, term, is_literal, weight in spans:
            if start < window_start or end > window_end:
                continue
            if is_literal:
                if term not in literal_terms:
                    literal_terms.add(term)
                    literal_score += weight
            elif term not in expansion_terms:
                expansion_terms.add(term)
                expansion_score += weight
        return literal_score, expansion_score, -window_start

    best_start = max(candidates, key=window_priority)
    return line[best_start : best_start + _MAX_TEXT_LENGTH]


def rank(
    query: str,
    docs: Mapping[str, str],
    expansions: Iterable[str] = (),
    limit: int = 8,
) -> list[dict]:
    """在内存文档中执行确定性的中文全文 + 语义扩展混合排序。

    Args:
        query: 查询文本；中文按二元词、英文按小写整词匹配。
        docs: {相对路径字符串: 全文字符串}。
        expansions: 本地模型给出的语义近义短语，权重低于字面命中。
        limit: 最多返回的结果条数。

    Returns:
        list[dict]，每项含 path、line（从 1 开始）、text（原文行或命中附近
        最多 240 字符的片段）、score（float）。每篇文档最多 3 条。
    """
    if not isinstance(query, str):
        raise TypeError("query must be a string")
    if not isinstance(docs, Mapping):
        raise TypeError("docs must be a mapping of strings to strings")
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise TypeError("limit must be an integer")
    if limit <= 0:
        return []

    literal_terms = _extract_terms(query)
    if not literal_terms:
        return []

    literal_weights = {term: _term_weight(term) for term in literal_terms}
    literal_total = sum(literal_weights.values())

    expansion_terms = _prepare_expansions(expansions, literal_terms)
    expansion_weights = {
        term: _term_weight(term) * _EXPANSION_COVERAGE_FACTOR
        for term in expansion_terms
    }
    expansion_total = sum(expansion_weights.values())

    needs_english = any(kind == "en" for kind, _token in literal_terms) or any(
        kind == "en" for kind, _token in expansion_terms
    )

    all_hits: list[dict] = []
    for path, content in docs.items():
        if not isinstance(path, str) or not isinstance(content, str):
            raise TypeError("docs must map strings to strings")

        doc_hits: list[dict] = []
        for line_number, line in enumerate(content.splitlines(), start=1):
            if not line.strip():
                continue
            scored = _score_line(
                line,
                literal_weights,
                literal_total,
                expansion_weights,
                expansion_total,
                needs_english,
            )
            if scored is None:
                continue
            raw_score, literal_hits, expansion_hits = scored
            doc_hits.append(
                {
                    "path": path,
                    "line": line_number,
                    "text": _excerpt(line, literal_hits, expansion_hits),
                    "score": round(float(raw_score), 6),
                }
            )

        doc_hits.sort(key=lambda item: (-item["score"], item["line"]))
        all_hits.extend(doc_hits[:_MAX_HITS_PER_DOC])

    all_hits.sort(key=lambda item: (-item["score"], item["path"], item["line"]))
    return all_hits[:limit]