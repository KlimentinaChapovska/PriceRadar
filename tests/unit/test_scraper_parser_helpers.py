"""Unit tests for HTML/JSON parsing helpers."""

import pytest

from app.scrapers.parsers.helpers import (
    extract_json_ld,
    find_next_url,
    parse_json_response,
    safe_attr,
    safe_text,
    strip_currency,
)


class TestStripCurrency:
    def test_euro_prefix(self):
        assert strip_currency("€ 2,49") == "2,49"

    def test_euro_suffix(self):
        assert strip_currency("1.99 €") == "1.99"

    def test_euro_attached(self):
        assert strip_currency("3,50€") == "3,50"

    def test_no_currency(self):
        assert strip_currency("2,49") == "2,49"

    def test_empty_string(self):
        assert strip_currency("") == ""


class TestSafeText:
    def test_none_element_returns_default(self):
        assert safe_text(None) == ""
        assert safe_text(None, default="fallback") == "fallback"

    def test_strips_whitespace(self):
        class FakeEl:
            def get_text(self):
                return "  hello  "
        assert safe_text(FakeEl()) == "hello"

    def test_empty_text_returns_default(self):
        class FakeEl:
            def get_text(self):
                return "   "
        assert safe_text(FakeEl(), default="empty") == "empty"


class TestSafeAttr:
    def test_none_element_returns_default(self):
        assert safe_attr(None, "href") == ""
        assert safe_attr(None, "href", default="N/A") == "N/A"

    def test_attribute_present(self):
        class FakeEl:
            def get(self, attr, default=""):
                return "https://example.com"
        assert safe_attr(FakeEl(), "href") == "https://example.com"

    def test_attribute_missing_returns_default(self):
        class FakeEl:
            def get(self, attr, default=""):
                return default
        assert safe_attr(FakeEl(), "src", default="missing") == "missing"

    def test_list_value_joined(self):
        class FakeEl:
            def get(self, attr, default=""):
                return ["class-a", "class-b"]
        assert safe_attr(FakeEl(), "class") == "class-a class-b"


class TestParseJsonResponse:
    def test_valid_json_object(self):
        result = parse_json_response('{"key": "value"}')
        assert result == {"key": "value"}

    def test_valid_json_list(self):
        result = parse_json_response('[1, 2, 3]')
        assert result == [1, 2, 3]

    def test_invalid_json_returns_none(self):
        assert parse_json_response("not json") is None

    def test_empty_string_returns_none(self):
        assert parse_json_response("") is None


class TestExtractJsonLd:
    def test_extracts_single_block(self):
        html = '''<html><head>
        <script type="application/ld+json">{"@type": "Product", "name": "Test"}</script>
        </head></html>'''
        result = extract_json_ld(html)
        assert len(result) == 1
        assert result[0]["@type"] == "Product"

    def test_extracts_multiple_blocks(self):
        html = '''
        <script type="application/ld+json">{"@type": "Product"}</script>
        <script type="application/ld+json">{"@type": "BreadcrumbList"}</script>
        '''
        result = extract_json_ld(html)
        assert len(result) == 2

    def test_skips_invalid_blocks(self):
        html = '''<script type="application/ld+json">not json</script>'''
        result = extract_json_ld(html)
        assert result == []

    def test_extracts_list_block(self):
        html = '''<script type="application/ld+json">[{"@type": "A"}, {"@type": "B"}]</script>'''
        result = extract_json_ld(html)
        assert len(result) == 2

    def test_no_json_ld_returns_empty(self):
        html = "<html><body><p>No structured data</p></body></html>"
        assert extract_json_ld(html) == []


class TestFindNextUrl:
    def test_rel_next_anchor(self):
        html = '<a rel="next" href="/page/2">Next</a>'
        assert find_next_url(html) == "/page/2"

    def test_rel_next_link_tag(self):
        html = '<link rel="next" href="https://example.com/page/3"/>'
        assert find_next_url(html) == "https://example.com/page/3"

    def test_no_next_returns_none(self):
        html = "<html><body><p>No pagination</p></body></html>"
        assert find_next_url(html) is None

    def test_single_quotes_supported(self):
        html = "<a rel='next' href='/page/4'>Next</a>"
        assert find_next_url(html) == "/page/4"
