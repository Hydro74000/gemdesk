"""Unit tests for Markdown -> Qt RichText conversion."""

from __future__ import annotations

import unittest

from gemdesk.markdown_fmt import markdown_to_qt_html


class TestMarkdownFmt(unittest.TestCase):
    def test_basic_formatting(self) -> None:
        html = markdown_to_qt_html("# Titre\n\nTexte **gras** et *italique* et `code <1>`.")
        self.assertIn("Titre", html)
        self.assertIn("<b>gras</b>", html)
        self.assertIn("<i>italique</i>", html)
        self.assertIn("code &lt;1&gt;", html)

    def test_fenced_code_block_escaped(self) -> None:
        md = "```python\nprint('<script>alert(1)</script>')\n```"
        html = markdown_to_qt_html(md)
        self.assertIn("python", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)

    def test_lists_and_links_and_quotes(self) -> None:
        md = "> Note\n\n- un\n- deux\n\nVoir [KDE](https://kde.org)"
        html = markdown_to_qt_html(md)
        self.assertIn("<blockquote", html)
        self.assertIn("<ul", html)
        self.assertIn("<li>un</li>", html)
        self.assertIn('href="https://kde.org"', html)

    def test_empty(self) -> None:
        self.assertEqual(markdown_to_qt_html(""), "")


if __name__ == "__main__":
    unittest.main()
