---
Created: 2026-12-05
Last-Modified: 2026-12-05
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The licence sweep harness, and a baseline on `main`

See also: [reconcile-0-25-2.md](../design/provenance-taxonomy/reconcile-0-25-2.md)
(the rulings D1 to D11 this measures for),
[reconcile-0-25-2-plan-inputs.md](../design/provenance-taxonomy/reconcile-0-25-2-plan-inputs.md)
(its "Left to the plan" asks for the three thresholds; what the owner
ruled from this page), [adoption-0-10-1.md](licenseid/adoption-0-10-1.md) (the
earlier sweep of 301 files), `scripts/licence_sweep/` (the harness),
`tests/scripts/test_licence_sweep.py` and `test_licence_sweep_records.py`.

**Status:** the harness is built and changes no behaviour of Pitloom. The
owner accepted three values on 2026-12-05 (near miss, "matches
nothing", the gate on `score`); the D8a value was accepted and withdrawn
the same day, and rule X, measured below, takes its place as a proposal.
Since ruled (2026-12-05): rule X at 0.99, its tie let through with a
tie-break of Pitloom's own; where this page says "proposed" or "still
has to rule", the plan-inputs page holds the ruling.
No code applies any of them yet. Baseline: `main` ba3e4075 (0.25.2), LicenseID 0.10.1 (list
3.29.0), Python 3.13, Linux, 2026-12-05.

## Running it

```shell
licenseid update --source packaged          # once per environment
.venv/bin/python scripts/licence_sweep --out OUT                 # this tree
.venv/bin/python scripts/licence_sweep --base MAIN --head TREE --out OUT
.venv/bin/python scripts/licence_sweep --out OUT --manifest OLD/manifest.jsonl
.venv/bin/python scripts/licence_sweep --out OUT --only 'case-*' --files 'probe/*'
```

`MAIN` and `TREE` are two checkouts (two git worktrees). Each tree runs in
its own processes with `PYTHONPATH` set to its `src`; a run fails if the
`pitloom` a worker imported is not that tree's. Both trees use the
interpreter that runs the harness, so its environment (LicenseID, the
installed distributions) is the same for both. The corpus always comes
from one checkout (`--corpus-root`, default: the one holding the
harness). `SOURCE_DATE_EPOCH` is pinned. A full run of two trees takes
about two minutes with `-j 6`.

The network is blocked by `_netguard/sitecustomize.py`, on the
`PYTHONPATH` of every worker after the tree's `src`: Python imports it
at start-up in the worker and in each Python process the worker starts
with that environment. `connect`, `connect_ex`, `create_connection` and
`getaddrinfo` fail there, and each attempt is written to a file the
run counts (`network_attempts`). A worker without the guard stops.

A file over Pitloom's cap of 256 KiB, or one that cannot be read, is not
dropped: the manifest lists it as `skipped` with the reason and no
digest, stdout counts it (`CORPUS_SKIPPED`) and stderr names it. A
fixture that is no readable archive, a duplicate record id or a path
into the hostile fixtures ends the run with one `ERROR:` line.

Written to `OUT`:

| File | Holds |
| --- | --- |
| `manifest.jsonl` | one line per licence file: shown path, kind, distribution and version, sha256, size |
| `base.jsonl`, `head.jsonl` | the records of each tree, sorted; no machine path, no clock |
| `counters.json`, `counters.txt` | the counters of the base tree, with the list behind each and the threshold trials |
| `diff.json`, `diff.txt` | with two trees: every record that moved, by kind of move, counts on top |

Records: `file` (one licence file read alone: `read_license_text` with
nothing stated and with 11 stated values, LicenseID's first five rows,
the best `similarity` over all rows, an `SPDX-License-Identifier` tag
and what stands beside it, and where a fragment ranks first the rows of
the text without its copyright notice lines), `target` (one SBOM: its outcome and its
`INFO:`, `WARNING:` and `ERROR:` lines) and `element` (declared and
concluded licences, licence conflicts, and the provenance keys on the
element, the relationship and the licence element).

Kinds of move: record gained or lost; declared changed; concluded
gained, lost or changed; conflict gained or lost; provenance key
changed (a key appears on, or leaves, a role's licences); provenance
value changed (same keys and licences, another value); root changed;
stderr line changed; outcome changed; reading changed (per stated
value); detection changed (LicenseID's rows). A record can be listed
under several.

Checked: `main` against this branch gives 0 moves and byte-identical
record files (the branch changes nothing under `src/`); a scratch copy
of `main` with `_FRAGMENT_COVERAGE` set to 0.05 gives 49 moves (38
readings, 2 declared, 1 concluded gained, 1 conflict gained, 3
provenance keys, 1 provenance value, 3 stderr lines).

## The corpus of this run

434 licence files, 258 distinct by sha256; none skipped. Digest of the
whole manifest: `b00afe594aca...`.

| Kind | Files | Digest (first 12) | Follows |
| --- | ---: | --- | --- |
| `fixture`: licence-named files under `tests/fixtures/`, all of `license-texts/` | 44 | `af07bbcf6532` | the repository |
| `sdist`: licence-named members of the 21 `.tar.gz` fixtures, at any depth | 127 | `72289af1a855` | the repository |
| `probe`: 34 texts built from fixtures and fixed lines (`_sweep_probes.py`) | 34 | `bbddad179164` | the repository |
| `dist`: all of `.dist-info/licenses/`, and licence-named files of `.dist-info/`, of 164 installed distributions | 229 | `02407bd72b77` | the environment |

This is not the corpus of the 301-file sweep: that environment is gone,
sympy is not installed here, and this one counts every member of an
sdist and every file under `licenses/` (so `AUTHORS` and `CHANGELOG`
files too). The first three digests are the same on any machine at this
commit; the `dist` one changes with every upgrade. Nothing under
`tests/fixtures/aimodels/hostile/` is listed or opened (the walk does
not enter it, and a path naming it is refused).

SBOM targets, 90: 21 fixture projects, 21 sdists, 23 built cases each
as a project and as a wheel (no wheel is among the fixtures), one model
folder (a safetensors fixture and an MIT text) and the installed
environment. One target fails on every tree
(`sampleproject-hatchling-dynver`, an invalid version on purpose).

## Baseline on `main`

File level, the 400 real files (probes apart), nothing stated: 304 give
an id (295 `single-text`, 8 `variant-default`, 1 `text-variant`), 17 hold
several texts, 11 are a notice, 68 give nothing (42 are under 100
characters). With `Apache-2.0` stated the 11 notices give `Apache-2.0`
(`stated-agrees`); no other stated value moves more than 3 answers.

Element level: 315 element records in 90 targets; 287 with a declared
licence, 28 with a concluded one (17 sdist roots, 11 built projects; no
dependency, no wheel), 24 with a licence conflict (12 in the
environment, each a classifier text beside a file's id), 28 roots with
no licence at all, 40 tagged stderr lines, 0 network attempts.

| Counter | Files | Distinct | Real, distinct |
| --- | ---: | ---: | ---: |
| A fragment ranks first (`coverage` under 0.8, not in `texts`) | 51 | 38 | 12 |
| Holds an `SPDX-License-Identifier` tag | 6 | 6 | 4 |
| A tie at the top (two texts, at or over the gate) | 3 | 3 | 0 |
| First row under the gate of 0.85 | 14 | 7 | 6 |
| No row from LicenseID (100 characters or more) | 20 | 20 | 19 |
| Best `similarity` under 0.85 | 30 | 21 | 18 |
| Under 100 characters | 44 | 10 | 8 |
| An id although the first row's `similarity` is under 0.85 | 9 | 8 | 8 |
| Only one side has a `WITH` (elements) | 1 | | 0 |
| Wheel root with a licence file and no licence | 10 | | built cases |
| Metadata states an SPDX licence, a file read alone gives another | 32 | | 11 packages |

## The lists

**A fragment ranks first.** The 12 real files, with the first row's
`similarity`:

| File (one copy of each) | First row | `similarity` | `coverage` | `score` | Today |
| --- | --- | ---: | ---: | ---: | --- |
| sortedcontainers `LICENSE` | Apache-2.0 | 0.9274 | 0.0571 | 1.0 | notice |
| cachecontrol `LICENSE.txt` (3 copies) | Apache-2.0 | 0.9238 | 0.0571 | 1.0 | notice |
| msgpack `COPYING` (4 copies) | Apache-2.0 | 0.9023 | 0.0596 | 0.993 | notice |
| coverage `NOTICE.txt` | Apache-2.0 | 0.8647 | 0.0677 | 0.9554 | notice |
| tzdata `LICENSE` | Apache-2.0 | 0.8638 | 0.0639 | 0.9545 | notice |
| watchdog `COPYING` | Apache-2.0 | 0.8488 | 0.069 | 0.9395 | notice |
| packaging `LICENSE`, a pointer to two files (6 copies) | RPL-1.1 | 0.7441 | 0.0061 | 0.7441 | none |
| sniffio `LICENSE`, a pointer | MVT-1.1 | 0.6629 | 0.012 | 0.6629 | none |
| cyclonedx-python-lib `NOTICE` | Apache-1.1 | 0.6103 | 0.0532 | 0.6103 | none |
| numpy `splitmix64/LICENSE.md`, a CC0 dedication | Unlicense | 0.5222 | 0.2513 | 0.5222 | none |
| certifi `LICENSE`, prose then the MPL notice (3 copies) | MPL-2.0 | 0.4854 | 0.0669 | 0.5301 | none |
| python-dateutil `LICENSE`, a notice then BSD-3-Clause (2 copies) | Apache-2.0 | 0.4738 | 0.2639 | 0.9187 | several |

For each of the six Apache notices the next row is `FSL-1.1-ALv2`, and
in four its `similarity` is higher than Apache-2.0's (0.9653 against
0.9238 for cachecontrol). The built probes:

| Probe | First row | `similarity` | `coverage` | Today |
| --- | --- | ---: | ---: | --- |
| a GPL 2 "or later" notice alone | GPL-2.0-or-later, `variant_stated` | 1.0 | 0.0144 | notice |
| BSD-3-Clause without its disclaimer | BSD-3-Clause | 0.9345 | 0.4633 | notice |
| MIT, the grant paragraph only | MIT-advertising | 0.9071 | 0.3687 | notice |
| MIT without the warranty paragraph | MIT | 0.9041 | 0.5471 | notice |
| msgpack's notice, then "Commercial use is prohibited." | Apache-2.0 | 0.8786 | 0.0621 | notice |
| the notice, then a no-commerce sentence (19 words) | Apache-2.0 | 0.8721 | 0.0708 | notice |
| the notice, then "the remainder is proprietary" | Apache-2.0 | 0.8552 | 0.0708 | notice |
| the notice, then a Commons Clause condition | Apache-2.0 | 0.7353 | 0.0953 | notice |
| the notice, then both | Apache-2.0 | 0.6813 | 0.1066 | notice |

Every one of the five "notice, then a restriction" probes gives
`Apache-2.0` by `stated-agrees` when `Apache-2.0` is stated: today's
rule reads a stated id into a notice whatever follows it.

**A tag.** boolean.py `README.rst` (`BSD-2-Clause`; 2,800 characters
beside it, no licence text), dulwich `COPYING` (`Apache-2.0 OR
GPL-2.0-or-later`; 29,513 characters beside it that LicenseID reads as
no one text), license-expression `NOTICE` (`Apache-2.0`; beside it an
Apache notice, 0.8785), the SPDX model's `LICENSE` (`CC-BY-4.0`; beside
it the text of `Community-Spec-1.0`, 0.9989: the tag and the text
differ). Probe: an `Apache-2.0` tag over the MIT text reads as
`Apache-2.0`, `single-text` (beside it MIT, 0.9751). A tag alone in a
file (28 characters) gives nothing today: LicenseID has the row
(`method` `tag`), Pitloom's length test comes first.

**Ties.** None in the 400 real files as they are. Two probes, the
clean Apache header alone and with a trailing blank, tie `Apache-2.0`
with `FSL-1.1-ALv2` (both `score` 1.0, `similarity` 1.0) and give
nothing, stated or not. A third: the MIT warranty
paragraph alone scores 1.0 for `ECL-1.0`, `FSL-1.1-MIT`, `Linux-OpenIB`,
`MIT` and `MIT-0`, each `similarity` 1.0, and gives nothing.

**Under the gate.** Six real files: the five "none" rows of the first
table (0.4854 to 0.7441) and numpy `highway/LICENSE` (Apache-2.0, 0.7008,
`coverage` 1.0, three texts held: several). The nearest id is wrong for
four of them (RPL-1.1, MVT-1.1, Apache-1.1, Unlicense) and right for
certifi's, the lowest. Probe: the Apache notice then the MIT text gives
MIT at 0.7811 (`score` 0.8128) and nothing today.

**Low against everything.** 19 real files have no row: 5 hold several
texts (`texts()` names them), 14 are `AUTHORS`, `CONTRIBUTORS`,
`CHANGELOG` and `CODE_OF_CONDUCT` files that wheels ship under
`licenses/`. Files with rows and a best `similarity` under 0.85: the six
above, and those of the next list.

**An id although `similarity` is under 0.85** (the gate reads `score`):
ast-serialize `crates/LICENSE` and ruff `LICENSE` (MIT, 0.1051: the MIT
text first, then 20,000 characters of other notices), pymdown-extensions
`LICENSE.md` (MIT, 0.4168), license-expression `README.rst` (Apache-2.0,
0.4729, `coverage` 0.9347, not in `texts`: a README read as a licence),
numpy `random/LICENSE.md` (BSD-3-Clause, 0.5887), mdurl (MIT, 0.6413),
tqdm (MIT, 0.7248), onnx `NOTICE` (BSD-3-Clause, 0.8181), numpy
`dragon4_LICENSE.txt` (MIT, 0.8479). Seven of the nine hold the text
whole. Of the 303 answers that have a `similarity`, 262 are at 0.95 or
over, 21 from 0.90, 11 from 0.85 and 9 under.

**Only one side has a `WITH`.** No real element. The built case (row
15: `GPL-2.0-only WITH Classpath-exception-2.0` stated, the plain GPL 2
text): declared as stated, concluded `GPL-2.0-only` by `stated-twin`,
one conflict Annotation.

**Wheel roots.** Each of the ten built wheels that holds a licence file
and states nothing ends with no licence (one text under `licenses/` or
right in `.dist-info`, twins, an id line, a tag, a notice, several
texts). The 13 that state a licence keep it alone: no concluded licence,
no conflict (`Apache-2.0` stated over the MIT text). The model folder's
root has none either, with an MIT `LICENSE` beside the model.

**Metadata against a file read alone**, 32 pairs in 11 packages of the
environment (today these files are not read, since the metadata states
an SPDX licence):

- 3, only the variant parts them (the stated id has the file's text):
  astroid `LGPL-2.1-or-later` and fickling `LGPL-3.0-or-later` and pylint
  `GPL-2.0-or-later`, each against the bare text read as `-only`.
- 14, the file's id is one term of the stated expression (D6): numpy
  (11), packaging (2), tqdm (1).
- 2, a top-level file of another licence: ml-dtypes `LICENSE.eigen`
  (`MPL-2.0` beside `Apache-2.0`), onnx `NOTICE` (`BSD-3-Clause` beside
  `Apache-2.0`).
- 13, a bundled part's file deeper down: pip's vendored packages (8),
  h5py (3), flit-core (1), numpy `lapack_lite` (1).

So a dependency setting that compares every file would raise 15
conflicts here that are no disagreement about the package's own licence.

**The case table, run.** Project route as the table says, with three
readings to correct in `reconcile-0-25-2.md` (since noted on the
plan-inputs page):

| Row | Case | Project today | Wheel today |
| --- | --- | --- | --- |
| 1 | none; MIT text | declared MIT, `single-text` | no licence |
| 2 | none; GPL 2 text | declared GPL-2.0-only, `variant-default` | no licence |
| 3 | none; "or later" notice, then the GPL 2 text | declared GPL-2.0-only, `variant-default` | no licence |
| 4 | none; `Apache-2.0` as the whole file | declared, `stated-in-file` | no licence |
| 4 | none; a tag line alone | no licence | no licence |
| 5 | none or MIT; an Apache notice | none from it, one `INFO:` | as stated |
| 7 | none; several texts | none, one `INFO:` | no licence |
| 8 | MIT; MIT text | declared and concluded MIT | declared only |
| 9 | LGPL-3.0-or-later; LGPL 3 text | declared and concluded as stated | declared only |
| 9 | Apache-2.0; an Apache notice | declared and concluded, `stated-agrees` | declared only |
| 10 | `GPLv2`; GPL 2 text | declared GPL-2.0, concluded GPL-2.0-only, a conflict | declared only |
| 11 | `GPLv2`; notice, then the text | as row 10: concluded GPL-2.0-only, `variant-default` | declared only |
| 12 | Apache-2.0; MIT text | declared Apache-2.0, concluded MIT, a conflict | declared only |
| 13 | MIT; GPL 2 text | concluded GPL-2.0-only, a conflict | declared only |
| 14 | GPL-2.0-only; notice, then the text | declared and concluded GPL-2.0-only, no conflict | declared only |
| 15 | GPL-2.0-only `WITH` Classpath; GPL 2 text | concluded GPL-2.0-only, `stated-twin`, a conflict | declared only |
| 16 | MIT OR Apache-2.0; MIT text | declared `Apache-2.0 OR MIT`, concluded MIT, a conflict | declared only |
| - | classifier `BSD License`; BSD-3-Clause text | declared a custom text, concluded BSD-3-Clause, a conflict | declared only |

1. Row 10 as run has a conflict Annotation (`GPL-2.0` against
   `GPL-2.0-only`), which the table's "today" does not say.
2. Rows 3, 11 and 14: LicenseID sets `variant_stated` only for the notice
   alone. An "or later" notice in front of the whole GPL 2 text reads as
   the bare text (`variant_stated` false, `GPL-2.0-only` by the default),
   so "the text states its variant" is reached today only by a file that
   is nothing but the notice, which is a fragment and gives no id without
   a stated one. Rows 11 and 14 "today" (`text-variant`) do not happen
   with a whole text.
3. Row 15, now run: the stated exception is dropped from the conclusion.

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
rule unchanged, would lose the four real notices. `Apache-2.0` was the
first of the tied rows in all eight texts; how LicenseID orders a tie
was not looked up. Recommended: let this tie through and take the
first row, since a file that is only the header names the Apache
License in its own words; it needs the owner's word, as it reads one of
two equal rows.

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
same value: no band between the two). 26 real files, 19 distinct. No
lower value is supported: under the gate `similarity` does not order
right from wrong (certifi's MPL notice, right, is the lowest at 0.4854;
packaging's pointer, wrong, the highest at 0.7441). By the route that
would read the file:

| Route | Files | Distinct | Which |
| --- | ---: | ---: | --- |
| The project route reads it (`LICENSE`, `LICENCE`, `COPYING` or `COPYRIGHT`, with no suffix or `.txt`, `.rst`, `.md`) | 6 | 4 | certifi, packaging and sniffio `LICENSE` at their own root; the same two names inside pip's vendored copies and numpy's `splitmix64/LICENSE.md`, which the route reaches only where that part is itself the project |
| The dependency route only (any `License-File`) | 20 | 17 | 14 prose files (`AUTHORS`, `CONTRIBUTORS`, `CHANGELOG`, `CODE_OF_CONDUCT`), cyclonedx-python-lib `NOTICE`, and vendored copies of the packaging and certifi files deeper in three sdists |

(Two digests are on both routes.) So a custom text for "matches
nothing" reaches a project's own SBOM through three pointer or notice
files, and a dependency's through every `AUTHORS` a wheel lists as a
`License-File`, wherever nothing else states a licence. The
notice-then-MIT probe (0.7811) is in the set too.

**Beside (D10): keep the gate on `score`.** A gate on `similarity` at
0.85 would lose the nine answers listed above, seven of them a licence
text held whole under other text. What neither number catches: the MIT
text followed by a no-commerce sentence reads as `MIT`, `single-text`
(`score` 1.0, `similarity` 0.9431, `exact` false).

## Not checked

- Windows and macOS: the harness was run on Linux only. Its tests carry
  the `platform` marker; path masking is tested with Windows spellings.
- Linters: every one of `CLAUDE.md` is clean on `scripts/licence_sweep/`
  (pylint run from inside the folder, as its modules import each other
  by bare name). `pyrefly check` keeps its 4 errors of `main` (`fuzz/`,
  `scripts/check_sbom_license.py`). CI lints none of `scripts/`.
- The 301-file corpus was not rebuilt, and no number here was compared
  with that sweep's.
- Real wheels: every wheel target is built by the harness. Real
  wheels' `METADATA` and licence files are covered at file level only
  (the installed distributions).
- Hugging Face, Git and PyPI URL targets, `embed-wheel --project-dir`,
  the Hatchling hook and the CLI: not swept (library API, local targets).
- The stated values are 11; the adoption sweep used 13 to 16 others.
  The LGPL 2.1 "any later version" notice and the one-line MPL header of
  that page are not among the probes.
- Thresholds: tried on six real notices, all Apache 2.0, and on 34
  built texts. No real notice of another licence, no real near miss and
  no real tie is in the corpus. Rule X was tried on the Apache header
  only; the header of no other licence (MPL, GPL beyond one notice) was
  built, and how LicenseID orders two rows of one score was not read.
- Rule X drops a line by its text: a line the notice finder leaves out
  by its place (the FSF's own notice heading a GNU licence) and that is
  spelt like a notice elsewhere in the file would go too. None is in
  the corpus.
- The network guard does not cover a program that is not Python, nor a
  Python started without the environment or with `-I`, `-E` or `-S`.
  The model folder is generated without `offline`: for a local model
  file Pitloom answers that option with a `WARNING:` that it has no
  effect.
- Provenance is read from the `fields` Annotations; the `comment` text
  of an element is not compared. A licence element shared by several
  packages carries the provenance of one (`shared` in the record).
- The harness imports one private name, `read_license_text` of
  `pitloom.extract._license_text_match`, and keeps copies of five
  private values (the 256 KiB cap, the 100-character floor, the 0.85
  gate, the 0.8 fragment bound, the project route's file names); a test
  compares each with its source. The corpus's name rule is wider than
  Pitloom's (`NOTICE`, `LICENSE.APACHE`).
- Mutation testing of the harness, the manual CLI checks and coverage
  of the new files were not run (no change under `src/`).
