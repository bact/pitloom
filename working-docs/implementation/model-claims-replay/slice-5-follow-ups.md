---
Created: 2026-12-19
Last-Modified: 2026-12-19
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 5: follow-ups after #761

See also: [slice-5.md](slice-5.md) (what was built) and
[slice-5-review-rounds.md](slice-5-review-rounds.md) (the review fix
rounds these come from).

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-01 to R-07
([identity of base models](open-rulings/identity-of-base-models.md)).

Points the review rounds found and left for later PRs.

- J-M1: a one-part display name and a card id in another letter case
  give two packages.
- J-M4: a local card's `base_model_relation` is not read.
- J-M6: two `?code=` values give two packages of one name.
- `hf.base_model` keeps the first base only.
- Three relation stores to one.
- Typed key sets in `BaseIdentity` (name, written, exact, page).
- One dot-segment rule shared with `hub_url_dot_segment`.
- Rename `base_model_display.py` (it holds the fold; split it before 500
  lines).
- W03: the fragment reads `held_bases` from the first result only.
- A09: a renamed stub stays in `unnamed_stubs`.
- The Hub card's non-text `base_model` items are dropped silently.
- `(None, Meta)` beside `(v1, None)` with no full statement: two
  packages (no rule says which is broader).
- Organisations compare case-sensitively, but gguf-py takes their case
  from the id's spelling: a card listing `microsoft/phi-2` and
  `MICROSOFT/PHI-2` beside its GGUF gives two packages.
- A card's local path (`./m`, `/data/m`) and its GGUF entry give two
  packages (documented in docs/ai-model-formats-base-models.md).
- Hand-written display entries only: a stated Hub locator is lost when
  its statement is shared by two releases; the first pass joins an
  ambiguous statement to one page by sort order without a line; a display
  name spelt as a Hub id gives two packages of one name.
- `card-malformed` (YAML-invalid) line repeats once per model of a folder.
- The fold is quadratic for library callers past the reader caps.
