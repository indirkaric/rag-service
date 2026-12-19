"""Text normalization, hashing and Markdown-aware chunking (pure functions)."""

import hashlib
import re
import unicodedata
from dataclasses import dataclass

_TOKEN = re.compile(r"\w+|[^\w\s]")
# Unambiguous on purpose (linear time): the title is trimmed in Python, see _heading_title.
_HEADING = re.compile(r"^(#{1,6})[ \t]+(\S.*)$")
_FENCE = "```"
_PARAGRAPH_BREAK = re.compile(r"\n{2,}")
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")
_HEADING_JOIN = " > "
_PARAGRAPH_SEP = "\n\n"
_INLINE_SEP = " "
_PREFIX_SHARE = 4
"""The heading path takes at most size // _PREFIX_SHARE tokens of a chunk, so the body budget can't collapse."""


@dataclass(frozen=True)
class TextChunk:
    ordinal: int
    content: str
    token_count: int


@dataclass(frozen=True)
class _Section:
    headings: tuple[str, ...]
    body: str


@dataclass(frozen=True)
class _Piece:
    text: str
    sep: str
    tokens: int


def normalize(text: str) -> str:
    """NFC, LF line endings, no trailing whitespace on any line, no leading or trailing blank lines."""
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(line.rstrip() for line in text.split("\n")).strip("\n")


def content_hash(normalized: str) -> str:
    """The sha256 hex digest of the normalized text."""
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def count_tokens(text: str) -> int:
    """An approximate token count: words and single punctuation characters."""
    return len(_TOKEN.findall(text))


def chunk_text(normalized: str, size: int, overlap: int) -> list[TextChunk]:
    """Splits the text into chunks of at most size tokens that never cross a Markdown section.

    Each chunk's content is the section's heading path (cut to size // 4 tokens) plus its body; the
    next chunk of the same section starts with the last overlap tokens of the previous one, at most
    half the body budget, so every chunk advances by at least half of it.
    """
    sections = _sections(normalized)
    bodies = [section for section in sections if section.body]
    if not bodies and normalized:
        bodies = [_Section((), normalized)]  # headings only: keep the text itself as one section
    contents: list[str] = []
    for section in bodies:
        prefix = _head(_HEADING_JOIN.join(section.headings), size // _PREFIX_SHARE)
        budget = size - count_tokens(prefix)
        for body in _chunk_section(section.body, budget, min(overlap, budget // 2)):
            contents.append(f"{prefix}{_PARAGRAPH_SEP}{body}" if prefix else body)
    return [TextChunk(ordinal, content, count_tokens(content)) for ordinal, content in enumerate(contents)]


def _sections(text: str) -> list[_Section]:
    sections: list[_Section] = []
    stack: list[tuple[int, str]] = []
    lines: list[str] = []
    in_fence = False

    def close() -> None:
        sections.append(_Section(tuple(title for _, title in stack), "\n".join(lines).strip("\n")))

    for line in text.split("\n"):
        if line.lstrip().startswith(_FENCE):
            in_fence = not in_fence
        heading = None if in_fence else _HEADING.match(line)
        if heading is None:
            lines.append(line)
            continue
        if lines or stack:
            close()
        lines = []
        level = len(heading.group(1))
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, _heading_title(heading.group(2))))
    close()
    return [section for section in sections if section.body or section.headings]


def _heading_title(text: str) -> str:
    """The heading text without trailing whitespace or a closing run of # preceded by a space."""
    title = text.rstrip()
    without_closing = title.rstrip("#")
    if without_closing != title and (not without_closing or without_closing[-1] in " \t"):
        title = without_closing.rstrip()
    return title


def _chunk_section(body: str, budget: int, overlap: int) -> list[str]:
    tokens = count_tokens(body)
    if tokens <= budget:
        return [body]
    pieces = _split(body, budget - overlap)
    chunks: list[str] = []
    current = ""
    current_tokens = 0
    for piece in pieces:
        if current and current_tokens + piece.tokens > budget:
            chunks.append(current)
            current = _tail(current, overlap)
            current_tokens = count_tokens(current)
        current = f"{current}{piece.sep}{piece.text}" if current else piece.text
        current_tokens += piece.tokens
    chunks.append(current)
    return chunks


def _split(body: str, limit: int) -> list[_Piece]:
    """Pieces of at most limit tokens: paragraphs, else their sentences, else token windows."""
    pieces: list[_Piece] = []
    for paragraph in _PARAGRAPH_BREAK.split(body):
        sep = _PARAGRAPH_SEP
        for sentence in [paragraph] if count_tokens(paragraph) <= limit else _SENTENCE_BREAK.split(paragraph):
            for window in _windows(sentence, limit):
                pieces.append(_Piece(window, sep, count_tokens(window)))
                sep = _INLINE_SEP
    return pieces


def _windows(text: str, limit: int) -> list[str]:
    spans = [match.span() for match in _TOKEN.finditer(text)]
    if len(spans) <= limit:
        return [text]
    return [text[spans[i][0] : spans[min(i + limit, len(spans)) - 1][1]] for i in range(0, len(spans), limit)]


def _head(text: str, tokens: int) -> str:
    """The first tokens tokens of the text (a long heading path is cut to this)."""
    ends = [match.end() for match in _TOKEN.finditer(text)]
    if len(ends) <= tokens:
        return text
    return text[: ends[tokens - 1]] if tokens > 0 else ""


def _tail(text: str, tokens: int) -> str:
    """The last tokens tokens of the text (the overlap carried into the next chunk)."""
    if tokens <= 0:
        return ""
    starts = [match.start() for match in _TOKEN.finditer(text)]
    return text[starts[-tokens] :] if len(starts) > tokens else text
