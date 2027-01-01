import pytest
from bs4 import BeautifulSoup

from app.services.ingestion.extract import _fast_strip, strip_citations


@pytest.mark.parametrize(
    "markup",
    [
        "<pre><code>if (x &lt; 2) { return 3; }</code></pre>",
        "<table><tr><td>125</td><td>μs</td></tr></table>",
        '<div class="wp-block-paragraph">日本語と中文</div>',
        '<section class="gh-content"><p dir="rtl">اللغة العربية</p></section>',
        '<div class="newsletter"><a href="https://example.org">Read</a><br>Issue 7</div>',
    ],
)
def test_fast_citations_preserve_formatting_and_tail(markup, monkeypatch):
    page = (
        "<html><body>" + markup + '<p>Start<sup class="reference">1</sup>, end.</p>'
        '<div class="reflist"><ol class="references"><li>Remove</li></ol></div></body></html>'
    )
    monkeypatch.setenv("FAST_CITATION_CLEANER", "0")
    expected = strip_citations(page)
    monkeypatch.setenv("FAST_CITATION_CLEANER", "1")
    actual = strip_citations(page)
    assert _fast_strip(page) is not None
    assert BeautifulSoup(actual, "html.parser") == BeautifulSoup(expected, "html.parser")
    assert "Start, end." in actual and "Remove" not in actual


def test_invalid_input_falls_back(monkeypatch):
    page = '<p>hello\x00<sup class="reference">1'
    monkeypatch.setenv("FAST_CITATION_CLEANER", "0")
    expected = strip_citations(page)
    monkeypatch.setenv("FAST_CITATION_CLEANER", "1")
    assert _fast_strip(page) is None
    assert _fast_strip("a" * 4_000_001) is None
    assert strip_citations(page) == expected
