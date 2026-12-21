"""Turn the mirrored daily notes into chunks for the course_notes collection.

Each lesson is split at its h2/h3 headings. A section that is too long is split between
blocks (paragraphs, tables, code), and code stays with the paragraph that introduces it.
Quizzes, practice tasks, their answers and the source lists are left out.
"""

import hashlib
import re
from html.parser import HTMLParser

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src import config

SITE_DIR = config.ROOT / "notes" / "site"
SITE_URL = "https://2494-gen-ai-cn.github.io/training/"


class _Lesson(HTMLParser):
    """Collects (h2, h3, [blocks]) from a page's <article>."""

    SKIP_TAGS = {"script", "style", "svg", "button", "nav", "aside", "h1"}
    SKIP_CLASSES = {"cite", "tag", "k", "meta", "ix-legend", "ix-task", "ix-predict", "check", "practice", "reading-sources"}
    SKIP_IDS = {"quiz", "practice"}
    BLOCKS = {"p", "ul", "ol", "table", "div", "section", "details", "summary"}

    def __init__(self):
        super().__init__()
        self.sections = [("Overview", "", [])]
        self.title = ""
        self.buffer: list[str] = []
        self.skip_tag, self.skip_depth = None, 0
        self.in_article = self.in_title = self.in_pre = False
        self.heading = None

    def flush(self):
        text = "".join(self.buffer)
        text = text.strip("\n").rstrip() if self.in_pre else re.sub(r" ?\n ?", "\n", re.sub(r"[ \t]+", " ", text)).strip()
        self.buffer = []
        if text:
            self.sections[-1][2].append(f"```\n{text}\n```" if self.in_pre else text)

    def handle_starttag(self, tag, attrs):
        if self.skip_tag:
            self.skip_depth += tag == self.skip_tag
            return
        attrs = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "article":
            self.in_article = True
        elif self.in_article:
            classes = set((attrs.get("class") or "").split())
            if tag in self.SKIP_TAGS or classes & self.SKIP_CLASSES or attrs.get("id") in self.SKIP_IDS:
                if tag in self.BLOCKS:
                    self.flush()
                self.skip_tag, self.skip_depth = tag, 1
            elif tag in ("h2", "h3"):
                self.flush()
                self.heading = tag
            elif tag == "pre":
                self.flush()
                self.in_pre = True
            elif tag in self.BLOCKS:
                self.flush()
            elif tag == "li":
                self.buffer.append("\n- ")
            elif tag == "tr":
                self.buffer.append("\n")
            elif tag in ("td", "th"):
                self.buffer.append(" | ")

    def handle_endtag(self, tag):
        if self.skip_tag:
            self.skip_depth -= tag == self.skip_tag
            if not self.skip_depth:
                self.skip_tag = None
        elif tag == "title":
            self.in_title = False
        elif tag == self.heading:
            text = " ".join("".join(self.buffer).split())
            self.buffer, self.heading = [], None
            self.sections.append((text, "", []) if tag == "h2" else (self.sections[-1][0], text, []))
        elif tag == "pre":
            self.flush()
            self.in_pre = False
        elif tag == "article":
            self.flush()
            self.in_article = False
        elif tag in self.BLOCKS:
            self.flush()

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif self.in_article and not self.skip_tag:
            # Outside code, the file's own line breaks mean nothing.
            self.buffer.append(data if self.in_pre else re.sub(r"\s+", " ", data))


def pack(blocks: list[str], size: int) -> list[str]:
    """Join blocks into pieces of about ``size`` characters without parting code from its lead-in."""
    by_size = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=config.NOTES_CHUNK_OVERLAP)
    pieces: list[list[str]] = [[]]
    for block in blocks:
        for part in by_size.split_text(block) if len(block) > size else [block]:
            current = pieces[-1]
            if current and sum(map(len, current)) + len(part) > size:
                lead_in = current[-1] if part.startswith("```") and not current[-1].startswith("```") else None
                pieces.append([lead_in] if lead_in and len(lead_in) <= size // 2 else [])
            pieces[-1].append(part)
    return ["\n\n".join(p) for p in pieces if p]


def load_notes_chunks() -> list[Document]:
    chunks: list[Document] = []
    for path in sorted(SITE_DIR.glob("weeks/*/*.html")):
        week, day = re.search(r"week-(\d+)/day-(\d+)", path.as_posix()).groups()
        doc_id = f"NOTE-W{week}D{day}"
        lesson = _Lesson()
        lesson.feed(path.read_text(encoding="utf-8"))
        title = lesson.title.split(" | 2494")[0].strip()
        index = 0
        for h2, h3, blocks in lesson.sections:
            if h2 == "Check yourself":  # only the introduction to the quiz is left
                continue
            section = f"{h2} > {h3}" if h3 else h2
            for piece in pack(blocks, config.NOTES_CHUNK_SIZE):
                content = f"{title} — {section}\n{piece}"
                chunks.append(
                    Document(
                        page_content=content,
                        metadata={
                            "doc_id": doc_id,
                            "title": title,
                            "doc_type": "notes",
                            "category": "daily_notes",
                            "week": str(int(week)),
                            "source": SITE_URL + path.relative_to(SITE_DIR).as_posix(),
                            "section": section,
                            "chunk_index": index,
                            "chunk_id": f"{doc_id}::chunk-{index}",
                            "content_hash": hashlib.sha256(content.encode()).hexdigest()[:16],
                        },
                    )
                )
                index += 1
    return chunks
