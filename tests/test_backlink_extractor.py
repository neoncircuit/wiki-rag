"""Tests for backlink extraction from MediaWiki wikitext."""

import pytest

from src.knowledge.backlink_extractor import extract_backlinks, extract_link_target, is_valid_link


class TestExtractBacklinks:
    def test_standard_wikilink(self):
        wikitext = "[[Dragon claws]] and [[Giant mole]]"
        links = extract_backlinks(wikitext, "Test page")
        assert len(links) == 2
        assert "Dragon claws" in links
        assert "Giant mole" in links

    def test_aliased_wikilink(self):
        wikitext = "[[Dragon claws|claws]] and [[Giant mole|mole]]"
        links = extract_backlinks(wikitext, "Test page")
        assert len(links) == 2
        assert "Dragon claws" in links
        assert "Giant mole" in links

    def test_mixed_link_formats(self):
        wikitext = "[[A]] [[B|Display]] [[C]]"
        links = extract_backlinks(wikitext, "Page")
        assert len(links) == 3
        assert "A" in links
        assert "B" in links
        assert "C" in links

    def test_deduplicates_links(self):
        wikitext = "[[A]] [[B]] [[A]] [[A|Alias]]"
        links = extract_backlinks(wikitext, "Page")
        assert len(links) == 2
        assert links.count("A") == 1

    def test_filters_external_links(self):
        wikitext = "[[A]] [[http://example.com/B]]"
        links = extract_backlinks(wikitext, "Page")
        assert len(links) == 1
        assert "A" in links
        assert "http://example.com/B" not in links

    def test_filters_category_links(self):
        wikitext = "[[A]] [[Category:B]] [[File:C.png]]"
        links = extract_backlinks(wikitext, "Page")
        assert len(links) == 1
        assert "A" in links
        assert "Category:B" not in links
        assert "File:C.png" not in links

    def test_empty_wikitext(self):
        links = extract_backlinks("", "Test")
        assert links == []

    def test_no_links(self):
        wikitext = "This page has no links."
        links = extract_backlinks(wikitext, "Page")
        assert links == []


class TestExtractLinkTarget:
    def test_standard_link(self):
        target = extract_link_target("Dragon claws")
        assert target == "Dragon claws"

    def test_aliased_link(self):
        target = extract_link_target("Dragon claws|claws")
        assert target == "Dragon claws"

    def test_whitespace_handling(self):
        target = extract_link_target("  Dragon claws  ")
        assert target == "Dragon claws"

    def test_empty_link(self):
        target = extract_link_target("")
        assert target == ""


class TestIsValidLink:
    def test_valid_internal_link(self):
        assert is_valid_link("Dragon claws")
        assert is_valid_link("Giant mole")

    def test_invalid_external_link(self):
        assert not is_valid_link("http://example.com/Link")

    def test_invalid_category_link(self):
        assert not is_valid_link("Category:Monsters")

    def test_invalid_file_link(self):
        assert not is_valid_link("File:Image.png")

    def test_invalid_template_link(self):
        assert not is_valid_link("Template:Infobox")

    def test_invalid_user_link(self):
        assert not is_valid_link("User:Admin")

    def test_invalid_empty_link(self):
        assert not is_valid_link("")
        assert not is_valid_link("   ")
