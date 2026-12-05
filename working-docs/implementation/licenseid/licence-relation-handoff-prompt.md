---
Created: 2026-12-05
Last-Modified: 2026-12-05
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID hand-off prompt: relation, variants, tag beside a text

See also: [licence-families-handoff.md](licence-families-handoff.md)
(the data and the first form of the ask, 2026-11-28),
[upstream-issues.md](upstream-issues.md),
[reconcile-0-25-2.md](../../design/provenance-taxonomy/reconcile-0-25-2.md)
(Pitloom's rulings of 2026-12-04, D1 to D11, which these asks serve).

A prompt to paste into a LicenseID session. Not handed over yet. Every
"today" below was run on LicenseID 0.10.1 from Pitloom's development
environment on 2026-12-05; nothing of it was read in LicenseID's source
except where a file is named. The LicenseID repository is not edited
from Pitloom.

## The prompt

```text
From Pitloom (consumer of LicenseID), four asks. Each says what Pitloom
needs, what 0.10.1 answers today (run 2026-12-05), and what is open for
you to decide. Do not edit Pitloom. Verify each "today" yourself before
you build on it: they are runs of the released wheel, not readings of
your source.

How to work: be mindful of resources. Use cheaper models and lower
effort for mechanical work (greps, running tests and linters, building
tables); keep the strongest model and higher effort for the design of
the relation and of the family data, and for anything with no clear
answer in advance. No needless fan-out of agents. Pass this paragraph
on in any brief you write.

Context. Pitloom now separates two things (its owner's rulings of
2026-12-04). A DECLARED licence is the reading of one statement taken
alone: a metadata value, a classifier, a licence file. A CONCLUDED
licence is Pitloom's decision over all statements of one package. To
decide, Pitloom must say how two statements RELATE. The words of the
first hand-off (narrowing, widening) each held two senses, so Pitloom
names instead the first LEVEL at which two statements part and HOW:

  levels: family > member (the version) > variant (-only, -or-later)
          > exception (WITH)
  kinds:  silent  = one side says nothing at that level
          differs = both say something there, and not the same
  plus:   same, unknown

  BSD License          vs BSD-3-Clause        member, silent
  BSD-2-Clause         vs BSD-3-Clause        member, differs
  GPL-2.0 (bare)       vs GPL-2.0-or-later    variant, silent
  GPL-2.0-only         vs GPL-2.0-or-later    variant, differs
  GPL-2.0-only         vs GPL-2.0-only WITH Classpath-exception-2.0
                                              exception, differs
  Apache Software License vs MIT              family, differs

"silent" is no conflict and Pitloom may conclude the more specific
side; "differs" is a conflict and Pitloom concludes nothing. Loosely in
SKOS: same = exactMatch, silent = narrowMatch or broadMatch by its
direction, differs = no mapping property.

ASK 1. Family data (the first hand-off, unchanged in substance).
Today: licenseid has no in_family, family_of or relation;
resolve("BSD License") and resolve("Apache Software License") are
category "unresolved". Pitloom keeps no table of families and will not.
Needed: for a trove classifier or family name and an SPDX id, whether
the id is a member of that family; for two SPDX ids, whether they share
a family and whether they are the same member. The data and the 15
packages behind it are in the first hand-off.

ASK 2. The relation in levels. Could relation(a, b), or whatever you
name it, answer with the level and the kind above (or give Pitloom the
parts to work it out: the family, the member, the variant and the
exception of each side)? Open for you: a full SPDX id with no WITH
against the same id WITH an exception. Pitloom rules it "differs" (no
WITH states that there is no exception); only a name that is not an
SPDX id is "silent" there. And expressions: Pitloom compares term by
term (a file that is MIT beside a stated "MIT OR Apache-2.0"
corroborates one term).

ASK 3. A variant that the input does not state.
Today, the GPL 2 text alone (pylint 4.1.4's LICENSE, 17,984
characters): detect() gives GPL-2.0-only, variant_stated False, texts
['GPL-2.0-only'], same_text ['GPL-2.0-or-later'], with the warning
"input: variant not stated: GPL-2.0; using GPL-2.0-only".
detect(variant="as-written") gives the same GPL-2.0-only; "or-later"
gives GPL-2.0-or-later. resolve("GPLv2") and resolve("GPL-2.0") give
GPL-2.0, category assumed_only.
(a) Pitloom's declared licence for that text is the bare id, GPL-2.0:
    what the text says and nothing more. Today the bare id is only in
    the warning's words. Could a text match with variant_stated False
    give the bare id under variant="as-written", or carry it in a field
    of its own? The six GFDL invariants families have no bare id: what
    then?
(b) A notice beside the whole text is not seen. Today: the standard
    "either version 2 of the License, or (at your option) any later
    version" notice ALONE gives GPL-2.0-or-later, variant_stated True.
    The same notice before or after the whole GPL 2 text gives
    GPL-2.0-only, variant_stated False, with the "variant not stated"
    warning. A "version 2 only" notice before the text: the same. The
    GPL's own appendix holds the "or later" wording as a template, so
    this is hard; but a notice outside the licence's own text is the
    originator stating the variant, and Pitloom would record it. Can
    the two be told apart?

ASK 4. A tag beside a text.
Today: for a file that holds an SPDX-License-Identifier line and a
whole licence text, detect() returns the tag's row only (method "tag",
exact True, texts None). With the tag "Apache-2.0" over the MIT text
the answer is Apache-2.0 and nothing shows the MIT text; the MIT text
alone gives MIT with texts ['MIT']. Pitloom records the tag as the
originator's statement and does not cut the tag line out to read the
rest itself. Could a tag row carry texts, or the text's own row follow
it, so that a caller can see that the two disagree?

Also measured, no ask, for your own check: the 12-line Apache 2.0
header alone has coverage 0.0564, similarity 0.9247, score 1.0, and the
second row is FSL-1.1-ALv2 with similarity 0.9663 (higher than the
first). With a Commons Clause condition after it: similarity 0.7440,
score 0.9187. Pitloom will judge "the file is only this notice" by
similarity, since score stays high with foreign text.

Please answer per ask: taken (and in which release), not taken (and
why), or needs more from Pitloom.
```

## Not checked

- Anything in LicenseID's source beyond `similarity.py`
  (`calculate_base_similarity`), `types.py` (`Detection`) and
  `result.py` (`public_result`), read for the `coverage` definition.
- LGPL, AGPL and GFDL texts for ask 3: only the GPL 2 text was run.
- Whether a newer LicenseID than 0.10.1 exists.
