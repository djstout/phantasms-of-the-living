"""Lay out the settled text: headings, paragraphs, small type, verse and each page's notes.

Every line of proofreading/reconciled.md (with the corrections of scripts/proofreading.py, via scripts/text.py) has the
box and type size of the printed line it came from (proofreading/geometry.tsv, written by scripts/reconcile.py).

The book sets its body at a line pitch of about 62 pixels, its quotations, verse and notes in a smaller type at about
50–55. The readings' type size is noisy (a body line can read anywhere from 43 to 52), so the pitch decides, with the
size only to break ties. So, page by page:

  headings    from STRUCTURE (below): every heading, subtitle, epigraph and signature, each checked on the scan
  notes       the run of small type at the foot of the page, from the first of its lines that begins with a figure
  small       small type within the text: a quotation, or verse (a run whose lines are set in and mostly stop short)
  paragraphs  begin where a line is set in from the left edge (fitted per page: the scan is skewed), or after a line
              that ends a sentence well short of the right edge
  marks       the printer's gathering marks at the foot of a page (B, C2…) are dropped

Some passages the readings could not follow (the numbered verses of the Gita, the list of essays in Appendix XII) are
set by hand from the scan in proofreading/hand.md and stand in for those lines.

Lines are joined into paragraphs; a word broken at a line end is joined, keeping the hyphen only if the book never
prints the word unbroken. A paragraph that runs on from the page before starts with "+ ".

Output: proofreading/text.md (one block to a line, `<!-- Page N -->` between pages):

  # Foreword by the Author                    a piece of the front matter
  ## Chapter I: The Rational and …            a chapter (## Appendix I: … an appendix)
  {subtitle} Creature-Feeling                 the line set under a chapter's title
  {epigraph} text                             an epigraph, one line to a block
  ### 1. The Element of Awefulness            a section heading within a chapter
  text…                                       a paragraph ("+ text…" continues the paragraph before)
  > text…                                     a quotation in small type ("> + " continues one)
  | line                                      a line of verse (consecutive lines are one stanza)
  {verse 7} text                              a numbered verse of the Gita, set with a hanging figure
  {break}                                     a section break (* * *)
  {signature} J. W. H.                        a signature or date line, set to the right
  [n] text…                                   a note at the foot of the page, n its mark as read
  [+] text…                                   the end of a note carried on from the page before
"""
import csv
import os
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GEOMETRY = ROOT / "proofreading" / "geometry.tsv"
HAND = ROOT / "proofreading" / "hand.md"
OUT = ROOT / "proofreading" / "text.md"



def measure(p):
    """The page's pitches: the book sets its body at a line pitch of about 68 pixels (the hOCR's, of a 400 ppi scan),
    its cases, quotations and the passages of SMALL_TEXT in a smaller type at about 54, and its notes smaller still, at
    about 40; a note stands below a space of 80 to 150. The readings' type size is no guide here."""
    if p in SMALL_TEXT:
        return {"small": 0, "tie": 0, "tie_size": 0, "note_gap": 78, "continued_gap": 95}
    return {"small": 61, "tie": 62, "tie_size": 0, "note_gap": 78, "continued_gap": 95}

VERSE_INDENT = 200     # pixels in from the fitted left edge: verse, or a line set like it (a signature)
SHORT = 145            # pixels short of the right edge: a paragraph's last line
INDENT = 36            # pixels in from the fitted left edge: a paragraph's first line
FIRST, LAST = 9, 1755  # the Preface to the Table of Numbered Cases (Volume II's pages are PDF page + 1000); the Index is
                       # set from proofreading/index.md (read against the scan from index_build.py's draft)
SKIP = {8}   # the note on later copies (set on the title page)

# Passages set wholly in the smaller type which are text, not quotations: the Editorial Note, the Glossary and the
# Syllabuses. PDF page -> the first line of the page that is in it.
SMALL_TEXT = {**{q: 0 for q in range(77, 89)}, 1009: 0, 1010: 0, **{q: 0 for q in range(1027, 1034)}}


def chapter(n, title):
    return f"## Chapter {n}: {title}"


def supplement(n, title):
    return f"## Supplement, Chapter {n}: {title}"


def synopsis(n, title):
    return f"### Chapter {n}: {title}"


def epigraph(*lines):
    return [f"{{epigraph}} {l}" for l in lines]


# The book's structure, each line checked on the scan: (PDF page, first line, how many lines, what they become).
# Headings are set in the text's own wording, in title case (the book sets them in capitals).
STRUCTURE = [
    (9, 0, 1, ["# Preface"]),
    # the Synopsis of Volume I
    (15, 0, 3, ["# Synopsis of Volume I", "### Introduction", "{center} I."]),
    (16, 11, 1, ["{center} II."]),
    (17, 5, 2, [synopsis("I", "Preliminary Remarks: Grounds of Caution")]),
    (18, 0, 2, [synopsis("II", "The Experimental Basis: Thought-Transference")]),
    (20, 8, 2, [synopsis("III", "The Transition from Experimental to Spontaneous Telepathy")]),
    (21, 14, 2, [synopsis("IV", "General Criticism of the Evidence for Spontaneous Telepathy")]),
    (27, 0, 2, [synopsis("V", "Specimens of the Various Types of Spontaneous Telepathy")]),
    (28, 13, 2, [synopsis("VI", "Transference of Ideas and Mental Pictures")]),
    (29, 8, 2, [synopsis("VII", "Emotional and Motor Effects")]),
    (29, 29, 3, [synopsis("VIII", "Dreams"), "{center} Part I.—The Relation of Dreams to the Argument for Telepathy."]),
    (32, 16, 2, [synopsis("IX", "“Borderland” Cases")]),
    (33, 17, 2, [synopsis("X", "Hallucinations: General Sketch")]),
    (35, 12, 2, [synopsis("XI", "Transient Hallucinations of the Sane: Ambiguous Cases")]),
    (37, 0, 2, [synopsis("XII", "The Development of Telepathic Hallucinations")]),
    (39, 0, 1, ["# Introduction"]),
    (39, 1, 4, epigraph("<span lang=\"grc\">καὶ τὸν θεὸν τοιοῦτον ἐξεπίσταμαι,</span>",
                        "<span lang=\"grc\">σοφοῖς μὲν αἰνικτῆρα θεσφάτων ἀεί,</span>",
                        "<span lang=\"grc\">σκαιοῖς δὲ φαῦλον κἀν βραχεῖ διδάσκαλον.</span>") + ["{signature} Sophocles."]),
    (77, 0, 2, ["# Additions and Corrections", "{center} Volume I."]),
    # Volume I
    (89, 0, 2, ["# Volume I", chapter("I", "Preliminary Remarks: Grounds of Caution")]),
    (98, 0, 3, [chapter("II", "The Experimental Basis: Thought-Transference")]),
    # the letters of M. Richet's experiments, set out under each other in the middle of the line, as printed
    (161, 32, 2, ["{center} N A P O L E O N", "{center} U P M T D E Y V"]),
    (162, 20, 2, ["{center} J F A R D", "{center} J E A N R"]),
    (167, 3, 3, ["{center} D A L E N", "{center} D A M E S", "{center} D A N D S"]),    # DANDS, which the readings took for BANDS
    (163, 14, 2, ["{center} J F A—N E F—F O Q—H E N—C H E—E P J—C H E—A L L",     # the letters produced, in two
                  "{center} J E A—L E G—E S T—H I G—D I E—D O R—C H E—Z K O"]),   # lines as printed (O read as 0)
    (166, 3, 2, ["{center} R\u2003\u2003PT", "{center} JON HNYES ROSAT"]),     # the anagram, set as displayed
    (174, 0, 4, [chapter("III", "The Transition from Experimental to Spontaneous Telepathy")]),
    (202, 0, 4, [chapter("IV", "General Criticism of the Evidence for Spontaneous Telepathy")]),
    (260, 21, 1, ["### Note on Witchcraft"]),
    (274, 0, 4, [chapter("V", "Specimens of the Various Types of Spontaneous Telepathy")]),
    (320, 0, 3, [chapter("VI", "Transference of Ideas and of Mental Pictures")]),
    (357, 0, 3, [chapter("VII", "Emotional and Motor Effects")]),
    (383, 0, 4, [chapter("VIII", "Dreams"), "### Part I.—The Relation of Dreams to the Argument for Telepathy"]),
    (401, 0, 2, ["### Part II.—Examples of Dreams Which May Be Reasonably Regarded as Telepathic"]),
    (477, 0, 3, [chapter("IX", "“Borderland” Cases")]),
    (545, 0, 3, [chapter("X", "Hallucinations: General Sketch")]),
    (584, 0, 3, [chapter("XI", "Transient Hallucinations of the Sane: Ambiguous Cases")]),
    (607, 0, 3, [chapter("XII", "The Development of Telepathic Hallucinations")]),
    (661, 43, 2, []),        # END OF VOLUME I. and the printer's imprint
    # Volume II's front matter
    (1009, 0, 1, ["# Further Additions and Corrections"]),
    (1011, 0, 5, ["# Synopsis of Volume II", "### Additions and Corrections", "{center} xxi–xxvii",
                  synopsis("XIII", "The Theory of Chance-Coincidence")]),
    (1013, 0, 2, [synopsis("XIV", "Further Visual Cases Occurring to a Single Percipient")]),
    (1014, 3, 2, [synopsis("XV", "Further Auditory Cases Occurring to a Single Percipient")]),
    (1014, 29, 3, [synopsis("XVI", "Tactile Cases, and Cases Affecting More Than One of the Percipient’s Senses")]),
    (1015, 9, 2, [synopsis("XVII", "Reciprocal Cases")]),
    (1016, 0, 2, [synopsis("XVIII", "Collective Cases")]),
    (1019, 9, 1, ["### Conclusion"]),
    (1019, 28, 2, ["### Note (by Mr. Myers) on a Suggested Mode of Psychical Interaction"]),
    (1022, 22, 2, ["### Supplement: Introduction"]),
    (1023, 6, 3, ["### Supplement, Chapter I: Further Examples of Thought-Transference, Principally in Hypnotic Cases"]),
    (1023, 20, 2, ["### Supplement, Chapter II: Ideal, Emotional, and Motor Cases"]),
    (1024, 2, 2, ["### Supplement, Chapter III: Dreams"]),
    (1024, 18, 2, ["### Supplement, Chapter IV: “Borderland” Cases"]),
    (1025, 0, 2, ["### Supplement, Chapter V: Visual Cases"]),
    (1025, 15, 2, ["### Supplement, Chapter VI: Auditory and Tactile Cases"]),
    (1025, 23, 3, ["### Supplement, Chapter VII: Cases Affecting More Than One of the Percipient’s Senses", "{center} 578–589"]),
    (1025, 26, 4, ["### Supplement, Chapter VIII: Reciprocal Cases", "{center} 590–599"]),
    (1026, 0, 2, ["### Supplement, Chapter IX: Collective Cases"]),
    (1026, 12, 2, ["### Additional Chapter of Cases Received Too Late for Insertion in Their Proper Places"]),
    (1027, 0, 2, ["# Additions and Corrections", "{center} Volume II."]),
    # Volume II
    (1035, 0, 3, ["# Volume II", chapter("XIII", "The Theory of Chance-Coincidence")]),
    (1063, 0, 3, [chapter("XIV", "Further Visual Cases Occurring to a Single Percipient")]),
    (1135, 0, 4, [chapter("XV", "Further Auditory Cases Occurring to a Single Percipient")]),
    (1167, 0, 4, [chapter("XVI", "Tactile Cases and Cases Affecting More Than One of the Percipient’s Senses")]),
    (1187, 0, 3, [chapter("XVII", "Reciprocal Cases")]),
    (1202, 0, 3, [chapter("XVIII", "Collective Cases")]),
    (1305, 0, 1, ["## Conclusion"]),
    (1311, 0, 2, ["## Note, by Mr. Myers, on a Suggested Mode of Psychical Interaction"]),
    (1351, 0, 1, ["# Supplement"]),
    (1353, 0, 2, ["## Supplement: Introduction"]),
    (1356, 0, 4, [supplement("I", "Further Examples of Thought-Transference, Principally in Hypnotic Cases")]),
    (1381, 0, 3, [supplement("II", "Ideal, Emotional, and Motor Cases")]),
    (1412, 0, 3, [supplement("III", "Dreams")]),
    (1481, 0, 3, [supplement("IV", "“Borderland” Cases")]),
    (1541, 0, 3, [supplement("V", "Visual Cases")]),
    (1593, 0, 3, [supplement("VI", "Auditory and Tactile Cases")]),
    (1610, 0, 3, [supplement("VII", "Cases Affecting More Than One of the Percipient’s Senses")]),
    (1622, 0, 3, [supplement("VIII", "Reciprocal Cases")]),
    (1632, 0, 3, [supplement("IX", "Collective Cases")]),
    (1673, 38, 1, []),       # END OF THE SUPPLEMENT.
    (1674, 0, 3, ["## Additional Chapter of Cases Received Too Late for Insertion in Their Proper Places"]),
    (1739, 0, 1, ["## Table of Numbered Cases"]),
]
# the figures (scripts/figures.py), each where it stood, with its printed legend: a figure that interrupts a
# paragraph is set after it
FIGURE_PLACES = [
    (127, 0, 7, ['{figure 1} No. 1. Original Drawing (left) and Reproduction (right). Mr. Guthrie and Miss Edwards. No contact.', '{figure 2} No. 2. Original Drawing (left) and Reproduction (right). Mr. Guthrie and Miss Edwards. No contact.']),
    (128, 0, 9, ['{figure 3} No. 3. Original Drawing (left) and Reproduction (right). Mr. Guthrie and Miss Edwards. No contact.', '{figure 4} No. 4. Original Drawing (left) and Reproduction (right). Mr. Guthrie and Miss Edwards. No contact.']),
    (129, 0, 9, ['{figure 5} No. 5. Original Drawing (left) and Reproduction (right). Mr. Guthrie and Miss Edwards. No contact.', '{figure 6} No. 6. Original Drawing. Mr. Guthrie and Miss Edwards. No contact.', '{figure 7} No. 6. Reproduction. Miss Edwards almost directly said, “Are you thinking of the bottom of the sea, with shells and fishes?” and then, “Is it a snail or a fish?”—then drew as above.']),
    (130, 0, 3, ['{figure 8} No. 7. Original Drawing. Mr. Gurney and Miss Relph. Contact for half-a-minute before the reproduction was drawn.', '{figure 9} No. 7. Reproduction.']),
    (131, 0, 9, ['{figure 10} No. 8. Original Drawing (left) and Reproduction (right). Mr. Gurney and Miss Relph. No contact.', '{figure 11} No. 9. Original Drawing. Mr. Birchall and Miss Relph. No contact.', '{figure 12} No. 9. Reproduction. Miss Relph said she seemed to see a lot of rings, as if they were moving, and she could not get them steadily before her eyes.']),
    (132, 0, 6, ['{figure 13} No. 10. Original Drawing (left) and Reproduction (right). Mr. Birchall and Miss Relph. No contact.', '{figure 14} No. 11. Original Drawing (left) and Reproduction (right). Mr. Birchall and Miss Edwards. No contact.']),
    (133, 0, 3, ['{figure 15} No. 12. Original Drawing. Mr. Steel and Miss Relph. No contact.', '{figure 16} No. 12. Reproduction.']),
    (134, 0, 10, ['{figure 17} No. 13. Original Drawing (left) and Reproduction (right). Mr. Steel and Miss Edwards. Contact before the reproduction was made.', '{figure 18} No. 14. Original Drawing (left) and Reproduction (right). Mr. Hughes and Miss Edwards. Contact before the reproduction was made. Miss Edwards said, “A box or chair badly shaped”—then drew as above.']),
    (135, 0, 5, ['{figure 19} No. 15. Original Drawing. Mr. Hughes and Miss Edwards. No contact.', '{figure 20} No. 15. Reproduction. Miss Edwards said, “It is like a mask at a pantomime,” and immediately drew as above.']),
    (1676, 0, 14, ['{figure 23} I. Agent: H. B.', '{figure 24} II. Agent: H. B.', '{figure 25} III. Agent’s name omitted. It appears here that the agent’s image included an impression of the left part of the frame.—M. D.']),
    (1677, 0, 7, ['{figure 26} IV. Agent: H. B.', '{figure 27} V. Agent: H. B.']),
    (1678, 0, 11, ['{figure 28} VI. Agent: M. D.', '{figure 29} VII. Agent: W. S. While the second reproduction was proceeding, an interruption occurred which prevented its completion.']),
    (1679, 0, 14, ['{figure 30} VIII. Agent: H. B.', '{figure 31} IX. Agent: H. B. The percipient said, “It looks like a window.”', '{figure 32} X. Agent: M. D.']),
    (1680, 0, 5, ['{figure 33} XI. Agent: H. B.']),
    (1681, 0, 9, ['{figure 34} XII. Agent: H. B.', '{figure 35} XIII. Agent: E. W. The percipient said, “It looks like a window.”']),
    (1682, 0, 14, ['{figure 36} XIV. Agent: E. W.', '{figure 37} XV. Agent: E. W. The <i>first</i> attempt at reproduction appears to have been a failure.', '{figure 38} XVI. Agent: E. W.']),
    (1683, 0, 18, ['{figure 39} XVII. Agent: E. W.', '{figure 40} XVIII. Agent: E. W. The percipient said, “I see two bright triangles, but I cannot tell exactly how the second is situated.”', '{figure 41} XIX. Agent: E. W.']),
    (1684, 0, 12, ['{figure 42} I. (The experiments of <i>Sphinx</i>, June, 1886.)', '{figure 43} II.', '{figure 44} III. The correction was made by the percipient before the original was shown to her.']),
    (1685, 0, 11, ['{figure 45} IV.', '{figure 46} V. The percipient said, “It is a circle outside, and there is something else inside it;” then, after a pause, “A triangle.” She then drew the reproduction, and added that the circle was an imperfect one.']),
    (136, 0, 3, ['{figure 21} No. 16. Original Drawing. Mr. Hughes and Miss Edwards. No contact.', '{figure 22} No. 16. Reproduction.']),
]
STRUCTURE += FIGURE_PLACES
LINE_STARTS = {(150, "I 12. But"): "§ 12. But", (184, "I 5. It will"): "§ 5. It will",
               (1564, "§. 3. A large"): "§ 3. A large"}
HAND_LINES = {113: [(0, None)], 141: [(35, None)], 142: [(0, 72)], 150: [(10, 21), (28, 58)], 1686: [(11, None)], 1693: [(11, 37)], 1694: [(0, None)], 1695: [(0, 45)], 1696: [(2, 46)],
              1739: [(1, None)], **{p: [(0, None)] for p in range(1740, 1755)}, 1755: [(12, 19)], 1026: [(14, None)]}   # the tables, set by hand
NOTES_AT = {114: "1 The formula",
            # notes set in the size of the small type above them, and read as part of it
            115: '1 Even the successes',
            151: '1 A planchette has two',
            168: '1 The impulse might',
            176: '1 Natural and Mesmeric',
            295: '1 As to the disappeara',
            298: '1 See Vol. ii., p. 37,',
            306: '1 In conversation Mr.',
            373: '1 One of these cases,',
            550: '1 It may even be super',
            563: '1 The abnormality may',
            614: '1 For this sort of for',
            647: '1 In conversation, Cap',
            657: '1 Mr. Cooper unfortuna',
            1047: '1 Some of these cases',
            1048: '1 Nos. 33, 158',
            1051: '1 In 3 of the cases',
            1068: '1 Compare the dream-ca',
            1166: '1 Other drowning cases',
            1195: '1 Compare Mr. Moule’s',
            1347: '1 I should explain in',
            1395: '1 The same remark appl',
            1437: '1 From The Life and Ti',
            1511: '1 Compare cases 253',
            1513: '1 See case 193, and',
            1521: '1 As to compacts of',
            1650: '1 See p. 37, note.',
            1653: '1 A narrative somewhat',
            1667: '1 It is very doubtful,',
            1721: '1 The journal, though',
            335: '1 To a person who is',
            526: '1 See p. 409, note.',
            630: '1 Cf. case 196,',
            1041: '1 This comprehensive question',
            1247: '1 See p. 33. note.',
            1494: '1 This refers to the mention',
            1506: '1 See p. 48, note.',
            1516: '1 See p. 105, second note.',
            1622: '1 See Vol. i., p. 268.',
            1645: '1 See p. 268.',
            1723: '1 I have mentioned (Vol. i.',
            278: '1 See pp. 63-9.',
            457: '1 See Professor Lodge',
            538: '1 Mr. Clarke is quite'}
NOTE_RUN_ON = []
# a note's later paragraph whose first line the search takes for a note of its own: (page, as read)
NOTE_GOES_ON = []
# a line within a note that begins with a figure ("42 miles long"), which the search takes for a note of its own
NOT_A_NOTE = [(1397, "42 miles long")]
STANZA_BEFORE = []
VERSE_SET_IN = []
VERSE_AT = {}
BESIDE_FIGURE = {}
CARRY_ON = []
NEW_PARAGRAPH = []
PROSE_LINES = []
# the printer's marks at the foot of a page: the gathering's letter (B, 2C), with VOL. I or VOL. II on its first leaf;
# a chapter's first page also has its page number there
GATHERING_MARK = re.compile(r"(?:VOL[.,]\s*I{1,2}\b.{0,12}|(?:\d\s?)?[A-Z]{1,2}\s?2?|[a-z] ?2|\d{1,3}(?:\s+[A-Z])?)")
MARK = r"(?:[*°®•†‡]|\d{1,2})"   # (§ opens a section of the synopsis or the text, never a note)
# note lines whose superior figure the readings took for a quotation mark or dropped: (page, as read) -> as printed
NOTE_MARKS = {(272, "в Misanthropus"): "6 Misanthropus",
              (1062, "5 See, for example"): "2 See, for example",
              (1196, "1 may note here"): "I may note here",
              (187, '-It is hardly'): '2 It is hardly',
              (270, '« Remy'): '6 Remy',
              (270, '-Michaelis'): '7 Michaelis',
              (531, '-The vision took'): '2 The vision took',
              (538, '-In conversation'): '2 In conversation',
              (616, '-Cf. the “borderland”'): '2 Cf. the “borderland”',
              (1469, '‘The following'): '“The following',
              (1488, '‘2 As to the appearance'): '2 As to the appearance',
              (661, '‘^ '): '10 '}
MARGIN = ROOT / "proofreading" / "margin-notes.md"      # (the book has none)
NOTE_OPEN, NOTE_CLOSE = "⟦", "⟧"
MARGIN_AT = {}


def margin_notes():
    return {}


NOTE_START = re.compile(rf"^{MARK}(?!\s*[A-Z]{{3,}}[ ,‘’])(?:\s+(?=\S)|(?=[A-ZÀ-Ý“‘(”’]))")   # not an address ("46 GREEN STREET")


def page_sizes():
    """{PDF page: (width, height)} of the hOCR's pages."""
    import reconcile
    out = {}
    for vol, path in reconcile.HOCR.items():
        for n, page in enumerate(path.read_text(encoding="utf-8").split('<div class="ocr_page"')[1:]):
            w, h = re.search(r"bbox \d+ \d+ (\d+) (\d+)", page).groups()
            out[vol + n] = (int(w), int(h))
    return out


def unmerge(g, pages):
    """The hOCR now and then boxes two or three lines as one, which hides a paragraph's indent and its short last
    line: each such line takes the box of the line of Vision's reading most like it (Vision boxes every line), or
    failing one, its share of the merged box."""
    import difflib
    import reconcile
    sizes = None
    byp = {}
    for (p, i), x in g.items():
        byp.setdefault(p, {})[i] = x
    for p, d in byp.items():
        ks = sorted(d)
        runs, j = [], 0
        while j < len(ks):
            k = j
            while k + 1 < len(ks) and ks[k + 1] == ks[k] + 1 and d[ks[k + 1]][:4] == d[ks[j]][:4]:
                k += 1
            if k > j:
                runs.append(ks[j:k + 1])
            j = k + 1
        if not runs:
            continue
        sizes = sizes or page_sizes()
        W, H = sizes[p]
        rows = reconcile.vision_rows(p)
        lines = pages[p].splitlines()
        for run in runs:
            x0, y0, x1, y1, size = d[run[0]]
            for n, i in enumerate(run):
                def like(r):
                    return difflib.SequenceMatcher(None, lines[i], r[1]).ratio()
                cands = [r for r in rows if y0 / H - 0.01 <= r[0][1] <= y1 / H + 0.01]
                best = max(cands, key=like, default=None)
                if best and like(best) > 0.7:
                    b = best[0]
                    g[p, i] = (round(b[0] * W), round(b[1] * H), round(b[2] * W), round(b[3] * H), size)
                else:
                    h = (y1 - y0) / len(run)
                    g[p, i] = (x0, round(y0 + n * h), x1, round(y0 + (n + 1) * h), size)
    return g


def geometry(pages=None):
    g = {}
    with GEOMETRY.open(encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            g[int(r["pdf"]), int(r["line"])] = (int(r["x0"]), int(r["y0"]), int(r["x1"]), int(r["y1"]), float(r["size"]))
    pages = pages or text.load()
    return by_vision(unmerge(g, pages), pages)


def whole_rows(rows):
    """Vision now and then reads a printed line as two or three pieces side by side: each such row is put together."""
    rows = sorted(rows, key=lambda r: r[0][0])
    out = []
    for b, t in rows:
        h = b[3] - b[1]
        for k, (c, u) in enumerate(out):
            if abs((c[1] + c[3]) / 2 - (b[1] + b[3]) / 2) < 0.4 * h and b[0] >= c[2] - 0.01:
                out[k] = ((c[0], min(c[1], b[1]), b[2], max(c[3], b[3])), u + " " + t)
                break
        else:
            out.append((b, t))
    return out


def by_vision(g, pages):
    """The hOCR's boxes of this scan lose a line's first words in the shadow of the gutter, which makes a full line
    look set in: each line takes the left and right of Vision's line of the same words nearby, where there is one (Vision boxes
    every line, and keeps the shadowed words)."""
    import difflib
    import reconcile
    sizes = page_sizes()
    byp = {}
    for (p, i), x in g.items():
        byp.setdefault(p, []).append(i)
    for p, ids in byp.items():
        if p not in pages or p not in sizes:
            continue
        W, H = sizes[p]
        rows = whole_rows(reconcile.vision_rows(p))
        lines = pages[p].splitlines()
        for i in ids:
            if i >= len(lines) or not lines[i].strip():
                continue
            x0, y0, x1, y1, size = g[p, i]
            near = [r for r in rows if abs(r[0][1] * H - y0) < 120]
            sm = difflib.SequenceMatcher(None, "", lines[i], autojunk=False)
            best, score = None, 0.75
            for b, t in near:
                sm.set_seq1(t)
                if sm.real_quick_ratio() > score and sm.quick_ratio() > score:
                    r = sm.ratio()
                    if r > score:
                        best, score = b, r
            if best:
                g[p, i] = (round(best[0] * W), y0, round(best[2] * W), y1, size)     # the hOCR's pitch is the steadier
    return g


def hand_pages():
    """{(PDF page, first line): [blocks]} from proofreading/hand.md, each passage under "<!-- Page P:A -->" (lines
    beginning with % are comments; a line's "⏎" is a line break within a note)."""
    if not HAND.exists():
        return {}
    out, cur = {}, None
    for line in HAND.read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"<!-- Page (\d+):(\d+) -->", line.strip())
        if m:
            cur = out.setdefault((int(m.group(1)), int(m.group(2))), [])
        elif line.strip() and cur is not None and not line.startswith("%"):
            cur.append(line.replace("⏎", NOTE_LINE))
    return out


def left_edge(rows):
    """The left edge of the text as a line x = a + b*y, fitted to the lines that are not set in."""
    pts = [(y, x) for x, y in rows]
    for _ in range(3):
        if len(pts) < 3:
            break
        ys, xs = zip(*pts)
        my, mx = statistics.mean(ys), statistics.mean(xs)
        vy = sum((y - my) ** 2 for y in ys) or 1
        b = sum((y - my) * (x - mx) for y, x in pts) / vy
        a = mx - b * my
        res = [x - (a + b * y) for y, x in pts]
        keep = [(y, x) for (y, x), r in zip(pts, res) if r < 20]
        if len(keep) == len(pts):
            break
        pts = keep
    ys, xs = zip(*pts) if pts else ((0,), (0,))
    my, mx = statistics.mean(ys), statistics.mean(xs)
    vy = sum((y - my) ** 2 for y in ys) or 1
    b = sum((y - my) * (x - mx) for y, x in pts) / vy
    return lambda y: mx + b * (y - my)


def gaps(rows):
    """For each row, the pitch to the row before and after (None where a row has no box or the boxes are merged).
    A run of merged boxes takes the pitch above and below the run."""
    ys = [x[1] if x else None for _, _, x in rows]
    before = [ys[j] - ys[j - 1] if j and ys[j] is not None and ys[j - 1] is not None and ys[j] > ys[j - 1] else None
              for j in range(len(ys))]
    return before, before[1:] + [None]


def small_flags(rows, m, skip=()):
    """For each row, whether it is set in the smaller type. A line in the smaller type stands closer to its neighbour
    (about 53 pixels against 62); but a short line's box often starts lower than the type (no capital or ascender),
    so one close pitch proves nothing: it takes a run of three such lines, or two that also read small."""
    before, after = gaps(rows)
    cand = [j not in skip and (any(d is not None and d <= m['small'] for d in (b, a))
                               or (b is None and a is None and x is not None and x[4] < m['tie_size']))   # merged boxes
            for j, ((_, _, x), b, a) in enumerate(zip(rows, before, after))]
    flags = [False] * len(rows)
    j = 0
    while j < len(rows):
        if not cand[j]:
            j += 1
            continue
        k = j + 1
        while k < len(rows) and cand[k] and (before[k] is None or before[k] < m['note_gap']):   # a space ends a run
            k += 1
        sizes = [rows[i][2][4] for i in range(j, k) if rows[i][2]]
        inner = [before[i] for i in range(j + 1, k) if before[i] is not None]
        close = not inner or sum(inner) / len(inner) <= m['small']     # pitches that only alternate are noise
        quoted = rows[j][1][:1] in "‘“" and j > 0 and rows[j - 1][1].rstrip().endswith(":")    # an introduced quotation
        if close and k - j >= 2:      # (the readings' type size is no guide in this book: two close lines suffice)
            for i in range(j, k):
                flags[i] = True
        j = k
    return flags


def box(x, l):
    """A line's box, or None where the readings boxed a speck instead (far narrower than the line's letters)."""
    return None if x and len(l.strip()) > 3 and x[2] - x[0] < 10 * len(l.strip()) else x


def same_row(p, lines, g):
    """The readings now and then give one printed line as two, its halves side by side: each such pair is joined into
    the first line, which takes both boxes, and the second is left empty (so the page's line numbers stand)."""
    for i in range(len(lines) - 1):
        a, b = g.get((p, i)), g.get((p, i + 1))
        if not (a and b and lines[i].strip() and lines[i + 1].strip()):
            continue
        overlap = min(a[3], b[3]) - max(a[1], b[1])
        if overlap < 0.5 * min(a[3] - a[1], b[3] - b[1]):
            continue
        if b[0] >= a[2] - 25:
            lines[i] = lines[i].rstrip() + " " + lines[i + 1].strip()
        elif b[2] <= a[0] + 25:
            lines[i] = lines[i + 1].rstrip() + " " + lines[i].strip()
        else:
            continue
        g[p, i] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]), a[4])
        lines[i + 1] = ""
        del g[p, i + 1]
    return lines


NOTED = {}      # page -> the last line of the notes at its foot, as classify finds them


def carried(p, row, edge):
    """Whether a line can carry on a note from the page before: that page has notes, and the line is not set in as
    a paragraph's first line (Myers sets his cases in small type below a space, as a carried-on note stands)."""
    i, l, x = row
    if p - 1 not in NOTED:
        return False
    if re.match(r"[a-z]", l.strip()):
        return True
    return not re.search(r"[.?!][”’)\]]*\s*$", NOTED[p - 1]) and not (x and x[0] - edge(x[1]) > INDENT)


def classify(p, lines, g, taken):
    """{line: (kind, text, geometry, indent, ends)} for a page's lines not in `taken` (headings and hand-set lines,
    laid out elsewhere); kinds: body, small, verse, note. The gathering mark at the page's foot is left out."""
    rows = [(i, l, box(g.get((p, i)), l)) for i, l in enumerate(lines) if i not in taken and l.strip()]
    while rows and (GATHERING_MARK.fullmatch(rows[-1][1].strip()) or len(rows[-1][1].strip()) <= 4):
        rows.pop()
    m = measure(p)
    boxed = [r[2] for r in rows if r[2]]
    widest = max((x[2] - x[0] for x in boxed), default=0)
    edge = left_edge([(x[0], x[1]) for x in boxed if x[2] - x[0] >= 0.85 * widest] or [(x[0], x[1]) for x in boxed])
    # verse (and lines set like it: a centred attribution): set in well beyond a paragraph's indent
    beside = {j for j, (i, _, x) in enumerate(rows) if p in BESIDE_FIGURE and BESIDE_FIGURE[p][0] <= i <= BESIDE_FIGURE[p][1]}
    verse = {j for j, (i, _, x) in enumerate(rows) if x and x[0] - edge(x[1]) > VERSE_INDENT
             or p in VERSE_AT and VERSE_AT[p][0] <= i <= VERSE_AT[p][1]} - beside
    verse -= {j for j, (i, l, x) in enumerate(rows) if any(p == q and l.strip().startswith(w) for q, w in PROSE_LINES)}
    flags = small_flags(rows, m, verse)
    body = [(x[0], x[1]) for j, ((i, l, x), s) in enumerate(zip(rows, flags)) if x and not s and j not in verse]
    edge = left_edge(body or [(r[2][0], r[2][1]) for r in rows if r[2]])
    widths = sorted(x[2] for j, ((i, l, x), s) in enumerate(zip(rows, flags)) if x and not s and j not in verse)
    right = widths[len(widths) * 3 // 4] if widths else max((r[2][2] for r in rows if r[2]), default=0)
    # the notes: the foot of the page below a space (wider than any pitch within the text), every line of it in the
    # smaller type and at least one beginning a note; lines above its first figure carry on a note from the page before
    before, _ = gaps(rows)
    smallish = [f or j in verse or (x is not None and x[4] < m['tie_size']) or NOTE_START.match(l) is not None
                or (before[j] is not None and before[j] <= m['small'] + 3)     # a note's line read in the body's size
                for j, (f, (_, l, x)) in enumerate(zip(flags, rows))]
    if rows and rows[-1][2] and right - rows[-1][2][2] > SHORT and len(rows) > 1 and smallish[-2]:
        smallish[-1] = True          # the last line of a note, short, whose box stands off from the line above
    notes_from = len(rows)
    for j in range(len(rows) - 1, -1, -1):
        if not smallish[j]:
            break
        if NOTE_START.match(rows[j][1]) and (before[j] is None or before[j] >= m['note_gap']):
            notes_from = j
        elif carried(p, rows[j], edge) and before[j] is not None and before[j] >= m['continued_gap'] and \
                (flags[j] or j in verse) and j and \
                rows[j - 1][0] == rows[j][0] - 1 and not rows[j - 1][1].rstrip().endswith(":") and \
                any(NOTE_START.match(rows[k][1]) for k in range(j + 1, len(rows))):     # (after a colon: a quotation)
            notes_from = j
    if notes_from == len(rows):
        # a note's line read in the body's size stops the search from the foot: take the first figure below a space
        # whose lines below stand at the notes' pitch
        for j, (i, l, x) in enumerate(rows):
            if NOTE_START.match(l) and before[j] is not None and before[j] >= m['note_gap']:
                inner = [b for b in before[j + 1:] if b is not None and b > 20]
                if not inner or statistics.median(inner) <= 56:
                    notes_from = j
                    break
    if notes_from == len(rows):
        # a note carried on from the page before, with no figure: small type to the foot, below a wide space
        for j in range(1, len(rows)):
            if carried(p, rows[j], edge) and before[j] is not None and before[j] >= m['continued_gap'] and \
                    all(smallish[j:]) and flags[j]:
                notes_from = j
                break
    if p in NOTES_AT:       # None: the page has no notes
        notes_from = len(rows) if NOTES_AT[p] is None else \
            next(j for j, r in enumerate(rows) if r[1].lstrip().startswith(NOTES_AT[p]))
    for j in range(notes_from, len(rows)):
        flags[j] = True
    if notes_from < len(rows):
        NOTED[p] = rows[-1][1]
    out, prev_line, prev_short = {}, "", False
    for j, (i, l, x) in enumerate(rows):
        kind = "note" if j >= notes_from else "verse" if j in verse else "small" if flags[j] else "body"
        ind = (x[0] - edge(x[1])) if x and j not in beside else 0
        short = bool(x) and right - x[2] > SHORT
        ends = short and re.search(r"[.?!:’”)\]]\W*$", l) is not None
        # a line set in after a full line that breaks off mid-sentence is not a new paragraph
        if kind != "note" and prev_line and not prev_short and re.search(r"[A-Za-zà-ž,;-]$", prev_line):
            ind = 0
        prev_line, prev_short = l, short
        out[i] = (kind, l, x, ind, ends)
    return out


def unbroken_words(pages):
    """The words the book prints whole, and the compounds it prints with a hyphen within a line."""
    whole = {w.lower() for x in pages.values() for w in re.findall(r"(?<![-\w’])[A-Za-zÀ-žāēīōū]+(?![-\w’])", x)}
    compounds = {c.lower() for x in pages.values() for c in re.findall(r"[A-Za-zÀ-žāēīōū]+-[A-Za-zÀ-žāēīōū]+", x)}
    return whole, compounds


_DICT = None
SUFFIXES = ("s", "es", "ed", "d", "ing", "ly", "al", "ally", "ness", "ity", "ities", "ism", "ist", "ists", "ion", "ions",
            "ive", "ively", "ies", "ied", "er", "ers", "ment", "ments", "ical", "ically", "ize", "izes", "ized", "ization",
            "able", "ability", "ibility", "ous", "ously")


LOOKUPS = ROOT / "proofreading" / "dictionary.tsv"   # every answer the word list gave, so a build needs no word list
_SEEN = None


def in_dictionary(w):
    """The system's word list, with the common endings. Each answer is kept in proofreading/dictionary.tsv, which
    is all a machine without the word list (the CI) has to go on."""
    global _DICT, _SEEN
    w = w.lower()
    if _SEEN is None:
        _SEEN = {}
        if LOOKUPS.exists():
            for line in LOOKUPS.read_text(encoding="utf-8").splitlines()[1:]:
                k, v = line.split("\t")
                _SEEN[k] = v == "yes"
    if w in _SEEN:
        return _SEEN[w]
    words = Path("/usr/share/dict/words")
    if not words.exists():
        sys.exit(f"{w!r} is not in {LOOKUPS.name}, and there is no word list here: run the scripts on macOS and "
                 "commit what they write")
    if _DICT is None:
        _DICT = {x.strip().lower() for x in open(words, encoding="utf-8")}
    found = False
    for v in {w, w.replace("our", "or"), w.replace("ll", "l")}:      # British spellings
        if v in _DICT or any(v.endswith(x) and (v[:-len(x)] in _DICT or v[:-len(x)] + "e" in _DICT
                                                or v[:-len(x)] + "y" in _DICT) for x in SUFFIXES):
            found = True
            break
    _SEEN[w] = found
    LOOKUPS.write_text("word\tin the word list\n" + "".join(f"{k}\t{'yes' if v else 'no'}\n" for k, v in sorted(_SEEN.items())),
                       encoding="utf-8")
    return found


NOTE_LINE = "\u2028"    # a line break within a note (notes are one line each): before each line of verse in a note
                        # ("| " then the line) and before the prose that follows it


# Words broken at a line end that the dictionary does not know (Latin, German, names), checked on the scan: JOIN
# are one word, KEEP are hyphenated. proofreading/hyphens.md lists every hyphen kept at a line end.
JOIN = {
    "Bally-heigue",
    "Barnolds-wick",
    "Cole-hill",
    "Farm-hill",
    "Gehörs-störungen",
    "Hawk-hurst",
    "Heb-born",
    "Hugh-enden",
    "Pet-worth",
    "Quedlin-burg",
    "Sebasto-pol",
    "Théra-peutique",
    "Tregar-then",
    "Willing-ton",
    "abon-damment",
    "antérieure-ment",
    "arti-ficiel",
    "com-pléter",
    "cous-tume",
    "déses-poir",
    "enterre-ment",
    "fore-saw",
    "in-dividualisation",
    "rap-portaient",
    "tom-bèrent",
    "éveil-lait",
}
KEEP = set()
KEPT = []
HYPHENS = ROOT / "proofreading" / "hyphens.md"


def join_lines(a, b, words):
    """Join a printed line to the next; a word broken at the line end loses its hyphen unless the book prints it
    with one within a line, or neither the book nor the dictionary has it whole."""
    if not a:
        return b
    if a.endswith("-") and not a.endswith("--"):
        whole, compounds = words
        m1 = re.search(r"([A-Za-zÀ-žāēīōū]+)-$", a)
        m2 = re.match(r"([A-Za-zÀ-žāēīōū]+)", b)
        if m1 and m2:
            w1, w2 = m1.group(1).lower(), m2.group(1).lower()
            if f"{w1}-{w2}" in {w.lower() for w in JOIN} or f"{w1}-{w2}" not in compounds and f"{w1}-{w2}" not in KEEP and \
                    (w1 + w2 in whole or in_dictionary(w1 + w2)):
                return a[:-1] + b
            KEPT.append(f"{m1.group(1)}-{m2.group(1)}")
        return a + b
    if re.search(r"\b[A-Z]——$", a) and re.match(r"[a-zà-ÿ]", b):
        return a + " " + b                               # a name left blank, then the sentence goes on: "d’E—— avait"
    if a.endswith(("—", "‘", "“")) or b.startswith("—") and not b.startswith("——"):
        return a + b                                     # a dash at either end of a line: "it seems to me / —to"
    return a + " " + b


DATELINE = re.compile(rf"(?:{text.MONTHS}|\b\d{{1,2}}(?:st|nd|rd|th)?)\b.*\d{{4}}\b[^a-z]*$|^\d{{1,2}}/\d{{1,2}}/\d{{2,4}}|^\(?(?:{text.MONTHS})\b.{{0,12}}$")


# the pages whose lines set in are verse (or an inscription, or automatic writing given line by line)
VERSE_PAGES = set()


def rejoin_centred(out):
    """A line taken as centred that a paragraph goes on from (the next line begins in lower case, or the line has no
    end) is the paragraph's first line: it joins it. A section's number opening it says so too."""
    res = []
    for k, o in enumerate(out):
        if o.startswith("{center} "):
            t = o[9:]
            nxt = next((x for x in out[k + 1:] if x.strip() and not x.startswith("<!--")), "")
            body = nxt[2:] if nxt.startswith("> ") else nxt
            if body.startswith("+ "):
                body = body[2:]
            if nxt.startswith("{center} ") and re.match(r"[a-z]", nxt[9:]):
                # two lines of one sentence, each taken as centred: a paragraph
                res.append(t + "\u0000")
                continue
            if re.fullmatch(r"[A-Z .\u2003—]+", t):       # a line of capitals set out on its own (pp. 75, 78)
                res.append(o)
                continue
            if (nxt and not nxt.startswith(("{", "#", "|", "[")) and
                    (re.match(r"[a-z]", body) or t.endswith(("-", ",")) or re.match(r"\d{3}\. ", t) or
                     not re.search(r"[.?!:;”’)\]—]$", t))):
                res.append(("> " if nxt.startswith("> ") else "") + t + "\u0000")     # joined below
                continue
        res.append(o)
    joined = []
    for o in res:
        if joined and joined[-1].endswith("\u0000") and not o.startswith("<!--") and o.strip():
            head = joined.pop()[:-1]
            body = o[2:] if o.startswith("> ") else o
            body = body.removeprefix("{center} ")
            if body.startswith("+ "):
                body = body[2:]
            joined.append(head[:-1] + body if head.endswith("-") else head + " " + body)
        else:
            joined.append(o)
    return [o[:-1] if o.endswith("\u0000") else o for o in joined]


# a signature, a date or an address set at the right of a paragraph's last line, where it had room: read as part of
# the line (a dateline may run on into the letter it heads; a note's figure may stand between)
RUN_IN_SIGNATURE = re.compile(
    r"(?:(?<=[.!?’”:—)\],])(?P<mark> [1-9])? ?|^(?:> )?(?=«))(?:[«<“\"‘]+ ?|(?<= )” ?)+"
    r"(?P<tail>(?P<name>[A-Z][A-Za-z.,’'\- ]*?[A-Z]{2,}[A-Za-z.,’'\- ]*?)|(?P<initials>[A-Z]\.(?: ?[A-Z]\.)+)"
    r"|(?P<date>(?:[A-Z0-9][\w.,’ ]{0,40}?)?\d{4})"
    r"|(?P<address>(?:\d+, )?[A-Z][a-z]+(?: [A-Z][a-z]+)*(?:, [A-Z][a-z]+(?: [A-Z][a-z]+)*)+))"
    r"(?P<end>[.,]?(?: ?[”\"])?\.?(?: ?“$)?)(?:$|[ \u2028](?=[“‘] ?[A-Z])|(?<=[”\"])[ \u2028](?=[A-Z]))")


def split_signatures(out):
    """Set on a line of its own a signature, date or address that ends a paragraph's text (see RUN_IN_SIGNATURE)."""
    res = []
    for o in out:
        if o.startswith(("{signature} « ", "{center} « ")):     # an opening quotation mark read as «
            o = re.sub(r" ?[“\"]$", "”", o.replace("« ", "“", 1))
        m = None if o.startswith(("{", "[", "<!--", "#", "|")) else RUN_IN_SIGNATURE.search(o)
        if m:
            tail = m.group("tail").strip()
            letters = [c for c in tail if c.isalpha()]
            name = (m.group("name") is not None and sum(c.isupper() for c in letters) >= 0.6 * len(letters)) \
                or m.group("initials") is not None
            date = m.group("date") is not None and (DATELINE.search(tail) or re.fullmatch(r"\d{4}", tail))
            address = m.group("address") is not None and (m.end() == len(o) or o[m.end():].lstrip().startswith("“"))
            if name or date or address:
                end = m.group("end").replace(" ", "")
                stop = "." if "." in end or tail.endswith(".") else ""
                close = "”" if name and re.search(r"[”“\"]", end) else ""
                if o[:m.start()].strip() not in ("", ">"):
                    res.append(o[:m.start()] + (m.group("mark") or ""))
                sig = len(res)
                res.append(None)
                rest = o[m.end():].strip()
                if name and not close and rest.startswith("“") and not re.search(r"[”’]\W*$", rest):
                    rest, close = rest[1:].lstrip(), "”"      # the signature's closing quotation mark, read as “
                res[sig] = "{signature} “" + small_caps(tail.rstrip(".")) + stop + close
                if rest:
                    res.append(("> " if o.startswith("> ") else "") + rest)
                continue
        res.append(o)
    return res


def signature_like(l):
    """A line set far in that is a signature, an address or a date, not verse: mostly capitals (the book sets names
    and addresses in small capitals), or "(Signed)", or a date."""
    t = l.strip()
    letters = [c for c in t if c.isalpha()]
    caps = sum(c.isupper() for c in letters)
    return bool(letters) and (caps >= 0.6 * len(letters) or t.startswith(("(Signed)", "[Signed]")) or
                              DATELINE.search(t) is not None)


SMALL_WORDS = {"of", "de", "la", "le", "von", "van", "and", "on", "the", "du", "des", "in", "at"}


def small_caps(t):
    """A line in capitals and small capitals, as the readings give it in capitals, in title case: MARY HAMILTON.
    is Mary Hamilton. Initials (J. H. W.), abbreviations with points within (U.S.) and roman numerals stay."""
    def word(m):
        w = m.group(0)
        if len(w) < 2 or re.fullmatch(r"[IVXL]+", w) and len(w) <= 4 and w not in ("LIL", "VIVI"):
            return w
        low = w.lower()
        if low in SMALL_WORDS and m.start() > 0:
            return low
        if low.startswith("mc") and len(low) > 3:
            return "Mc" + low[2:].capitalize()
        return low.capitalize()
    return re.sub(r"(?:(?<=\b[A-Z][’'])|(?<![A-Za-z’'0-9]))[A-ZÀ-Ý]{2,}(?![a-z])", word, t)   # (D’OYLY: D’Oyly)


def split_notes(t):
    """Short notes are set two or three to a line ("2 Suso, … pp. 289 ff. 3 Ibid., p. 291."): split a note where the
    next figure in order follows the end of a sentence."""
    m = re.match(r"\[(\d+)\] ", t)
    if not m:
        return [t]
    n, out = int(m.group(1)), []
    while True:
        nxt = re.search(rf"(?<=[.)’”])\s+{n + 1} (?=[A-Z‘“(])", t)
        if not nxt:
            return out + [t]
        out.append(t[:nxt.start()])
        n += 1
        t = f"[{n}] " + t[nxt.end():]


def main():
    pages = text.load()
    g = geometry(pages)
    words = unbroken_words(pages)
    hand = hand_pages()
    structure = {}
    for p, first, n, blocks in STRUCTURE:
        structure.setdefault(p, []).append((first, n, blocks))
    out = []
    cur = None      # the open block: [kind, text]
    ended = False   # the last body line ended a paragraph short of the right edge

    pending = []    # figures to set after the paragraph that runs on past them
    notes = margin_notes()
    placed = 0

    def flush():
        nonlocal cur
        if cur:
            k, t = cur
            if k == "note":
                out.extend(split_notes(t))
            else:
                out.append({"body": "", "small": "> ", "cont": "+ ", "smallcont": "> + "}[k] + t)
        cur = None

    for p in range(FIRST, LAST + 1):
        if p in SKIP or p not in pages:
            continue
        out.append(f"\n<!-- Page {p} -->\n")
        lines = pages[p].splitlines()
        for (q, read), printed in {**NOTE_MARKS, **LINE_STARTS}.items():
            if q == p:
                hit = [j for j, l in enumerate(lines) if l.lstrip().startswith(read)]
                if len(hit) != 1:
                    sys.exit(f"NOTE_MARKS: page {p}: {read!r} begins {len(hit)} lines")
                lines[hit[0]] = lines[hit[0]].replace(read, printed, 1)
        lines = same_row(p, lines, g)
        taken, at = set(), {}
        for first, n, blocks in structure.get(p, []):
            taken.update(range(first, first + n))
            at[first] = blocks
        for a, b in HAND_LINES.get(p, []):
            b = len(lines) if b is None else b
            taken.update(range(a, b))
            at.setdefault(a, []).append(f"{{hand {a}}}")
        rows = classify(p, lines, g, taken)
        # each marginal note at the line of text it is set level with: the line whose top is nearest the note's
        beside = {}
        for top, t in notes.get(p, []):
            text_rows = [i for i in rows if rows[i][0] != "note" and rows[i][2]]
            i = min(text_rows, key=lambda i: abs(rows[i][2][1] - top))
            # a note nearly always stands at a paragraph's first line: one within a line of its top is preferred
            near = [j for j in text_rows if abs(rows[j][2][1] - top) <= 75 and rows[j][3] > INDENT]
            if near and rows[i][3] <= INDENT:
                i = min(near, key=lambda j: abs(rows[j][2][1] - top))
            at_line = [w for (q, n), w in MARGIN_AT.items() if q == p and t.startswith(n)]
            if at_line:
                i = next(j for j in rows if rows[j][1].lstrip("+ ").startswith(at_line[0]))
            beside.setdefault(i, []).append(t)
        placed += sum(len(v) for v in beside.values())
        first_on_page = True
        for i in range(len(lines)):          # in printed order, so a heading falls where it stood
            figures = [b for b in at.get(i, []) if b.startswith("{figure")]
            pending.extend(figures)            # a figure waits for the end of the paragraph it interrupts
            blocks = [b for b in at.get(i, []) if b not in figures]
            if blocks:
                flush()
                out.extend(pending)
                pending.clear()
                ended = False
                for b in blocks:
                    m = re.fullmatch(r"\{hand (\d+)\}", b)
                    if m and not hand.get((p, int(m.group(1)))):
                        sys.exit(f"hand.md has no passage for page {p}, line {m.group(1)}")
                    out.extend(hand[p, int(m.group(1))] if m else [b])
                first_on_page = False
            if i not in rows:
                continue
            kind, l, x, ind, ends = rows[i]
            if i in beside:
                mark = "".join(f"{NOTE_OPEN}{t}{NOTE_CLOSE}" for t in beside[i])
                if cur and cur[1].endswith("-") and " " in l:   # a word broken at the line end stays whole
                    w, rest = l.split(" ", 1)
                    l = f"{w} {mark}{rest}"
                else:
                    l = mark + l
            if re.fullmatch(r"[*\s]+", l):
                flush()
                out.append("{break}")
                continue
            if kind == "note":
                if any(p == q and l.startswith(w) for q, w in NOTE_GOES_ON):
                    l = re.sub(r"^\S+ ", "“", l) if l[0].isdigit() else l
                if NOTE_START.match(l) and (ind > 20 or not (cur and cur[0] == "note")) \
                        and not any(p == q and l.startswith(w) for q, w in NOT_A_NOTE):
                    flush()
                    m = NOTE_START.match(l)
                    rest = l[m.end():]
                    rest = {"”": "“", "’": "‘"}.get(rest[:1], rest[:1]) + rest[1:]   # an opening quote read as closing
                    cur = ["note", f"[{m.group(0).strip()}] {rest}"]
                elif (cur and cur[0] == "note" and (re.match(r"[a-z]", l.strip())
                                                     or not re.search(r"[.?!:;”’)\]—]$", cur[1].rstrip()))):
                    cur[1] = join_lines(cur[1], l, words)     # a sentence runs on: the indent the reading gave misleads
                elif cur and cur[0] == "note" and ind > VERSE_INDENT:
                    # verse in a note: each line after a line separator and a bar, as "| " in the text
                    cur[1] = cur[1].rstrip() + NOTE_LINE + "| " + l.strip()
                elif cur and cur[0] == "note" and cur[1].rsplit(NOTE_LINE, 1)[-1].startswith("| "):
                    cur[1] = cur[1].rstrip() + NOTE_LINE + l.strip()        # the prose again after the verse
                elif cur and cur[0] == "note" and ind > 20 and not any(p == q and l.startswith(w) for q, w in NOTE_RUN_ON):
                    cur[1] = cur[1].rstrip() + NOTE_LINE + l.strip()        # a new paragraph within the note
                elif cur and cur[0] == "note":
                    cur[1] = join_lines(cur[1], l, words)
                else:
                    flush()
                    cur = ["note", "[+] " + l]
                continue
            if kind == "verse" and signature_like(l) and not re.match(r"[a-z]", l.strip()):
                flush()
                out.append("{signature} " + small_caps(l.strip()))
                first_on_page = False
                continue
            if kind == "verse" and p not in VERSE_PAGES:
                # a line set in that is not verse: a centred heading or label when it is short and stands alone;
                # otherwise prose, which the indent of a hanging line or a skewed scan made look like verse
                t = l.strip()
                runs_on = cur and cur[0] != "note" and (re.match(r"[a-z]", t) or
                                                        not re.search(r"[.?!:;”’)\]—]$", cur[1].rstrip()))
                if len(t) < 64 and not runs_on:
                    flush()
                    out.append("{center} " + t)
                    first_on_page = False
                    continue
                kind = "small" if cur and cur[0] in ("small", "smallcont") else "body"
                ind = 0 if runs_on else INDENT + 1
            if kind == "verse":
                flush()
                if re.match(r"[a-z]", l) and out and out[-1].startswith("| "):      # a turnover
                    out[-1] += " " + l.strip()
                else:
                    if any(p == q and l.strip().startswith(w) for q, w in STANZA_BEFORE):
                        out.append("|")                                     # a stanza ends
                    em = "\u2003" if any(p == q and l.strip().startswith(w) for q, w in VERSE_SET_IN) else ""
                    out.append("| " + em + l.strip())
                first_on_page = False
                continue
            # a line beginning in lower case carries on its paragraph, whatever its box says
            starts = (ind > INDENT or ended or any(p == q and l.startswith(w) for q, w in NEW_PARAGRAPH)) and \
                not re.match(r"[a-z]", l) and not any(p == q and l.startswith(w) for q, w in CARRY_ON)
            # in the contents an entry ends at its page reference, which stands at the right edge
            ended = ends or (p in text.SYNOPSIS and re.search(r"\. \. \. [\dlxvi–]+$", l.rstrip()))
            block = "small" if kind == "small" and p not in text.SYNOPSIS else "body"
            if cur and cur[0] != "note" and re.match(r"[a-z]", l):     # a lower-case line carries on the open block
                block = "small" if cur[0] in ("small", "smallcont") else "body"
            if cur and cur[0] in ("body", "cont") and block == "body" and not starts:
                cur[1] = join_lines(cur[1], l, words)
            elif cur and cur[0] in ("small", "smallcont") and block == "small" and not starts:
                cur[1] = join_lines(cur[1], l, words)
            else:
                prev = next((o for o in reversed(out) if o.strip() and "<!--" not in o and not re.match(r"\[\S+\] ", o)), "")
                cont = first_on_page and not starts and prev and not prev.startswith(("#", "{", "|"))
                flush()
                if not cont:
                    out.extend(pending)
                    pending.clear()
                if block == "body":
                    cur = ["cont" if cont else "body", l]
                else:
                    cur = ["smallcont" if cont else "small", l]
            first_on_page = False
        flush()
    flush()
    out.extend(pending)
    out = split_signatures(rejoin_centred(out))
    OUT.write_text("\n".join(out).lstrip() + "\n", encoding="utf-8")
    HYPHENS.write_text("# Hyphens kept at a line end\n\nBy scripts/layout.py: check each on the scan; a word to join goes in "
                       "JOIN.\n\n" + "".join(f"- {w}\n" for w in sorted(set(KEPT))), encoding="utf-8")
    total = sum(len(v) for q, v in notes.items() if FIRST <= q <= LAST and q not in SKIP)
    if placed != total:
        sys.exit(f"{placed} of {total} marginal notes placed")
    print(OUT.relative_to(ROOT), sum(1 for o in out if o and not o.startswith(("<!--", "\n"))), "blocks;", placed,
          "marginal notes")


if __name__ == "__main__":
    main()
