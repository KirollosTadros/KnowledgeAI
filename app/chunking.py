"""Turn a document into chunks, either fixed-size or section-based.

strategy:
  "fixed"   -> sliding word windows (PDF: per page, so every chunk knows its page)
  "section" -> one chunk per section; long sections are split again with word windows
                 .md  : sections start at # headings
                 .pdf : sections come from the PDF bookmarks (table of contents),
                        else from numbered headings like "1.2 Scope" / "Chapter 3"
  "auto"    -> .md: section, .pdf: section if structure is found, .txt: fixed

If section mode finds no structure it falls back to fixed; the returned strategy says
which one was really used.
"""
import io
import re
from dataclasses import dataclass, field

from pypdf import PdfReader

CHUNK_SIZE = 200  # words per chunk (MiniLM reads ~256 tokens, about 180-200 words)
OVERLAP = 50      # words shared between neighbouring chunks so sentences aren't cut in half
STRATEGIES = ("auto", "fixed", "section")

MD_HEADING = re.compile(r"^#{1,6}\s+(.+)$", re.MULTILINE)
NUMBERED_HEADING = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?|chapter\s+\w+|section\s+\w+|part\s+\w+|annex\s+\w+)\s+\S.{0,80}$",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass
class Chunk:
    text: str                 # what gets embedded and returned to the LLM
    meta: dict = field(default_factory=dict)  # section / page_start / page_end (only when known)


def windows(text: str, size: int = CHUNK_SIZE, overlap: int = OVERLAP) -> list[str]:
    """Fixed-size chunking: word windows of `size` words, sliding by size - overlap."""
    words = text.split()
    if not words:
        return []
    step = size - overlap
    return [" ".join(words[i:i + size]) for i in range(0, max(len(words) - overlap, 1), step)]


# ---------- reading ----------

def read_pdf(data: bytes) -> tuple[PdfReader, list[str]]:
    reader = PdfReader(io.BytesIO(data))
    return reader, [page.extract_text() or "" for page in reader.pages]


# ---------- sections ----------

def _flatten_outline(reader: PdfReader, items, out: list[tuple[str, int]]) -> None:
    """Bookmarks are nested lists (chapter -> sub-sections). Flatten to [(title, page_index)]."""
    for item in items:
        if isinstance(item, list):
            _flatten_outline(reader, item, out)
            continue
        try:
            page = reader.get_destination_page_number(item)
        except Exception:
            continue
        title = re.sub(r"\s+", " ", str(item.title)).strip(" ￼")
        if title and page is not None:
            out.append((title, page))


def _pdf_sections(reader: PdfReader, pages: list[str]) -> list[tuple[str, int, int, str]]:
    """Return [(heading, page_start, page_end, text)] for a PDF, or [] if no structure found.

    All pages are joined into one string; we remember where each page starts so any
    position in the text can be mapped back to a page number.
    """
    page_offsets, full, pos = [], [], 0
    for text in pages:
        page_offsets.append(pos)
        full.append(text)
        pos += len(text) + 1
    full_text = "\n".join(full)

    def page_at(offset: int) -> int:
        page = 0
        while page + 1 < len(page_offsets) and page_offsets[page + 1] <= offset:
            page += 1
        return page

    # 1) bookmarks: find each title's position on its page so the split is exact
    starts: list[tuple[int, str]] = []
    outline: list[tuple[str, int]] = []
    try:
        _flatten_outline(reader, reader.outline, outline)
    except Exception:
        outline = []
    for title, page in outline:
        page_start = page_offsets[page] if page < len(page_offsets) else 0
        page_end = page_offsets[page + 1] if page + 1 < len(page_offsets) else len(full_text)
        found = re.search(r"\s+".join(map(re.escape, title.split())), full_text[page_start:page_end], re.IGNORECASE)
        starts.append((page_start + found.start() if found else page_start, title))

    # 2) no bookmarks: numbered headings in the text
    if len(starts) < 2:
        starts = [(m.start(), m.group(0).strip()) for m in NUMBERED_HEADING.finditer(full_text)]
    if len(starts) < 2:
        return []

    starts.sort()
    if starts[0][0] > 0:
        starts.insert(0, (0, "Front matter"))  # cover, title page, contents...

    sections = []
    for i, (start, heading) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else len(full_text)
        body = full_text[start:end].strip()
        if body:
            sections.append((heading, page_at(start) + 1, page_at(max(end - 1, start)) + 1, body))
    return sections


def _md_sections(text: str) -> list[tuple[str, str]]:
    """Return [(heading, text)] split at Markdown headings, or [] if there are fewer than 2."""
    matches = list(MD_HEADING.finditer(text))
    if len(matches) < 2:
        return []
    sections = []
    if text[:matches[0].start()].strip():
        sections.append(("Introduction", text[:matches[0].start()].strip()))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end():end].strip()
        if body:
            sections.append((m.group(1).strip(), body))
    return sections


def _split_section(heading: str, body: str, meta: dict) -> list[Chunk]:
    """A section becomes one chunk, or several if it is long. The heading is kept on every
    piece and embedded with it, so a question that uses the heading's words still finds it."""
    if len(body.split()) <= len(heading.split()) + 3:
        return []  # heading with no text of its own (e.g. a chapter title right before its first sub-section)
    return [Chunk(f"{heading}\n{piece}", {**meta, "section": heading}) for piece in windows(body)]


# ---------- entry point ----------

def chunk_document(filename: str, data: bytes, strategy: str = "auto") -> tuple[list[Chunk], str]:
    """Return (chunks, strategy_used)."""
    if strategy not in STRATEGIES:
        raise ValueError(f"strategy must be one of {STRATEGIES}")
    is_pdf = filename.lower().endswith(".pdf")
    is_md = filename.lower().endswith(".md")
    want_sections = strategy == "section" or (strategy == "auto" and (is_pdf or is_md))

    if is_pdf:
        reader, pages = read_pdf(data)
        if want_sections:
            sections = _pdf_sections(reader, pages)
            if sections:
                chunks = []
                for heading, p_start, p_end, body in sections:
                    chunks += _split_section(heading, body, {"page_start": p_start, "page_end": p_end})
                return chunks, "section"
        # fixed, per page: every chunk knows exactly which page it came from
        chunks = [Chunk(piece, {"page_start": n, "page_end": n})
                  for n, text in enumerate(pages, 1) for piece in windows(text)]
        return chunks, "fixed"

    text = data.decode("utf-8", errors="ignore")
    if want_sections:
        sections = _md_sections(text)
        if sections:
            chunks = []
            for heading, body in sections:
                chunks += _split_section(heading, body, {})
            return chunks, "section"
    return [Chunk(piece) for piece in windows(text)], "fixed"
