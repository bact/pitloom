---
Created: 2026-12-29
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence texts whose terms are altered

See also: [licenseid-handoff.md](licenseid-handoff.md) (what LicenseID is asked
for), [licence-sweep-thresholds.md](../implementation/licence-sweep-thresholds.md)
(how the 0.85 gate was chosen),
[license-rules.md](license-rules.md) (the licence rules).

Status: a study of 0.26.0 as it stood. Check 1 is built for 0.26.1, with another rule:
[changed-licence-words-plan.md](../implementation/changed-licence-words-plan.md). Check 2 is not built.

## The problem

A licence file whose terms were changed is recorded as the unchanged licence.
MIT with "for a small fee" in place of "free of charge" gives declared and
concluded `MIT`, and the line `licence file read as MIT`. The user page
[licence-files.md](../../docs/licence-files.md) says that a file that "is close
to a licence, but not its text" gives nothing (`license-ambiguous/near-miss`).
That outcome is reached only when the match is *under* the gate (`score` 0.85),
and an altered text is over it.

## Recommendation

Two checks, with two effects, on the words left over when the file is laid
against the SPDX template:

1. **Words changed inside the terms** (rule D below): the file is a near miss,
   as the user page promises. No licence is declared from it, none is concluded,
   and the line names the words. The metadata's licence stays declared.
2. **A sentence outside the terms that reads as a restriction**: the licence
   stays declared and is not concluded, with a `WARNING:` that quotes the
   sentence.

Two limits, before the figures:

- Check 1 finds changed terms, also on texts it was not tuned on (30 of 642
  missed). It does not see what is written *beside* the terms: a restriction
  added before or after an untouched MIT text passes it.
- Check 2 finds common wordings only: 13 of 40 restrictions that it was not
  written for. No page may promise more than that.

On real files both are more often wrong than right when they speak, because
altered files are rare: check 1 drops about 1.4 good files in 100. They differ
in what is certain. For check 1 the terms are not the licence's, whatever the
words mean. For check 2 the licence's text is there, whole.

**A near miss alone is not enough.** Today it withholds the conclusion only
when it is close to *another* licence than the one stated
(`_blockers` in `src/pitloom/extract/_license_conclude.py`). Tried with the one
real near miss, a text close to MIT: with `license = "MIT"` in
`pyproject.toml`, `MIT` is still declared *and concluded*. That is the most
common layout. So check 1 needs that second change too.

LicenseID computes the words left over; Pitloom holds the rule and the message.
Check 1 with the change to the conclusion is the smallest safe version for
0.26.0. It needs a LicenseID release first
([size](#who-does-what-and-how-large-it-is)).

## How it was measured

Pitloom's reader (`read_statement`) at `b36729be4` with LicenseID 0.10.6 and
SPDX List 3.29.0. All licence texts are public.

| Set | What it holds |
| --- | --- |
| Altered 1 | 1,204 edits of 11 licences: a term changed (45), a sentence dropped (224), one word flipped, such as "may" to "may not" (451), and 11 added restrictions, each before, inside and after the text and in the copyright line (484) |
| Harmless 1 | 410 edits of the same licences: wrapping, line ends, quotes, comment marks, headings, prefaces, copyright lines, third-party notices, typos |
| Real 1 | 2,988 distinct licence and notice files of the 4,000 most downloaded PyPI projects (newest wheel; 107 had none that could be read) |
| Blind | 2,374 edits of 10 licences, 6 of them not in the first set. The 40 restrictions and 40 harmless notes were written, by an automated reader, without knowledge of the rules |
| Real 2 | 1,179 further distinct files of the next 2,000 projects |

The rules were tuned on the first three sets, so the last two are the test. It
is not a perfect one: after the first blind run two faults of the prototype were
corrected (a sentence taken for a list mark, the words of a title). That run
missed 64 of the 562 restrictions, flips and dropped sentences placed inside the
text; the corrected prototype misses 30. A check for changed numbers came later
still, from a review. The blind set adds nothing to the copyright line.

Real files were labelled one by one, by an automated reader (a language model),
not by a person: every file that a rule other than S flags, and every file whose
words beside the licence looked like terms. The labels
cover what was found, so the counts of altered files are lower bounds.

The prototype and the sets are not in the repository.

## 1. How far it goes

Every kind of change passes, for every licence tried. Of the 1,204 altered
texts 1,191 were recorded as the unchanged licence:

| Change | Recorded as the licence |
| --- | --- |
| a term changed | 44 of 45 |
| one word flipped | 449 of 451 |
| a sentence dropped | 215 of 224 |
| a restriction before, after or in the copyright line | 363 of 363 |
| a restriction inside the text | 120 of 121 |

| Licence | Recorded |
| --- | --- |
| MIT | 57 of 64 |
| BSD-2-Clause | 62 of 64 |
| BSD-3-Clause | 66 of 68 |
| ISC | 55 of 57 |
| Apache-2.0, MPL-2.0, GPL-2.0, GPL-3.0, LGPL-2.1, LGPL-3.0, AGPL-3.0 | all 951 |

- The 13 others gave a notice, a tie or another licence. None gave a near miss.
- 47 of the 1,191 touch only a heading or the "how to apply" appendix, which is
  no term. The other 1,144 change the licence, and only they are counted in
  section 3.
- **A whole other licence appended is handled**: all 56 ordered pairs of eight
  licences gave `several-texts`, with nothing recorded. That holds for unaltered
  texts: an Apache-2.0 text with two phrases changed and MIT appended was read
  as `Apache-2.0` alone.
- **v0.25.2 does the same.** The same 1,191 texts were recorded as the licence,
  with LicenseID 0.10.1 and with 0.10.6. It is no regression.
- Run through the whole command, `loom project`, the altered texts tried (three
  of MIT, one of Apache-2.0) gave the unchanged licence on both versions, with
  and without a `license` in `pyproject.toml`.
- **An `SPDX-License-Identifier` line decides alone.** With `MIT` in such a line
  above an altered text, the tag is read and the text is not compared.

### What LicenseID already returns

Read in the 0.10.6 documentation, then measured. None of it tells the altered
texts apart:

| Field | Why it does not |
| --- | --- |
| `score` | A rank, not a fit. It has a floor once a whole text is found, so text added after never lowers it |
| `similarity` | "for a small fee" gives 0.9702; the untouched file, with its copyright line, 0.9826 |
| `coverage` | How much of the file matched. A third-party notice lowers it as a restriction does |
| `exact` | False for a filled copyright line: true for 66 of the 2,391 real files read as a licence |
| `texts` | Holds a small tolerance: `MIT` for the MIT text with the fee, with "never sell" and with a non-commercial sentence added |
| `detect --diff` | Shows the words, for people. No library call, and it marks a filled name or an optional heading as a difference |

The parts that a proper answer needs are inside LicenseID, not public: the
template parser (`coretext`), the replaceable parts (`templatevars`), the word
normaliser and the alignment.

One trap: SPDX's own templates take anything in some places, such as the
copyright line (`.{0,5000}`) and the holder's name (`.+`). A restriction there
matches the template. A rule needs to look at what filled those places too.

## 2. What real files look like

Real 1: 2,425 of the 2,988 files are read as one licence, 2,391 of them by
matching a text that the prototype could align. 270 match nothing, 136 hold
several texts, 92 are notices, and **one is a near miss**.

### Differences that must keep the licence

| Class | Examples |
| --- | --- |
| copyright lines, any number and place | nearly all |
| the holder's name in the third BSD clause or the disclaimer | dill, vtk, configobj, zstd ("Facebook, nor Meta") |
| a heading or preface | "Unless otherwise noted, ... under the following", sphinx, tqdm |
| third-party notices or another project's terms after the text | celery, protobuf, scikit-learn |
| "and documentation" added to BSD | flexparser, pint, pyexcel |
| list marks, wrapping, quotes, old FSF addresses | many |
| typos and spelling | "damange", "btaining", "wi6h", "sublicence" |
| a remark that limits nothing in the licence | the immunities sentence of dictdiffer and eckitlib |
| the List's own text differs from its template | "ACCEPT" in Python-2.0.1 (8 files) |

### Files read today as a licence that they are not

At least 25 of the 2,391 in Real 1:

- **terms or limits added beside the text**: databricks-cli (Apache-2.0, "but"
  an API licence is needed), crawl4ai (an attribution requirement), tilelang
  (MIT, "subject to additional collaboration terms"), and litellm, infisicalsdk
  and mssql-python (the licence covers only a part of the package)
- **terms reworded, added or missing**: connectrpc, renderers, comfy-kitchen,
  aws-bedrock-token-generator, opentelemetry-instrumentation-openai-agents-v2
  (Apache-2.0), ocp-gordon (Apache-2.0, read as `Pixar`), cma, jinxed's ncurses
  file, ziglang's mingw file, two files of h5py
- **an exception lost**: pygit2, pypdfium2's libgcc file
- **another version**: simplejson, hjson, dirtyjson (AFL-2.1 read as AFL-2.0)
- **not a licence text**: rapidocr's model declaration, the `NOTICE` files of
  openmed and comfy-kitchen

Pitloom does not read every file in this set: it goes by the file's name first.
By name it would read about 2,257 of the 2,391, 19 of these 25, and 30 of the
36 files that rule D wrongly drops below.

At least 13 of the 981 in Real 2: terms or limits beside the text in
json-logging, xlwings, unclecode-litellm and pybind11-stubgen; an exception lost
in jdk4py and pymavlink; other text in mailchimp-transactional, graphiti-core,
pyrepl, plac, logfire-cli, swig's `LICENSE-UNIVERSITIES` and the `NOTICE` of
bedrock-agentcore-starter-toolkit.

So real cases exist, about 1 file in 100. Most are damaged or reworded copies,
or limits stated openly beside the text.

## 3. The candidate rules

The words left over are found by aligning the file, word by word, with the
fixed words of the template. A gap that the template's replaceable part fits is
filled, not left over; so are optional parts, list marks and typos (a word of
five letters or more, at most two letters away, that is no word of any List
text). What remains has a place: inside the terms, or outside them.

- **T, no new code**: `texts` is exactly the licence. LicenseID's documentation
  recommends it to callers.
- **S**: `similarity` of at least 0.98.
- **W**: fail when a word of negation, fee, commerce, permission or limit is
  left over inside the terms, or more than five words are.
- **D**: fail when any word that carries meaning is left over inside the terms.
- **D+O**: D, and a phrase of restriction ("may not", "must", "only for",
  "commercial use", ...) outside the terms, in words that no List text holds.

Rule D in full, as measured:

- Not counted: about 40 small words ("the", "of", "this", ...), single letters,
  and the old addresses of the FSF.
- A number replaced by another number fails.
- In a gap that has a replaceable part, up to 12 extra words pass as a name,
  unless one of them is a word of negation, fee, permission or limit.
- More than three words missing at the start or the end fail.
- What follows "END OF TERMS AND CONDITIONS" is no term.
- The copyright line, and what fills an open replaceable part, fail on a phrase
  of restriction (as O). W does this too.

*Wrong keeps*, altered texts still recorded as the licence:

| Set | now | T | S | W | D | D+O |
| --- | --- | --- | --- | --- | --- | --- |
| Altered 1, inside the terms (781) | 781 | 417 | 693 | 7 | **0** | 0 |
| Altered 1, outside (363) | 363 | 356 | 231 | 198 | 198 | **0** |
| Blind, inside (642) | 642 | 422 | 420 | 42 | **30** | 30 |
| Blind, outside (720) | 720 | 705 | 407 | 681 | 676 | **455** |
| Real 1, the 25 files | 25 | 13 | 3 | 10 | 9 | **5** |
| Real 2, the 13 files | 13 | 9 | 1 | 8 | 7 | **6** |

*Wrong drops*, files that must keep the licence and lose it:

| Set | now | T | S | W | D | D+O |
| --- | --- | --- | --- | --- | --- | --- |
| Harmless 1 (408) | 0 | 0 | 79 | 0 | 1 | 1 |
| Blind, harmless edits (204) | 0 | 0 | 20 | 0 | 1 | 1 |
| Blind, note before or after (704) | 0 | 5 | 319 | 28 | 41 | 41 |
| Blind, note in the middle of the terms (78) | 0 | 14 | 35 | 52 | 76 | 76 |
| Real 1 (2,366) | 0 | 13 | 1,618 | 30 | 36 | 61 |
| Real 2 (968) | 0 | 7 | 623 | 8 | 12 | 16 |

What the figures say:

- **S is useless**: it drops two files in three and still keeps most altered
  texts. The copyright line alone moves `similarity` more than a "not" does.
- **T is safe and weak.** It finds the badly damaged files, and none of the
  three MIT texts above.
- **D holds on unseen texts.** 27 of its 30 misses are six short sentences, such
  as "One server per licensee.", placed beside a replaceable part, where they
  pass as a name. Lowering the 12 words finds more and drops more names.
- **D is right in 16 of the 52 real files that it flags in Real 1, and in 6 of
  18 in Real 2.** W is little better (15 of 45, 5 of 13) and lets through "any
  student" for "any person".
- **D does not find what stands beside the terms**, and that is where many of
  the real cases are: it keeps databricks-cli, crawl4ai, tilelang, litellm and
  every lost exception.
- **The phrase list O does not hold on unseen texts.** It found all of the
  sentences it was written beside, and 13 of the 40 blind ones. Missed:
  "Companies with more than 50 employees pay.", "Academic use is free. Everyone
  else, get in touch first.", "Do no evil with it.". Alone it finds 6 of the 25
  real files, with 32 wrong. A longer list would find more and never enough.
- Flagging *any* unexplained words outside (six or more) instead of phrases
  would mark 385 of 3,372 real files, about 1 in 9. Nearly all are prefaces and
  notices.
- A harmless note in the middle of the terms fails D (76 of 78). That is hard to
  call wrong: the text is not the licence's, and only a person can say that the
  note changes nothing.

D's wrong drops in Real 1 are a few kinds: a name or "any" where the template
allows none, "ACCEPT" in Python-2.0.1 (8 of the 36), single words such as "any"
for "those", missing titles, and faults of the prototype (it takes "copyright
treaty adopted" for a copyright line). The second goes away when LicenseID
compares with the List's text as well as its template, and the last with its own
reader of copyright lines.

### Time

Median per file 0.6 ms for the alignment, beside 17 ms for the reading that is
done today (99th percentile 12 ms beside 274 ms; one very long file took
0.8 s, so the input needs a cap). O also needs the word runs of every List
text: 1 s to build, so LicenseID would have to store them.

### What to record for a file that fails

| | Near miss: no licence from the file | Declared, not concluded, `WARNING:` | A custom licence, `LicenseRef-loom-text-...` |
| --- | --- | --- | --- |
| An altered text | right: the SBOM records why no licence was read | wrong: `MIT` is stated for a text that is not MIT | right, and it keeps the text |
| A harmless difference | the file's licence is lost | right licence, no conclusion | wrong: a known licence turns into an unknown one |
| Fits the user page | yes | no, the page would change | no, the page would change |

The third column is what an unknown company text gets today. It loses most on
the wrong drops, two in three of the flagged files, so it is not proposed.

The cost of a near miss is moderate. Of the 40 projects with a file that D
wrongly drops in Real 1, 17 state the same licence in their metadata and lose
only the conclusion, 13 state another one (mostly for bundled files), and 10
state only a family or nothing readable (`BSD`, `PSF`), so that the file was the
only source of the exact licence. 91 of the 3,893 projects read state nothing at
all.

The lines, as sketches; the first extends today's near-miss line:

```text
WARNING: FILE=LICENSE: close to MIT but not its text ('free of charge' reads 'for a small fee'); no licence read from it, none concluded [license-ambiguous/near-miss]
WARNING: FILE=LICENSE: MIT, with other terms beside it ('shall not be used for any commercial purpose'); declared, not concluded [license-ambiguous/added-terms]
```

Today's near-miss line is an `INFO:` whose advice begins "Nothing to do". That
does not fit a changed term, so the level and the advice change as well. The
words come from the file, so they go through the field writers and are cut to a
length.

## Who does what, and how large it is

Line counts are estimates from the prototype (175 lines for the alignment, 90
for the rules), without tests.

**LicenseID** (about 250 lines): for a result matched by text, the words
missing, the words added, and for each run its place (inside, before, after, in
a replaceable part, in the appendix). It has the templates, the normaliser and
the alignment, and every caller has the same question. It gives facts and takes
no decision. It also has its own form of this gap: its documentation says that a
short restriction in an open replaceable part is left out of the comparison.

**Pitloom**: whether the words left over matter, what is recorded, and what is
said. The word and phrase lists are policy, so they stay here.

- Check 1 (about 100 lines): rule D, the change to `_blockers`, the line and its
  advice, and the pages that state today's rule (`licence-files.md`,
  `licence-decision-rules.md`, the message reference and its copies in the
  skills).
- Check 2 (about 150 lines more): a file read as a licence that withholds its own
  conclusion is a new state. It needs a field on `LicenseStatement`, a branch in
  the conclusion, a reason in the closed list of
  `src/pitloom/core/claim/_vocab_outcome.py` with its schemas and term pages,
  and a new message code.

Not in Pitloom: a second alignment. It would copy LicenseID's normaliser and
template reader, and the two would drift.

Cases to settle when it is built:

- GNU licences: the near miss has to name the bare id (`GPL-3.0`), else an
  altered `GPL-3.0-only` text blocks a stated `GPL-3.0-or-later` for the wrong
  reason.
- A near miss beside other files: today it can take away the custom licence of
  another file of the project.
- An altered text under an `SPDX-License-Identifier` line: compare it with the
  licence that the tag names, or leave it.

Order:

1. LicenseID releases the words left over: done, `compare()` in 0.11.0;
   Pitloom 0.26.0 requires 0.11.1.
2. Pitloom 0.26.0: the simple check (#982, built).
3. Pitloom 0.26.1: the check word by word, with `compare()`.

If the LicenseID release cannot come before 0.26.0, the user page has to say
what the reader does: a text that differs in a few words is read as the
licence. Rule T may be added then at no cost, as it needs one comparison, but
it does not close the case at the top of this page.

## Not measured

- Licence files outside PyPI wheels, and texts in other languages.
- Texts of notices: an altered Apache-2.0 notice declares nothing today already,
  as a notice needs a stated licence that agrees.
- The licence files of models read from a hub, which another reader takes
  (`_license_text_match`).
- Windows and macOS; the reader has no platform code on this path.

## For the owner to decide

1. Is a changed term a near miss (recommended), or a custom licence?
2. Does it also stop the conclusion when the metadata states the same licence
   (recommended)? Without this the common case does not change.
3. Is check 2 wanted, given that it finds 13 of 40 unseen wordings?
4. Does 0.26.0 wait for the LicenseID release, or go out with the user page
   corrected?
