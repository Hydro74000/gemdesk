"""Lightweight pure-Python Markdown -> Qt RichText HTML converter."""

from __future__ import annotations

import html
import re

_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+|file://[^)\s]+)\)")
_BOLD_ITALIC_RE = re.compile(r"\*\*\*([^*]+)\*\*\*")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*|__([^_]+)__")
_ITALIC_RE = re.compile(r"(?<!\*)\*([^*\n]+)\*(?!\*)|(?<!\w)_([^_\n]+)_(?!\w)")
_STRIKE_RE = re.compile(r"~~([^~]+)~~")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_UL_RE = re.compile(r"^\s*[-*+]\s+(.*)$")
_OL_RE = re.compile(r"^\s*(\d+)[.)]\s+(.*)$")
_HR_RE = re.compile(r"^\s*(?:---+|___+|\*\*\*+)\s*$")


def _format_inline(text: str, code_bg: str, accent: str) -> str:
    """Escape HTML and apply inline Markdown formatting safely."""
    placeholders: list[str] = []

    def _stash(fragment: str) -> str:
        idx = len(placeholders)
        placeholders.append(fragment)
        return f"\x00CODE{idx}\x00"

    # Extract inline code first so markdown characters inside code aren't altered.
    def _replace_code(m: re.Match[str]) -> str:
        escaped = html.escape(m.group(1))
        return _stash(
            f'<span style="font-family: monospace; background-color: {code_bg}; '
            f'padding: 1px 4px;">{escaped}</span>'
        )

    out = _INLINE_CODE_RE.sub(_replace_code, text)
    out = html.escape(out, quote=False)

    # Links (URL already escaped minimally; restore & if needed inside href)
    def _replace_link(m: re.Match[str]) -> str:
        label = m.group(1)
        url = html.escape(html.unescape(m.group(2)), quote=True)
        return f'<a href="{url}" style="color: {accent}; text-decoration: none;">{label}</a>'

    out = _LINK_RE.sub(_replace_link, out)
    out = _BOLD_ITALIC_RE.sub(r"<b><i>\1</i></b>", out)
    out = _BOLD_RE.sub(lambda m: f"<b>{m.group(1) or m.group(2)}</b>", out)
    out = _ITALIC_RE.sub(lambda m: f"<i>{m.group(1) or m.group(2)}</i>", out)
    out = _STRIKE_RE.sub(r"<s>\1</s>", out)

    for idx, fragment in enumerate(placeholders):
        out = out.replace(f"\x00CODE{idx}\x00", fragment)
    return out


def markdown_to_qt_html(
    md: str,
    *,
    code_bg: str = "#14161b",
    border_color: str = "#363c48",
    accent: str = "#3daee9",
    muted: str = "#a1a9b1",
) -> str:
    """Convert Markdown text into clean HTML compatible with Qt QML Text.RichText."""
    if not md:
        return ""

    lines = md.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    parts: list[str] = []
    in_code = False
    code_lang = ""
    code_lines: list[str] = []
    in_ul = False
    in_ol = False
    in_quote = False
    paragraph: list[str] = []

    def close_blocks() -> None:
        nonlocal in_ul, in_ol, in_quote
        if paragraph:
            content = "<br/>".join(_format_inline(line, code_bg, accent) for line in paragraph)
            parts.append(f'<p style="margin: 4px 0;">{content}</p>')
            paragraph.clear()
        if in_ul:
            parts.append("</ul>")
            in_ul = False
        if in_ol:
            parts.append("</ol>")
            in_ol = False
        if in_quote:
            parts.append("</blockquote>")
            in_quote = False

    def flush_code() -> None:
        nonlocal in_code, code_lang
        escaped = html.escape("\n".join(code_lines))
        header = (
            f'<div style="color: {muted}; font-size: 10px; font-family: monospace; margin-bottom: 4px;">'
            f"{html.escape(code_lang)}</div>"
            if code_lang
            else ""
        )
        parts.append(
            f'<table width="100%" cellspacing="0" cellpadding="8" '
            f'style="background-color: {code_bg}; border: 1px solid {border_color}; margin: 6px 0;">'
            f'<tr><td>{header}<pre style="margin: 0; font-family: monospace; white-space: pre-wrap;">'
            f"{escaped}</pre></td></tr></table>"
        )
        code_lines.clear()
        code_lang = ""
        in_code = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                flush_code()
            else:
                close_blocks()
                in_code = True
                code_lang = stripped[3:].strip()
            continue

        if in_code:
            code_lines.append(line)
            continue

        if not stripped:
            close_blocks()
            continue

        if _HR_RE.match(line):
            close_blocks()
            parts.append(f'<hr style="border: 0; border-top: 1px solid {border_color};"/>')
            continue

        h_match = _HEADING_RE.match(line)
        if h_match:
            close_blocks()
            level = len(h_match.group(1))
            sizes = {1: "16px", 2: "15px", 3: "14px", 4: "13px", 5: "12px", 6: "12px"}
            text = _format_inline(h_match.group(2), code_bg, accent)
            parts.append(
                f'<p style="font-size: {sizes[level]}; font-weight: bold; margin: 8px 0 4px 0;">{text}</p>'
            )
            continue

        if stripped.startswith(">"):
            if paragraph or in_ul or in_ol:
                close_blocks()
            if not in_quote:
                parts.append(
                    f'<blockquote style="margin: 6px 0; padding-left: 10px; '
                    f'border-left: 3px solid {accent}; color: {muted};">'
                )
                in_quote = True
            quote_text = stripped[1:].lstrip()
            parts.append(_format_inline(quote_text, code_bg, accent) + "<br/>")
            continue
        elif in_quote:
            close_blocks()

        ul_match = _UL_RE.match(line)
        if ul_match:
            if paragraph or in_ol:
                close_blocks()
            if not in_ul:
                parts.append('<ul style="margin: 4px 0; padding-left: 18px;">')
                in_ul = True
            parts.append(f"<li>{_format_inline(ul_match.group(1), code_bg, accent)}</li>")
            continue

        ol_match = _OL_RE.match(line)
        if ol_match:
            if paragraph or in_ul:
                close_blocks()
            if not in_ol:
                parts.append('<ol style="margin: 4px 0; padding-left: 18px;">')
                in_ol = True
            parts.append(f"<li>{_format_inline(ol_match.group(2), code_bg, accent)}</li>")
            continue

        if in_ul or in_ol:
            close_blocks()
        paragraph.append(line)

    if in_code:
        flush_code()
    close_blocks()
    return "".join(parts)
