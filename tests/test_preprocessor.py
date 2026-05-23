"""Unit tests for wikitext preprocessing and text chunking."""

import pytest

from src.ingestion.preprocessor import (
    preprocess_wikitext,
    _resolve_wikilinks,
    _clean_headings,
    _clean_lists,
    _clean_external_links,
    _clean_magic_words,
    _normalise_whitespace,
)
from src.ingestion.ingestor import Ingestor
from src.utils.token_counter import count_tokens


class TestWikitextPreprocessing:
    """Tests for the wikitext preprocessor."""

    def test_removes_infobox(self):
        text = "{{infobox\n| title = Test\n| data = value\n}}Main content here."
        result = preprocess_wikitext(text)
        assert "infobox" not in result.lower()
        assert "Main content here" in result

    def test_removes_navbox(self):
        text = "Content here.{{navbox|name=Nav}}Navigation links.{{/navbox}}"
        result = preprocess_wikitext(text)
        assert "navbox" not in result.lower()
        assert "Content here." in result

    def test_removes_categories(self):
        text = "Some text.\n[[Category:Action films]]\n[[Category:TV shows]]"
        result = preprocess_wikitext(text)
        assert "Category:" not in result
        assert "Some text." in result

    def test_removes_file_links(self):
        text = "Intro text.\n[[File:Example.jpg|thumb|caption]]\nMore text."
        result = preprocess_wikitext(text)
        assert "File:" not in result
        assert "Intro text." in result
        assert "More text." in result

    def test_removes_ref_tags(self):
        text = "A claim.<ref name=\"cite1\">Source</ref>Another claim."
        result = preprocess_wikitext(text)
        assert "<ref" not in result
        assert "A claim." in result

    def test_removes_html_comments(self):
        text = "Visible text.<!-- hidden comment -->More visible text."
        result = preprocess_wikitext(text)
        assert "<!--" not in result
        assert "Visible text." in result

    def test_removes_html_tags(self):
        text = "Text with <br/>line break and <b>bold</b> tags."
        result = preprocess_wikitext(text)
        assert "<br" not in result
        assert "<b>" not in result

    def test_resolves_wikilinks_with_display(self):
        text = "See [[Dragon|dragon]] for details."
        result = preprocess_wikitext(text)
        assert "dragon" in result
        assert "[[" not in result

    def test_resolves_wikilinks_without_display(self):
        text = "See [[Dragon]] for details."
        result = preprocess_wikitext(text)
        assert "Dragon" in result
        assert "[[" not in result

    def test_cleans_headings(self):
        text = "== Section Title ==\nContent under the section."
        result = preprocess_wikitext(text)
        assert "==" not in result
        assert "Section Title" in result

    def test_cleans_bullet_lists(self):
        text = "* First item\n* Second item\n* Third item"
        result = preprocess_wikitext(text)
        assert "First item" in result
        assert "* First" not in result

    def test_cleans_numbered_lists(self):
        text = "# Step one\n# Step two\n# Step three"
        result = preprocess_wikitext(text)
        assert "Step one" in result
        assert "# Step" not in result

    def test_cleans_external_links(self):
        text = "Visit [https://example.com example site] for more."
        result = preprocess_wikitext(text)
        assert "example site" in result
        assert "https://example.com" not in result

    def test_removes_magic_words(self):
        text = "__NOTOC__\n__NOEDITSECTION__\nActual content."
        result = preprocess_wikitext(text)
        assert "__NOTOC__" not in result
        assert "Actual content." in result

    def test_normalises_whitespace(self):
        text = "Line one.\n\n\n\n\n\nLine two."
        result = preprocess_wikitext(text)
        assert result.count("\n\n") == 1

    def test_strips_leading_trailing_whitespace(self):
        text = "  content with spaces  "
        result = preprocess_wikitext(text)
        assert result == "content with spaces"

    def test_combined_preprocessing(self):
        text = (
            "{{infobox|title=Squid Game}}\n"
            "== Plot ==\n"
            "The [[Squid Game]] is a Korean drama.<ref>Citation</ref>\n"
            "[[Category:TV Shows]]\n"
            "__NOTOC__\n"
        )
        result = preprocess_wikitext(text)
        assert "infobox" not in result.lower()
        assert "Squid Game" in result
        assert "<ref" not in result
        assert "Category:" not in result
        assert "__NOTOC__" not in result
        assert "Plot" in result

    def test_empty_input(self):
        result = preprocess_wikitext("")
        assert result == ""

    def test_only_templates_returns_empty(self):
        text = "{{infobox|a=1}}{{navbox}}{{sidebar}}"
        result = preprocess_wikitext(text)
        assert result == ""


class TestChunking:
    """Tests for the text chunking algorithm."""

    @pytest.fixture
    def ingestor(self):
        """Create an Ingestor with default settings (no registry needed for chunking)."""
        return Ingestor(
            registry=None,
            chunk_size_tokens=512,
            chunk_overlap_tokens=64,
        )

    def test_short_text_single_chunk(self, ingestor):
        text = "This is a short piece of text."
        chunks = ingestor._split_by_tokens(text)
        assert len(chunks) == 1
        assert chunks[0] == text

    def test_multiple_paragraphs_multiple_chunks(self, ingestor):
        paragraphs = ["This is paragraph one. " * 40] * 10
        text = "\n\n".join(paragraphs)
        chunks = ingestor._split_by_tokens(text)
        assert len(chunks) > 1

    def test_overlap_between_chunks(self, ingestor):
        long_para = "Word " * 200
        text = "\n\n".join([long_para] * 5)
        chunks = ingestor._split_by_tokens(text)
        if len(chunks) >= 2:
            last_words_end = chunks[0].split()[-5:]
            first_words_start = chunks[1].split()[:5]
            overlap = set(last_words_end) & set(first_words_start)
            assert len(overlap) > 0

    def test_empty_text_no_chunks(self, ingestor):
        chunks = ingestor._split_by_tokens("")
        assert chunks == []

    def test_single_word_no_chunks(self, ingestor):
        chunks = ingestor._split_by_tokens("hello")
        assert len(chunks) == 1

    def test_chunk_sizes_approximate(self, ingestor):
        paragraphs = ["This is paragraph content. " * 30] * 20
        text = "\n\n".join(paragraphs)
        chunks = ingestor._split_by_tokens(text)
        for chunk in chunks:
            tokens = count_tokens(chunk)
            assert tokens <= 512 + 100

    def test_no_duplicate_content(self, ingestor):
        paragraphs = ["Unique paragraph number " + str(i) + "." for i in range(20)]
        text = "\n\n".join(paragraphs)
        chunks = ingestor._split_by_tokens(text)
        all_text = " ".join(chunks)
        for para in paragraphs:
            assert all_text.count(para) == 1
