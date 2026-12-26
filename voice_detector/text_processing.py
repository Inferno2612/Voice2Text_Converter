from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

_WORD = re.compile(r"\S+")
_SENTENCE_START = re.compile(r"(^|[.!?…]\s+|\n+)([\"'«„“(\[]*)([\wÀ-ɏЁё])", re.UNICODE)


@dataclass(frozen=True, slots=True)
class Segment:
    text: str
    start: float = 0.0
    end: float = 0.0


def _normal(word: str) -> str:
    return word.casefold().strip(" \t\r\n.,!?;:!?…—–-\"'«»„“”()[]{}")


def _tokens(value: str) -> list[str]:
    return _WORD.findall(value.strip())


def merge_text_parts(parts: Iterable[str]) -> str:
    """Объединяет фрагменты, удаляя только повтор на границе."""
    result: list[str] = []
    for part in parts:
        words = _tokens(part)
        if not words:
            continue
        if not result:
            result = words
            continue
        normal_result = [_normal(word) for word in result]
        normal_words = [_normal(word) for word in words]
        max_overlap = min(len(result), len(words), 40)
        overlap = 0
        for size in range(max_overlap, 0, -1):
            left = normal_result[-size:]
            right = normal_words[:size]
            if left == right and any(left):
                overlap = size
                break
        result.extend(words[overlap:])
    return " ".join(result).strip()


def join_segments(segments: Iterable[Segment], paragraph_pause: float = 1.4) -> str:
    paragraphs: list[str] = []
    current: list[Segment] = []
    previous: Segment | None = None
    for segment in segments:
        if not segment.text.strip():
            continue
        if previous is not None and segment.start - previous.end >= paragraph_pause:
            paragraphs.append(merge_text_parts(item.text for item in current))
            current = []
        current.append(segment)
        previous = segment
    if current:
        paragraphs.append(merge_text_parts(item.text for item in current))
    return postprocess_text("\n\n".join(filter(None, paragraphs)))


def postprocess_text(text: str) -> str:
    """Исправляет пробелы и заглавные буквы, не меняя формулировки."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"\s+([,.;:!?…%)}\]])", r"\1", text)
    text = re.sub(r"([({\[])\s+", r"\1", text)
    text = re.sub(r"([,;:!?…])(?=[^\s\n.,;:!?…)\]}])", r"\1 ", text)

    def capitalize(match: re.Match[str]) -> str:
        return match.group(1) + match.group(2) + match.group(3).upper()

    return _SENTENCE_START.sub(capitalize, text).strip()
