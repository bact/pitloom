---
Created: 2026-12-19
Last-Modified: 2026-12-22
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

Points the review rounds found and left for later PRs, each with its
status (triage of 2026-12-21): **built** (in the base-model identity
pull request), **settled** (built or ruled before it), **refactor** (no
owner ruling needed, not built yet) or **owner** (two plausible rules: the
default the triage would pick is given; the open-rulings page holds the
question).

| Point | Status |
| --- | --- |
| J-M1: a one-part display name and a card id in another letter case give two packages | **built**: the Hub takes an id in any ASCII letter case as one model (checked: `huggingface.co/MICROSOFT/PHI-2` answers 307 to `microsoft/phi-2`), so a display name meets the id when `gguf-py` writes it from some spelling of the id (`GPT2` and `Gpt2` both meet `gpt2`); a name `gguf-py` cannot write (`gpt2`) still meets only its own text. Replaces the pinned "case kept" row. Open-rulings R-04 |
| J-M4: a local card's `base_model_relation` is not read | **settled** since #776 (`CARD_BASE_MODEL_RELATION_POINTER`) |
| J-M6: two `?code=` values give two packages of one name | **built** (owner ruling R-05): `code` and `model_key` are no part of a base model's identity (`strip_unkept`, `core/unkept_params.py`); two values on one address are one package, the values masked in its name and, since the owner's ruling of 2026-12-21, in its written locator (`mask_value`; since 2026-12-22 in every URL, name and version), except a
locator that also holds another credential, written as stated so the one
fingerprint of the source URL accepts it (confirmed by the owner,
2026-12-22; open-rulings R-05); any other parameter only possibly a credential (`sort_key`, `session`) still tells two models apart |
| `hf.base_model` keeps the first base only | **settled** since #776 (the whole list) |
| Three relation stores to one | **refactor** |
| Typed key sets in `BaseIdentity` (name, written, exact, page) | **refactor** |
| One dot-segment rule shared with `hub_url_dot_segment` | **refactor**; round 4 keeps the shared rule apart on purpose (it would change target refusal lines) |
| Rename `base_model_display.py` (it holds the fold; split before 500 lines) | **built**: the fold is `core/base_model_fold.py`; the display module keeps the identity of one statement |
| W03: the fragment reads `held_bases` from the first result only | **built** as a test: the code already takes the first result that reports one; the mutant is now killed |
| A09: a renamed stub stays in `unnamed_stubs` | **built** as a test: the code already discards it; a third model's spelling no longer renames it in the test |
| The Hub card's non-text `base_model` items are dropped silently | **built**: the local card's `card-malformed` lines, from one helper (`say_unread_card_bases`), `WARNING:` as round 6 ruled for a local card. Open-rulings R-06 suggested an `INFO:`; this follows the local card |
| `(None, Meta)` beside `(v1, None)`, no full statement: two packages | **owner** (R-01). Default: keep two packages (no rule picks the broader) |
| Organisations compare case-sensitively; `gguf-py` takes their case from the id | **built**: a version and an organisation are compared in any ASCII letter case (`gguf-py` takes both from the id's spelling); of a fold, the stub keeps the organisation of the statement that sorts first by text and detail. Open-rulings R-02 |
| A card's local path and its GGUF entry give two packages | **built** (owner ruling R-03): one package where `gguf-py`'s own transform of the card's text (`core/base_model_path.py`, `written_entry`, a drift guard against gguf-py) gives exactly the entry's name, organisation and `repo_url` (`BaseDetail.repo_url`) and no other card text gives it; else two and a coded `INFO:` saying why (`model-field-conflict/base-model-path`). The package is named by the entry, not the path. A path is POSIX or Windows (`.\m`, `C:\m`, `\\server\share`), `~user/` or a `file:` URL; the entry is written from the card's text as stated, unstripped. A path matching several entries (two releases) stays apart, said with their count (owner, 2026-12-21) |
| Hand-written display entries only (three behaviours) | **built** (owner ruling R-07), wider than the row: R-07(a) applies to any statement naming several releases, a card's Hub id included, not only a hand-written display entry: ruled (owner, 2026-12-21: keep, any shared statement). Each release whose lead states no locator takes the locator of the statement `lead_index` ranks first (`BaseGroup.located`; a fragment says it cannot add it); each other one of another page is said with the one taken (`BaseFold.unkept`, `BASE_MODEL_SHARED_UNKEPT_LINE`). A statement of no page naming several pages joins the first by sort order with one coded `INFO:` (`BaseFold.ties`, `model-field-conflict/base-model-tie`), unless it names several releases itself (the shared line says it). A display name spelt as a Hub id stays two packages (pinned in the routes harness) |
| `card-malformed` (YAML-invalid) line repeats once per model of a folder | **built**: once per card and kind |
| (review) `statement_is_own` compared a display name with the model's own id by a Unicode case fold | **built**: by the fold's written key |
| The fold is quadratic for library callers past the reader caps | **built**: only statements sharing a key and the detail each pass compares are compared (many releases of one name too), a repeated statement joins its run's first; a linear-time test. The assembler's per-base scan of the document (`find_or_create_base_pkg`, `_holds_edge`) is still quadratic in the base count: a follow-up |

Left over from the triage:

- The assembler's scan above: an index of the document's base packages
  and edges in `_LineageContext`.
- The GGUF dataset reader (`_gguf_datasets.py`) compares a display name
  with `id_to_title` of the id as spelt, as the base-model fold did
  before J-M1.
