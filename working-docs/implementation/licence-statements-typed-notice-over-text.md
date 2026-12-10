---
Created: 2026-12-06
Last-Modified: 2026-12-06
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# A notice over a GNU licence text: rows 3, 11 and 14

See also: [licence-statements-typed-sweep.md](licence-statements-typed-sweep.md)
(where the three rows fail), [licence-statements-typed.md](licence-statements-typed.md)
(the modules), [reconcile-0-25-2.md](../design/provenance-taxonomy/reconcile-0-25-2.md)
(the case table) and
[licence-relation-handoff-prompt.md](licenseid/licence-relation-handoff-prompt.md)
(what is asked of LicenseID).

**Status:** measured, nothing built and nothing changed. Rows 3, 11 and
14 of the case table need the words "or (at your option) any later
version" that stand over a whole GPL text. LicenseID 0.10.1 does not
report them. This page measures whether Pitloom can read them apart
from the text, and how often the shape occurs.

## How it was run

`main` 4b25b6e, LicenseID 0.10.1, Python 3.13, Linux, 2026-12-06, a
scratch script kept out of the repository. The texts are the sweep's:
the GPL 2 text of pylint's `LICENSE` and the notice of
`_sweep_cases.GPL2_OR_LATER`. "Head" is what stands before the line
that is the licence's title (`GNU GENERAL PUBLIC LICENSE` and its
LGPL, AGPL and GFDL forms).

## What LicenseID says of the whole file

| Input | First rows | `variant_stated` |
| --- | --- | --- |
| the GPL 2 text | `GPL-2.0-only`, `GPL-2.0-or-later`, 0.9881 both | false |
| the "or later" notice, then the text | the same two, 0.9817 both | false |
| the text, then the "or later" notice | the same two, 0.9817 both | false |
| a "version 2 of the License only." notice, then the text | the same two, 0.9827 both | false |

`LicenseDetector.texts()` gives `GPL-2.0-only` for all four: it does
not report the notice as a second part. The phrase "any later version"
cannot be searched for in the file: the GPL 2 text holds it three
times itself, in its terms and its appendix.

## The head read as a statement of its own

| Head | `read_statement()` of the head alone |
| --- | --- |
| the "or later" notice | a notice, `GPL-2.0-or-later`, `variant_stated` true, `similarity` 1.0, `coverage` 0.0144 |
| the "version 2 only" notice | a notice, candidate `GPL-2.0`, `variant_stated` false, `similarity` 0.8134: no id |

With the head and the text as two statements of one file, `conclude()`
gives the proposed cell of each row. The "Head apart" column is the
same under every convention; the "One statement" column is convention
`only`:

| Row | Stated | One statement (as built, `only`) | Head apart | Proposed |
| --- | --- | --- | --- | --- |
| 3 | nothing | `GPL-2.0-only`, `variant-default` | `GPL-2.0-or-later`, `text-variant` | `GPL-2.0-or-later` |
| 11 | `GPLv2` | `GPL-2.0-only`, `variant-default` | `GPL-2.0-or-later`, `text-variant` | `GPL-2.0-or-later`, `text-variant` |
| 14 | `GPL-2.0-only` | `GPL-2.0-only`, `stated-twin` | none, variant `differs` | none |
| | `GPL-2.0-or-later` | the same, `stated-twin` | the same, `stated-twin` | |
| | `MIT` | none, `differs` | none, `differs` | |

The rule named for row 3 is `text-variant`, where the table says
`sole-statement`: the file is two statements once it is split. As one
statement, rows 3 and 11 give `GPL-2.0-or-later` by `variant-default`
under convention `or-later`, and `GPL-2.0` under `none` (by
`sole-statement` and `statements-agree`).

## How often the shape occurs

Of the 247 distinct files of the corpus (419 files; nine probes were
added after the sweep page's 238, four of them among the probes
below), 12 read as a GNU licence or hold one:

| Files | What they are | Words over the title |
| --- | --- | --- |
| pylint (GPL 2), astroid (LGPL 2.1), fickling (LGPL 3) | the whole text | none |
| numpy `LICENSE.txt` and its fixture copy | several texts, the GPL 3 text among them | the texts of other licences |
| dulwich `COPYING` (a fixture) | a dual-licence file: the Apache 2.0 text, then the GPL 2 text | prose ("version 2.0 or later"), an `SPDX-License-Identifier: Apache-2.0 OR GPL-2.0-or-later` tag and the whole Apache text |
| 5 probes | a notice or header alone (one reads as a tie) | no title |
| 1 probe | the built case of rows 3, 11 and 14 | the "or later" notice |

**No real file in this corpus has the GNU notice over a GNU text; one
states "or later" over it in another way.** dulwich's `COPYING` reads
as `Apache-2.0 OR GPL-2.0-or-later` from its tag, `variant_stated`
true, whole or split at the title; the part from the title reads as
`GPL-2.0`, and `texts()` gives `Apache-2.0` and `GPL-2.0-only`. Its
head by the title rule is a whole other licence text, not a notice. An
earlier count missed it: the scratch filter matched an id only at the
start of the expression. The three rows are measured on a built case
only. In the installed environment,
astroid, fickling and pylint state their variant in the metadata
(`-or-later`), and the conclusion comes from there (`stated-twin`).

## What it means for the plan

- Reading the head apart is enough for the built case and needs no
  change in LicenseID. It needs a rule of Pitloom's for where the text
  starts; the title line was found in every GNU text of the corpus
  (GPL 2, GPL 3, LGPL 2.1, LGPL 3).
- It does not cover a notice placed after the text, and the appendix
  of the GPL is itself such a notice, as a template.
- An "only" notice in prose is not read as stating the variant, in
  the four wordings tried (one `no-match`, three a notice with
  candidate `GPL-2.0`, at 0.8084 to 0.8231). So the mirror of row 14
  (`GPL-2.0-or-later` stated, the "only" notice over the text, head
  apart) concludes `GPL-2.0-or-later` by `stated-twin`, as run, where
  the words differ from the stated value. With nothing stated,
  convention `or-later` concludes `GPL-2.0-or-later` by
  `variant-default`, against the file's own words. A head of
  `SPDX-License-Identifier: GPL-2.0-only` is read as that id, and
  gives none, `differs`, beside `GPL-2.0-or-later` stated.
- The alternative is the request to LicenseID: say the variant, and
  where it is said, for a whole text with a notice beside it.
- Two more facts from the probes, for rule X: the GPL 3 header alone
  ties four ways (`GPL-3.0-only`, `GPL-3.0-or-later`, `LGPL-3.0-only`,
  `LGPL-3.0-or-later`), and with one copyright line it is a notice at
  0.8242 with no id.

## Not checked

- Real files with the notice wording: none was at hand. The corpus
  holds three whole GNU texts alone, dulwich's dual-licence file and
  numpy's file of several texts.
- Titles other than the four GNU ones; a head that holds a second
  notice. Tried once each, by a reviewer's scratch script: a copyright
  line, or a project name and a copyright line, before the notice
  makes the head a notice with no id (0.888, 0.789), and the built
  case still concludes `GPL-2.0-or-later` by `text-variant`; in a copy
  with CRLF line ends the scratch pattern finds no title, so no head.
- The LGPL, AGPL and GFDL texts under a notice: only GPL 2 was built.
- `conclude()` was given the head as a statement with the file's path;
  how the code stage labels two statements of one file is not designed.
