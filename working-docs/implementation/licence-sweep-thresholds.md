---
Created: 2026-12-05
Last-Modified: 2026-12-06
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The licence sweep: the thresholds of D8, measured

See also: [licence-sweep.md](licence-sweep.md) (the harness, the corpus
and the baseline every number here is read from),
[reconcile-0-25-2-plan-inputs.md](../design/provenance-taxonomy/reconcile-0-25-2-plan-inputs.md)
(what the owner ruled from this page; where this page says "proposed"
or "still has to rule", that page holds the ruling).

## The thresholds

Accepted by the owner on 2026-12-05, not yet in code: the D8b near miss
from 0.80, "matches nothing" under 0.80 or with no row, and the gate
kept on `score`. They go into the code stage of the claim model, not
into this change. All read the `similarity` of the row LicenseID ranks
first by `score`, never the row with the highest `similarity`.

**1. D8a, a notice that is the whole file: rule X (proposed).**

*What was withdrawn.* "`similarity` at or over 0.90, `coverage` under
0.2" was accepted and withdrawn by the owner the same day. The first
probes added their restrictions to msgpack's notice, which starts at
0.9023, so every addition fell under 0.90. On the clean header of the
licence's appendix (no copyright line; verified here on LicenseID
0.10.1, six of the taxonomy session's seven numbers to the digit) the
order is another:

| Text | `similarity` |
| --- | ---: |
| the header alone | 1.0 |
| header, then `NC` | 0.9472 |
| header, then "Non-commercial." | 0.9369 |
| header, then "No commercial use." | 0.9332 |
| "All rights reserved.", then the header | 0.9307 |
| a title line, then the header; header, then "Not for military use." | 0.9305 |
| one copyright line, then the header | 0.9247 |
| a URL line, then the header | 0.9234 |
| header, then "Commercial use is prohibited." | 0.9233 |
| copyright line, header, "No commercial use." | 0.9091 |
| a title, two copyright lines, then the header | 0.8904 |
| "This product includes software developed by...", then the header | 0.8847 |

A two-letter restriction passes 0.90 and a title with two copyright
lines fails: `similarity` falls with the number of words added, not
with what they say. (The seventh number, 0.8749 there, depends on the
title's wording.)

*Rule X.* Take out the lines Pitloom finds to be copyright notices,
then read the rest: the notice is the whole file when what is left is
a fragment ranked first alone, with `coverage` under 0.2 and a
near-exact `similarity`. Measured as a trial only (`_sweep_trials.py`,
on the `strip` rows of each file record), with the public
`pitloom.extract.copyright_notices.find_copyright_notices`: the harness
drops each line that equals one of the notices it returns. Pitloom has
no public "text without its notice lines"; the code stage needs one.

The 12 real files where a fragment ranks first, after the strip:

| File | Before | After | Lines out | What is left beside the header |
| --- | ---: | ---: | ---: | --- |
| cachecontrol `LICENSE.txt` (3 copies) | 0.9238 | 1.0 | 1 | nothing |
| msgpack `COPYING` (4 copies) | 0.9023 | 1.0 | 1 | nothing |
| sortedcontainers `LICENSE` | 0.9274 | 1.0 | 1 | nothing |
| watchdog `COPYING` | 0.8488 | 1.0 | 4 | nothing |
| tzdata `LICENSE` | 0.8638 | 0.9179 | 2 | a title, "Apache Software License 2.0" |
| coverage `NOTICE.txt` | 0.8647 | 0.8934 | 2 | the header reworded ("Except where noted otherwise, this software is licensed under...") |
| cyclonedx-python-lib `NOTICE` | 0.6103 | 0.6168 (XFree86-1.1) | 1 | no licence notice at all |
| certifi, packaging, sniffio, numpy `splitmix64` | 0.4854 to 0.7441 | the same | 0 | (under the gate before and after) |
| python-dateutil `LICENSE` | 0.4738 | several texts | 7 | (not a notice) |

The probes after the strip: the header with a copyright line, with
CRLF line ends or with a trailing blank reads 1.0. Benign lines that
still cost: a title (0.9305), "All rights reserved." on a line of its
own, which is no notice line (0.9307), a URL (0.9234), a "This product
includes" sentence (0.8847). No restriction passes: the highest is
`NC` at 0.9472; on msgpack's notice the five additions read 0.691 to
0.9233.

*The value: 0.99.* Nothing in the corpus lies between 0.9472 and 1.0, so
the data cannot tell 0.95 from 0.99; under 0.9472 benign lines and
restrictions are interleaved and no value parts them. 0.99 is the
strictest value that keeps everything that passes at all. In effect
the rule admits the licence's own header, copyright lines and white
space, and nothing else: tzdata and coverage stay notices with no id.

*What the owner still has to rule: the tie.* Every text that reaches
1.0 ties with `FSL-1.1-ALv2`, whose text holds the same header (`score`
1.0 and `similarity` 1.0 for both; `coverage` 0.0539 against 0.149).
"Ranked first alone" as worded therefore admits no Apache notice at
all:

| Rule X at 0.99 | Real files | Probes |
| --- | --- | --- |
| first alone | 0 | the GPL "or later" notice (its tie is its twin) |
| a tie at the top let through | 9 (4 distinct: the first four rows above) | also the header alone, with a copyright line, with CRLF, with a trailing blank |

The same tie is why the header with no copyright line reads as nothing
today, even with `Apache-2.0` stated, while one copyright line in front
makes it a notice: taking the notice lines out first, with today's
rule unchanged, would lose the four real notices.

*The tie-break, measured (after the ruling of 2026-12-05).* The tie is
let through by a rule of Pitloom's own, never by LicenseID's order.
That order, read in `licenseid.ranking.ranking_key` (0.10.1): the
score, a deprecated id last, popularity where it is switched on, then
the licence id; `Apache-2.0` came first only by its spelling. Two
candidates tried as trials (`pick_at_top`), on the texts tied at the
top after the strip, a twin counted as the same text:

- *lowest `coverage`*: the tied row whose licence text is the longest;
- *named in the text*: the one tied row whose licence the text names,
  that is, the words of its name in the licence list up to its version
  ("apache license", "gnu lesser general public license") stand in the
  text in that order (`names_licence`; the name is read from
  LicenseID's public `db.get_license_details`).

| Text (after the strip) | Tied at 1.0 | Lowest `coverage` | Named in the text |
| --- | --- | --- | --- |
| the four real Apache notices (9 files), the clean header and its copyright, CRLF and trailing-blank forms | `Apache-2.0` (0.0539), `FSL-1.1-ALv2` (0.149) | `Apache-2.0` | `Apache-2.0` |
| the GPL 3 notice of "How to Apply These Terms", alone or under a copyright line | `GPL-3.0-or-later` (0.0184), `LGPL-3.0-or-later` (0.0151) | `LGPL-3.0-or-later`: wrong | `GPL-3.0-or-later` |
| MIT without its warranty, the MIT grant alone, the MIT warranty alone | four or five texts | `FSL-1.1-MIT` (0.1034 to 0.1343): wrong | no id (none, or several, named) |
| the MPL 2.0 header, the AGPL 3 notice, the LGPL 2.1 notice, the GPL 2 "or later" notice | only its twin | the id, no tie | the id, no tie |

Lowest `coverage` fails twice: the LGPL 3 text is the shorter one of
the two that hold the GPL 3 notice, and among the texts that hold the
MIT paragraphs the longest is `FSL-1.1-MIT`, which a truncated MIT
text then reads as, under the 0.2 bound. Naming is right on every tie
tried and gives no id where it cannot tell. The GPL 3 notice shows
the same pattern as the Apache header: alone it reads as nothing
today, under a copyright line as a notice.

The other way round holds too: the FSL's own "Grant of Future License"
paragraph with the header reads `FSL-1.1-ALv2` alone at 1.0
(`coverage` 0.2565, so no id by rule X; `Apache-2.0` is second at
0.7393), the FSL's opening lines read `FSL-1.1-ALv2` at 0.8055, and a
sentence that points to the FSL by name is matched by name. No FSL
fragment tried reads as `Apache-2.0`.

Limits of the naming rule as tried: it is a match on normalised words,
so a notice that names two tied licences gets no id, and where the
name ends is cut at the first number, which was checked on the names
in the table only. No real file ties at the top, so both rules were
told apart on built texts alone.

*More headers.* Typed, not fetched, and read alone
(`_sweep_probe_headers.py`). The GPL, LGPL, AGPL, MPL and ECL ones are
the licence's own words for the head of a file, and the EPL 2.0
Exhibit A is in its text; the EPL headers are the Eclipse
Foundation's recommended wording, the CDDL one the OpenSolaris
header, "GPL 2 only" the Linux kernel's wording, and the Boost
sentence and the dual pointer are common project wording:

| Header | First row, `similarity` | Today | Rule X at 0.99 |
| --- | --- | --- | --- |
| ECL 2.0 (the Apache header with the name changed) | `ECL-2.0` 1.0, alone; `FSL-1.1-ALv2` 0.9466, `Apache-2.0` 0.8993 | notice | `ECL-2.0` |
| GPL 2, "or (at your option) any later version" | `GPL-2.0-or-later` 1.0, its twin only | notice | `GPL-2.0-or-later` |
| GPL 2, "version 2 as published by" (no licence text holds it) | `GPL-2.0-only` 0.8242 (`score` 0.8682) | notice | no id |
| LGPL 3 (the GPL 3 notice with "Lesser"; the LGPL 3 gives none) | `LGPL-3.0-or-later` 0.8279 (`score` 0.874) | notice | no id |
| MPL 1.1 | `MPL-1.1` 1.0 tied with `NPL-1.1` 1.0 | nothing; under a copyright line a notice of `MPL-1.0` | lowest `coverage`: `NPL-1.1`, wrong; named: `MPL-1.1` |
| EPL 2.0 | `SPL-1.0` 0.5325 | nothing | no id |
| EPL 2.0 with a Secondary License (Exhibit A filled in) | `GPL-2.0-only` 0.4788 (`score` 0.836); `EPL-2.0` second at 0.6505 | nothing | no id |
| EPL 2.0 Exhibit A as the text holds it, placeholder and all | `EPL-2.0` 1.0, alone (`coverage` 0.0196) | notice | `EPL-2.0` |
| EPL 1.0 | `RPSL-1.0` 0.5546 | nothing | no id |
| CDDL 1.0 | `ImageMagick` 0.5674 | nothing | no id |
| "Licensed under either of Apache 2.0 or MIT, at your option" | `Apache-2.0` 0.6595 | nothing | no id |
| "Distributed under the Boost Software License, Version 1.0." | `BSL-1.0` by `method` `name` | `BSL-1.0`, `single-text` | (no fragment) |

What this adds:

- A third tie where lowest `coverage` is wrong and naming is right
  (`NPL-1.1` is the shorter text that holds the MPL 1.1 header).
- The ECL 2.0 header differs from the Apache one by its name and URL
  only, and the two are told apart without a tie rule, both ways.
- Of these built headers, rule X at 0.99 admits those a licence text
  in LicenseID's list holds word for word, and no other. No real file
  of these licences is in the corpus, so this is what the 12 texts of the table
  show, not a general fact. The EPL 2.0 text does hold its Secondary
  Licenses notice (Exhibit A): as written there it reads `EPL-2.0` at
  1.0, and with the placeholder filled in, as a file would carry it,
  it falls to 0.6505, second. The recommended EPL headers and the
  CDDL one are in no text. All of these read far under the gate with
  a wrong nearest id, and by D8b as accepted they "match nothing".
  Each names its licence: reading them needs a rule on the name, not
  a value of `similarity`.
- A reworded notice (GPL 2 only, LGPL 3) is a notice today and gives
  no id under rule X: 0.99 costs these two.
- Today's reading of the MPL 1.1 header under a copyright line names
  the wrong version, and the Boost sentence, one line that points to
  a file, reads as the licence text itself (`single-text`).

*Beside it.* `coverage` under 0.2 keeps the truncated texts out after
the strip too (BSD-3-Clause without its disclaimer 0.4495, MIT without
its warranty 0.5118), the MIT grant alone only just (0.2168, and it
ties five ways); every notice is at 0.0596 or under.

**2. D8b, a near miss: `similarity` at or over 0.80**, first row under
the gate. Moves nothing in this corpus: no file lies between 0.80 and
the gate. It keeps out the pointer files whose nearest id is wrong
(packaging's at 0.7441 is the highest). No real near miss was observed,
so the value rests on what it keeps out, not on a case it names.

**3. D8b, "matches nothing": `similarity` under 0.80, or no row** (the
same value: no band between the two). 28 real files, 21 distinct. No
lower value is supported: under the gate `similarity` does not order
right from wrong (certifi's MPL notice, right, is the lowest at 0.4854;
packaging's pointer, wrong, the highest at 0.7441). By the route that
would read the file:

| Route | Files | Which |
| --- | ---: | --- |
| The project route reads it (`LICENSE`, `LICENCE`, `COPYING` or `COPYRIGHT`, with no suffix or `.txt`, `.rst`, `.md`, at the root) | 3 | certifi, packaging and sniffio `LICENSE`, each at its own root |
| The dependency route only (any `License-File`) | 25 | 16 prose files (`AUTHORS`, `CONTRIBUTORS`, `CHANGELOG`, `CODE_OF_CONDUCT`), cyclonedx-python-lib `NOTICE`, numpy's `splitmix64/LICENSE.md`, and 7 vendored copies of the packaging and certifi files deeper in pip and in three sdists |

The route is a fact of the path, so it is counted by file: a vendored
copy has its original's bytes and is on the other route. So a custom
text for "matches nothing" reaches a project's own SBOM through three
pointer or notice files, and a dependency's through every `AUTHORS` a
wheel lists as a `License-File`, wherever nothing else states a
licence. The notice-then-MIT probe (0.7811) is in the set too.

*A second condition, measured.* The set holds licence-like files
(pointers, a notice, a dedication) and files that are no licence, and
the real corpus has no licence text in a project's own words, so nine
texts were built (`_sweep_probe_texts.py`): six `custom-*` (terms of
use, "all rights reserved", a permissive text and a dedication in
plain words, a pointer to a file, a text in German) and three
`prose-*` (authors, a change log and a README, the last two with
licence words), beside the older `prose` probe. Each candidate says "a licence text all the same";
kept wrongly or lost wrongly is counted against that
(`second_condition`):

| Second condition | Real: 5 licence-like kept | Real: 16 prose kept | Built: 6 custom kept | Built: 4 prose kept |
| --- | ---: | ---: | ---: | ---: |
| LicenseID gives a row (any `similarity`) | 5 | 0 | 4 | 1 |
| Holds a licence word | 5 | 4 | 2 | 3 |
| Holds two licence words | 1 | 2 | 2 | 3 |

The two conditions on a file's name are facts of the path, counted by
file (a built text has no name):

| Second condition | Real: 12 licence-like files kept | Real: 16 prose files kept |
| --- | ---: | ---: |
| Named as a licence file, at any depth | 12 | 0 |
| Read on the project route | 3 | 0 |

The trial lists the files each condition keeps and loses; the split
into licence-like (certifi, packaging and sniffio `LICENSE`,
cyclonedx-python-lib `NOTICE`, numpy's `splitmix64/LICENSE.md`, and
their copies) and prose was made by hand from those lists.

- *LicenseID gives a row* parts the real files exactly, but not by
  design: it loses the permissive text in plain words and the German
  one (no row), and keeps the README (20 rows, nearest `AFL-2.1` at
  0.5208).
- *Licence words* (`copyright`, `liable`, `licence`, `permission`,
  `rights`, `warranty`; `_sweep_files.LICENCE_WORDS`) fail both ways:
  two `CHANGELOG`s, an `AUTHORS` and a code of conduct hold them, and
  four of the six custom texts do not. No file that LicenseID reads
  at the gate lacks every word.
- *The name* (`LICENSE`, `LICENCE`, `COPYING`, `COPYRIGHT`, `NOTICE`,
  alone or set off by `-`, `_`, `.`) parts the real files exactly and
  does not read the text, so no wording defeats it. It is the same
  test that picked the sdist files and most fixture files of this
  corpus; the files of an installed distribution are the ones that
  could fail it, and the 16 prose files are all there.
- The project route alone keeps 3 of the 12: it drops
  cyclonedx-python-lib's `NOTICE`, numpy's nested `LICENSE.md` and the
  7 vendored copies.

The five built headers that match nothing (EPL, CDDL, the dual
pointer) are kept by the row and by one word, and have no name here.

**Beside (D10): keep the gate on `score`.** A gate on `similarity` at
0.85 would lose the nine answers listed above, seven of them a licence
text held whole under other text. What neither number catches: the MIT
text followed by a no-commerce sentence reads as `MIT`, `single-text`
(`score` 1.0, `similarity` 0.9431, `exact` false).
