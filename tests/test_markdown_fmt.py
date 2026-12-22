"""Unit tests for Markdown -> Qt RichText conversion."""

from __future__ import annotations

import unittest

from goomini.markdown_fmt import markdown_to_qt_html


class TestMarkdownFmt(unittest.TestCase):
    def test_basic_formatting(self) -> None:
        html = markdown_to_qt_html("# Titre\n\nTexte **gras** et *italique* et `code <1>`.")
        self.assertIn("Titre", html)
        self.assertIn("<b>gras</b>", html)
        self.assertIn("<i>italique</i>", html)
        self.assertIn("code &lt;1&gt;", html)

    def test_explicit_qt_margins_without_artificial_line_stretch(self) -> None:
        html = markdown_to_qt_html("Ligne 1\nLigne 2\n\nParagraphe 2.")
        # Qt QTextDocument ignores CSS shorthand `margin: X Y;` — must emit explicit margin-top/bottom
        self.assertNotIn("margin:", html)
        self.assertNotIn("line-height:", html)
        self.assertIn("Ligne 1<br/>Ligne 2", html)
        self.assertIn("margin-top:", html)
        self.assertIn("margin-bottom: 10px;", html)
        # Last paragraph trims bottom margin cleanly
        self.assertTrue(html.endswith("Paragraphe 2.</p>"))
        self.assertIn("margin-bottom: 0px;", html)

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
        self.assertIn(">un</li>", html)
        self.assertIn(">deux</li>", html)
        self.assertIn('href="https://kde.org"', html)

    def test_nested_lists_preserve_hierarchy(self) -> None:
        md = "- Parent\n  - Enfant 1\n  - Enfant 2\n- Frere"
        html = markdown_to_qt_html(md)
        self.assertEqual(html.count("<ul"), 2)
        self.assertEqual(html.count("</ul>"), 2)
        self.assertIn(">Parent<ul", html)
        self.assertIn(">Enfant 1</li>", html)
        self.assertIn(">Frere</li>", html)

    def test_empty(self) -> None:
        self.assertEqual(markdown_to_qt_html(""), "")


if __name__ == "__main__":
    unittest.main()
