"""Gets the text out of a document: .txt, .md, .html, .pdf, .docx and .epub.

library.py runs this file as a program of its own. A broken or malicious file can then only end
that program, its memory is free again afterwards, and Digit keeps moving while a long PDF is read.

    python -I documents.py FILE

It prints JSON lines: {"at": 12, "of": 300} on the way, and at the end the result, which has
"title", "author", "pages", "sections" and "code" (examples in Python), or a "problem" that Digit can tell the user.
Nothing in a document is ever run or opened, and no address in it is visited.
"""
import json
import os
import re
import sys
import zipfile
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import unquote
from xml.etree import ElementTree

TEXT = (".txt", ".text", ".md", ".markdown", ".rst", ".log", ".csv")
WEB = (".html", ".htm", ".xhtml")
KINDS = (*TEXT, *WEB, ".pdf", ".docx", ".epub")

BIGGEST_FILE = 200_000_000
BIGGEST_PART = 60_000_000 # Of an unpacked .docx or .epub
MOST_CHARACTERS = 4_000_000 # More than War and Peace
MOST_PAGES = 5000


class Problem(Exception):
    """Why a file can't be read, in words for the user."""


def tell(**what):
    sys.stdout.buffer.write(json.dumps(what).encode() + b"\n")
    sys.stdout.buffer.flush()


def tidy(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00ad", "").replace("\u00a0", " ").replace("\0", "")
    text = "".join(c for c in text if c >= " " or c in "\n\t")
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()


# --- Examples of Python code, for Digit's playground ---

MOST_EXAMPLES = 400
CODE_LINE = re.compile(r"\s*(?:(?:def|class|for|while|if|elif|with|try|except|else|finally)\b.*:\s*(?:#.*)?$|(?:import|from|return|print|raise|break|continue|pass|global|assert|del|yield)\b|[@#)\]}]|[A-Za-z_][\w.]*(?:\[[^\]]*\])?(?:\s*,\s*\w+)*\s*(?:[-+*/%|&]|//|\*\*)?=(?!=)\s*\S|[A-Za-z_][\w.]*\(.*\)\s*(?:#.*)?$|[\"'\[({].*[,\])}\"']\s*$)")
examples = [] # Of this document: {"about": the words before it, "code", "page"}


def works(code):
    """Whether this is Python. It is only parsed, never run."""
    import ast
    import warnings
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return bool(ast.parse(code).body)
    except (SyntaxError, ValueError, RecursionError, MemoryError): return False


def find_code(text, page=0):
    """Collects the programs in a text that still has its lines and spaces."""
    text = text.replace("\r\n", "\n").replace("\u00a0", " ").replace("\t", "    ").translate({0x201c: '"', 0x201d: '"', 0x2018: "'", 0x2019: "'", 0x2212: "-"})
    lines, at, before = text.split("\n"), 0, ""
    while at < len(lines) and len(examples) < MOST_EXAMPLES:
        strip = lambda line: re.sub(r"^\s{0,8}\d{1,3}(?: |$)", "", line) if numbered else re.sub(r"^\s*(?:>>>|\.\.\.) ?", "", line) if prompted else line
        numbered, prompted = bool(re.match(r"\s{0,8}1 +\S", lines[at]) and at + 1 < len(lines) and re.match(r"\s{0,8}2(?: |$)", lines[at + 1])), lines[at].lstrip().startswith(">>>")
        if not CODE_LINE.match(strip(lines[at])):
            if len(lines[at].split()) > 2: before = lines[at].strip()
            at += 1
            continue
        end, indent = at, len(strip(lines[at])) - len(strip(lines[at]).lstrip())
        while end < len(lines) and end - at < 80:
            line = strip(lines[end])
            if prompted and not re.match(r"\s*(?:>>>|\.\.\.)", lines[end]): break
            if line.strip() and not CODE_LINE.match(line) and len(line) - len(line.lstrip()) <= indent: break
            end += 1
        block = [strip(line).rstrip() for line in lines[at:end]]
        for cut in range(min(6, len(block))): # The last lines may be text again
            some = block[:len(block) - cut]
            code = "\n".join(line[indent:] if not line[:indent].strip() else line for line in some).strip("\n")
            if sum(bool(line.strip()) for line in some) >= 3 and 40 < len(code) < 2500 and re.search(r"\b(?:print|def|for|while|import)\b", code) and works(code):
                examples.append({"about": before[:160], "code": code, "page": page})
                break
        at = max(end, at + 1)


# --- Plain text ---

def read_text(path):
    data = open(path, "rb").read(BIGGEST_PART)
    if data.startswith((b"\xff\xfe", b"\xfe\xff")): return data.decode("utf-16", "replace")
    if b"\0" in data[:4000]: raise Problem("That isn't text inside, so I can't make sense of it.")
    try: return data.decode("utf-8-sig")
    except UnicodeDecodeError: return data.decode("cp1252", "replace")


def plain(path):
    text = read_text(path)
    find_code(text)
    text = tidy(text)
    title = author = ""
    # Books from Project Gutenberg have their license around the text
    start = re.search(r"^\*\*\* ?START OF .*?\*\*\*\s*$", text, re.MULTILINE | re.DOTALL)
    if start:
        for name, words in re.findall(r"^(Title|Author): (.+)$", text[:start.start()], re.MULTILINE):
            if name == "Title": title = title or words.strip()
            else: author = author or words.strip()
        end = re.search(r"^\*\*\* ?END OF ", text, re.MULTILINE)
        text = re.sub(r"^\s*Produced by .+?\n\s*\n", "", text[start.end():end.start() if end else len(text)], flags=re.DOTALL)
    # Lines of a fixed width are one paragraph
    lines = text.split("\n")
    long = sorted(len(line) for line in lines if line.strip())
    if long and 40 < long[len(long) * 9 // 10] < 100: text = re.sub(r"(?<=[^\n]{40})\n(?=[^\s\n#*•-])", " ", text)
    if not path.lower().endswith((".md", ".markdown")): return title, author, [("", 0, text)]
    heading = re.search(r"^# +(.+)$", text, re.MULTILINE)
    parts = re.split(r"^#{1,3} +(.+)$", text, flags=re.MULTILINE)
    return title or (heading[1].strip("# ") if heading else ""), author, [("", 0, parts[0])] + [(name.strip("# "), 0, part) for name, part in zip(parts[1::2], parts[2::2])]


# --- Web pages, and the pages of an .epub ---

class Page(HTMLParser):
    BREAKS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "section", "article", "pre", "dt", "dd"}
    SKIPS = {"script", "style", "svg", "noscript", "nav", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.title, self.heading, self.skipping, self.inside = [], "", "", 0, ""

    def handle_starttag(self, tag, attributes):
        if tag in self.SKIPS: self.skipping += 1
        if tag in self.BREAKS: self.parts.append("\n" if tag in ("br", "li", "tr") else "\n\n")
        if tag == "title" or tag in ("h1", "h2") and not self.heading.strip(): self.inside = tag

    def handle_endtag(self, tag):
        if tag in self.SKIPS: self.skipping = max(0, self.skipping - 1)
        if tag in self.BREAKS: self.parts.append("\n\n" if tag not in ("li", "tr", "br") else "")
        if tag == self.inside: self.inside = ""

    def handle_data(self, data):
        if self.skipping: return
        if self.inside == "title":
            self.title += data
            return
        if self.inside: self.heading += data + " "
        self.parts.append(re.sub(r"\s+", " ", data))


def read_page(text):
    page = Page()
    page.feed(text)
    return page, tidy(re.sub(r" *\n *", "\n", "".join(page.parts)))


def find_web_code(source):
    import html
    for block in re.findall(r"<pre\b[^>]*>(.*?)</pre>", source, re.DOTALL | re.IGNORECASE):
        find_code(html.unescape(re.sub(r"<[^>]*>", "", re.sub(r"<br\s*/?>", "\n", block))))


def web(path):
    source = read_text(path)
    find_web_code(source)
    page, text = read_page(source)
    return " ".join(page.title.split()), "", [("", 0, text)]


# --- .docx and .epub are .zip files with XML inside ---

def part_of(archive, name):
    try: about = archive.getinfo(name)
    except KeyError: raise Problem("Something is missing in that file. It may be damaged.")
    if about.file_size > BIGGEST_PART: raise Problem("That file is too big for me when it's unpacked.")
    with archive.open(about) as f: return f.read(BIGGEST_PART)


def xml_of(archive, name):
    data = part_of(archive, name)
    if b"<!ENTITY" in data: raise Problem("That file is built in a way that I don't trust, so I left it alone.")
    return ElementTree.fromstring(data)


def bare(element):
    return element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""


def about_document(archive, name):
    title = author = ""
    if name in archive.namelist():
        for each in xml_of(archive, name).iter():
            if bare(each) == "title": title = title or (each.text or "").strip()
            if bare(each) == "creator": author = author or (each.text or "").strip()
    return title, author


def word(path):
    with zipfile.ZipFile(path) as archive:
        if "word/document.xml" not in archive.namelist():
            raise Problem("That Word file has a password, or it isn't one. I can't open it.")
        title, author = about_document(archive, "docProps/core.xml")
        body = next((e for e in xml_of(archive, "word/document.xml") if bare(e) == "body"), [])
        sections, lines = [], []
        name = ""
        for block in body:
            if bare(block) == "tbl":
                lines += [" | ".join("".join(t.text or "" for t in cell.iter() if bare(t) == "t").strip() for cell in row if bare(cell) == "tc") for row in block if bare(row) == "tr"]
                continue
            for paragraph in ([block] if bare(block) == "p" else [p for p in block.iter() if bare(p) == "p"]):
                text = "".join({"t": e.text or "", "tab": "\t", "br": "\n"}.get(bare(e), "") for e in paragraph.iter())
                style = next((v for e in paragraph.iter() if bare(e) == "pStyle" for k, v in e.attrib.items() if k.endswith("val")), "")
                if re.fullmatch(r"(?:heading|berschrift|titre|titolo)\s?[12]", style, re.IGNORECASE) and text.strip():
                    sections.append((name, 0, "\n\n".join(lines)))
                    name, lines = text.strip(), []
                if style.lower() == "title": title = title or text.strip()
                lines.append(text)
        return title, author, sections + [(name, 0, "\n\n".join(lines))]


def ebook(path):
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        try: package = next(e.attrib["full-path"] for e in xml_of(archive, "META-INF/container.xml").iter() if bare(e) == "rootfile")
        except StopIteration: raise Problem("That e-book is damaged. I can't find its pages.")
        if "META-INF/encryption.xml" in names and "META-INF/rights.xml" in names or "META-INF/sinf.xml" in names:
            raise Problem("That e-book is locked by the shop it came from, so I can't read it.")
        root = xml_of(archive, package)
        title, author = about_document(archive, package)
        pages = {e.attrib.get("id"): e.attrib for e in root.iter() if bare(e) == "item"}
        order = [e.attrib.get("idref") for e in root.iter() if bare(e) == "itemref"]
        sections, folder = [], PurePosixPath(package).parent
        for i, each in enumerate(order):
            about = pages.get(each, {})
            if "html" not in about.get("media-type", "") or "nav" in about.get("properties", ""): continue
            name = os.path.normpath(str(folder / unquote(about["href"]))).replace("\\", "/")
            if name not in names: continue
            source = part_of(archive, name).decode("utf-8", "replace")
            find_web_code(source)
            page, text = read_page(source)
            sections.append((" ".join(page.heading.split())[:120], 0, text))
            if i % 10 == 0: tell(at=i, of=len(order))
        if sum(len(s[2]) for s in sections) > 500 and "*** START OF" in sections[0][2][:5000]:
            sections[0] = (sections[0][0], 0, sections[0][2].split("***")[-1])
        if sections and "END OF THE PROJECT GUTENBERG" in sections[-1][2].upper(): # Its license
            sections[-1] = (*sections[-1][:2], re.split(r"\*\*\* ?END OF|\bEND OF THE PROJECT GUTENBERG", sections[-1][2])[0])
        return title, author, sections


# --- .pdf ---

def join_lines(text):
    """A PDF has only lines. Those that go on belong together."""
    text = re.sub(r"(?<=[a-zà-ÿ])-\n(?=[a-zà-ÿ])", "", text)
    return re.sub(r"(?<![.!?:\n])\n(?=[a-zà-ÿ0-9(\"“'‘])", " ", text)


def without_repeats(pages):
    """Leaves out what is at the top or bottom of most pages, such as the name of the chapter and the page's number."""
    def key(line): return re.sub(r"\d+", "#", line.strip().lower())
    counts = {}
    for page in pages:
        lines = [line for line in page.split("\n") if line.strip()]
        for line in {key(line) for line in lines[:2] + lines[-2:]}: counts[line] = counts.get(line, 0) + 1
    often = {line for line, n in counts.items() if n > max(3, len(pages) * 0.3)}
    clean = []
    for page in pages:
        lines = [line for line in page.split("\n") if line.strip()]
        clean.append("\n".join(line for i, line in enumerate(lines) if not ((i < 2 or i >= len(lines) - 2) and (key(line) in often or key(line) == "#"))))
    return clean


def pdf(path):
    import logging
    logging.disable(logging.CRITICAL)
    import pypdf
    reader = pypdf.PdfReader(path)
    if reader.is_encrypted and not reader.decrypt(""):
        raise Problem("That PDF has a password. Save a copy without one, and I'll read that.")
    about = reader.metadata or {}
    title, author = (str(about.get(name) or "").strip() for name in ("/Title", "/Author"))
    texts, total, length = [], len(reader.pages), 0
    for i in range(min(total, MOST_PAGES)):
        try: text = tidy(reader.pages[i].extract_text() or "")
        except Exception: text = "" # One broken page isn't a broken book
        if re.search(r"\bprint ?\(|\bdef \w+\(|^\s*import \w+", text, re.MULTILINE):
            try: find_code(reader.pages[i].extract_text(extraction_mode="layout") or "", i + 1) # With the spaces at the start of a line
            except Exception: pass
        texts.append(text)
        length += len(text)
        if i % 5 == 0: tell(at=i, of=total)
        if length > MOST_CHARACTERS: break
    if length < 40 * min(3, max(1, total)) and length < 25 * total:
        raise Problem("That PDF is only pictures of pages, without real text in it. I can't read those yet.")
    return title, author, [("", i + 1, join_lines(text)) for i, text in enumerate(without_repeats(texts))]


# --- All of them ---

def read(path):
    kind = os.path.splitext(path)[1].lower()
    if kind not in KINDS: raise Problem("I can't read that kind of file.")
    size = os.path.getsize(path)
    if not size: raise Problem("That file is empty.")
    if size > BIGGEST_FILE: raise Problem("That file is too big for me.")
    way = plain if kind in TEXT else web if kind in WEB else {".pdf": pdf, ".docx": word, ".epub": ebook}[kind]
    title, author, sections = way(path)
    found, length = [], 0
    for name, page, text in sections:
        text = tidy(text)[:MOST_CHARACTERS - length]
        length += len(text)
        if text: found.append({"name": name[:120], "page": page, "text": text})
    if not length: raise Problem("I opened it, but there's no text in it.")
    return {"title": " ".join(title.split())[:150], "author": " ".join(author.split())[:100], "pages": max(s["page"] for s in found), "cut": length >= MOST_CHARACTERS, "sections": found, "code": examples}


if __name__ == "__main__":
    try: tell(**read(sys.argv[1]))
    except Problem as e: tell(problem=str(e))
    except (PermissionError, FileNotFoundError): tell(problem="Windows doesn't let me open that file. Is another program using it?" if os.name == "nt" else "I'm not allowed to open that file.")
    except MemoryError: tell(problem="That file is too big for me.")
    except Exception as e: tell(problem="That file is damaged, or it isn't what its name says. I couldn't open it.", detail=f"{type(e).__name__}: {e}"[:300])
