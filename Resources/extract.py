"""Extract a title and readable plain text from an HTML string."""

from html.parser import HTMLParser
import re

MAX_TITLE = 200
MAX_TEXT = 8000

_SKIP_TAGS = {
    "script", "style", "nav", "form", "noscript", "template",
    "head", "title", "iframe", "svg",
}
_VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}
_BLOCK_TAGS = {
    "address", "article", "aside", "blockquote", "br", "caption", "dd",
    "details", "div", "dl", "dt", "fieldset", "figcaption", "figure",
    "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li",
    "main", "ol", "p", "pre", "section", "summary", "table", "tbody",
    "td", "tfoot", "th", "thead", "tr", "ul",
}
_SPACES = re.compile(r"\s+")
_HIDDEN_CSS = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)


def _clean(value: str) -> str:
    return _SPACES.sub(" ", value).strip()


def _hidden(tag: str, attrs: dict[str, str]) -> bool:
    return (
        "hidden" in attrs
        or attrs.get("aria-hidden", "").strip().lower() == "true"
        or (tag == "input" and attrs.get("type", "").strip().lower() == "hidden")
        or bool(_HIDDEN_CSS.search(attrs.get("style", "")))
    )


class _Extractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._stack: list[tuple[str, bool]] = []
        self._lines: list[str] = []
        self._buffer: list[str] = []
        self._title_parts: list[str] = []
        self._in_title = False
        self._h1_parts: list[str] = []
        self._in_h1 = False
        self._h1: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): (value or "") for key, value in attrs}
        parent_ignored = self._stack[-1][1] if self._stack else False
        ignored = parent_ignored or tag in _SKIP_TAGS or _hidden(tag, values)

        if tag == "title":
            self._in_title = True
            self._title_parts = []
        if tag == "h1" and not ignored and self._h1 is None:
            self._in_h1 = True
            self._h1_parts = []
        if tag in _BLOCK_TAGS:
            self._flush()
        if tag not in _VOID_TAGS:
            self._stack.append((tag, ignored))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in _VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in _BLOCK_TAGS:
            self._flush()
        if tag == "title":
            self._in_title = False
        if tag == "h1" and self._in_h1:
            self._flush()
            candidate = _clean("".join(self._h1_parts))
            if candidate:
                self._h1 = candidate
            self._in_h1 = False
        self._pop(tag)

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_parts.append(data)
            return
        if self._stack and self._stack[-1][1]:
            return
        if self._in_h1:
            self._h1_parts.append(data)
        self._buffer.append(data)

    def _pop(self, tag: str) -> None:
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] == tag:
                del self._stack[index:]
                return

    def _flush(self) -> None:
        line = _clean("".join(self._buffer))
        self._buffer = []
        if line:
            self._lines.append(line)

    def result(self) -> tuple[str, str]:
        self._flush()
        title = _clean("".join(self._title_parts)) or self._h1 or ""
        title = title[:MAX_TITLE].rstrip()
        text = "\n".join(self._lines)[:MAX_TEXT].rstrip()
        return title, text


def article(html: str) -> tuple[str, str]:
    """Return (title, plain text) for an HTML string, capped at 200 and 8000 chars."""
    parser = _Extractor()
    parser.feed(html)
    parser.close()
    return parser.result()