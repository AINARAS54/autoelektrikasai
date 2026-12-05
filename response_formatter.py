import re

def clean_telegram_text(text: str) -> str:
    text = text or ""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)

    text = re.sub(r"\([a-zA-Z0-9.-]+\.[a-zA-Z]{2,}[^)]*\)", "", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)
    for bad, good in {
        "nulaužimui": "atstatymui",
        "nulaužimas": "atstatymas",
        "nulaužimą": "atstatymą",
        "nulaužti": "atstatyti",
    }.items():
        text = text.replace(bad, good)
    lines = [x.strip() for x in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    out, blank = [], False
    for line in lines:
        if not line:
            if not blank:
                out.append("")
            blank = True
        else:
            out.append(line)
            blank = False
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()

from html import escape
from html.parser import HTMLParser


def split_telegram_html(text: str, limit: int = 3800) -> list[str]:
    """Split on visible UTF-16 length, preserving balanced Telegram HTML."""
    class Splitter(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack = []
            self.parts = []
            self.buf = []
            self.size = 0
        def flush(self):
            if self.size:
                self.parts.append(''.join(self.buf) + ''.join('</'+tag+'>' for tag, _ in reversed(self.stack)))
            self.buf = [raw for _, raw in self.stack]
            self.size = 0
        def handle_starttag(self, tag, attrs):
            raw = self.get_starttag_text()
            self.stack.append((tag, raw))
            self.buf.append(raw)
        def handle_endtag(self, tag):
            if self.stack and self.stack[-1][0] == tag:
                self.stack.pop()
                self.buf.append('</'+tag+'>')
        def handle_data(self, data):
            for token in re.findall(r'\s+|\S+', data):
                n = len(token.encode('utf-16-le')) // 2
                if self.size and self.size+n > limit:
                    self.flush()
                for ch in token:
                    width = 2 if ord(ch)>0xffff else 1
                    if self.size+width > limit:
                        self.flush()
                    self.buf.append(escape(ch, quote=False))
                    self.size += width
    if limit < 2:
        raise ValueError('limit must be at least 2')
    parser = Splitter()
    parser.feed(text)
    parser.close()
    parser.flush()
    return parser.parts
