import time

from app.services.chunking import chunk_text, content_hash, count_tokens, normalize


def test_normalize_line_endings_and_trailing_whitespace() -> None:
    text = "\n\n  # Title  \r\nline one\t \rline two\r\n\r\n\n"

    assert normalize(text) == "  # Title\nline one\nline two"


def test_normalize_composes_unicode() -> None:
    assert normalize("café") == "café"


def test_hash_stable_across_line_endings() -> None:
    unix = normalize("# A\n\nBody text.\n")
    windows = normalize("# A\r\n\r\nBody text.  \r\n")

    assert content_hash(unix) == content_hash(windows)
    assert len(content_hash(unix)) == 64
    assert content_hash(unix) != content_hash(normalize("# A\n\nOther text."))


def test_count_tokens() -> None:
    assert count_tokens("Hello, world!") == 4
    assert count_tokens("append-only rule") == 4
    assert count_tokens("   ") == 0


def test_splits_on_headings_and_keeps_heading_path() -> None:
    text = normalize("Intro.\n\n# Guide\n\nGuide body.\n\n## Setup\n\nSetup body.\n\n# Other\n\nOther body.")

    chunks = chunk_text(text, 512, 77)

    assert [chunk.content for chunk in chunks] == [
        "Intro.",
        "Guide\n\nGuide body.",
        "Guide > Setup\n\nSetup body.",
        "Other\n\nOther body.",
    ]
    assert [chunk.ordinal for chunk in chunks] == [0, 1, 2, 3]
    assert all(chunk.token_count == count_tokens(chunk.content) for chunk in chunks)


def test_headings_inside_code_fence_ignored() -> None:
    text = normalize("# Shell\n\n```\n# not a heading\necho hi\n```\n\nAfter the fence.")

    chunks = chunk_text(text, 512, 77)

    assert len(chunks) == 1
    assert chunks[0].content.startswith("Shell\n\n```\n# not a heading")


def test_long_section_respects_size_and_overlap() -> None:
    words = " ".join(f"word{i}" for i in range(300))
    text = normalize(f"# Long\n\n{words}")

    chunks = chunk_text(text, 50, 10)

    assert len(chunks) > 1
    assert all(chunk.token_count <= 50 for chunk in chunks)
    assert all(chunk.content.startswith("Long\n\n") for chunk in chunks)
    for previous, current in zip(chunks, chunks[1:], strict=False):
        previous_tail = previous.content.split()[-10:]
        assert current.content.removeprefix("Long\n\n").split()[:10] == previous_tail
    assert "word299" in chunks[-1].content


def test_falls_back_to_paragraphs_then_sentences() -> None:
    paragraph_one = "Alpha beta gamma delta."
    long_paragraph = " ".join(f"Sentence {i} ends here." for i in range(10))
    text = normalize(f"{paragraph_one}\n\n{long_paragraph}")

    chunks = chunk_text(text, 20, 0)

    assert chunks[0].content.startswith(paragraph_one)
    assert all(chunk.token_count <= 20 for chunk in chunks)
    # Sentences are never cut in the middle: every chunk after the first holds whole sentences.
    assert all(chunk.content.endswith(".") for chunk in chunks)
    assert "Sentence 9 ends here." in chunks[-1].content


def test_section_without_heading_keeps_body_alone_and_heading_only_text_is_kept() -> None:
    assert [chunk.content for chunk in chunk_text("Just text.", 512, 77)] == ["Just text."]
    assert [chunk.content for chunk in chunk_text("# Only a heading", 512, 77)] == ["# Only a heading"]
    assert chunk_text("", 512, 77) == []


def test_heading_with_long_whitespace_runs_is_chunked_in_linear_time() -> None:
    # The old heading regex backtracked cubically on this line (n=2000 did not finish in 120 s).
    spaces = " " * 50_000
    text = normalize(f"# {spaces}x{spaces}y\n\nBody.")

    started = time.perf_counter()
    chunks = chunk_text(text, 512, 77)

    assert time.perf_counter() - started < 2
    assert chunks[0].content.startswith("x")
    assert chunks[0].content.endswith("y\n\nBody.")


def test_heading_title_drops_closing_hashes_only_after_a_space() -> None:
    text = normalize("## Setup ##\n\nOne.\n\n## C#\n\nTwo.\n\n#\tTabbed #\t\n\nThree.\n\n#NoSpace\n\nFour.")

    contents = [chunk.content for chunk in chunk_text(text, 512, 77)]

    assert contents == ["Setup\n\nOne.", "C#\n\nTwo.", "Tabbed\n\nThree.\n\n#NoSpace\n\nFour."]


def test_long_heading_is_capped_so_chunk_count_stays_bounded() -> None:
    heading = " ".join(["a"] * 1000)
    body = " ".join(["w"] * 20_000)
    text = normalize(f"# {heading}\n\n{body}")

    chunks = chunk_text(text, 512, 77)

    # The heading path keeps at most 512 // 4 tokens; each chunk advances by at least 384 - 77 body tokens.
    assert len(chunks) <= 20_000 // (512 - 128 - 77) + 1
    assert all(chunk.token_count <= 512 for chunk in chunks)
    assert chunks[0].content.startswith(" ".join(["a"] * 128) + "\n\n")
    assert "w" in chunks[-1].content


def test_overlap_never_exceeds_half_the_body_budget() -> None:
    body = " ".join(f"t{i}" for i in range(100))

    chunks = chunk_text(body, 10, 9)

    assert all(chunk.token_count <= 10 for chunk in chunks)
    assert len(chunks) <= 100 // 5 + 1
    assert chunks[1].content.split()[:5] == chunks[0].content.split()[-5:]
    assert "t99" in chunks[-1].content


def test_tiny_size_drops_the_heading_path() -> None:
    chunks = chunk_text(normalize("# Heading\n\none two three"), 3, 0)

    assert [chunk.content for chunk in chunks] == ["one two three"]
