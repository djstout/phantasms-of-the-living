#!/usr/bin/env python3
"""Accents in the book's French passages (the letters, procès-verbaux and quotations), which the vote lost: the
readings of the witnesses and the Archive's OCR read an accent as a mark beside its letter (e’ tat, Lie ‘geois,
carre *), as a capital (reVeil, carreY), or not at all (Resultat, frere). Apple Vision's reading of the primary scan
has them right; each word of a French paragraph is set as that reading of the same page sets it.

A word is changed only where the page's reading has the word with its accent and not without it, so a name or a
word the book prints without an accent (Etant, as capitals often are) is left alone. Every change is listed in
proofreading/french-accents.md.

    used by scripts/find_italics.py, on the text it writes
"""
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VISION = ROOT / "proofreading" / "readings" / "vision"
LOG = ROOT / "proofreading" / "french-accents.md"

FR = set("le la les de des du et est que qui une un pas dans pour il elle je vous nous sur au aux avec mais ce cette "
         "son sa ses mon ma mes ne se en lui".split())
EN = set("the and of to a in that was is it for he she with as his her had on be at by not this have".split())
ELIDED = {"l", "d", "j", "n", "s", "c", "m", "t", "qu", "jusqu", "lorsqu", "puisqu", "quelqu", "presqu"}
# a capital the readings put for an accent's mark after the word: carreY dit (carré,’ dit), reVeilleX M. (réveillée,)
TRAILING = {"X": ",", "Y": ",’"}
# words the page's reading has wrong too, read on the scan: page -> (as set above, as printed)
BY_HAND = {381: [("retra9a", "retraça")],
           1378: [("belle-sceur", "belle-sœur"), ("belle-soeur", "belle-sœur"), ("s’etait", "s’était"),
                  ("s’e’ tait trouve ‘e", "s’était trouvée")],
           1689: [("c6te", "côté")], 1731: [("fiancé *.", "fiancé.")], 1715: [("a 6te de", "a été de")],
           1728: [("n’dtant pas deVote", "n’étant pas dévote")], 1729: [("plut6t", "plutôt")], 1690: [("carré *.)", "carré.)"), ("restant réveille, M.", "restant réveillée, M."), ("Oe n’est", "Ce n’est"),
                  ("Done résultat", "Donc résultat")],
           1500: [("déja", "déjà")]}


def strip(w):
    return "".join(c for c in unicodedata.normalize("NFD", w) if not unicodedata.combining(c))


def french(line):
    ws = re.findall(r"[a-zà-ÿ]+", line.lower())
    if len(ws) < 8:
        return False
    f, e = sum(w in FR for w in ws), sum(w in EN for w in ws)
    return f >= 3 and f > e


def reading(p):
    """The page's words as Vision reads them: plain form -> the forms it gives, with and without accents."""
    out = {}
    for q in (p, p - 1, p + 1):
        f = VISION / f"{q:04d}.txt"
        if f.exists():
            for w in re.findall(r"[A-Za-zÀ-ÿœŒæÆ]+", f.read_text(encoding="utf-8")):
                out.setdefault(strip(w).lower(), Counter())[w.lower()] += 1 if q == p else 0.5
    return out


def accented(plain, words):
    """The form with accents the page gives for this plain word, if it gives no form without them."""
    forms = words.get(plain.lower())
    if not forms or plain.lower() in forms:
        return None
    best = max(forms, key=forms.get)
    if re.search(r"ç[eiy]", best):              # Vision's own slip (acçidents): no ç stands before e or i
        return None
    return best if best != plain.lower() else None


def cased(new, old):
    if old.isupper() and len(old) > 1:
        return new.upper()
    return new[0].upper() + new[1:] if old[0].isupper() else new


GARBLED = re.compile(r"(?<![\w’‘])([A-Za-zÀ-ÿ]*[aeiouAEIOU])( ?[’‘'”“*] ?)([a-zà-ÿ]+)(?![\w’])")
CAPITAL = re.compile(r"(?<![\w’‘])([a-zà-ÿ]+[A-Z][a-zà-ÿ]*|[A-Za-zà-ÿ]*[a-zà-ÿ][XY])(?![\w’])")
WORD = re.compile(r"(?:(?<![\w’‘*-])|(?<=\b[a-zA-Z]’)|(?<=\bqu’))[A-Za-zÀ-ÿ]{3,}(?![\w’‘])")


SUSPECT = re.compile(r"[a-zà-ÿ][’‘”“*] ?[a-zà-ÿ]|[a-zà-ÿ] [’‘”“*][a-zà-ÿ]|[a-zà-ÿ][0-9]|[0-9][a-zà-ÿ]|[a-zà-ÿ][A-Z]|^II$|^F[a-z]+[’‘]|^I[’‘]")


def norm(s):
    s = strip(s).lower().translate(str.maketrans("69", "oc"))
    return re.sub(r"[^a-z]", "", s)


def vision_tokens(p):
    out = []
    for q in (p - 1, p, p + 1):
        f = VISION / f"{q:04d}.txt"
        if f.exists():
            out += f.read_text(encoding="utf-8").split()
    return out


def core(t):
    m = re.match(r"^([^\wÀ-ÿ]*)(.*?)([^\wÀ-ÿ]*)$", t)
    return m.groups()


ELISION = re.compile(r"(?:[ldjnsmtcLDJNSMTC]|[Qq]u|[Jj]usqu|[Ll]orsqu|[Pp]uisqu|[Qq]uelqu|[Pp]resqu|[Aa]ujourd|[Ee]ntr|"
                     r"[Pp]arcequ)’[a-zà-ÿ]+(?:’[a-zà-ÿ]+)?")
CLEAN = re.compile(r"(?:[A-Za-zà-ÿœæ]+’)?[A-Za-zÀ-ÿœæŒÆ]+")


def suspect(t):
    c = core(t)[1]
    return bool(SUSPECT.search(c)) and not ELISION.fullmatch(c)


def realign(line, vis, page, changes):
    """Words still garbled after the passes below, set from the page's reading where it lines up with them: the
    reading's word must be one clean word, with ours letter for letter but for the accents (or near it, where ours has
    a figure or a capital for a letter: c6te, inteYessants)."""
    toks = line.split(" ")
    if not SUSPECT.search(line):
        return line
    from difflib import SequenceMatcher
    a, b = [norm(t) for t in toks], [norm(t) for t in vis]
    def fix(ours, theirs):
        """ours (a few tokens) set as the reading's one word, or None."""
        span = " ".join(ours)
        if not suspect(span):
            return None
        lead, mid, trail = core(span)
        vl, vc, vt = core(theirs.replace("'", "’"))
        exact = norm(mid) == norm(vc)
        near = re.search(r"[0-9]|[a-zà-ÿ][A-Z]", mid) and len(norm(mid)) > 3 and \
            SequenceMatcher(None, norm(mid), norm(vc)).ratio() >= 0.85
        if re.match(r"F[a-z]", mid) and vc.startswith("l’") and norm(mid[1:]) == norm(vc[2:]):
            exact = True
        if not (exact or near) or not CLEAN.fullmatch(vc) or vc == mid:
            return None
        if not re.search(r"[^\x00-\x7f]", vc) and not near and not re.match(r"F[a-z]", mid):
            return None
        if re.search(r"[A-Z]", mid[1:]) and mid[-1] in TRAILING:
            return lead + vc + TRAILING[mid[-1]]
        return lead + vc + (vt if not trail or re.search(r"[’‘”“*]", trail) and vt else trail)

    out = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        ours = toks[i1:i2]
        if tag != "replace" or i2 - i1 > 6 or j2 - j1 > 4:
            out += ours
            continue
        k = 0
        while k < len(ours):
            done = False
            for n in (3, 2, 1):
                piece = ours[k:k + n]
                if len(piece) < n:
                    continue
                for v in vis[j1:j2]:
                    new = fix(piece, v)
                    if new:
                        changes.append((page, " ".join(piece), new))
                        out.append(new)
                        k += n
                        done = True
                        break
                if done:
                    break
            if not done:
                out.append(ours[k])
                k += 1
    return " ".join(out)


def accents(text):
    """The text with its French paragraphs' accents set from the reading of each page; and the changes made."""
    out, changes, page, words = [], [], None, {}
    for line in text.split("\n"):
        m = re.match(r"<!-- Page (\d+) -->", line)
        if m:
            page, words = int(m.group(1)), None
            out.append(line)
            continue
        if page is None or line.startswith("{html}") or not french(line):
            out.append(line)
            continue
        if words is None:
            words = reading(page)

        def garbled(m):
            a, sep, b = m.groups()
            if a.lower() in ELIDED or a.lower().endswith("qu"):
                return m.group(0)
            new = accented(strip(a + b), words)
            if not new:
                return m.group(0)
            changes.append((page, m.group(0), cased(new, a)))
            return cased(new, a)

        def capital(m):
            w = m.group(0)
            tail = ""
            if w[-1] in TRAILING and w[-2].islower():
                w, tail = w[:-1], TRAILING[w[-1]]
            new = accented(strip(w), words) if strip(w).lower() in words else None
            if not new:
                return m.group(0)
            changes.append((page, m.group(0), cased(new, w) + tail))
            return cased(new, w) + tail

        def plain(m):
            w = m.group(0)
            if strip(w) != w:
                return w
            new = accented(w, words)
            if not new:
                return w
            changes.append((page, w, cased(new, w)))
            return cased(new, w)

        line = GARBLED.sub(garbled, line)
        line = CAPITAL.sub(capital, line)
        line = WORD.sub(plain, line)
        line = realign(line, vision_tokens(page), page, changes)
        line = re.sub(r"\bMile\.", "Mlle.", line)
        line = re.sub(r"(?<![\w.])II(?= [a-zà-ÿ’])", "Il", line)       # Il read as the numeral
        line = re.sub(r"(?<![\w’])I’ ?(?=[a-zà-ÿ])", "l’", line)         # l’ read as I’
        for old, new in BY_HAND.get(page, []):
            if old in line:
                changes.append((page, old, new))
                line = line.replace(old, new)
        out.append(line)
    rows = Counter(changes)
    LOG.write_text("# Accents set in the French passages\n\nBy scripts/french.py, from Apple Vision's reading of each "
                   "page of the primary scan.\n\n| PDF | as voted | as printed | times |\n|---|---|---|---|\n"
                   + "".join(f"| {p} | {a} | {b} | {n} |\n" for (p, a, b), n in sorted(rows.items())),
                   encoding="utf-8")
    return "\n".join(out), len(changes)
