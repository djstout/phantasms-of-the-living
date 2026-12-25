#!/usr/bin/env python3
"""Build everything and publish it as a GitHub release.

    python3 scripts/make_release.py notes.md            # check, then ask before publishing
    python3 scripts/make_release.py notes.md --dry-run  # build and check only

The release is named after the edition number in scripts/build_epub.py (EDITION = "1.3" makes the tag v1.3 and the
title "Anamnesis Edition 1.3"), so the number printed inside the book and the release always match: to make a new
release, raise EDITION, rebuild, commit and push, then run this.

It rebuilds the EPUB, the PDF and the Kindle MOBI, runs check_epub.py and EPUBCheck, and stops if anything fails, if
the tag exists already, or if the working tree differs from what is committed and
pushed (the release is tagged at the pushed main). Then it attaches the files under the names the README's download
links use (Phantasms.of.the.Living.epub, Phantasms.of.the.Living.pdf, Phantasms.of.the.Living.mobi).

The notes file is the release description, in Markdown. Its "Files" list should give the PDF's page count, which this
script prints.

Needs the GitHub CLI (`gh`, signed in), epubcheck, weasyprint and Calibre (`brew install gh epubcheck
weasyprint` and `brew install --cask calibre`).
"""
import io
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
NAME = "Phantasms of the Living"            # build/NAME.epub
ASSET = "Phantasms.of.the.Living"          # the file names on the release
STEPS = []                              # scripts that write committed files, run after the EPUB is built
WORKLISTS = []                          # proofreading lists whose disagreements must be at zero
EXTRA = []                      # further build files attached to the release, by extension


def run(*cmd, capture=False):
    print("$", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=ROOT, capture_output=capture, text=True)
    if r.returncode:
        sys.exit(f"failed: {' '.join(cmd)}\n{(r.stdout or '') + (r.stderr or '') if capture else ''}")
    return r.stdout if capture else ""


def ebook_convert():
    """Calibre's converter: on the PATH, or inside the Mac app."""
    found = shutil.which("ebook-convert")
    app = Path("/Applications/calibre.app/Contents/MacOS/ebook-convert")
    if found or app.exists():
        return found or str(app)
    sys.exit("the Kindle MOBI needs Calibre's ebook-convert (brew install --cask calibre)")


def edition():
    m = re.search(r'^EDITION, EDITION_YEAR, EDITOR = "([^"]+)"', (ROOT / "scripts" / "build_epub.py").read_text(), re.M)
    if not m:
        sys.exit("no EDITION in scripts/build_epub.py")
    return m.group(1)


def same_epub(path, committed):
    """The two EPUBs hold the same files, the build time apart."""
    def contents(z):
        return {n: re.sub(rb'<meta property="dcterms:modified">[^<]*</meta>', b"", z.read(n)) for n in z.namelist()}
    with zipfile.ZipFile(path) as new, zipfile.ZipFile(io.BytesIO(committed)) as old:
        return contents(new) == contents(old)


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = "--dry-run" in sys.argv
    if len(args) != 1:
        sys.exit(__doc__)
    notes = args[0]
    if not Path(notes).is_file():
        sys.exit(f"no notes file: {notes}")
    number = edition()
    tag, title = f"v{number}", f"Anamnesis Edition {number}"
    if subprocess.run(["gh", "release", "view", tag], cwd=ROOT, capture_output=True).returncode == 0:
        message = f"{tag} is released already: raise EDITION in scripts/build_epub.py for a new release"
        if not dry:
            sys.exit(message)
        print(f"warning: {message}")

    run("python3", "scripts/build_epub.py")
    check = run("python3", "scripts/check_epub.py", capture=True)
    print(check)
    if re.search(r"^\s*(XML errors|broken internal links)\s*: [1-9]|^    \w+\s+: [1-9]", check, re.M):
        sys.exit("check_epub.py found problems")       # the leftovers it counts must all be at zero
    run("epubcheck", f"build/{NAME}.epub")
    for step in STEPS:
        run("python3", f"scripts/{step}")
    for wl in WORKLISTS:
        # only the disagreements: "missing" and "only in the edition" are mostly text the edition moves on purpose
        # (a comment joined up over the page, a footnote given whole), and are read through rather than zeroed
        counts = re.findall(r"^- Both readings disagree[^*]*\*\*(\d+)\*\*", (ROOT / wl).read_text(), re.M)
        if any(int(c) for c in counts):
            sys.exit(f"{wl} is not at zero: {counts}")
    pdf = run("python3", "scripts/build_pdf.py", capture=True)
    print(pdf.strip().splitlines()[-1])

    # the Kindle file: a joint MOBI (old MOBI and KF8 in one), which a Kindle's browser downloads; Kindles since
    # 2011 read its KF8 part, so it keeps the EPUB's layout, links and notes
    run(ebook_convert(), f"build/{NAME}.epub", f"build/{NAME}.mobi", "--mobi-file-type", "both", "--no-inline-toc",
        capture=True)

    # the EPUB records when it was built: if that is all that differs from the committed one, keep the committed one
    changed = run("git", "status", "--porcelain", capture=True).splitlines()
    epub = next((x for x in (f' M "build/{NAME}.epub"', f" M build/{NAME}.epub") if x in changed), None)   # git quotes a name with spaces
    if epub and same_epub(BUILD / f"{NAME}.epub", subprocess.run(
            ["git", "show", f"HEAD:build/{NAME}.epub"], cwd=ROOT, capture_output=True, check=True).stdout):
        run("git", "checkout", "--", f"build/{NAME}.epub")
        changed.remove(epub)
    if changed:
        sys.exit("the build changed committed files; commit and push them first:\n" + "\n".join(changed))
    run("git", "fetch", "-q", "origin")
    if run("git", "rev-parse", "HEAD", capture=True) != run("git", "rev-parse", "origin/main", capture=True):
        sys.exit("HEAD is not the pushed main: push first, or check out main")

    if dry:
        print(f"dry run: {tag} ({title}) not published")
        return
    with tempfile.TemporaryDirectory() as tmp:
        files = []
        for ext in ("epub", "pdf", "mobi", *EXTRA):
            dst = Path(tmp) / f"{ASSET}.{ext}"
            shutil.copy(BUILD / f"{NAME}.{ext}", dst)
            files.append(str(dst))
        if input(f"Publish {tag} ({title}) with {', '.join(Path(f).name for f in files)}? [y/N] ").strip().lower() != "y":
            sys.exit("not published")
        run("gh", "release", "create", tag, "--target", "main", "--title", title, "--notes-file", notes, *files)


if __name__ == "__main__":
    main()
