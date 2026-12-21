---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: identity of base models

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

7 points, R-01 to R-07. Quick confirmations of built defaults come first.

### R-01 None and Meta beside v1 and None

Should a base named `(None, Meta)` and another named `(v1, None)`, with no
statement naming both, stay two packages?

- Built: Two packages: no rule says which name is the broader.
- Suggested alternative: A rule that picks the broader and folds the two.
- Effect on output: Two `descendantOf` edges (built) against one.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md)

Ruling:

### R-02 Organisation case against gguf-py

Should a card listing `microsoft/phi-2` and `MICROSOFT/PHI-2` beside its GGUF
give one package?

- Built: Organisations compare case-sensitively, but gguf-py takes their case
  from the id's spelling: two packages.
- Suggested alternative: Compare organisations case-insensitively. This reverses
  the review rounds, which list a case-blind or reverse-guessed fold as not
  taken.
- Effect on output: One package and edge fewer.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md), [slice 5 review
  rounds](../slice-5-review-rounds.md)

Ruling:

### R-03 A card's local path and its GGUF entry

Should a card's local path (`./m`, `/data/m`) and the GGUF entry for the same
base give one package?

- Built: Two packages (documented in `docs/ai-model-formats-base-models.md`).
- Suggested alternative: A rule that joins a path to a GGUF entry; none is
  proposed in the source.
- Effect on output: One package and edge fewer.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md)

Ruling:

### R-04 One-part display name in another case

Should a one-part display name and a card id spelt in another letter case (J-M1)
give one package?

- Built: Two packages of one base.
- Suggested alternative: Fold the case of a one-part name against the card's
  ids. This reverses the review rounds, which list a case-blind or
  reverse-guessed fold as not taken.
- Effect on output: One package and edge fewer.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md), [slice 5 review
  rounds](../slice-5-review-rounds.md)

Ruling:

### R-05 Two code query values

Should two `?code=` values on one Hub address (J-M6) give one package?

- Built: Two packages of one name.
- Suggested alternative: Treat `code` and `model_key` as non-identity parameters
  (`_url_name` in `core/base_model_key.py` keeps other query parameters on
  purpose).
- Effect on output: One package and edge fewer.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md)

Ruling:

### R-06 Non-text base model items in a Hub card

Should a Hub card's `base_model` item that is no text still be dropped silently?

- Built: Dropped silently (an absent fact, not a read failure).
- Suggested alternative: A coded INFO naming the item.
- Effect on output: One stderr line.
- Source: [slice 5 follow-ups](../slice-5-follow-ups.md)

Ruling:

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

Ruling:
