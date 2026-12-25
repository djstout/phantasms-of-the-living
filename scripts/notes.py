"""Number the notes and tie each to its reference mark in the text.

The book numbers its notes with superior figures, afresh on each page. The readings garble the small figures, often
into !, ?, *, °, ® or •, and set them off from the word as a separate token. So, in proofreading/text.md (from
scripts/layout.py):

  - the notes are numbered through the book (the EPUB's note numbers), and each figure read is checked against its
    place on its page; a note carried over from the page before ("[+] …") is joined to it;
  - on each page, the marks in the text are found in order: a symbol, or a figure equal to the number of a note on the
    page, standing after a word or a closing mark; there must be as many as the page has notes. MARKS (below), checked
    on the scan, gives the mark's exact text where this finds the wrong one or none.

Writes proofreading/text-notes.md: the text with each mark as [^n] and each note as "[^n]: text".
Reports problems in proofreading/notes-check.md.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = ROOT / "proofreading" / "text.md"
OUT = ROOT / "proofreading" / "text-notes.md"
REPORT = ROOT / "proofreading" / "notes-check.md"

SYMBOL = r"[*°®•^]"      # (^: a superior figure read as a caret)
PUNCT_SYMBOL = r"[!?]"     # a figure read as ! or ?: only after a stop or a closing mark
# Marks settled on the scan, where the search finds the wrong ones or none: PDF page -> [(text as read, text with ⟨⟩
# where the mark stands)], one for each note on the page, in order. The readings often take a superior figure for a
# closing quotation mark, or drop it.
MARKS = {
    323: [('suggestion.!', 'suggestion.⟨⟩')],
    50: [('of a supernormal ‘kind', 'of a supernormal⟨⟩kind')],
    68: [('assured conclusion. ^', 'assured conclusion.⟨⟩')],
    81: [('blind, thought 1 I', 'blind, thought⟨⟩ I')],
    82: [('was ever investigated. ‘” ^', 'was ever investigated.’ ”⟨⟩')],
    83: [('corresponded precisely.!', 'corresponded precisely.⟨⟩')],
    86: [('anyone else. ^ And', 'anyone else.⟨⟩ And'), ('quite certain now 2 whether', 'quite certain now⟨⟩ whether')],
    87: [('me on paper 1 before', 'me on paper⟨⟩ before')],
    93: [('suffer exceptions. But', 'suffer exceptions.⟨⟩ But'), ('“psychical” 2 phenomena', '“psychical”⟨⟩ phenomena')],
    95: [('supernormal or supersensuous ^ faculty', 'supernormal or supersensuous⟨⟩ faculty')],
    96: [('commands attention. ^ The', 'commands attention.⟨⟩ The')],
    101: [('with mesmerism; but', 'with mesmerism;⟨⟩ but')],
    102: [('of Bradford, ‘and', 'of Bradford,⟨⟩and')],
    103: [('was taking. ^ But', 'was taking.⟨⟩ But')],
    114: [('present case, 1 in', 'present case,⟨⟩ in'), ('By this method, 2 with', 'By this method,⟨⟩ with'), ('appropriate tables, I find', 'appropriate tables,⟨⟩ I find'), ('in the secret. * When', 'in the secret.⟨⟩ When')],
    115: [('far higher; ^ but', 'far higher;⟨⟩ but')],
    121: [('little perseverance. ^', 'little perseverance.⟨⟩'), ('practical certainty. ^ I', 'practical certainty.⟨⟩ I')],
    123: [('for Psychical Research /', 'for Psychical Research⟨⟩ /')],
    137: [('In his report ‘he', 'In his report⟨⟩he')],
    140: [('this sort. Thus', 'this sort.⟨⟩ Thus')],
    142: [('“Nutmeg.”<sup>1</sup>', '“Nutmeg.”⟨⟩')],
    145: [('hypnotic subjects.! The', 'hypnotic subjects.⟨⟩ The'), ('locality of a pain.-But', 'locality of a pain.⟨⟩ But')],
    151: [('planchette 1 or', 'planchette⟨⟩ or'), ('his wife f and', 'his wife;⟨⟩ and')],
    152: [('to the operator ■ }', 'to the operator;⟨⟩'), ('—\n7. 2 Write', '—\n7.⟨⟩ Write'), ('both parties. 3 Naturally', 'both parties.⟨⟩ Naturally')],
    157: [('they lead. ^ I', 'they lead.⟨⟩ I')],
    162: [('in the alphabet ^ { ‘^ ■ fj-,', 'in the alphabet⟨⟩ (e.g.,')],
    167: [('right moments. ^ But', 'right moments.⟨⟩ But')],
    168: [('cases. ^ (See', 'cases.⟨⟩ (See')],
    175: [('startling form. ^', 'startling form.⟨⟩')],
    176: [('says:-1', 'says:—⟨⟩')],
    177: [('by Reichenbach, and', 'by Reichenbach,⟨⟩ and'), ('the evening.?', 'the evening.⟨⟩')],
    181: [('sort.! We', 'sort.⟨⟩ We'), ('” S. H. B. “2', '“S. H. B.”⟨⟩')],
    183: [('assumed), ^ her', 'assumed),⟨⟩ her')],
    187: [('day before.! Neither', 'day before.⟨⟩ Neither'), ('fail us.? I', 'fail us.⟨⟩ I')],
    190: [('the apparition.', 'the apparition.⟨⟩')],
    193: [('told me. ^”', 'told me.⟨⟩”')],
    195: [('psychological fancies, ^ &', 'psychological fancies,⟨⟩ &'), ('the door opened 2 and', 'the door opened⟨⟩ and')],
    198: [('the trial. ^ I', 'the trial.⟨⟩ I'), ('for telepathy.?', 'for telepathy.⟨⟩')],
    204: [('do so. ^ Putting', 'do so.⟨⟩ Putting')],
    207: [('personal testimony. ^', 'personal testimony.⟨⟩')],
    209: [('a class. ^ The', 'a class.⟨⟩ The')],
    218: [('for publication. ^', 'for publication.⟨⟩')],
    228: [('any sort. ^ But', 'any sort.⟨⟩ But')],
    233: [('really overpassed. ^ A', 'really overpassed.⟨⟩ A')],
    234: [('much exceeded, and', 'much exceeded,⟨⟩ and')],
    235: [('an invention.!', 'an invention.⟨⟩')],
    237: [('the original. ^ But', 'the original.⟨⟩ But')],
    243: [('his uncle.! This', 'his uncle.⟨⟩ This'), ('of minute inquiry? But', 'of minute inquiry.⟨⟩ But')],
    246: [('hand accounts; ^ as', 'hand accounts;⟨⟩ as'), ('previously attained.? Our', 'previously attained.⟨⟩ Our')],
    247: [('of a sceptical ^ lawyer', 'of a sceptical⟨⟩ lawyer'), ('of points; 2 and', 'of points;⟨⟩ and')],
    255: [('of names. ^ It', 'of names.⟨⟩ It')],
    260: [('records of trials,', 'records of trials⟨⟩,')],
    261: [('(outside confessions ^)', '(outside confessions⟨⟩)'), ('l’Ancre 2 admits', 'l’Ancre⟨⟩ admits')],
    262: [('a huntsman; but', 'a huntsman;⟨⟩ but'), ('witches in 1645 2 contains', 'witches in 1645⟨⟩ contains'), ('black imps; 3 and', 'black imps;⟨⟩ and'), ('an imposture. 4 I', 'an imposture.⟨⟩ I'), ('have received. 5 To', 'have received.⟨⟩ To')],
    263: [('bargains.” 1 “', 'bargains.”⟨⟩ “'), ('injuriously constrained l “^ As', 'injuriously constrained?”⟨⟩ As'), ('the air; 3 and', 'the air;⟨⟩ and'), ('interviewed. Grillandus 4 says', 'interviewed. Grillandus⟨⟩ says'), ('confessions. Binsfeld 5 considers', 'confessions. Binsfeld⟨⟩ considers'), ('drinking bout. 6', 'drinking bout.⟨⟩')],
    264: [('be forthcoming.! Even', 'be forthcoming.⟨⟩ Even'), ('almost taken for ^ ranted', 'almost taken for⟨⟩ ranted'), ('judicial evidence. 3', 'judicial evidence.⟨⟩'), ('nearly universal. 4 One', 'nearly universal.⟨⟩ One')],
    265: [('-existent. ^', '-existent.⟨⟩'), ('ton of authority? And', 'ton of authority.⟨⟩ And')],
    267: [('was overwhelming. i', 'was overwlielming.⟨⟩ i'), ('the devil. 2 This', 'the devil.⟨⟩ This')],
    268: [('credulous writers; i', 'credulous writers;⟨⟩ i'), ('natural phenomenon. 2 Ady', 'natural phenomenon.⟨⟩ Ady')],
    270: [('the facts. 1 And', 'the facts.⟨⟩ And'), ('the sufferer,? and', 'the sufferer,⟨⟩ and'), ('actually present. 3 His', 'actually present.⟨⟩ His'), ('medical opinion. * Cases', 'medical opinion.⟨⟩ Cases'), ('same category. 5 Similarly', 'same category.⟨⟩ Similarly'), ('supposed witch. ° Great', 'supposed witch.⟨⟩ Great'), ('numerous victims.? And', 'numerous victims.⟨⟩ And')],
    271: [('supervened. ‘It', 'supervened.⟨⟩ It'), ('of the time.? Thi', 'of the time.⟨⟩ Thi'), ('drug administered. 3', 'drug administered.⟨⟩'), ('not a woman. *', 'not a woman.⟨⟩')],
    272: [('feeling torture.! Neither', 'feeling torture.⟨⟩ Neither'), ('placed there.? Perkins', 'placed there.⟨⟩ Perkins'), ('s range; 3 but', 's range;⟨⟩ but'), ('be.” 4 His', 'be.”⟨⟩ His'), ('indignation.-^ Even', 'indignation.⟨⟩ Even'), ('the morning; ở and', 'the morning;⟨⟩ and'), ('her apparition. “Bayle', 'her apparition.⟨⟩ “Bayle')],
    288: [('quelques jours 1 aupar', 'quelques jours⟨⟩ aupar')],
    294: [('or three days ^ from', 'or three days⟨⟩ from')],
    295: [('disappeared.! The', 'disappeared.⟨⟩ The'), ('next day 2 I', 'next day⟨⟩ I')],
    297: [('supernatural. “1', 'supernatural. “⟨⟩')],
    306: [('pass you; 1 so', 'pass you;⟨⟩ so')],
    310: [('young man, S. B., 1 who', 'young man, S. B.,⟨⟩ who'), ('carriage drive. ‘^ On', 'carriage drive.⟨⟩ On')],
    317: [('Rosy, Rosy! ‘l Thinking', 'Rosy, Rosy!’⟨⟩ Thinking'), ('calling him.? We', 'calling him.⟨⟩ We')],
    321: [('is very small! We', 'is very small.⟨⟩ We')],
    326: [('” Benjamin T. Merrill. “^', '“Benjamin T. Merrill.”⟨⟩')],
    344: [('specially close.!', 'specially close.⟨⟩')],
    349: [('brothers in Portugal ^ in', 'brothers in Portugal⟨⟩ in')],
    354: [('clairvoyance } But', 'clairvoyance.⟨⟩ But')],
    357: [('distinctly retained, ^ the', 'distinctly retained,⟨⟩ the')],
    364: [('at home. 1', 'at home.⟨⟩')],
    373: [('satisfy myself. ^', 'satisfy myself.⟨⟩')],
    374: [('in mourning.! I', 'in mourning.⟨⟩ I')],
    376: [('on record.', 'on record.⟨⟩')],
    381: [('pas moi. ‘^', 'pas moi.’⟨⟩')],
    385: [('inner sense, before', 'inner sense,⟨⟩ before')],
    389: [('unlikely kind.', 'unlikely kind.⟨⟩')],
    390: [('horrible events. ^ In', 'horrible events.⟨⟩ In')],
    393: [('the other; and', 'the other;⟨⟩ and')],
    394: [('-hand, dreamt', '-hand,⟨⟩ dreamt')],
    395: [('of ‘—is', 'of⟨⟩—is'), ('expect.’ ^ And', 'expect.⟨⟩ And'), ('remarkable way. 3 But', 'remarkable way.⟨⟩ But')],
    398: [('about it.! A', 'about it.⟨⟩ A'), ('who do.?', 'who do.⟨⟩')],
    401: [('in it. ^ These', 'in it.⟨⟩ These')],
    412: [('the dream. 1', 'the dream.⟨⟩')],
    417: [('contending influences. ^ But', 'contending influences.⟨⟩ But')],
    420: [('few days afterwards ‘a', 'few days afterwards⟨⟩a')],
    429: [('quite unaware. ^ At', 'quite unaware.⟨⟩ At')],
    435: [('. Seymour. ^', '. Seymour.⟨⟩')],
    436: [('corresponded with reality ^]', 'corresponded with reality⟨⟩]')],
    437: [('a waking vision i', 'a waking vision⟨⟩ i')],
    447: [('percipient faculty. ^', 'percipient faculty.⟨⟩')],
    449: [('both the waking 1 and', 'both the waking⟨⟩ and')],
    450: [('already given.! Miss', 'already given.⟨⟩ Miss')],
    452: [('her death. i', 'her death.⟨⟩ i')],
    455: [('telepathic explanation.!', 'telepathic explanation.⟨⟩')],
    457: [('joint agency, ‘and', 'joint agency,⟨⟩and')],
    464: [(', 1878. 1 “', ', 1878.⟨⟩ “')],
    478: [('subjective phantasms. 1', 'subjective phantasms.⟨⟩'), ('or landscape. ^ In', 'or landscape.⟨⟩ In')],
    479: [('waking image. ^', 'waking image.⟨⟩'), ('very uncommon.? But', 'very uncommon.⟨⟩ But')],
    483: [('death.’ 1 After', 'death.’⟨⟩ After')],
    504: [('a hand,! wearing', 'a hand,⟨⟩ wearing')],
    507: [('to the other. 1', 'to the other.⟨⟩')],
    508: [('June 22nd. 1 A', 'June 22nd.⟨⟩ A')],
    509: [('to herself.!', 'to herself.⟨⟩')],
    510: [(', 1857. 1', ', 1857.⟨⟩')],
    512: [('good-bye also. “‘1” Wm. C. L. DE GUERIN. “', 'good-bye also.”’⟨⟩ “Wm. C. L. de Guerin.”')],
    513: [('a spirit, ^ but', 'a spirit,⟨⟩ but'), ('or whiskers? 2 But', 'or whiskers?⟨⟩ But')],
    521: [('actually dressed.! He', 'actually dressed.⟨⟩ He')],
    531: [('of May, ‘in the night', 'of May,⟨⟩ in the night'), ('rather morning,? I', 'rather morning,⟨⟩ I')],
    538: [('drowned.” ‘i I then said,’ Why', 'drowned.”’⟨⟩ I then said, ‘Why'), ('if needful.?\n>', 'if needful.⟨⟩\n>')],
    539: [('clairvoyant vision 1', 'clairvoyant vision⟨⟩'), ('telepathic percepts.?', 'telepathic percepts.⟨⟩')],
    543: [('my dream, 1 only', 'my dream,⟨⟩ only')],
    546: [('an associate; ^ and', 'an associate;⟨⟩ and')],
    547: [('. Taine; 1 but', '. Taine;⟨⟩ but'), ('it suggests. ^', 'it suggests.⟨⟩')],
    549: [('to Baillarger. ^ He', 'to Baillarger.⟨⟩ He')],
    550: [('experience. ^ To', 'experience.⟨⟩ To')],
    551: [('recently pointed out ‘)', 'recently pointed out⟨⟩)')],
    555: [('take it, i for', 'take it,⟨⟩ for'), ('hallucination depends.? It', 'hallucination depends.⟨⟩ It'), ('function continued. 3 It', 'function continued.⟨⟩ It'), ('the sound eye *—', 'the sound eye⟨⟩—')],
    557: [('prominently suggested. ^ Professor', 'prominently suggested.⟨⟩ Professor')],
    558: [('the retina. ^ On', 'the retina.⟨⟩ On')],
    560: [('to them. Another', 'to them.⟨⟩ Another'), ('whole room. 2 Sir', 'whole room.⟨⟩ Sir'), ('’s, ^ who', '’s,⟨⟩ who'), ('his side. * The', 'his side.⟨⟩ The'), ('complete darkness, and', 'complete darkness,⟨⟩ and')],
    561: [('defies detection.! As', 'defies detection.⟨⟩ As'), ('more distinct phantasms? So', 'more distinct phantasms.⟨⟩ So')],
    562: [('so on. Now', 'so on.⟨⟩ Now'), ('as the eye moves.?', 'as the eye moves.⟨⟩')],
    564: [('always wrong. ^ We', 'always wrong.⟨⟩ We'), ('and delusions. ^ This', 'and delusions.⟨⟩ This')],
    565: [('torturing them.! The', 'torturing them.⟨⟩ The'), ('audible character. ^ But', 'audible character.⟨⟩ But'), ('the other. 3 They', 'the other.⟨⟩ They')],
    567: [('voluntarily originated.! Wigan', 'voluntarily originated.⟨⟩ Wigan'), ('the phantasm.? He', 'the phantasm.⟨⟩ He'), ('to move. 3 And', 'to move.⟨⟩ And'), ('sensation.” 4 He', 'sensation.”⟨⟩ He')],
    568: [('who describe it 1 agree', 'who describe it⟨⟩ agree'), ('.” ‘^ Owing', '.” ‘⟨⟩ Owing'), ('class as psychic 3 hallucinations', 'class as psychic⟨⟩ hallucinations')],
    569: [(', sensorial element V', ', sensorial element⟨⟩ V'), ('” hallucination. ^ And', '” hallucination.⟨⟩ And')],
    571: [('the house. ^', 'the house.⟨⟩')],
    572: [('and of starvation ^ as', 'and of starvation⟨⟩ as')],
    575: [('external organ, to', 'external organ,⟨⟩ to')],
    576: [('morbid cases, the', 'morbid cases,⟨⟩ the'), ('whatever one wants? We', 'whatever one wants.⟨⟩ We')],
    578: [('in character. ^ So', 'in character.⟨⟩ So'), ('after-image ^ as', 'after-image⟨⟩ as')],
    582: [('lower centres. ^', 'lower centres.⟨⟩'), ('she looks. ^ One', 'she looks.⟨⟩ One')],
    583: [('nervous vibrations. ‘But', 'nervous vibrations.⟨⟩But')],
    588: [('the devil, the', 'the devil,⟨⟩ the')],
    590: [('. Andral reports ^ that', '. Andral reports⟨⟩ that')],
    591: [('and crashes; ^ the', 'and crashes;⟨⟩ the')],
    592: [('and arm; ^ another', 'and arm;⟨⟩ another')],
    593: [('by memory.! Of', 'by memory.⟨⟩ Of'), ('the following types ^:', 'the following types⟨⟩:')],
    594: [('the latter. ^', 'the latter.⟨⟩')],
    596: [('the question, we', 'the question,⟨⟩ we'), ('—indeed Bernard 2 mentions', '—indeed Bernard⟨⟩ mentions')],
    598: [('the death. ^ Now', 'the death.⟨⟩ Now')],
    604: [('own arrival. ^ None', 'own arrival.⟨⟩ None')],
    606: [('later chapter. ^ On', 'later chapter.⟨⟩ On')],
    610: [('Vol. II., p. 71. In the', 'Vol. II., p. 71.⟨⟩ In the')],
    614: [('outline. ^ The', 'outline.⟨⟩ The'), ('dress.? It', 'dress.⟨⟩ It'), ('supernatural 3 till', 'supernatural⟨⟩ till'), ('even. * I do', 'even.⟨⟩ I do')],
    616: [('his accident. 1 She', 'his accident.⟨⟩ She'), ('visual hallucination.? Miss', 'visual hallucination.⟨⟩ Miss')],
    620: [('door opened, ^ and', 'door opened,⟨⟩ and')],
    626: [('84.) ^', '84.)⟨⟩')],
    627: [('and imagery. ^ We', 'and imagery.⟨⟩ We')],
    629: [('no hallucination, but', 'no hallucination,⟨⟩ but')],
    634: [('human figure; ‘three', 'human figure;⟨⟩three'), ('forehead.” 2 In', 'forehead.”⟨⟩ In')],
    637: [('a coincidence. ^ She', 'a coincidence.⟨⟩ She')],
    638: [('the air, i', 'the air,⟨⟩ i'), ('at Mass,? to', 'at Mass,⟨⟩ to'), ('supernatural presence; 3 but', 'supernatural presence;⟨⟩ but')],
    643: [('double”; ‘and', 'double”;⟨⟩and')],
    645: [('utter a sound. ^ I', 'utter a sound.⟨⟩ I'), ('through it,? and', 'through it,⟨⟩ and'), ('Monday following, 3 he', 'Monday following,⟨⟩ he')],
    650: [('phorescence 1 one', 'phorescence⟨⟩ one'), ('my spine,-reached', 'my spine,⟨⟩ reached')],
    651: [('comatose state, ^ and', 'comatose state,⟨⟩ and')],
    654: [('the same. l', 'the same.⟨⟩ l')],
    655: [('out of myself! My', 'out of myself.⟨⟩ My')],
    656: [('half transparent. ^ The', 'half transparent.⟨⟩ The')],
    657: [('Cooper, ‘mentioned', 'Cooper,⟨⟩ mentioned')],
    658: [('telepathic agency. ^', 'telepathic agency.⟨⟩')],
    660: [('visible phantom. ^ In', 'visible phantom.⟨⟩ In'), ('at the time? One', 'at the time.⟨⟩ One')],
    661: [('or tenuity; ^ rudimentary', 'or tenuity;⟨⟩ rudimentary'), ('rudimentary appearances; ^ fragmentary', 'rudimentary appearances;⟨⟩ fragmentary'), ('fragmentary appearances; ^ rapid', 'fragmentary appearances;⟨⟩ rapid'), ('rapid repetitions; * movement', 'rapid repetitions;⟨⟩ movement'), ('figures seen; ^ gradual', 'figures seen;⟨⟩ gradual'), ('gradual disappearance; 6 special', 'gradual disappearance;⟨⟩ special'), ('modes of disappearance; disappearance on', 'modes of disappearance;⟨⟩ disappearance on'), ('speech or gesture; response', 'speech or gesture;⟨⟩ response'), ('hallucinated person; the fact', 'hallucinated person;⟨⟩ the fact'), ('or vicinity; i ° and', 'or vicinity;⟨⟩ and'), ('seems hereditary. ^ ^', 'seems hereditary.⟨⟩')],
    1031: [('round it, 1 so', 'round it,⟨⟩ so')],
    1032: [('the usual passes 1 just', 'the usual passes⟨⟩ just')],
    1036: [('coincidence is startling ‘—that', 'coincidence is startling⟨⟩—that')],
    1042: [('to 500. 1 If', 'to 500.⟨⟩ If')],
    1046: [('sensory experiences; and', 'sensory experiences;⟨⟩ and'), ('when awake,? experienced', 'when awake,⟨⟩ experienced')],
    1047: [('persons, 101 profess', 'persons, 10⟨⟩ profess')],
    1048: [('specified time. 1 On', 'specified time.⟨⟩ On'), ('population. 2 No', 'population.⟨⟩ No')],
    1049: [('’s.!', '’s.⟨⟩')],
    1050: [('as 23. 1 That', 'as 23.⟨⟩ That'), ('the population. 2 Now', 'the population.⟨⟩ Now')],
    1051: [('first-hand ‘and', 'first-hand⟨⟩ and'), ('time;? and', 'time;⟨⟩ and')],
    1054: [('208 millions. 1 It', '208 millions.⟨⟩ It'), ('to take; 2 but', 'to take;⟨⟩ but')],
    1056: [('amply justified. 1', 'amply justified.⟨⟩')],
    1060: [('is death. It', 'is death.⟨⟩ It')],
    1062: [('the affections.! But', 'the affections.⟨⟩ But'), ('not markedly abnormal? I', 'not markedly abnormal.⟨⟩ I')],
    1068: [('blood x flowing', 'blood⟨⟩ flowing')],
    1069: [('on a flat surfaced On', 'on a flat surface.⟨⟩ On')],
    1073: [('la porte. 1 II', 'la porte.⟨⟩ II')],
    1077: [('been drowned. 1 This', 'been drowned.⟨⟩ This')],
    1079: [('saw a ghost! with', 'saw a ghost⟨⟩ with')],
    1082: [('actuality of supernatural l', 'actuality of supernatural⟨⟩ l')],
    1093: [('some hours. 1', 'some hours.⟨⟩')],
    1106: [('the vision: l', 'the vision:⟨⟩ l')],
    1107: [('definite figure; l', 'definite figure;⟨⟩ l')],
    1108: [('bright shadow, 1,', 'bright shadow,⟨⟩,')],
    1111: [('several examples; but', 'several examples;⟨⟩ but')],
    1115: [('was my mother? dressed', 'was my mother,⟨⟩ dressed')],
    1123: [('hall.’ 1 B', 'hall.’⟨⟩ B')],
    1124: [('beheld the spirit 1 of', 'beheld the spirit⟨⟩ of'), ('be proved; 2 but', 'be proved;⟨⟩ but'), ('may serve. 3 The', 'may serve.⟨⟩ The')],
    1125: [('figure disappeared. 1 On', 'figure disappeared.⟨⟩ On'), ('never have seen.?', 'never have seen.⟨⟩')],
    1133: [('their occurrence.]', 'their occurrence.⟨⟩]')],
    1135: [('apparent externalisation; but', 'apparent externalisation;⟨⟩ but'), ('the agent,? the', 'the agent,⟨⟩ the')],
    1156: [('other instance; ‘at', 'other instance;⟨⟩at'), ('the spine; 2 and', 'the spine;⟨⟩ and')],
    1161: [('point to.! Moreover', 'point to.⟨⟩ Moreover'), ('purely subjective hallucination ‘—', 'purely subjective hallucination⟨⟩—'), ('of hallucination. 3 The', 'of hallucination.⟨⟩ The')],
    1171: [('inner voice, 1 ‘', 'inner voice,⟨⟩ ‘')],
    1184: [('veins; x no', 'veins;⟨⟩ no')],
    1192: [('saw the spirit ‘of', 'saw the spirit⟨⟩of')],
    1193: [('of simultaneous dreams l', 'of simultaneous dreams⟨⟩ l')],
    1194: [('the letter; l', 'the letter;⟨⟩ l')],
    1196: [('to act abnormally! In', 'to act abnormally.⟨⟩ In'), ('and dreams,? supplying', 'and dreams,⟨⟩ supplying')],
    1200: [('that afternoon, ‘and', 'that afternoon,⟨⟩and')],
    1210: [('the chair. 1 The', 'the chair.⟨⟩ The')],
    1216: [('misty vapour, 1 hanging', 'misty vapour,⟨⟩ hanging')],
    1218: [('psychologists of repute r1', 'psychologists of repute⟨⟩ r1'), ('than the insane? that', 'than the insane⟨⟩ that'), ('its tail. Either', 'its tail.⟨⟩ Either')],
    1232: [('our relations.” 1', 'our relations.”⟨⟩')],
    1238: [('was complete. 1 The', 'was complete.⟨⟩ The')],
    1241: [('cool one; l', 'cool one;⟨⟩ l'), ('thinnest vapour, 2 float', 'thinnest vapour,⟨⟩ float')],
    1247: [('half figure, l the', 'half figure,⟨⟩ the')],
    1252: [('these require; but', 'these require;⟨⟩ but')],
    1254: [('-law, 1 I', '-law,⟨⟩ I')],
    1258: [('Myers urges, that', 'Myers urges,⟨⟩ that')],
    1277: [('world. “]', 'world. “⟨⟩]')],
    1281: [('the hour. ‘They', 'the hour.⟨⟩They')],
    1288: [('of Dunraven, 1 I', 'of Dunraven,⟨⟩ I')],
    1295: [(') down. 1’', ') down.⟨⟩’')],
    1300: [('2 above; l', '2 above;⟨⟩ l')],
    1302: [('considerably interested; l', 'considerably interested;⟨⟩ l'), ('to be; 2 or', 'to be;⟨⟩ or'), ('old home; 3 or', 'old home;⟨⟩ or')],
    1321: [('justify belief; ‘and', 'justify belief;⟨⟩and')],
    1322: [('actual somnolence. ‘In', 'actual somnolence.⟨⟩In')],
    1341: [('induce slumber. 1', 'induce slumber.⟨⟩')],
    1353: [('transitional class, where', 'transitional class,⟨⟩ where')],
    1363: [('from convincing; and', 'from convincing;⟨⟩ and')],
    1381: [('with others) form', 'with others)⟨⟩ form')],
    1391: [('never come. 1 My', 'never come.⟨⟩ My'), ('was confusion.? But', 'was confusion.⟨⟩ But')],
    1397: [('means of transport. 1', 'means of transport.⟨⟩')],
    1399: [('with these cases 1 are', 'with these cases⟨⟩ are')],
    1400: [('about 5 or 61 in', 'about 5 or 6⟨⟩ in')],
    1401: [('overwhelmed.’ l', 'overwhelmed.’⟨⟩ l')],
    1437: [('1794, 1 and', '1794,⟨⟩ and'), ('repeated, 2 but,', 'repeated,⟨⟩ but,'), ('dictation, is', 'dictation,⟨⟩ is')],
    1456: [('three times, 1 and', 'three times,⟨⟩ and')],
    1458: [('child the night! of', 'child the night⟨⟩ of')],
    1469: [('saw.” 1\n', 'saw.”⟨⟩\n')],
    # where a ? was read as the figure 1 and taken for the mark, and the true mark read as a quote or a letter
    445: [('occur again; ‘and', 'occur again;⟨⟩ and')],
    615: [('perfectly cold; i was', 'perfectly cold;⟨⟩ was')],
    1532: [('chilliness,’ and', 'chilliness,⟨⟩ and'), ('my bed.? Moving', 'my bed.⟨⟩ Moving')],
    1630: [('summer time. “l', 'summer time.”⟨⟩'), ('in my dream. “2', 'in my dream.”⟨⟩')],
    1672: [('heard nothing,’ and', 'heard nothing,⟨⟩ and')],
    1422: [('” M. Cope. “1', '“M. Cope.”⟨⟩')],     # the “?” after “him” was read as the figure 1
    1481: [('are visual; l', 'are visual;⟨⟩ l')],
    1486: [('a few words l', 'a few words⟨⟩ l')],
    1488: [('Nairn, N-R1 “April', 'Nairn, N.B.⟨⟩ “April'), ('not recognise.? I', 'not recognise.⟨⟩ I')],
    1492: [('about him j1 but', 'about him;⟨⟩ but'), ('new uniform. ‘2 He', 'new uniform.’⟨⟩ He')],
    1494: [('week afterwards, 1 and', 'week afterwards,⟨⟩ and')],
    1496: [('many years. 1 I', 'many years.⟨⟩ I'), ('was gone. 2 I', 'was gone.⟨⟩ I')],
    1505: [('quickly.’ l', 'quickly.’⟨⟩ l'), ('world. “2 Soon', 'world. “⟨⟩ Soon')],
    1508: [('his brains; l', 'his brains;⟨⟩ l'), ('quite light. 2 My', 'quite light.⟨⟩ My'), ('the ceiling. 3 I', 'the ceiling.⟨⟩ I')],
    1511: [('light ‘at', 'light⟨⟩ at'), ('47 years of age.', '47 years of age.”⟨⟩')],
    1513: [('vapeur, 1 se', 'vapeur,⟨⟩ se'), ('trois 2 fois', 'trois⟨⟩ fois'), ('parole, me', 'parole,⟨⟩ me')],
    1523: [('water dripping, and', 'water dripping,⟨⟩ and')],
    1527: [('sat up.! It', 'sat up.⟨⟩ It')],
    1528: [('bona fides. 1', 'bona fides.⟨⟩')],
    1529: [('another world. This', 'another world.⟨⟩ This')],
    1531: [('‘” ‘l', '‘” ‘⟨⟩l')],
    1537: [('be seated. 1 Then', 'be seated.⟨⟩ Then')],
    1543: [('till many months 2 after', 'till many months⟨⟩ after'), ('knew well, 1 but', 'knew well,⟨⟩ but')],
    1549: [('see nothing, but', 'see nothing,⟨⟩ but')],
    1555: [('in 1846, 1 standing', 'in 1846,⟨⟩ standing')],
    1558: [('a friend.! It', 'a friend.⟨⟩ It')],
    1559: [('a little. 1 It', 'a little.⟨⟩ It'), ('a Wednesday. 2 He', 'a Wednesday.⟨⟩ He')],
    1560: [('at Kintbury.!', 'at Kintbury.⟨⟩')],
    1565: [('his logbook, ‘giving', 'his logbook,⟨⟩giving')],
    1567: [('saw them, 1 though', 'saw them,⟨⟩ though')],
    1575: [('a door opened! from', 'a door opened⟨⟩ from')],
    1591: [('purely subjective. 1 See', 'purely subjective.⟨⟩ See')],
    1599: [('been made aware l', 'been made aware⟨⟩ l')],
    1615: [('her daughter.!', 'her daughter.⟨⟩'), ('Madame Nyo, 2 without', 'Madame Nyo,⟨⟩ without'), ('opposite wall. 3 An', 'opposite wall.⟨⟩ An')],
    1616: [('3 times; so', '3 times;⟨⟩ so'), (', Brighton. 2', ', Brighton.⟨⟩')],
    1617: [('supernatural l before.', 'supernatural⟨⟩ before.')],
    1620: [('better do so, ‘1 and', 'better do so,’⟨⟩ and')],
    1626: [(', 1884, 1 I', ', 1884,⟨⟩ I')],
    1629: [('knees up, and', 'knees up,⟨⟩ and')],
    1635: [('large coffin, 1 and', 'large coffin,⟨⟩ and')],
    1637: [('said so. 1 I', 'said so.⟨⟩ I'), ('door behind it. 2', 'door behind it.⟨⟩')],
    1639: [('Jane.’ 1 The', 'Jane.’⟨⟩ The')],
    1643: [('faintest bluish light;', 'faintest bluish light⟨⟩;')],
    1652: [('see it, 1 but', 'see it,⟨⟩ but')],
    1655: [('precisely concordant account l', 'precisely concordant account⟨⟩ l'), ('sceptically inclined, 2 but', 'sceptically inclined,⟨⟩ but')],
    1663: [('to me, 1 telling', 'to me,⟨⟩ telling')],
    1667: [('death-scream’—on', 'death-scream⟨⟩—on'), ('time 2 the', 'time⟨⟩ the')],
    1687: [('probably the latter 1—', 'probably the latter⟨⟩—'), ('word is toy. “2 ‘', 'word is toy.’⟨⟩ ‘')],
    1689: [('done exact. l', 'done exact.⟨⟩ l')],
    1691: [('prochaine 1 l ‘Peut', 'prochaine ?⟨⟩ ‘Peut'), ('le reprendre.?', 'le reprendre.⟨⟩'), ('autres personnes. 3 Je', 'autres personnes.⟨⟩ Je')],
    1692: [('pensants.” 1', 'pensants.”⟨⟩'), ('the conditions; 2 but', 'the conditions;⟨⟩ but')],
    1693: [('Portrait de la Salle.', 'Portrait de la Salle.⟨⟩')],
    1695: [('Vingt-deux expériences ont', 'Vingt-deux expériences⟨⟩ ont')],
    1701: [('believe in clairvoyance l', 'believe in clairvoyance⟨⟩ l')],
    1702: [('each other, ‘as at', 'each other,⟨⟩ as at')],
    1720: [('be dead. l', 'be dead.⟨⟩ l'), ('only a spirit 2 can', 'only a spirit⟨⟩ can')],
    1721: [('you see l I', 'you see⟨⟩ I'), ('before 2 the', 'before⟨⟩ the')],
    1729: [('en va. 1 C', 'en va.⟨⟩ C')],
    1730: [('.’” 1 [', '.’”⟨⟩ [')],
    1734: [('Tuesday night. 1 It', 'Tuesday night.⟨⟩ It'), ('two experiences. 2 In', 'two experiences.⟨⟩ In')],
    1736: [('dark night. 1 The', 'dark night.⟨⟩ The')],
    1755: [('of 8821 percipients', 'of 882⟨⟩ percipients')],
}
# Quotation marks and the like, read on the scan, in the text with its marks: (as read, as printed); each once.
FIXES = []


# A note on a note: PDF page -> (text in the note before, with ⟨⟩ where the last note's mark stands).
NOTE_IN_NOTE = {}

# A second mark of a note already marked on the page (the Analysis cites its one note twice): PDF page ->
# [(text as read, text with ⟨⟩ at the mark, which of the page's notes, from 0)]
SAME_NOTE = {288: [("25 fevrier, ^ et", "25 février,⟨⟩ et", 0)], 1755: [("Of 70S1 agents", "Of 708⟨⟩ agents", 0)]}


def candidates(body, numbers):
    """(start, end) of each likely mark in a page's text, in order."""
    found = []
    for m in re.finditer(rf"(?<=[\w.,;:’”)\]])\s?(\d\s?{SYMBOL}|{SYMBOL}(?: ?{SYMBOL})?|(?<=[.,;:’”)]){PUNCT_SYMBOL}|\d{{1,2}})"
                         rf"(?=[\s.,;:’”)—]|$)", body):
        tok = m.group(1)
        if tok == "*" and not m.group(0).startswith(" "):
            continue        # the asterisk of an italic phrase
        if re.fullmatch(r"\d{1,2}", tok) and (m.start() == 0 or body[m.start() - 1] == "\n" or m.group(0)[0] == "\n"):
            continue        # the figure of a numbered paragraph
        if re.fullmatch(rf"\d\s?{SYMBOL}", tok) and int(tok[0] + "0") // 10 not in {n // 10 for n in numbers if n >= 10}:
            continue
        if re.fullmatch(r"\d{1,2}", tok):
            if int(tok) not in numbers:
                continue
            before = body[max(0, m.start() - 12):m.start()]
            # a figure in a reference (Part I, 52; Ch. II, 15) or a date is not a mark
            if re.search(r"(?:Part|Ch|Sect|Bk|Book|[IVX]+|\d)[.,]?\s?$", before):
                continue
        found.append((m.start(), m.end()))
    return found


def stray_quotes(body):
    """(start, end) of each closing quotation mark with no opening one before it on the page: the readings often take
    a superior figure for one ("justification.’ Difficult"). An apostrophe within or ending a word is not one."""
    out, open_ = [], {"’": 0, "”": 0}
    for m in re.finditer(r"[‘“’”]", body):
        c = m.group(0)
        if c in "‘“":
            if c == "‘" and m.start() and body[m.start() - 1].isalpha():
                continue
            open_["’" if c == "‘" else "”"] += 1
            continue
        if c == "’" and m.end() < len(body) and body[m.end()].isalpha():
            continue                                    # don’t, Bergson’s
        if c == "’" and re.search(r"(?:s|in)$", body[max(0, m.start() - 3):m.start()]) and \
                re.match(r" [a-z]", body[m.end():m.end() + 2]) and not open_["’"]:
            pass                                        # a plural possessive (the senses’ data) is also stray
        if open_[c]:
            open_[c] -= 1
            continue
        if m.start() and re.match(r"[\w.,;:)]", body[m.start() - 1]) and re.match(r"\s|$", body[m.end():m.end() + 1]):
            out.append((m.start(), m.end()))
    return out


def stray_openers(para):
    """An opening quotation mark just after a note's mark, which nothing in the paragraph closes, is the figure read
    twice."""
    for m in reversed(list(re.finditer(r"(?<=\]) ([‘“])(?=\w)", para))):
        a, b = ("‘", "’") if m.group(1) == "‘" else ("“", "”")
        rest = para[m.end():]
        if len(re.findall(rf"{b}(?!\w)", rest)) <= rest.count(a):
            para = para[:m.start()] + " " + para[m.end():]
    return para


def printed_style(s):
    """As the book sets them: ellipses spaced (". . .", after a sentence ". . . .")."""
    s = re.sub(r"(?<=\w)\.\.\.\.", ". . . .", s)
    s = re.sub(r"“\s?\.\.\.\s?", "“. . . ", s)
    s = re.sub(r"\s?\.\.\.(?=\S)(?![”’.])", " . . . ", s)
    s = re.sub(r"\s?\.\.\.", " . . .", s)
    return s


def main():
    lines = TEXT.read_text(encoding="utf-8").split("\n")
    # pass 1: number the notes
    seq, on_page, chapter, page = 0, 0, "Preface", None
    notes = {}        # line index -> (page, number, chapter, text)
    report = []
    last = None       # the line index of the last note, which a "[+]" line carries on
    for i, l in enumerate(lines):
        m = re.match(r"<!-- Page (\d+)", l)
        if m:
            page, on_page = int(m.group(1)), 0
        elif re.match(r"#{1,2} ", l):
            chapter = l.lstrip("# ")
        elif l.startswith("[+] "):
            if last is None:
                sys.exit(f"page {page}: a note carried on with no note before it")
            if notes[last][0] in NOTE_IN_NOTE:      # the note on a note is whole; the note it belongs to carries on
                last = sorted(notes)[-2]
            p0, n0, ch0, b0 = notes[last]
            notes[last] = (p0, n0, ch0, (b0[:-1] + l[4:]) if b0.endswith("-") else b0 + " " + l[4:])
            lines[i] = None
        elif re.match(r"\[(?:\d{1,2}|[*°®•†‡§¶])\] ", l):
            seq += 1
            on_page += 1
            mark, body = re.match(r"\[(\d{1,2}|[*°®•†‡§¶])\] (.*)", l).groups()
            body = re.sub(rf"^(?:{SYMBOL}\s?)+", "", body)   # a mark read twice ("1 ° Cf.")
            if mark.isdigit() and int(mark) != on_page and not (page in NOTE_IN_NOTE and int(mark) == 1):
                report.append(f"| {page} | {chapter} | note {on_page} on the page | figure read as {mark} |")
            notes[i] = (page, seq, chapter, body)
            last = i
    # pass 2: the marks, page by page
    by_page = {}
    for i, (p, n, ch, _) in notes.items():
        by_page.setdefault(p, []).append(n)
    out, page, cur_chapter = [], None, "Preface"
    unmatched = 0
    page_lines = []

    def emit_page():
        nonlocal unmatched
        if page is None:
            return
        nums = by_page.get(page, [])
        inner = None
        if page in NOTE_IN_NOTE:
            inner, nums = nums[-1], nums[:-1]
            old, new = NOTE_IN_NOTE[page]
            k = next(k for k, l in enumerate(page_lines) if l.startswith(f"[^{nums[-1]}]: "))
            if page_lines[k].count(old) != 1:
                sys.exit(f"NOTE_IN_NOTE[{page}]: {old!r} not in note {nums[-1]}")
            page_lines[k] = page_lines[k].replace(old, new.replace("⟨⟩", f"[^{inner}]"))
        # a mark settled in MARKS may stand in a heading (Appendix X's title)
        body_idx = [j for j, l in enumerate(page_lines)
                    if l and (not l.startswith(("<!--", "[^", "{")) or l.startswith("{html}")
                              or (page in MARKS and l.startswith("{signature}")))   # a mark after a signature
                    and (page in MARKS or not l.startswith("#"))]
        joined = "\n".join(page_lines[j] for j in body_idx)
        if page in MARKS:
            fixes = MARKS[page]
            if len(fixes) != len(nums):
                sys.exit(f"MARKS[{page}]: {len(fixes)} marks for notes {nums}")
            for (old, new), n in zip(fixes, nums):
                if joined.count(old) != 1:
                    sys.exit(f"MARKS[{page}]: {old!r} occurs {joined.count(old)} times")
                joined = joined.replace(old, new.replace("⟨⟩", f"[^{n}]"))
            for old, new, k in SAME_NOTE.get(page, []):
                if joined.count(old) != 1:
                    sys.exit(f"SAME_NOTE[{page}]: {old!r} occurs {joined.count(old)} times")
                joined = joined.replace(old, new.replace("⟨⟩", f"[^{nums[k]}]"))
            spans = []
        else:
            spans = candidates(joined, set(range(1, len(nums) + 1))) if nums else []   # figures as printed: per page
            if nums and len(spans) < len(nums):
                more = sorted(set(spans) | set(stray_quotes(joined)))
                if len(more) == len(nums):
                    spans = more
            elif nums and len(spans) > len(nums):
                # a caret or the like beside a figure of the text: the figure is no mark
                marks = [(a, b) for a, b in spans if not re.fullmatch(r"\s?\d{1,2}", joined[a:b])]
                if len(marks) == len(nums):
                    spans = marks
        if nums and page not in MARKS and len(spans) != len(nums):
            unmatched += 1
            report.append(f"| {page} | {cur_chapter} | notes {', '.join(map(str, nums))} | "
                          f"{len(spans)} marks found: {'; '.join(repr(joined[max(0, a - 15):b]) for a, b in spans)} |")
            spans = []
        for (a, b), n in sorted(zip(spans, nums), reverse=True):
            joined = joined[:a] + f"[^{n}]" + joined[b:]
        new = joined.split("\n") if body_idx else []
        for j, k in enumerate(body_idx):
            page_lines[k] = new[j]
        out.extend(page_lines)

    for i, l in enumerate(lines):
        if l is None:
            continue
        if l.startswith("<!-- Page"):
            emit_page()
            page = int(re.match(r"<!-- Page (\d+)", l).group(1))
            page_lines = [l]
            continue
        if re.match(r"#{1,2} ", l):
            cur_chapter = l.lstrip("# ")
        if i in notes:
            _, n, _, body = notes[i]
            l = f"[^{n}]: {body}"
        page_lines.append(l)
    emit_page()
    text = "\n".join(l for l in out if l is not None)
    for old, new in FIXES:
        if text.count(old) != 1:
            sys.exit(f"FIXES: {old!r} occurs {text.count(old)} times")
        text = text.replace(old, new)
    text = text.replace("•.. ", ". . . ").replace("•..", ". . .")      # an ellipsis
    # a gathering's signature (VOL. I. 2 M) at a page's foot that the layout took for text
    text = re.sub(r"(?m)^(?:> )?(?:VOL|vol|Vol)\.?\.? ?[iIl1nu]{1,2}\.? ?[0-9]? ?[A-Za-z0-9]{0,2}\n", "", text)
    text = re.sub(r":-(?=\]?$)", ":—", text, flags=re.M)               # the book's colon and dash
    text = text.replace("1 : 000 $ 000", "1:000$000")                     # Brazilian reis, as printed
    text = re.sub(r"\$ (?=\d)", "$", text)                                # dollars
    text = "\n".join(stray_openers(l) for l in text.split("\n"))
    # the book's own asterisks (the Glossary's mark of a word Myers coined; a row of stars) are set as ∗, so that
    # the asterisks of the italics are not confused with them
    text = re.sub(r"(?<![\w*])\* (?=[A-Za-z])", "∗", text)
    text = re.sub(r"(?m)^(?:\* ){5}\*", "∗ ∗ ∗ ∗ ∗ ∗", text)
    OUT.write_text(printed_style(text), encoding="utf-8")
    REPORT.write_text("# Notes to check on the scan\n\n| PDF | chapter | notes | problem |\n|---|---|---|---|\n"
                      + "\n".join(report) + "\n", encoding="utf-8")
    print(f"{len(notes)} notes; {unmatched} pages with marks to settle; {len(report)} lines in {REPORT.name}")


if __name__ == "__main__":
    main()
