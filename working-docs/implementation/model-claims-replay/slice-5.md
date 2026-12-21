---
Created: 2026-12-18
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 5: several base models

See also: [README.md](README.md) (the decision log this page is part of),
[relationships.md](relationships.md) (how `main` states the provenance of
a relationship; its "Several base models" note is answered here),
[mapping.md](mapping.md) (the `base_model` row),
[slice-8.md](slice-8.md) (the kit, which compares with a base model),
[slice-5-review-rounds.md](slice-5-review-rounds.md) (the review fix
rounds; F1 to F10 below are its fixes),
[gguf-card-study/decision.md](gguf-card-study/decision.md) (the owner's
rulings of 2026-12-20 and the study behind them) and the user pages
`docs/ai-model-formats-fields.md`, `docs/ai-model-scan-limits-caps.md`
and `docs/model-provenance-kit.md`.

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
| `--enrich` adds each card base the model file does not name | `enrich/_readme_base_models.py` (new), called from `enrich/readme.py` |
| what names a base model (its package's name, its locator, the keys two spellings meet by), moved out of the assembler so that enrichment decides "new" by it too | `core/base_model_key.py` (new), `core/hub_model_url.py` (the Hub URL grammar it reads) |
| a GGUF display name, its detail (version, organization, url) and the one comparison rule of a stated base | `core/base_model_display.py` (new) |
| `INFO: [model-field-conflict/card-base-models]` | `messages/_model_field.py` |
| one `descendantOf` per distinct base package; a fragment draws only the bases its run added | `assemble/spdx3/_ai_base_model.py`, `_ai_weight_match.py` |
| the kit's verdict over every base; the base it compares with | `enrich/provenance_kit/_enricher.py`, `_kit_bases.py` (`compared_base`) |

## Decisions

Each with the alternative not taken.

1. **One field, one claim per base.** `provenance["base_model"]` is a
   claims entry (`claims_entry(*claims)`), one claim per base in stated
   order, `Location` `#/base_model/<index>` on a card, the GGUF key on a
   GGUF file. This is the shape [mapping.md](mapping.md) gave the row.
   *Not taken*: a field per base (`base_model/0`, ...): a field name
   that carries an index is not a field, and every reader of `base_model`
   would need a pattern.
2. **Order and duplicates.** Stated order is kept. Extraction keeps
   each text once as spelt (a GGUF entry by its text and its detail).
   Assembly folds further spellings (a letter case, a Hub page URL and
   the id, a GGUF display name and the card id it is written from) into
   one package and one edge, said by one `INFO:` per later spelling, but
   their claims stay apart; an enrichment run lists such a spelling as
   no addition (decision 10). A list entry that is not a non-blank string is dropped,
   said once (`card-malformed`, round 6; a blank one silently), and the
   others keep their own index. *Not taken*: folding
   both spellings in extraction too, one claim per model (it would change what a claim's text records: record
   precisely, map loosely).
3. **Cap.** At most 100 bases per source (card, GGUF), one `WARNING:`
   past them (so a model file and its card give up to 200), `Change: cut`
   on the last kept claim of that source (decision 14). For GGUF the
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
   `base_models:<index>` each (decision 10). No conflict: a model file and its card
   both stand, and a second source adds a relationship, never retypes
   the first. A header with count 0 says "none": the card adds nothing,
   said by one `INFO:` (decision 11).
   *Not taken*: `conflict/1` in source order with the header first (two
   lists that differ are not two answers to one question).
   *Ruled 2026-12-20* (was question 3, see "Ruled by the owner"): union
   stays, made visible; a count of 0 is no veto (was question 5). The
   code follows separately.
7. **A self-named base among several.** One `WARNING:` per model; the
   other bases are linked.
8. **GGUF naming** (round 4). An entry is named by `repo_url`, else
   `name`, else `url`, as stated (a `repo_url` that cannot be a locator
   yields to the `name`, round 6). A `name` is a display name: never a
   Hub id, linked only to the entry's `url`. `version` and `organization`
   are a detail beside the text: the stub's `software_packageVersion`
   and `originatedBy`, and part of the identity; one left out is unknown
   and agrees with any (round 5). Both stay declared as the file states
   them, the organization never rewritten from the `repo_url` (ledger
   FG-43; ruled 2026-12-20, below). A `repo_url` on the Hub that names no Hub model
   has no locator. `author`, `doi`, `uuid` stay in properties only.
9. **`hf.base_model`** in `extra_data` stays the first base only (the
   Hub's own one-valued spelling). Assembly falls back to it only when
   `base_models` is `None` (`main`'s fallback, kept).

10. **One identity rule for "a new base model"** (review, H1 and M1).
    An enrichment run lists a card base as added only when no base the
    model already states names the same model by the assembler's rule
    (`base_model_identity`: the package name's keys, so a Hub URL and its
    id meet). A card's other spelling keeps its claim (the count of
    claims stays the count of bases, so the kit still finds each base's
    claim) but gets no enrichment field, so a fragment draws no second
    package. The field is keyed by the base's index in the model's list
    (`base_models:<index>`), its text only in `after`: a credential in a
    URL is never part of a field's name. The fragment draws the texts the
    run listed; the run is the one place "new" is decided. The rule moved
    from `assemble/spdx3/_ai_base_model.py` to `core/base_model_key.py`
    (round 4; every import top level, both import orders checked). Round
    5 makes it one fold for every route (`core/base_models.model_bases`:
    keys, version and organization; a statement of several base models
    adds none; the first Hub id of a group names its package), used by
    the assembler, the card enrichment, the fragment and the kit. Round
    6 makes the fold order-independent (two passes; a stated URL leads
    over the id it names, then the least spelling). *Not
    taken*: a second check in the fragment against the model's other
    bases: the fragment cannot tell
    the run's folded spellings from the file's own (a card's
    `https://huggingface.co/org/c` then `org/c` dropped the first).
11. **The model file's statement stands, said** (review, M2). A GGUF
    `general.base_model.count` of 0 (`gguf-py` also writes 0 for a card's
    `base_model` that is no list) takes no base model from the card:
    `INFO: FILE=<card>: model card names <n> base model(s), the model file
    states none; the model file's statement kept
    [model-field-conflict/card-base-models]`. The mirror, a card's empty
    list beside a file naming some, says the other line of the code. The
    first is a `WARNING:` since round 6 (the card's stated lineage is not
    recorded: effect `thinner`, actor `user`); the mirror stays `INFO:`
    (nothing is dropped). *Ruled 2026-12-20* (was question 5, see "Ruled
    by the owner"): reversed, the card's bases are linked; the code
    follows separately.
12. **An empty list is a statement** (review). A card's `base_model: []`
    (local or Hub) and a GGUF count of 0 each give one claim, at
    `#/base_model` or `general.base_model.count`, and no base model; the
    local card's also an enrichment field `base_models` with the value
    `[]` when the model stated nothing.
13. **A held entry in another form is kept** (review). When the model's
    `base_model` entry is not claims (a library caller's own text), the
    card's claims do not replace it; they are in the enrichment fields
    only, and the kit gives no `Agrees` (it cannot tell whose claim is
    whose). *Not taken*: dropping the held text for the card's claims.
14. **`Change: cut` ends the list of its source** (review). With a card's
    claims after a model file's, the file's marker stays on its last
    claim, mid-entry; the card's on the card's last. The docs say "the last
    claim of a source".
15. **Credentials in a locator** (review, M3). A non-Hub base URL's
    locator keeps user information as written, with `main`'s
    `credentials-unsafe/written` warning (the rule of 604, unchanged).
    This slice's new sources reach it: a GGUF entry's `url` or `repo_url`
    and every item of a card's list.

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
| GGUF count 0, alone and with a card | old wrote an empty `base_models` entry; new one claim at `general.base_model.count` and no base model; the card's bases are not added, said by one `INFO:` (decision 11) |
| GGUF entry named only by `name` ("Plain name") | the stub now has an external reference with the mark comment and no locator (rule of 604); old none |
| credential in a base URL | old: the stub's name and `spdxId` held the credential, three credential warnings; new: name `https://example.org/m?token`, the locator as written, with `main`'s credential warning on it, one warning (before the review the enrichment field's name held the URL too: decision 10) |
| self-named base | old drew `ft descendantOf ft`; new `WARNING: [model-field-invalid/own-base]`, no edge |
| duplicate by case, by URL, blank first, non-string entry, one entry, URL-only entry, hostile count | same |

Not swept: the Hub route (network). By reading: the old stack added a
base named only by a `base_model:<relation>:<id>` tag; this branch does
not (decision 5).

## What differs from the old stack

- No `base_models` provenance key; the field is `base_model`.
- No base from a Hub tag alone; a relation per base from its tag (R8).
- A GGUF entry's `version` and `organization` are on its base's stub
  (as the old stack did), with a claim at each key; `converted_from` and
  `model_family` of the old reader stay properties.
- A credential never reaches a name or an identifier; a locator keeps
  the URL as written and is warned about (`main`'s rule).

## Checks

- Branch coverage of the changed modules: 100% for each
  (`core/base_models.py`, `_gguf_base_models.py`, `gguf.py`,
  `base_model_key.py`, `huggingface.py`, `huggingface_field.py`,
  `_ai_base_model.py`, `_ai_weight_match.py`, `readme.py`,
  `_readme_base_models.py`, `_enricher.py`, `_runner.py`,
  `_model_field.py`, `_provenance_scan_say.py`).
- Review round (H1, M1-M3 and the minor points): the regression test
  `tests/assemble/test_ai_base_models_routes.py` compares the packages
  and `descendantOf` edges of `loom model --enrich` with `loom model` +
  `loom enrich` + `loom merge` (a Hub URL in the header and the id in the
  card; a URL alone; an id alone); it fails without decision 10.
- Mutants tried by hand, first round (25), each a rule of this slice: 23
  killed (one after a test of a base stated twice was added; one, the
  count bound left out, by the hostile count's run not ending). Two were
  equivalent and the code was simplified instead: a negative GGUF count
  reads no entry without its own test (an empty range), and a fragment run
  with no base added needs no guard before the lineage call.
- Second round, after the review (29, the first round's rules again and
  each new one: the identity rule, the index key, the empty statements,
  the INFO lines, the kept entry, the cut): all killed but one equivalent
  mutant, the blank guard of `base_model_identity` (no caller passes a
  blank text), removed instead.

## Ruled by the owner (2026-12-20)

Numbered as they were asked. Why, the options not taken and the evidence:
[gguf-card-study/decision.md](gguf-card-study/decision.md). The code
changes for 3, 5 and 9 follow in a separate pull request; until then the
decisions above describe what is built.

- **Was 1** (decision 2 and F2): fold spellings in extraction, one claim
  per model? Ruled: the default stands, one claim per spelling, folded in
  assembly.
- **Was 2** (decision 4): run the kit once per base? Ruled: the default
  stands, one compare, with the first base that names a Hub model.
- **Was 3** (decision 6): a card and a GGUF header that differ. Ruled:
  union, made visible. Every base either source states gets
  `descendantOf` (no claim of a direct parent); the card's
  `base_model_relation` goes only on the card's bases' edges; a
  `conflict/1` record on `base_model` lists both sources' statements when
  one names a base the other does not, the header-only bases labelled as
  probable bases of the conversion source; one coded `WARNING:`. *Not
  taken*: file wins (the header's list stands, the card's extras an
  `other` link), which in the study drops the true direct base in 255 of
  328 repos.
- **Was 5** (decision 11): a GGUF count of 0 beside a card. Ruled:
  reversed. Treated as any other disagreement: the card's bases are
  linked and the conflict recorded. gguf-py writes 0 when the converted
  model's own card states an empty `base_model`; 4 of 328 headers state
  it, 3 beside a card naming bases.
- **Was 9** (F4): `Value` on every compare claim? Ruled: yes, on every
  kit compare claim, for one claim shape.
- **Was 13** (decision 8, round 5): a GGUF `version` and `organization`.
  Ruled: the default stands, kept as declared and recorded as the
  converter's guess (ledger FG-43).

## Ruled by the owner (2026-12-20, second batch)

The seven questions asked after the first batch, by their renumbered
number (old number in brackets). The code follows in the lineage pull
request.

1. (4) Decision 9, `hf.base_model`: the whole list, as the union of
   ruling 3 adds bases a first-only field would drop.
2. (6) Decision 13, a held entry that is no claims (a library caller's own
   text): it becomes a claim, `Asserter: sbom-author`, `Basis: declared`,
   the text kept as its `Note`; the card's claims follow it in the same
   entry. Where the caller's and the card's bases differ (both stated, the
   folded sets unequal; an absent statement is none, a card's
   `base_model: []` is one), the union is drawn and a `conflict/1` record
   written by the helper ruling 3 uses, with its code and level. A format
   the caller states gets the same claim (format fact, its question 10).
   *Not taken*: keep the text (misattributes a card's extra base to the
   caller); replace it (loses the caller's statement); an `INFO:` only.
3. (7) Decision 15, user information in a non-Hub locator: the default
   stands, kept as written with `credentials-unsafe/written`; the lines
   are rechecked against the catalogue's wording.
4. (8) F3: two URLs that differ only by a credential's value are one
   model (the default). A digest of a short secret could be brute-forced.
5. (10) F6: a Hub relation tag naming no stated base goes on no edge (the
   default), now said by one coded `INFO:` per model. When online, the Hub
   route asks the Hub for each stated base's current name, so a renamed
   base's tag matches. In the GGUF study, 5 public repos (8 with the
   private corpus) carry a relation tag naming no stated base; in 3 of
   them (5 with the private corpus) the tag names a stated base's model
   under another owner, a Hub owner rename
   (`gguf-card-study/scripts/tables.py`). A rename of the model name
   itself is not detectable from the study's data.
6. (11) R1: bare `key`, `sig` and `auth` stay definite credentials, left
   out of the identity (the default).
7. (12) R1: another document's package named with a value left out and no
   locator gets a second stub (the default); a match by spelling would
   unify what only the spelling shares.

Later rulings that reach this slice's code (2026-12-21): an adapter's base
also gets a `dependsOn` (runtime) relationship; a GGUF header's
`general.source.repo_url` (else `general.source.url`), the model it was
converted from, is read as a declared base with its own claim.

## Known minor points (re-review, not fixed)

- A card base URL with user information keeps it in the enrichment
  annotation's `after` text; the credential scan names only the
  locator, which still warns (or refuses with `--refuse-url-credentials`).
  Goes with second-batch ruling 3 above (decision 15).
- `distinct_bases` drops only a spelling already stated: a card
  repeating a held base in many other spellings can fill the 100-entry
  cap and cut a real base after them.
- Spellings never folded (the same on both routes): `hf.co/o/m` or
  `huggingface.co/o/m` with no scheme, a `.git` suffix,
  `/models/o/m`, a doubled slash in a path (`https://huggingface.co//o/m`:
  RFC 3986 calls it another path). A card writing one beside a GGUF `repo_url` gives a
  second package.
- A library-built model with only `extra_data["hf.base_model"]` loses
  that base from lineage once a card sets `base_models`; the Hub reader
  always sets both, so only a library caller reaches it.
