---
Created: 2026-12-25
Last-Modified: 2026-12-25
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
       "technique": "license-text", "tool": "licenseid 0.10.5"}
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
  matched when it says nothing of it; one that cannot be read, that breaks a
  rule or is of another licence than the argument's stops the run
  ([`claim-invalid/entry`](message-codes-claims.md#claim-invalidentry)).
- **A package with no licence** (a blank value, a licence file that is a Git
  LFS pointer) has no licence entry, and one a library caller gave is dropped.
- **The licence element and the relationship** hold no licence provenance: one
  element serves every package of that licence.

In a `comment` each claim is a `license:` entry of its own. An SBOM of an
earlier version has the first licence declared under `legacy.license`, also on
the licence element, and the one concluded under `field.license_concluded`.
`loom merge` reads both forms and rewrites neither.

## The licence claims of a model, a dataset or a file

An AI model, a dataset and a source file have the same entry, `license`, on
their own element, with the [same keys](metadata-provenance-licences.md#how-a-licence-value-is-recorded): a claim
for each licence declared. Pitloom concludes none for them.

| Source | Claim |
| --- | --- |
| A model file's own key | `Source: m.safetensors \| Kind: artifact-content \| Location: #/__metadata__/license` |
| A model card, on the Hub or beside the file (`--enrich`) | `Source: README.md \| Kind: card \| Location: #/license`, and on the Hub the repository's page as `Container` |
| A Hub model's licence file | `Source: LICENSE \| Kind: package-file \| Container: <the page> \| Method: matched \| Technique: license-text` |
| A dataset card or a Croissant file | `Kind: card`; `Location` is the key read, a list where `license_name` or `license_link` was read too |
| `license_declared=` of the [`loom` SDK](python-api-tracking.md) | `Source: train.py \| Kind: caller \| Location: license_declared \| Note: function fit` |
| A source file's own tag | `Source: src/demo/a.py \| Kind: artifact-content \| Location: SPDX-License-Identifier` |

Each has `Asserter: originator` and `Basis: declared`. A licence a library
caller gives with no claim is the caller's, as for a package (`Location:
license`, `Asserter: sbom-author`); its source is the calling script.
A claim the caller gives with a value goes to the licence of that value, one
with no value to each licence given; a value that is none of them stops the run
([`claim-invalid/entry`](message-codes-claims.md#claim-invalidentry)).

A plain claim of a card (nothing changed, read at a commit) is in the Annotation
at `detail = "full"` only: `minimal` leaves it out, and a `comment` has at any
detail only what `minimal` keeps, so an SBOM with `format = "comment"` alone
does not hold it.
