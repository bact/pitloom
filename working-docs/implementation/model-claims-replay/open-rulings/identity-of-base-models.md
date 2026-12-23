---
Created: 2026-12-21
Last-Modified: 2026-12-22
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: identity of base models

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

7 points, R-01 to R-07. Quick confirmations of built defaults come first.
R-02, R-04 and R-06 are built by the base-model identity pull request
(the slice 5 follow-ups); their "Built" line says what it does, and each
waits for the owner's ruling to keep or revert it.

### R-01 None and Meta beside v1 and None

Should a base named `(None, Meta)` and another named `(v1, None)`, with no
statement naming both, stay two packages?

- Built: Two packages: no rule says which name is the broader.
- Suggested alternative: A rule that picks the broader and folds the two.
- Effect on output: Two `descendantOf` edges (built) against one.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md)
- Recommended: keep as built -- no source says which name is the broader, and a
  fold on a guess unifies what only part of a name shares (AGENTS.md: keying a
  merge on a spelling). Two packages lose nothing. Confidence: medium.

Ruling: keep two packages (owner, 2026-12-21).

### R-02 Organisation case against gguf-py

Should a card listing `microsoft/phi-2` and `MICROSOFT/PHI-2` beside its GGUF
give one package?

- Built (base-model identity pull request, pending this ruling): a version
  and an organisation compare in any ASCII letter case, as gguf-py takes their
  case from the id's spelling and the Hub compares ids so: one package, which
  keeps the organisation of the statement that sorts first by text and detail.
  This reverses the review rounds, which list a case-blind or reverse-guessed
  fold as not taken.
- Alternative: Revert to a case-sensitive compare: two packages.
- Effect on output: One package and edge fewer.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md), [slice 5 review
  rounds](../slice-5-review-rounds.md)
- Recommended: keep as built by #792 (organisations case-blind) -- the Hub
  compares ids in any letter case and `package_key` already does
  (`core/base_model_key.py:326`); AGENTS.md: compare identifiers the ecosystem's
  way. The review rounds refused a reverse-guessed fold, which this is not.
  Confidence: high.

Ruling: keep as built by #792 (owner, 2026-12-21).

### R-03 A card's local path and its GGUF entry

Should a card's local path (`./m`, `/data/m`) and the GGUF entry for the same
base give one package?

- Built: Two packages (documented in `docs/ai-model-formats-base-models.md`).
- Suggested alternative: A rule that joins a path to a GGUF entry; none is
  proposed in the source.
- Effect on output: One package and edge fewer.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md)
- Recommended: keep as built -- a local path names a place, not a model; no rule
  joins it to a GGUF entry without a guess, and the user page documents the two
  packages. Confidence: medium.

Ruling: one package where gguf-py's own transform of the card's string
(`Metadata.get_model_id_components`, `id_to_title`, the `repo_url` it builds)
gives exactly the GGUF entry's name, organisation and URL, and no other
`base_model` string of that card gives the same entry; else two packages and a
coded `INFO:` saying why. The path is recorded as stated, never resolved.
Principle: match through the same reader or writer the model's own tooling used
(as R-04) (owner, 2026-12-21); a follow-up pull request.

Ruling: a path joins a GGUF entry only when gguf-py's transform of it matches
exactly one entry (a statement and its repeats); when it matches several (`./m`
beside `M` v1 and `M` v2) the path stays a package of its own, with the coded
path `INFO:` saying it matches several (owner, 2026-12-21).

### R-04 One-part display name in another case

Should a one-part display name and a card id spelt in another letter case (J-M1)
give one package?

- Built (base-model identity pull request, pending this ruling): one package.
  A display name meets a Hub id when gguf-py writes it from some ASCII letter
  case of the id (`GPT2` and `Gpt2` both meet `gpt2`; `gpt2`, which gguf-py
  never writes, does not). This reverses the review rounds, which list a
  case-blind or reverse-guessed fold as not taken.
- Alternative: Revert: two packages of one base.
- Effect on output: One package and edge fewer.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md), [slice 5 review
  rounds](../slice-5-review-rounds.md)
- Recommended: keep as built by #792: fold only where gguf-py could have written
  the name -- match the card id through gguf-py's forward transform
  (`Metadata.id_to_title`) in any letter case, never by reading a display name
  back into an id; this keeps the review rounds' refusal of a reverse-guessed
  fold. Confidence: medium.

Ruling: keep as built by #792 (owner, 2026-12-21).

### R-05 Two code query values

Should two `?code=` values on one Hub address (J-M6) give one package?

- Built: Two packages of one name.
- Suggested alternative: Treat `code` and `model_key` as non-identity parameters
  (`_url_name` in `core/base_model_key.py` keeps other query parameters on
  purpose).
- Effect on output: One package and edge fewer.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md)
- Recommended: alternative (`code`, `model_key` no part of the identity) -- the
  written name masks both values (`_url_name`, `core/base_model_key.py:293`), so
  two packages share one visible name; an identity should hold only what the
  output can tell apart, and a value treated as a possible credential is no
  release marker. Confidence: medium.

Ruling: alternative, as recommended: `code` and `model_key` are no part of the
identity (owner, 2026-12-21); a follow-up pull request.

Ruling: their values are masked (`***`, the `core/url_masking` style) where the
locator is written too: the SBOM's external reference and every line naming
it, not only in the identity (owner, 2026-12-21).

Ruling: the existing `INFO:` on a parameter that may be a credential no longer
says the SBOM states it as written where the value is masked; it says the value
is masked in the SBOM (owner, 2026-12-21: "agree with masking. reword").

Ruling: one exception, as built (owner, 2026-12-22): a locator (in a value:
any link) that also holds another credential (`?token=`, `user:pass@`, `bob@` on
`https`) is written as stated, its `code` or `model_key` value unmasked
(`mask_value`, `core/unkept_params.py`), in every place the SBOM states it.
Why: the SBOM states that credential all the same (warned of, or refused), and
the user accepts it by the fingerprint of the URL as the source writes it, the
one origin/main gave;
masking `code` alone gave the locator a second fingerprint, so an accepted URL
was refused in the `refuse` mode. The credential check cannot map a masked
value back to its source, which it never sees.

Ruling: mask only values that are URLs, names or versions; free text and ids
from merged files are written as stated, with a `WARNING:` (owner, 2026-12-22).
Built: one reading (`core/unkept_params.py`), one step in the exporter
(`export/_spdx3_credentials/_mask.py`) by one table of fields
(`VALUE_FIELDS`), and the same reading where an id is made of a name. A string of
copied metadata is a value only when it is one whole URL, or when the last part
of its key is in a closed set of name, version and link keys (`is_value_key`,
`_fields.py`); any other is free text, and so is a whole statement not in the
form Pitloom writes (`canonical_value`). The ID registry keys a name as the SBOM
states it (`stated_key`), looked up as given first. Rejected:
masking inside free text and in ids Pitloom did not make, where each spelling
needed its own pattern and a masked id left its references dangling.

### R-06 Non-text base model items in a Hub card

Should a Hub card's `base_model` item that is no text still be dropped silently?

- Built (base-model identity pull request, pending this ruling): one coded
  `WARNING:` (`card-malformed`), as review round 6 ruled for a local card; this
  page suggested an `INFO:`.
- Alternative: An `INFO:`, or dropped silently as before.
- Effect on output: One stderr line.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md)
- Recommended: keep as built by #792: a coded `WARNING:` naming the item -- the
  item is present and of the wrong type, not absent (AGENTS.md: `dict.get`
  guards absence, not a wrong type), and a base model dropped can cost a
  `descendantOf` edge: no silent deviation. `WARNING:` rather than `INFO:` since
  the card is malformed there. Confidence: medium.

Ruling: keep as built by #792, a coded `WARNING:` (owner, 2026-12-21).

### R-07 Hand-written display entries

Three behaviours of display-name entries with no card id: a stated Hub locator
is lost when two releases share the statement; an ambiguous statement joins one
page by sort order, with no line; a display name spelt as a Hub id gives two
packages. Rule each, or leave?

- Built: As described: the first two are silent.
- Suggested alternative: A coded INFO for the sort-order join; keep the locator
  on both releases; fold the spelt-as-id name.
- Effect on output: Package count and stderr only.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md)
- Recommended: third option: say the two silent ones, keep the third -- keep the
  stated locator on both releases (a fact not recorded is lost) and a coded
  `INFO:` for the sort-order join (a tie-break is said); a display name spelt as
  a Hub id stays two packages: no display name is read back into an id (follows
  R-04). Confidence: medium.

Ruling: as recommended: keep the stated locator on both releases, a coded
`INFO:` for the sort-order join, a display name spelt as a Hub id stays two
packages (owner, 2026-12-21); a follow-up pull request.

Ruling: keep R-07(a) as built: it applies to any statement naming several
releases, a card's Hub id included, not only a hand-written display entry
(owner, 2026-12-21: keep, any shared statement).
