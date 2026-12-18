---
Created: 2026-12-18
Last-Modified: 2026-12-18
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 5: several base models

See also: [README.md](README.md) (the decision log this page is part of),
[relationships.md](relationships.md) (how `main` states the provenance of
a relationship; its "Several base models" note is answered here),
[mapping.md](mapping.md) (the `base_model` row),
[slice-8.md](slice-8.md) (the kit, which compares with a base model) and
the user pages `docs/ai-model-formats-fields.md`,
`docs/ai-model-scan-limits-caps.md` and `docs/model-provenance-kit.md`.

Slice 5 brings old pull request 589 ("several base models") to `main`'s
claim model, keeping every rule of pull request 604: a base model's stub
stays out of the ID registry, a model that names itself as its own base
gets `WARNING: [model-field-invalid/own-base]` and no link, and
credentials are stripped from a base model URL. Written anew; the old
branch (`model-provenance-kit`) was read only. No vocabulary word added.

## What was built

| Part | Where |
| --- | --- |
| the field, the cap, a card's `base_model` read as stated bases with their locations, each base once, the claims entry, the stated bases of a model | `core/base_models.py` (new) |
| `AiModelMetadata.base_models: list[str] \| None`, replacing `base_model: str \| None` (a clean rename, no alias) | `core/ai_metadata.py` |
| a GGUF file's `general.base_model.count` and `general.base_model.<id>.*` | `extract/ai_model/_gguf_base_models.py` (new), called from `gguf.py` |
| every base of a Hub card, one claim each | `extract/remote/huggingface_field.py`, `huggingface.py` |
| `--enrich` adds each card base the model file does not name | `enrich/readme.py` |
| one `descendantOf` per distinct base package; a fragment draws only the bases its run added | `assemble/spdx3/_ai_base_model.py`, `_ai_weight_match.py` |
| the kit's verdict over every base; the base it compares with | `enrich/provenance_kit/_enricher.py`, `_runner.py` (`compared_base`) |

## Decisions

Each with the alternative not taken.

1. **One field, one claim per base.** `provenance["base_model"]` is a
   claims entry (`claims_entry(*claims)`), one claim per base in stated
   order, `Location` `#/base_model/<index>` on a card, the GGUF key on a
   GGUF file. This is the shape [mapping.md](mapping.md) gave the row.
   *Not taken*: a field per base (`base_model/0`, ...): a field name
   that carries an index is not a field, and every reader of `base_model`
   would need a pattern.
2. **Order and duplicates.** Stated order is kept. Extraction keeps one
   base per `hub_repo_key` of its text (the first spelling; Hub ids are
   case-insensitive). Assembly folds further spellings (a Hub page URL
   and the id) into one package and one edge, but their claims stay
   apart. A list entry that is not a non-blank string is dropped
   silently, and the others keep their own index. *Not taken*: moving the
   Hub URL to id rule from assembly into core so extraction folds both
   spellings too (it would change what a claim's text records: record
   precisely, map loosely).
3. **Cap.** At most 100 bases per source (card, GGUF), one `WARNING:`
   past them, `Change: cut` on the last kept claim. For GGUF the
   reader's warning is relayed as `[over-cap/reader-field-limit]` and the
   outcome is `partial`. A declared count never permits a read: entries
   below the count, at most as many as the file has keys.
4. **First or all bases for `base_model_match`.** All: the kit's verdict
   over every stated base is `same` if any is the candidate, else
   `undecided` if any could be, else `different`. The claim `Agrees`
   with the claim of the base that matched. A conflict is recorded only
   when none match, and its kept side is the first base with its own
   claim. The kit compares with one base: the first that is a Hub id,
   else the first non-blank (`compared_base`). *Not taken*: running the
   kit once per base (a run per base costs a model download each), or
   the first stated base only (a GGUF name first would hide a Hub id).
5. **The relation comment.** `base_model_relation:<relation>` goes on
   every edge: the relation is stated once for the model.
   *Not taken*: a relation per base from the Hub tag naming that base
   (the old stack did this; the tag is not a statement about one base).
6. **A card and a GGUF header naming different bases.** Union: the
   card adds the bases the header does not name, after the header's,
   their claims appended to the entry, an `EnrichedField`
   `base_models:<text>` each. No conflict: a model file and its card
   both stand, and a second source adds a relationship, never retypes
   the first. A header with count 0 says "none": the card adds nothing.
   *Not taken*: `conflict/1` in source order with the header first (two
   lists that differ are not two answers to one question).
7. **A self-named base among several.** One `WARNING:` per model; the
   other bases are linked.
8. **GGUF naming.** An entry is named by `repo_url`, else `name`, else
   `url`, as stated. `author`, `version`, `organization`, `doi`, `uuid`
   stay in properties only.
9. **`hf.base_model`** in `extra_data` stays the first base only (the
   Hub's own one-valued spelling). Assembly falls back to it only when
   `base_models` is `None` (`main`'s fallback, kept).

## The parity sweep

Inputs (`make.py`): three cards with one, two and three bases, a GGUF
file with 0, 1, 2 entries, entries with a URL only, a hostile count,
duplicates by case and by URL, a blank first entry, a non-string entry, a
credential in a base URL, a self-named base, a GGUF file and a card that
differ. Each run: `pitloom model <file> -o - --creation-datetime
2026-01-01T00:00:00Z --enrich --offline`, old tip against this branch.

| Input | Difference (old -> new) |
| --- | --- |
| card with 1, 2, 3 bases | same elements and edges; provenance key `base_models` (one entry, `Field: base_model`) -> `base_model`, one card claim per base (dropped from the comment at minimal detail, a card being transparent there) |
| GGUF header and a card that differ | same edges (union); old recorded only the header entry, new the header claims and the card's claims; the card's spelling of a base the header names by Hub URL is a second claim (decision 2) |
| GGUF duplicate entries | old one claim, one edge; new two claims, one edge |
| GGUF count 0, alone and with a card | old wrote an empty `base_models` entry; new none |
| GGUF entry named only by `name` ("Plain name") | the stub now has an external reference with the mark comment and no locator (rule of 604); old none |
| credential in a base URL | old: the stub's name and `spdxId` held the credential, three credential warnings; new: name `https://example.org/m?token`, the locator as written, with `main`'s credential warning on it and on the claim's field, two warnings |
| self-named base | old drew `ft descendantOf ft`; new `WARNING: [model-field-invalid/own-base]`, no edge |
| duplicate by case, by URL, blank first, non-string entry, one entry, URL-only entry, hostile count | same |

Not swept: the Hub route (network). By reading: the old stack added a
base named only by a `base_model:<relation>:<id>` tag; this branch does
not (decision 5).

## What differs from the old stack

- No `base_models` provenance key; the field is `base_model`.
- No base from a Hub tag alone, no relation per base.
- GGUF `version`, `organization`, `converted_from` and `model_family`
  of the old reader are not replayed as claims; they stay properties.
- A credential never reaches a name or an identifier; a locator keeps
  the URL as written and is warned about (`main`'s rule).

## Checks

- Branch coverage of the changed modules: 100% for `core/base_models.py`,
  `_gguf_base_models.py`, `_ai_base_model.py`, `_ai_weight_match.py`,
  `_runner.py`, `huggingface.py`; the changed parts of `huggingface_field.py`,
  `_enricher.py`, `readme.py` and `gguf.py` are covered (their misses are
  older lines).
- Mutants tried by hand (25), each a rule of this slice: 23 killed (one
  after a test of a base stated twice was added; one, the count bound
  left out, by the hostile count's run not ending). Two
  were equivalent and the code was simplified instead: a negative GGUF
  count reads no entry without its own test (an empty range), and a
  fragment run with no base added needs no guard before the lineage call.

## Awaiting the owner

1. Decision 2: fold a Hub URL and its id in extraction too? Alternative:
   one claim per base package rather than per spelling.
2. Decision 4: compare with the first Hub-id base only, or run the kit
   per base (cost: a download per base)?
3. Decision 5: a relation per base from the Hub's tags, as the old stack
   did?
4. Decision 6: a card and a GGUF header that differ: union (built), or
   `conflict/1` with the header kept?
5. Decision 8: should a GGUF entry's `version` or `organization` be
   carried onto the stub (the old stack carried them)?
6. Decision 9: `hf.base_model` as the whole list instead of the first?
