---
Created: 2026-12-25
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The licence claims of a package

See also: [Metadata provenance](metadata-provenance.md) (what a claim is),
[Licences and copyright](metadata-provenance-licences.md) (the sources of a
licence, the conflict record and how a value is recorded) and
[Licence decision rules](licence-decision-rules.md).

The main package and each dependency have one provenance entry for their
licences, the field `license`, on the package: a claim for each licence
declared, then one for the licence concluded.

```json
"license": [
  {
    "agrees": [
      {"asserter": "originator", "basis": "declared", "kind": "package-file",
       "method": "matched", "source": "LICENSE",
       "technique": "license-text", "tool": "licenseid 0.11.4"}
    ],
    "asserter": "originator", "basis": "declared", "kind": "manifest",
    "location": "project.license", "source": "pyproject.toml", "value": "MIT"
  },
  {
    "asserter": "sbom-tool", "basis": "inferred", "method": "synthesized",
    "rule": "statements-agree", "value": "MIT"
  }
]
```

- **Which licence a claim is of** is its `value`: an SPDX expression, `NONE`,
  `NOASSERTION`, a short text as written (the `name` of its
  `SimpleLicensingText`), or the `LicenseRef-loom-text-<hash>`
  of a longer one. A single claim is an object, not a list.
- **The licence concluded** is the claim with `asserter: sbom-tool` and
  `method: synthesized`; its `rule` says why
  ([the rules](licence-decision-rules.md#what-pitloom-concludes-for-a-project)),
  and its `note` names classifiers left out.
- **Sources that agree** are one claim: the source that states the licence,
  before a file whose text was matched, with the others in `agrees`. Two keys
  of one file are one source. When the metadata states two licences, the
  claim that stands for the one kept says the `rule` (`source-order`).
  The [conflict record](metadata-provenance-licences.md#the-conflict-record),
  when there is one, lists more in `agrees` (each option of the metadata that
  states the licence), and its candidate is the source read first, also a
  matched text.
- **A licence of a library caller** is the caller's claim (`kind: caller`,
  `asserter: sbom-author`), declared or concluded; its `location` is the
  argument that gave it (`license_name`, `license_concluded`).
  A claim the caller gave is kept as it is,
  with the licence as recorded in `value`, and how a whole licence text was
  matched when it says nothing of it; one that is text, that cannot be read, that breaks a
  rule or is of another licence than the argument's stops the run
  ([`claim-invalid/entry`](message-codes-claims.md#claim-invalidentry)).
- **A package with no licence** (a blank value, a licence file that is a Git
  LFS pointer) has no licence entry, and one a library caller gave is dropped.
- **The licence element and the relationship** hold no licence provenance: one
  element serves every package of that licence.

In a `comment` each claim is a `license:` entry of its own.

## A source that gave no licence

A licence file from which no licence was taken has a
[source outcome](metadata-provenance-source-outcomes.md) on the package: which
file, what happened and why. So has a stated value passed over for a better one
(`Dual`, `See LICENSE`), with the key it is in. Real output for a project that
states `Dual` beside an MIT classifier and has four such files:

```text
Source: pyproject.toml | Kind: manifest | Location: project.license.text | Outcome: inconclusive | Reason: names-no-license | Reason-Class: inconclusive
Source: LICENSE | Kind: package-file | Outcome: inconclusive | Reason: several-texts | Reason-Class: inconclusive
Source: COPYING | Kind: package-file | Outcome: refused | Reason: over-license-file-limit | Reason-Class: limit | Note: license detection, byte limit 1048576
Source: LICENSE-DOCS | Kind: package-file | Outcome: inconclusive | Reason: names-no-license | Reason-Class: inconclusive
Source: LICENSE-FONTS | Kind: pointer | Outcome: refused | Reason: lfs-pointer | Reason-Class: reference
```

| `Outcome` | `Reason` | The file |
| --- | --- | --- |
| `inconclusive` | `several-texts` | holds the texts of several licences |
| `inconclusive` | `partial-notice` | is only a notice or fragment of a licence |
| `inconclusive` | `near-miss` | is closest to a licence, and is [not its text](licence-files.md#a-changed-licence-text) |
| `inconclusive` | `tie-unbroken` | matches several licences alike |
| `inconclusive` | `no-match` | is no known licence's text, or names licences and holds the text of none. With words beside a text or notice that may restrict use, its licence is in the `Note` (`MIT, with further terms`) |
| `inconclusive` | `names-no-license` | names no licence; also a stated value passed over |
| `refused` | `over-license-file-limit` | is over the 1048576-byte cap; is over 400000 characters or 50000 words, so compared with no licence (`license matching, word limit 50000`); or past the 32 files read of one package: one record for all of those, under the first that has no record or claim of its own, their number in its `Note` (`license files, file limit 32; 8 of 40 not read for a licence`); none when `license.file` names the only one |
| `refused` | `outside-project` | is a link to, or is named by `license = {file = "..."}` at, a place outside the project (or the installed package, or the directory given as one AI model). `Source` is its path with `/` and `..` collapsed; for an absolute path, or one on a drive, the key that names it. In a wheel, only a link out of the archive; in an sdist, also one out of its `name-version/` directory to no file of the archive |
| `refused` | `lfs-pointer` | is a Git LFS pointer; its `Kind` is `pointer` |
| `failed` | `tool-missing` | had to be matched and could not be: the LicenseID database is missing or cannot be used |
| `failed` | `format-unsupported` | is no plain UTF-8 text (a PDF, an RTF) |
| `failed` | `file-unreadable` | could not be opened; is a link that leads to nothing (in an sdist or a wheel, to nothing that would be in its `name-version/` directory or in the wheel); or is a dependency's, imported from a ZIP archive |

- The record says what the [line of the same file](licence-files.md) says, and
  is written whether the line is shown or not (a dependency's needs `-v`).
- A file that declares a licence, or whose own words are declared, has a claim
  and no outcome. A notice or a near miss of the licence stated has an outcome
  too, as nothing is declared from it. A blank file, a folder
  named `LICENSE` and a stated placeholder (`UNKNOWN`) have none.
- The stated values come first, then the files in the order they are read,
  each once, at every `provenance.detail`. A credential in the path of a file is
  masked (`***`), as in its line.
- **A dependency's file that was read** has one only when it is why no licence is
  concluded: beside a stated licence its line says so (`none concluded beside
  MIT`); with none stated, by its files or its PyPI record either, each file
  that names licences, or is in words of its own, and declares none has one. One in
  words of its own has one too where the metadata alone leaves the licence open
  (several classifiers). A file of the project always has. One that is `refused` or `failed` has one for both, and so has a stated
  value passed over. A file in `LICENSES/` that was not needed, as one at the
  top is the licence, is not matched and has none.
- The licence files of a dependency that states its licence are not read with
  [`--no-read-dependency-license-files`](cli-flags.md); then only
  one that could not be read for its copyright notices has a record.

## The licence claims of a model, a dataset or a file

An AI model, a dataset and a source file have the same entry, `license`, on
their own element, with the [same keys](metadata-provenance-licences.md#how-a-licence-value-is-recorded): a claim
for each licence declared. A model has one more for the licence concluded, when
[Pitloom concludes one](licence-decision-rules.md#what-pitloom-concludes-for-a-model),
with its `rule`, as a package has. None is concluded for a dataset or a source file.

| Source | Claim |
| --- | --- |
| A model file's own key | `Source: m.safetensors \| Kind: artifact-content \| Location: #/__metadata__/license` |
| A model card, on the Hub or beside the file (`--enrich`) | `Source: README.md \| Kind: card \| Location: #/license`, and on the Hub the repository's page as `Container`; `Location` is a list for an `other` that `license_name` names |
| A licence file of a model | `Source: LICENSE \| Kind: package-file \| Method: matched \| Technique: license-text`, and on the Hub the repository's page as `Container` |
| A dataset card or a Croissant file | `Kind: card`; `Location` is the key read, a list where `license_name` or `license_link` was read too |
| `license_declared=` of the [`loom` SDK](python-api-tracking.md) | `Source: train.py \| Kind: caller \| Location: license_declared \| Note: function fit` |
| A source file's own tag | `Source: src/demo/a.py \| Kind: artifact-content \| Location: SPDX-License-Identifier` |

Each of these has `Asserter: originator` and `Basis: declared`. A licence a library
caller gives with no claim is the caller's, as for a package (`Location:
license`, `Asserter: sbom-author`); its source is the calling script.
A claim the caller gives with a value goes to the licence of that value, one
with no value to each licence given; a value that is none of them stops the run
([`claim-invalid/entry`](message-codes-claims.md#claim-invalidentry)).

A plain claim of a card (nothing changed, read at a commit) is in the Annotation
at `detail = "full"` only: `minimal` leaves it out, and a `comment` has at any
detail only what `minimal` keeps, so an SBOM with `format = "comment"` alone
does not hold it.
