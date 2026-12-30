---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: which licence a package has, when its sources differ

See also: [README.md](README.md) (index of these notes),
[licence-text-altered-and-near-miss.md](licence-text-altered-and-near-miss.md)
(is this file the licence at all?),
[licence-matcher-limits-and-cost.md](licence-matcher-limits-and-cost.md) (what
the matching library can tell, and what it costs),
[dependency-licences-declared-and-concluded.md](dependency-licences-declared-and-concluded.md)
(the notes of November; some points here reverse them),
[root-licence-conclusion.md](../root-licence-conclusion.md) and
[licence-lists-as-built.md](../licence-lists-as-built.md) (what was built).

Work of 2026-12-22 to 2026-12-30, released in Pitloom 0.26.0 (2026-12-30).
**Checked today** means run on 2026-12-30 with `loom project` of `main` b7b230c5f
and LicenseID 0.11.1 (SPDX License List 3.29.0), on a small made-up project.
Other figures name their source and were not measured again. The inventories and
reviews named here were made by automated readers (language models), not by people.

## 1. Declared and concluded

- **Two sources that differ conclude nothing (#846).** `license = "MIT"` beside
  an Apache-2.0 `LICENSE` gives two `hasDeclaredLicense`, no
  `hasConcludedLicense` and one `WARNING:` (checked today). Before, the file's
  licence was concluded over the stated one, with a conflict record that said
  the two disagree. The order in which sources are read decides what to quote; it
  is no evidence of which is right.
  Do: let a conflict end the conclusion; never let the reading order settle it.
- **The rule for dependencies was reversed within a month.** In November nothing
  was concluded for a dependency, as only a person concludes
  ([section 4](dependency-licences-declared-and-concluded.md#4-concluded-needs-someone-who-concludes)).
  From #864 a dependency gets a conclusion by the project's own rules, and the
  claim names the rule (`sole-statement`, `statements-agree`, `stated-twin`), so
  that a reader can tell a tool's conclusion from a person's. The sweep of #864
  counted 275 licences concluded for the first time and none lost (the PR's own
  figure; it depends on the environment. **Provisional**: the SBOM-MinBench rerun
  may change every coverage figure that counts concluded licences).
  Do: when a tool concludes, write the rule beside the conclusion.
- **A conclusion of one source is still a conclusion.** Of 71 projects, 19 gained a
  concluded licence only because one lone source is now enough
  ([plan](../../design/provenance-taxonomy/wiring-step-7/licences.md), a run of
  2026-12-08). A consumer who reads "concluded" as "checked by someone" is wrong
  for those.
  Do: tell "one source said so" from "two sources agree" in the output.
- **The commonest conflict was silent on stderr.** The record was in the SBOM, but
  no line said why the package had no concluded licence, until #896.
  Do: say each outcome that removes a value on the terminal too.
- **An absent licence needs a reason.** A file that gave no licence left no trace in
  the SBOM. From #932 there is a source outcome, such as
  `Source: LICENSE | Outcome: inconclusive | Reason: several-texts`. The first
  version left out the case where a reader needs it most: a dependency that states
  nothing, with one unclear file. #952 added it.
  Do: list the ways to end with no value, and give each a reason before release.

## 2. Families: `BSD License` names no licence

- **A stated family beside a member of it is no conflict (#819).** The classifier
  `BSD License` beside a BSD-3-Clause file: both are declared, `BSD-3-Clause` is
  concluded. Beside an MIT file it is a conflict (both checked today). In the
  sweep of #819, 13 conflicts went and 12 dependencies gained a conclusion; no
  licence was lost
  ([as built](../licenseid/licence-families-built.md#sweeps)).
  Do: compare a family and a licence as set and member, not as two strings.
- **35 of the 89 `License ::` classifiers name no single licence.** LicenseID's
  table holds 49 that state an id, 5 that need an assumption and 35 with none
  (counted today, the same as in 0.9.4).
  Do: never turn a classifier into an id by its look.
- **"Cannot tell" is a third answer.** `in_family()` gives `True`
  (`BSD-3-Clause` in `BSD License`), `False` (`MIT`) or `None` (`BSD-3-Clause`
  in the bare word `BSD`, or `BSD-3-Clause OR MIT` in `BSD License`); checked
  today. Read as false, `None` makes a conflict nobody stated; read as true, it
  hides one.
  Do: carry the third answer to the place that decides.
- **Classifiers have gaps.** The trove list has no LGPL 2.1, so a version 2
  classifier says nothing against an LGPL-2.1 file (decision 2 of
  [root-licence-conclusion.md](../root-licence-conclusion.md)).
  Do: before calling a mismatch, ask whether the author could have said it better.

## 3. Lists: all of them, or a choice?

- **Pitloom gave one question two answers.** Several classifiers were joined by `AND`
  and concluded in one module; another took the same classifiers for a dual licence,
  a choice, and for that reason left the files unread. One was wrong for every
  package. From #867 each is declared and none concluded (`MIT License` and
  `ISC License (ISCL)`: two declared, a `WARNING:`; checked today, also with an MIT
  `LICENSE` beside them).
  Do: hold the reading of each list format in one table that every reader asks.
- **The formats really do differ.** As read on 2026-12-24, not again today:

  | A list in | Means | In whose words |
  | --- | --- | --- |
  | `CITATION.cff` 1.2.0, Maven | `OR` | "it is assumed their relationship is OR, not AND"; "can select any of them" |
  | Composer | `OR` | "when there is a choice between licenses" |
  | RubyGems | unstated | "the array itself does not state how the licenses combine" |
  | Trove classifiers, Hugging Face cards, Croissant | unstated | nothing on it |

  Sources and quotations:
  [licence-lists.md](../../design/licence-lists.md#2-what-each-formats-own-specification-says).
  A `CITATION.cff` list of MIT and Apache-2.0 gives `Apache-2.0 OR MIT`, declared
  and concluded (checked today).
  Do: cite the format's own sentence for each reading, and record "unstated" as an
  answer.
- **The case of the letters changes the answer.** `MIT/Apache-2.0` is read as
  `Apache-2.0 OR MIT` and concluded; `mit/apache-2.0` is kept as licence text
  (checked today). The ids of a model card are lower case, so the odd form is the
  usual one there. The slash itself means `OR` only by an old habit of Cargo, which
  now calls it deprecated.
  Do: test a separator with the spelling of each ecosystem.
- **The same list met three readers.** A Hub model card's `license: [mit, apache-2.0]`
  became the text `['mit', 'apache-2.0']`, Python's own print of a list; a local card
  ignored it without a word; a dataset card declared each. An inventory of 24
  sources, made by running and reading the code, found it (2026-12-24).
  Do: feed one list to every reader, and compare the answers in one test.
- **Two files are not a choice either.** `LICENSE-MIT` beside `LICENSE-APACHE`, the
  usual layout of a dual licence, gives two declared and none concluded. With
  `license = "MIT OR Apache-2.0"` stated, the expression is concluded (both checked
  today). The file names suggest a choice; they do not state it.
  Do: tell authors to state the expression; do not infer `OR` from file names.
- **A list is an attack surface.** Comparing each licence with each took a model card
  that lists 800 about 45 s
  ([list](../../design/releases-after-0-26-0.md), a measurement before the fix).
  #974 finds the pairs by licence id, with the same answer.
  Do: assume the author of a file can make any list as long as they like.

## 4. The variant: `-only` or `-or-later`

- **The GPL text does not say it.** The GPL 2 text alone is declared as the bare
  `GPL-2.0` and concluded as `GPL-2.0-only`, by a rule named `variant-default`;
  beside the `GPLv2+` classifier `GPL-2.0-or-later` is concluded (both checked
  today). `--license-variant only|or-later|none` sets the default (#899).
  Do: declare what the text holds; keep the guess in the conclusion, under a name.
- **The default can go against the file's own words, and still does.** With the
  notice "either version 2 of the License, or (at your option) any later version"
  *above* the whole GPL 2 text, 0.26.0 concludes `GPL-2.0-only` (checked today). The
  library reports the whole text, not the notice over it; and a search for "any later
  version" does not help, as the text holds that phrase itself. A corpus of 247
  files (2026-12-06) had no real file of this shape, so its frequency is unknown
  ([measurement](../licence-statements-typed-notice-over-text.md)).
  Do: read what stands over a licence text as a statement of its own.

## 5. Faults that green tests did not show

- **Not each licence file speaks for the package.** `NOTICE`, `AUTHORS` and
  `LICENSE-3RD-PARTY` do not, though some are listed as `License-File` by default.
  `FONT-LICENSE.txt` still counts, and costs the conclusion: Pitloom cannot tell what
  it covers (#864, #910).
  Do: decide by name what a file is about, before reading what it says.
- **Two runs number their licences alike.** A merge gave a package the licence of
  another SBOM, because two licence elements had one `spdxId` (#941). Each SBOM alone
  was right.
  Do: compare content before you unite two elements of one id.
- **The warning blamed the wrong file.** When a script set the licence, the line about
  a licence file that differs named `pyproject.toml` (#935).
  Do: assert the subject of a message, not only its presence.
