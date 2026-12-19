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
_UL_RE = re.compile(r"^([ \t]*)[-*+]\s+(.*)$")
_OL_RE = re.compile(r"^([ \t]*)(\d+)[.)]\s+(.*)$")
_HR_RE = re.compile(r"^\s*(?:---+|___+|\*\*\*+)\s*$")

# NOTE: Qt's QTextDocument / QML Text.RichText ignores CSS shorthand `margin: X Y;`
# and requires explicit `margin-top` / `margin-bottom` / `margin-left` properties.
# Keep normal intra-line spacing (no artificial line-height stretch) and only add
# vertical margins at real paragraph/block boundaries.
_P_STYLE = "margin-top: 0px; margin-bottom: 10px;"
_LI_STYLE = "margin-top: 0px; margin-bottom: 1px;"
_LIST_TOP_STYLE = "margin-top: 2px; margin-bottom: 10px;"
_LIST_NESTED_STYLE = "margin-top: 1px; margin-bottom: 1px;"


def _indent_width(prefix: str) -> int:
    return len(prefix.replace("\t", "  "))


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
    list_stack: list[tuple[str, int]] = []  # (tag: "ul"|"ol", indent_cols)
    quote_lines: list[str] = []
    paragraph: list[str] = []

    def close_lists() -> None:
        while list_stack:
            tag, _ = list_stack.pop()
            parts.append(f"</li></{tag}>")

    def close_quote() -> None:
        if quote_lines:
            content = "<br/>".join(_format_inline(ln, code_bg, accent) for ln in quote_lines)
            parts.append(
                f'<blockquote style="margin-top: 6px; margin-bottom: 10px; margin-left: 8px; '
                f'padding-left: 10px; border-left: 3px solid {accent}; color: {muted};">'
                f'{content}</blockquote>'
            )
            quote_lines.clear()

    def close_paragraph() -> None:
        if paragraph:
            content = "<br/>".join(_format_inline(line, code_bg, accent) for line in paragraph)
            parts.append(f'<p style="{_P_STYLE}">{content}</p>')
            paragraph.clear()

    def close_blocks() -> None:
        close_paragraph()
        close_lists()
        close_quote()

    def push_list_item(tag: str, indent: int, text: str) -> None:
        close_paragraph()
        close_quote()
        formatted = _format_inline(text, code_bg, accent)
        if not list_stack:
            list_stack.append((tag, indent))
            parts.append(f'<{tag} style="{_LIST_TOP_STYLE}"><li style="{_LI_STYLE}">{formatted}')
            return

        if indent > list_stack[-1][1]:
            # Open nested sub-list inside current <li>
            list_stack.append((tag, indent))
            parts.append(f'<{tag} style="{_LIST_NESTED_STYLE}"><li style="{_LI_STYLE}">{formatted}')
            return

        # Close current <li> and unwind deeper levels
        parts.append("</li>")
        while len(list_stack) > 1 and indent < list_stack[-1][1]:
            old_tag, _ = list_stack.pop()
            parts.append(f"</{old_tag}></li>")

        if list_stack[-1][0] != tag:
            old_tag, _ = list_stack.pop()
            parts.append(f"</{old_tag}>")
            style = _LIST_NESTED_STYLE if list_stack else _LIST_TOP_STYLE
            list_stack.append((tag, indent))
            parts.append(f'<{tag} style="{style}">')

        parts.append(f'<li style="{_LI_STYLE}">{formatted}')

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
            f'style="background-color: {code_bg}; border: 1px solid {border_color}; '
            f'margin-top: 6px; margin-bottom: 10px;">'
            f'<tr><td>{header}<pre style="margin-top: 0px; margin-bottom: 0px; '
            f'font-family: monospace; white-space: pre-wrap;">'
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
            parts.append(
                f'<hr style="border: 0; border-top: 1px solid {border_color}; '
                f'margin-top: 10px; margin-bottom: 10px;"/>'
            )
            continue

        h_match = _HEADING_RE.match(line)
        if h_match:
            close_blocks()
            level = len(h_match.group(1))
            sizes = {1: "16px", 2: "15px", 3: "14px", 4: "13px", 5: "12px", 6: "12px"}
            top_margin = "0px" if not parts else "14px"
            text = _format_inline(h_match.group(2), code_bg, accent)
            parts.append(
                f'<p style="font-size: {sizes[level]}; font-weight: bold; '
                f'margin-top: {top_margin}; margin-bottom: 6px;">{text}</p>'
            )
            continue

        if stripped.startswith(">"):
            close_paragraph()
            close_lists()
            quote_lines.append(stripped[1:].lstrip())
            continue
        elif quote_lines:
            close_quote()

        ul_match = _UL_RE.match(line)
        if ul_match:
            push_list_item("ul", _indent_width(ul_match.group(1)), ul_match.group(2))
            continue

        ol_match = _OL_RE.match(line)
        if ol_match:
            push_list_item("ol", _indent_width(ol_match.group(1)), ol_match.group(3))
            continue

        # Continuation line indented inside an active list item
        if list_stack and _indent_width(line[: len(line) - len(line.lstrip(" \t"))]) > list_stack[-1][1]:
            parts.append("<br/>" + _format_inline(stripped, code_bg, accent))
            continue

        if list_stack:
            close_lists()
        paragraph.append(line)

    if in_code:
        flush_code()
    close_blocks()

    # Trim trailing bottom margin on the final paragraph so bubbles stay balanced
    if parts and parts[-1].startswith(f'<p style="{_P_STYLE}">'):
        parts[-1] = parts[-1].replace("margin-bottom: 10px;", "margin-bottom: 0px;", 1)

    return "".join(parts)
