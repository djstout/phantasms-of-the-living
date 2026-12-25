#!/usr/bin/env python3
"""Typeset the Anamnesis Edition as a PDF: a 6 × 9 inch book with page numbers, running heads, a contents page with
page numbers, and every footnote and index link working inside the PDF.

    python3 scripts/build_pdf.py      # reads the built EPUB, writes build/Phantasms of the Living.pdf

Needs WeasyPrint (brew install weasyprint). It reads the EPUB rather than the OCR, so the PDF always matches the
EPUB: run scripts/build_epub.py first.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EPUB = ROOT / "build" / "Phantasms of the Living.epub"
OUT = ROOT / "build" / "Phantasms of the Living.pdf"

PRINT_CSS = """
@page {
  size: 6in 9in;
  margin: 0.8in 0.7in 0.85in 0.7in;
  @top-center {
    content: string(chapter);
    font-size: 7.5pt; letter-spacing: 0.12em; text-transform: uppercase; color: #8b6324;
  }
  @bottom-center { content: counter(page); font-size: 9pt; }
}
@page cover { margin: 0; @top-center { content: none } @bottom-center { content: none } }
@page front { @top-center { content: none } @bottom-center { content: none } }
@page :blank { @top-center { content: none } @bottom-center { content: none } }

html { font-family: "Iowan Old Style", "Palatino", "Georgia", serif; font-size: 10.5pt; }
body { padding: 0; margin: 0; }
section.chapter { page-break-before: always; }
section.cover-page { page: cover; }
section.front { page: front; }
.chapter-header h1, .chapter-header .chapter-title, .part-header.solo .part-title { string-set: chapter content(); bookmark-level: 1; }
h2, h3, h4 { bookmark-level: none; }
.cover-page img { display: block; width: 6in; height: 9in; object-fit: cover; }
.frontispiece-page { page-break-before: always; text-align: center; }
.frontispiece-page img { display: block; margin: 0.2in auto 0.15in auto; max-height: 6.3in; max-width: 100%; width: auto; }

/* the contents gets page numbers */
.toc-list a::after { content: leader('.') " " target-counter(attr(href), page); }
.toc-list a { text-decoration: none; }
.toc-list li { list-style: none; }
.toc-pg { display: none; }
.toc-sub a::after { content: ", " target-counter(attr(href), page); }
.toc-orig { display: none; }
.toc-sub { text-align: left; overflow-wrap: normal; word-break: normal; hyphens: manual; }

.figure { page-break-inside: avoid; }
.figure img { max-width: 100%; max-height: 6.2in; }
a { color: #1f4b82; text-decoration: none; }
aside.footnote { font-size: 0.85em; }
.figure img { max-height: 4.2in; }
.az-bar { font-size: 8pt; line-height: 1.6; }
"""


def body_of(x):
    return x[x.index(">", x.index("<body")) + 1:x.rindex("</body>")]


def main():
    if not shutil.which("weasyprint"):
        sys.exit("WeasyPrint isn't installed: brew install weasyprint")
    work = Path(tempfile.mkdtemp(prefix="aewt-pdf-"))
    with zipfile.ZipFile(EPUB) as z:
        z.extractall(work)
    oebps = work / "OEBPS"
    opf = (oebps / "package.opf").read_text(encoding="utf-8")
    items = dict((m.group(1), m.group(2)) for m in re.finditer(r'<item\b[^>]*\bid="([^"]+)"[^>]*\bhref="([^"]+)"', opf))
    files = [items[i] for i in re.findall(r'<itemref idref="([^"]+)"', opf)]

    def stem(f):
        return Path(f).stem

    def fix_links(x, here):
        # ids need only be unique within a chapter file: prefix them with the file's name
        x = re.sub(r'\sid="([^"]+)"', lambda m: f' id="{here}--{m.group(1)}"', x)

        def href(m):
            target = m.group(1)
            if re.match(r'^[a-z]+:', target):
                return m.group(0)
            f, _, frag = target.partition("#")
            f = stem(f) if f else here
            return f'href="#{f}--{frag}"' if frag else f'href="#{f}"'
        return re.sub(r'(?<![:\w])href="([^"]+)"', href, x)

    sections = []
    for f in files:
        here = stem(f)
        if here == "cover":
            sections.append('<section class="cover-page" id="cover"><img src="images/cover.jpg" alt="Cover"/></section>')
            continue
        if here == "nav":
            continue
        b = fix_links(body_of((oebps / f).read_text(encoding="utf-8")), here)
        b = re.sub(r'\bTap (any|a|the)\b', r'Click \1', b).replace(" tap ", " click ")
        cls = "chapter front" if here == "title" else "chapter"
        sections.append(f'<section class="{cls}" id="{here}">{b}</section>')

    css = (oebps / "style.css").read_text(encoding="utf-8")
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>Phantasms of the Living</title>
<meta name="author" content="Edmund Gurney, Frederic W. H. Myers and Frank Podmore"/>
<meta name="description" content="First edition (1886), both volumes, Anamnesis Edition"/>
<style>{css}</style><style>{PRINT_CSS}</style></head>
<body>
{chr(10).join(sections)}
</body></html>"""
    src = oebps / "book.html"
    src.write_text(doc, encoding="utf-8")
    OUT.unlink(missing_ok=True)
    subprocess.run(["weasyprint", "--quiet", "--optimize-images", str(src), str(OUT)], check=True)
    shutil.rmtree(work)
    info = subprocess.run(["pdfinfo", str(OUT)], capture_output=True, text=True).stdout if shutil.which("pdfinfo") else ""
    pages = re.search(r'Pages:\s+(\d+)', info)
    print(f"Wrote {OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e6:.1f} MB" + (f", {int(pages.group(1)):,} pages" if pages else ""))


if __name__ == "__main__":
    main()
