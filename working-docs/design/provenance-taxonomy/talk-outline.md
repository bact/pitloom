---
Created: 2026-12-05
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Talk outline: who says what in an SBOM, and how sure

See also: [README.md](README.md) (the claim model),
[reconcile-0-25-2.md](reconcile-0-25-2.md) (the licence rulings of
2026-12-04 and what was measured), [alignment.md](alignment.md) (PROV-O,
SOSA, SIO), [basis.md](basis.md), [method.md](method.md),
[conflict.md](conflict.md).

Material for slides, one section for each slide. Each is marked
**stable** (ruled; the words will not move), **ruled, not built** (the
decision stands, the output does not show it yet) or **open**. Every
number was run on LicenseID 0.10.1 and Pitloom 0.25.2 on 2026-12-04 or
2026-12-05; the runs are named in the pages linked. Nothing here is a
new decision.

## 1. The problem (stable)

An SBOM field holds one value. It does not say who stated it, whether
anyone measured it, or what the tool did to it on the way.

- One package, three licence statements: metadata says `GPLv2`, a
  classifier says "GNU General Public License v2 or later", the licence
  file is the GPL 2 text with no notice. Which goes in the SBOM, and as
  what?
- SPDX gives two slots, `hasDeclaredLicense` and `hasConcludedLicense`.
  Tools fill them by habit, not by a rule a reader can check.

## 2. A claim, not a value (stable)

Every recorded fact is a claim with five facets.

| Facet | Question | Values |
| --- | --- | --- |
| Source (+ Kind) | where was it read | a file, a field, a registry, the artefact itself |
| Asserter | whose statement is it | `originator`, `sbom-tool`, `sbom-author`, `other-party`, `ai-agent` |
| Basis | on what does it rest | `declared`, `measured`, `detected`, `inferred`, `lower-bound`, `not-measured` |
| Method (+ Technique, Tool) | what did the tool do | `read`, `parsed`, `matched`, `derived`, `synthesized` |
| Change | how does the written value differ from the source | `form`, `respelled`, `expanded`, `cut`, `escaped`, `split` |

Speaker note: the facets are independent. A licence file matched to an
id is the originator's declaration (`originator`, `declared`) reached
by matching (`matched`): three facets, three different answers.

## 3. Declared and concluded, by rule (ruled, not built)

- **Declared** is the reading of one statement taken alone. No hint
  from another statement, no guessed variant.
- **Concluded** is the tool's decision over all the statements of one
  element, and it names the rule that decided.

| | Stated in the package | Declared | Concluded |
| --- | --- | --- | --- |
| As written | `GPLv2` | `GPL-2.0` (canonical spelling, nothing more) | |
| A supporting source states the variant | + an "or later" notice | `GPL-2.0` | `GPL-2.0-or-later`, rule `text-variant` |
| Nothing states it | + the bare GPL 2 text | `GPL-2.0` | `GPL-2.0-only`, rule `variant-default` (a convention, by a setting) |

Speaker note: the guess never enters the declared licence. The one
conclusion that rests on no evidence has a name of its own and a switch.

## 4. How two statements relate (ruled, not built)

Name the first level at which they part, and how.

| First level that parts | `silent` (one side says nothing there) | `differs` (both speak, not the same) |
| --- | --- | --- |
| family | - | `Apache Software License` against the MIT text |
| member | `BSD License` against the BSD-3-Clause text | `BSD-2-Clause` against the BSD-3-Clause text |
| variant | `GPL-2.0` against `GPL-2.0-or-later` | `GPL-2.0-only` against `GPL-2.0-or-later` |
| exception | a classifier against `... WITH Classpath-exception-2.0` | `GPL-2.0-only` against `GPL-2.0-only WITH Classpath-exception-2.0` |

Two rules, one line each:

- `silent`: no conflict; conclude the more specific side.
- `differs`: a conflict that names its level; conclude nothing.

Loosely in SKOS: `same` is `skos:exactMatch`; `silent` is
`skos:narrowMatch` or `skos:broadMatch` by direction; `differs` has no
mapping property. (The SKOS wording was not checked word for word.)

## 5. The rules of a conclusion (ruled, not built; names open to one more change)

| Rule | Confident because |
| --- | --- |
| `sole-statement` | one declared licence, one source |
| `statements-agree` | several sources, the same licence |
| `stated-twin`, `stated-agrees`, `stated-tie` | a stated id settles what the file alone leaves open |
| `text-variant` | the text's own words state the variant |
| `narrowed` | a file gives the member of a family the metadata names (needs family data) |
| `variant-default` | a convention, by a setting: nothing states the variant |

No conclusion: any `differs`, an unknown family, a file of several
licences, a tie nothing breaks. The SBOM author's own value always wins.

## 6. A score is not a fit (stable: measured)

The 12-line Apache 2.0 header, through LicenseID 0.10.1:

| Input | `coverage` | `similarity` | `score` |
| --- | --- | --- | --- |
| the header alone | 0.0564 | 0.9247 | 1.0 |
| the header, then a Commons Clause condition | 0.0922 | 0.7440 | 0.9187 |
| the header, then "the remainder is proprietary" | 0.0809 | 0.7947 | 0.9187 |

- `coverage` is the input's length against the licence's: a size.
- `score` ranks candidates and stays high with foreign text after the
  notice.
- `similarity` is the fit. Quote it, and gate on it.
- For the header alone, the second candidate (`FSL-1.1-ALv2`) has a
  higher `similarity` than Apache-2.0: "a notice was found" can mean
  another licence.

## 7. What the tool cannot see (stable: measured)

| Input | Answer |
| --- | --- |
| the GPL 2 text alone | `GPL-2.0-only`, variant not stated (a guess, and it says so) |
| the "or later" notice alone | `GPL-2.0-or-later`, variant stated |
| the notice, then the whole text | `GPL-2.0-only`, variant not stated: the notice is not seen |
| a tag `Apache-2.0` over the MIT text | `Apache-2.0`; nothing shows the MIT text |

Speaker note: a match is tool output, not the truth about the file. The
record has to keep "stated" apart from "guessed", which is what
`variant_stated` and the claim's `Method` are for.

## 8. The same package, three answers (stable: read and run)

Whether a licence file is read at all depends on how the package
arrives:

| Target | Licence files read to an id |
| --- | --- |
| a project directory, an sdist | always |
| a wheel | never (opened for the copyright notice only) |
| a model on a hub | only when the card states no licence |
| a dependency | only when its metadata names no SPDX licence |

Run: a wheel with the MIT text and silent metadata gets no licence.
Ruled: always read for the root of every target; for dependencies by a
setting.

## 9. When a source gives nothing (ruled, not built)

- Silence is not an error: a field a source lacks stays absent.
- A source that was tried and not read leaves one record on the
  element: the source, `failed` or `refused`, and a reason from a small
  closed list (fault, limit, policy, denied, reference, not-able).
- A stand-in the format forces (the name `unknown`, a creation time of
  1970) is no claim, and is marked `placeholder-...`.

## 9b. What the tool made itself, said once (ruled, not built)

- Some values come from no source: the tool composes a package URL from
  the name and the version, and computes a hash from the bytes.
- Measured (offline runs over the fixtures, not checked twice): the package URL has no
  entry on 147 of 147 dependencies, so "the tool made it" and "a source
  said it, the entry is missing" look the same.
- One record about the run sits on the document: the limits in force,
  and a default per such field. A field is read in three steps: its own
  entry; else the default; else the SBOM does not say.
- One line for 147 dependencies, where an entry on each would be 147.

Example and the rule:
[wiring-steps-3-to-6-measured.md](wiring-steps-3-to-6-measured.md#ruled-for-steps-3-to-5-a-value-the-tool-composes);
the run record:
[flip.md](wiring-step-2/flip.md#example-one-gguf-model).

## 10. Where this meets the standards (stable, loose mappings)

- PROV-O: the source is what the tool's act `prov:used`; the tool is a
  `prov:SoftwareAgent`; the technique a `prov:Plan`.
- SOSA: technique = `sosa:Procedure`, tool = `sosa:Sensor`.
- SKOS and SSSOM for the relation of two statements.
- BSI TR-03183-2: "original licence" maps to declared, "distribution
  licence" to concluded, and it requires the second for every component.
- SPDX 3: nothing new in the model; the claims travel as Annotations.
  Gaps are kept in a ledger (`working-docs/design/sbom-format-gaps.md`).

## Not for a slide yet (open)

- The key that carries the relation, and its value form.
- The three thresholds (a whole-file notice, a near miss, "matches
  nothing"): proposed after the sweep.
- Family and member levels: wait for family data in LicenseID.
- The names of the reason classes.
- Counts over a corpus (how many packages show each case): the sweep
  harness is being built.

## Not checked

- Slide 10: the PROV-O, SOSA and BSI lines are taken from
  [alignment.md](alignment.md), [method.md](method.md) and
  [handover-0-25-2.md](handover-0-25-2.md), not read again in the
  standards.
- Slide 7: only the GPL 2 text was run for the notice rows.
- Slide 1's classifier wording is an example, not a package measured.
