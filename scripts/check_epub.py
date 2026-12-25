#!/usr/bin/env python3
"""Check a build: structure, links, footnotes, figures, page markers, and leftovers from the OCR.

    python3 scripts/check_epub.py                     # checks build/Phantasms of the Living.epub
    python3 scripts/check_epub.py --show split_para   # lists the cases of one check

Exits with 1 if anything structural is wrong or any leftover count is above zero.
"""
import html
import posixpath
import io
import re
import sys
import zipfile
from pathlib import Path
from xml.dom import minidom

from PIL import Image

DEFAULT = Path(__file__).resolve().parent.parent / "build" / "Phantasms of the Living.epub"


def plain(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def baseline_rgb(data):
    im = Image.open(io.BytesIO(data))
    return im.mode == "RGB" and not im.info.get("progressive") and not im.info.get("progression")


def main():
    args = sys.argv[1:]
    show = None
    if "--show" in args:
        i = args.index("--show")
        show = args[i + 1]
        del args[i:i + 2]
    epub = Path(args[0]) if args else DEFAULT
    z = zipfile.ZipFile(epub)
    names = z.namelist()
    files = {n: z.read(n).decode("utf-8") for n in names if n.endswith((".xhtml", ".opf"))}
    text_files = {n: t for n, t in files.items() if n.endswith(".xhtml") and not n.endswith("nav.xhtml")}

    ok_mimetype = names[0] == "mimetype" and z.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
    ids, xml_errors = {}, 0
    for n, t in files.items():
        try:
            d = minidom.parseString(t.encode("utf-8"))
            ids[n] = {e.getAttribute("id") for e in d.getElementsByTagName("*") if e.getAttribute("id")}
        except Exception as e:
            xml_errors += 1
            print(f"  XML error in {n}: {e}")

    broken, used_images = [], set()
    for n, t in files.items():
        if not n.endswith(".xhtml"):
            continue
        for ref in re.findall(r'\b(?:href|src)="([^"]+)"', t):
            if re.match(r"[a-z]+:", ref):
                continue
            path, _, frag = ref.partition("#")
            target = posixpath.normpath(posixpath.join(posixpath.dirname(n), path)) if path else n
            if target.startswith("OEBPS/images/"):
                used_images.add(target)
            if target not in names or (frag and frag not in ids.get(target, set())):
                broken.append((n, ref))
    unused_images = sorted({n for n in names if n.startswith("OEBPS/images/")} - used_images)

    refs = notes = 0
    unpaired = []
    for n, t in text_files.items():
        r = re.findall(r'id="fnref-(\d+)"', t)
        o = re.findall(r'id="fn-(\d+)"', t)
        refs += len(r)
        notes += len(o)
        if sorted(r) != sorted(o):
            unpaired.append(n)

    paras = []
    for n, t in text_files.items():
        if n.endswith(("table.xhtml", "title.xhtml", "contents.xhtml", "epigraphs.xhtml", "dedication.xhtml", "about.xhtml")):
            continue
        t = re.sub(r'<div class="amulet".*?</div>', "", t, flags=re.S)          # Pascal's amulet: lines, not paragraphs
        t = re.sub(r"</table>\s*</div>\s*<p", '</table></div><p class="after-table"', t)
        for cls, p in re.findall(r'<p( class="[^"]*")?>(.*?)</p>', t, re.S):
            paras.append((n, cls or "", plain(re.sub(r'<a class="fn-[^"]*"[^>]*>.*?</a>', "", p))))
    body = [p for _, c, p in paras if "figure" not in c and "scene-break" not in c]

    problems = {
        # an OCR or maths leftover
        "raw_markup": [p for p in body if re.search(r"\$(?!\d)|\\[a-z]+|<|>|\|", p)],
        # a running title or chapter number left in the text
        "running_head": [p for p in body if re.fullmatch(r"(\d+ )?PROCESS AND REALITY( \d+)?", p, re.I)],
        # a straight quotation mark the typesetting missed
        "straight_quote": [p for p in body if re.search(r"[\"']", p)],
        # a quotation mark between two letters ("the“word")
        # M‘Dougall: the printer's turned comma for Mc, before a capital
        "glued_quote": [p for p in body if re.search(r"[a-z][“‘][a-z]|[a-z]”[a-z]", re.sub(r"\bM‘(?=[A-Z])", "Mc", p),
                                                     re.I)],
        # a word still broken by a line-end hyphen ("con- sideration")
        "broken_hyphen": [p for p in body if re.search(r"[a-z]- (?!or |and |to )[a-z]", p)],
        # an asterisk that should have been a footnote link
        "stray_asterisk": [p for p in body if re.search(r"\*(?!\d+\.\d)", p)],   # *110.643 is printed
        # a paragraph that ends mid-sentence, followed by one starting in lower case: split at a page end
        "split_para": [f"{a[:80]} … | {b[:60]}" for (fa, ca, a), (fb, cb, b) in zip(paras, paras[1:])
                       if fa == fb and "figure" not in ca + cb and "scene-break" not in ca + cb and "display" not in ca
                       and "line" not in ca + cb and "after-table" not in cb and "cont" not in cb and "idx-" not in ca + cb
                       and re.search(r"[a-z,]$", a) and re.match(r"[a-z]", b)],     # Greek verse runs on by its lines
        "unused_images": unused_images,
        # KOReader shows a grey-scale or progressive JPEG as a blank box: baseline RGB only
        "image_not_rgb": [n for n in names if n.startswith("OEBPS/images/") and not baseline_rgb(z.read(n))],
        "unpaired_footnotes": unpaired,
    }

    all_text = "\n".join(text_files.values())
    print(f"{epub.name}: {len(names)} files, {epub.stat().st_size / 1e6:.2f} MB")
    print(f"  mimetype first and stored : {'yes' if ok_mimetype else 'NO'}")
    print(f"  XML errors                : {xml_errors}")
    print(f"  broken internal links     : {len(broken)}")
    for n, ref in broken[:15]:
        print(f"      {n} -> {ref}")
    print(f"  books, chapters           : {sum(1 for n in text_files if re.search(r'/book\d[.]xhtml$', n))}, "
          f"{sum(1 for n in text_files if re.search(r'/b\dch\d+[.]xhtml$', n))}")
    print(f"  figures                   : {len(re.findall(r'class="figure[ "]', all_text))}")
    print(f"  footnotes                 : {notes} (markers {refs})")
    print(f"  page markers              : {all_text.count('epub:type=\"pagebreak\"')}")
    print("  leftovers:")
    total = 0
    for k, v in problems.items():
        total += len(v)
        print(f"    {k:<22}: {len(v)}")
    if show:
        if show not in problems:
            sys.exit(f"--show takes one of: {', '.join(problems)}")
        for item in problems[show][:40]:
            print("      ·", item[:220])
    return 0 if ok_mimetype and not xml_errors and not broken and total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
