---
Created: 2026-12-18
Last-Modified: 2026-12-19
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
| `--enrich` adds each card base the model file does not name | `enrich/_readme_base_models.py` (new), called from `enrich/readme.py` |
| what names a base model (its package's name, its locator, the keys two spellings meet by), moved out of the assembler so that enrichment decides "new" by it too | `extract/remote/base_model_key.py` (new) |
| `INFO: [model-field-conflict/card-base-models]` | `messages/_model_field.py` |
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
   apart; an enrichment run lists such a spelling as no addition
   (decision 10). A list entry that is not a non-blank string is dropped
   silently, and the others keep their own index. *Not taken*: folding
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
7. **A self-named base among several.** One `WARNING:` per model; the
   other bases are linked.
8. **GGUF naming.** An entry is named by `repo_url`, else `name`, else
   `url`, as stated. `author`, `version`, `organization`, `doi`, `uuid`
   stay in properties only.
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
    from `assemble/spdx3/_ai_base_model.py` to
    `extract/remote/base_model_key.py`; enrichment imports it inside the
    function, since `pitloom.extract.remote` imports `enrich.readme` while
    it loads (both import orders checked). *Not taken*: a second check in
    the fragment against the model's other bases: the fragment cannot tell
    the run's folded spellings from the file's own (a card's
    `https://huggingface.co/org/c` then `org/c` dropped the first).
11. **The model file's statement stands, said** (review, M2). A GGUF
    `general.base_model.count` of 0 (`gguf-py` also writes 0 for a card's
    `base_model` that is no list) takes no base model from the card:
    `INFO: FILE=<card>: model card names <n> base model(s), the model file
    states none; the model file's statement kept
    [model-field-conflict/card-base-models]`. The mirror, a card's empty
    list beside a file naming some, says the other line of the code. INFO,
    not WARNING: no instruction of the user's is set aside, and rule R1
    holds an INFO-only code to no effect and no actor.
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
- No base from a Hub tag alone, no relation per base.
- GGUF `version`, `organization`, `converted_from` and `model_family`
  of the old reader are not replayed as claims; they stay properties.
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

## Fix round 2

The second review round (identity, output, security, tests), each fix
with a regression test that fails on the tree before it. Decisions 2, 4
and 5 above are replaced as F2, F4 and F6 say.

- **F1. A card's list is read no further than its cap.** A YAML alias is
  its anchor's object again, so a 240 KB card can name one 30 KB text
  30,000 times; stripping each copied it (900 MB). Each repeat of an
  object is read as nothing (`core/repeated_objects.py`,
  `first_of_each`): a local card's `base_model` and `datasets`, before
  the surrogate escape and any parse, and a Hub card's `base_model` (a
  Hub card's `datasets` only from R2 on). The cost is bounded by the
  card's size: the list is walked whole (the cap bounds what is kept),
  each text stripped as `distinct_bases` takes it. *Not taken*: a YAML loader
  that refuses or counts aliases (aliases are legitimate YAML, and the
  load itself shares objects, costing nothing); a cap on the list's
  length before reading (a list of blanks or non-strings would then hide
  a real base past it).
- **F2. Extraction keeps each spelling, the assembler folds and says
  it** (replaces decision 2's extraction rule). `distinct_bases` drops
  only a text stated already, as spelt (held ones too); every fold of two
  spellings into one package happens in the assembler, with one `INFO:`
  per later spelling and model: `model-field-conflict/base-model-spelling`
  (a new variant: no code said "one base model, two spellings";
  `dataset-conflict/spelling` is the datasets' twin). So a card's
  `Org/C` beside the file's `org/c` keeps its claim (the module's
  docstring), the very spelling adds nothing, and one rule folds every
  route. *Not taken*: an `INFO:` at each reader's case fold (three
  readers, three subjects, and the URL fold still in the assembler).
- **F3. What tells two base models apart.** A non-Hub URL keeps its
  query and fragment, a credential in them masked (`***`) rather than the
  whole tail dropped; its scheme and host are compared in lower case, a
  default port left out (RFC 3986). A revision is part of the name in
  both spellings, `owner/name@<rev>` and a page URL `.../tree/<rev>`
  (`owner/name@<rev>`, its locator the revision's page); `main` is no
  revision, so `org/a@main`, `.../tree/main` and `org/a` are one model.
  Two URLs that differ only by a credential's value (`?key=a`, `?key=b`)
  are one model, said by the F2 line. *Not taken*: a digest of a
  credential's value in the name (a short digest of a weak secret can be
  searched); the revision in neither spelling (two releases would share
  one package). A one-part id with `@` (`user@example.com`) names
  itself (replaced by R1 and R5).
- **F4. The kit uses the identity rule** (replaces decision 4's
  choice). The compared base is the first, in source order, whose text
  names a Hub *model* (`hub_model_of`: an id, or a Hub URL by its id;
  not a dataset id, not a revision), passed as its id; the scan verdict
  reads a Hub URL as its id. Every other base is said once per model it
  names (first spelling): `not a Hugging Face model id`, or `the kit
  compares with one base model, <id>`, or the offline/endpoint reason.
  The compare claim keeps `Value` (the compared id) when the model states
  more than one base, so the SBOM says which it confirms; with one, no
  `Value`, as before. *Not taken*: a `Location` on `Agrees` (the claim
  model's `Agreeing` has none; a new key in the vocabulary). The
  `base-model-conflict` line and record name the compared base, not the
  first declared. The rule is imported inside the runner's functions:
  `pitloom.extract.remote` imports `pitloom.enrich` while it loads (both
  import orders checked).
- **F5. The model itself is no addition.** A card base whose identity
  is the model's own name gets no enrichment field (it keeps its claim;
  the assembler's `own-base` WARNING says why there is no edge).
- **F6. A Hub tag's relation goes on the edge of the base it names**
  (replaces decision 5). The first `base_model:<relation>:<id>` tag's id
  is kept (`AiModelMetadata.base_model_relation_of`), and only the edge
  whose package that id names carries `base_model_relation:<relation>`;
  `None` (a library caller's one relation) keeps it on every edge.
  Confirmed with a mocked Hub response that before this every edge
  carried it. *Not taken*: a relation per base from every tag (the
  first relation tag is the one read, as before). Replaced by R8.
- **F7. A GGUF count of 0 beside a card** stays as decision 11 built it;
  the CHANGELOG bullet has no room, so `docs/ai-model-formats-fields.md`
  (the GGUF base models) says it.
- **F8. A malformed GGUF count is said.** A `general.base_model.count`
  that is no whole number of 0 or more (`"2"`, `2.0`, `True`, `-1`)
  reads no base model, with one `WARNING:` of the existing
  `model-field-unreadable` family (a reader line, relayed with the scan's
  frame, fields skipped `base_model`). No count stays silent. *Not
  taken*: `model-field-invalid` (its lines name a value an SBOM property
  cannot hold, said at assembly; this is a reader that could not read a
  part).
- **F9.** The skills' kit references (`cli-flags.md`,
  `deterministic-pass.md`) and `docs/model-provenance-kit.md` describe
  several bases and the compared one; the catalogue's kit texts were cut
  to stay under the page cap.
- **F10.** Tests from the test review: the Hub route's cap, cut and
  WARNING, its dedup, `hf.base_model` and its pointer with a non-string
  first item (`tests/extract/remote/test_hub_base_models.py`), the count in
  the card line (`names 1`), blank texts in the kit paths; the two
  fragment tests folded into one parametrize, `text_kv` in
  `gguf_builders.py`, the hostile count bounded by time, not by a call
  count.

Left as recorded: a line break in a base name (a package name with it),
a Hub organisation page URL read as a model id (both predate this PR),
and a card URL's credential in the enrichment annotation (the credential
check warns).

Checks: the enrich, extract, core, assemble and messages suites (30,815
passed) with the ratchet, file-size, changelog and docs-link tests; every
linter; the catalogue, reference and claim-schema checks; the model and
enrich manual CLI sets (138 pass); branch coverage of each changed source
file 100%. 50 of the changed or new tests fail on the tree before this
round (two test files only once given HEAD's spelling of the new names).

## Fix round 3

Four reviews (identity fuzz, diff, end to end, tests); each fix has a
test that fails on the tree before it (R3, R11 and R12 add mutant-killing
tests, which pass there by design).

- **R1. Only a definite credential leaves the identity.** A parameter
  the detector refuses (`is_secret_name(weak=False)`: `token`, `password`,
  `api_key`, and bare `key`, `sig`, `auth`) and user information are left
  out; one that is only possibly a credential (`model_key`, `sort_key`,
  `code`, `session`, `sid`, `ticket`, `otp`) keeps its value in
  `base_model_identity`, so `?model_key=llama` and `?model_key=mistral`
  are two bases. `sanitize_url` and `strip_secret_params` take `weak=`
  (the existing split, no new list). The package name, spdxId, every
  line and the claim are as before (the value left out or masked); the
  identity is compared in memory only. Two such packages share one name:
  a stub is found by its locator's identity
  (`_stated_identity`). *Not taken*: a digest of the value in the name
  (searchable for a weak secret, and written out); leaving the value out
  (merges two models).
- **R2. A Hub card's `datasets` and `language`** go through
  `first_of_each` (`_each_once`), indexes kept. *Not taken*: one pass
  over every key in `_load_model_card` (a `None` placeholder would read
  as a stated null where a reader warns on one).
- **R3.** A test for the guard in `card_base_models`; F1 and the
  docstring say "bounded by the card's size", not "stops at the cap".
- **R4. One self-name rule**: `own_name_key` and `is_own_base` in
  `base_model_key.py`, used by the assembler, the README route, the
  fragment and the kit's `declared_bases` (which now leaves out the
  model itself and lists each model once).
- **R5. Revisions.** A one-part id takes `@<rev>`, `/tree/<rev>` and
  `@main` as a two-part one does, with a locator; a revision is compared
  percent-decoded once (`package_key`: `refs%2Fpr%2F1` is `refs/pr/1`),
  the name and locator keep the written spelling; `refs/heads/v1` stays
  apart from `v1` (a tag and a branch may differ). `DEFAULT_BRANCH_NAMES`
  is one public constant of `_hub_url.py`. So `user@example.com` is now
  the Hub id `user` at `example.com`, with a locator, as a bare one-part
  text already gets one. *Not taken*: keeping one-part `@` texts as names
  (`gpt2@main` and `gpt2` would stay two).
- **R6. Dot segments.** A Hub URL with a `.`/`..` part
  (`hub_url_dot_segment`), or a Hub id or page whose revision has one
  (decoded once), names no Hub model: named as stated, no locator, not
  compared by the kit, one `WARNING: [model-field-invalid/base-dot-segment]`
  (new: `hf-url-invalid` is a target's ERROR refusal). *Not taken*: the
  URL as written as a locator (it reaches another model); dropping the
  base (a stated fact lost).
- **R7. GGUF version and organization.** An entry named by `name` with a
  `version` or `organization` is `Mistral (version v0.1, organization X)`,
  its claim at each key read, so two releases are two bases. *Not taken*:
  one package with an `INFO:` (two releases in one); stub fields
  (`packageVersion`: `base_models` holds texts; owner question 5).
  A card's `Mistral` beside such an entry is now a second package.
- **R8. A relation per tag.** `AiModelMetadata.base_model_relations`
  (id to relation, tag order, the first tag of an id) replaces
  `base_model_relation_of`; each edge carries its own base's relation;
  `hf.base_model_relation` stays the first tag's; `None` (a library
  caller) keeps the one relation on every edge.
- **R9.** The spelling `INFO:` names both spellings and the file of each
  (from the claims when one per base, else the model's file):
  new fields `kept_base`, `base_source`, `kept_source`; its summary
  lists the `@main` fold, an encoded revision, an empty port or query.
- **R10.** The kit says a Hub model at a revision as one; `sole` and
  `Value` count models, not spellings.
- **R11, R12.** The GGUF count spy is back (time only a hang guard);
  tests for each survivor T named; `tests/_memory_peak.py` (`reset_peak`,
  tracing left as found) in the PR's memory tests. The six older
  tracemalloc tests elsewhere are left as they are.
- **R13.** `docs/ai-model-formats-fields.md` no longer says a local
  card's `base_model_relation:` is read; it never was (pre-existing).

Left as recorded: the credential written twice (item 8), case variants
filling the cap, a raw newline in a name, a non-Hub URL's `#fragment`,
a `.git` suffix and IDNA hosts kept apart, claim placement, the first
spelling naming the package; a Hub card's nested `model-index` holds
aliases as read, and `_unique_list` compares tags pairwise (both predate
this PR).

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
7. Decision 11: a GGUF count of 0 beside a card listing base models: the
   file stands (built, with an `INFO:`), or treat the count as weak
   (`gguf-py` writes 0 for a card value it could not read) and take the
   card's?
8. Decision 15: strip user information from a non-Hub base URL's
   locator too, now that GGUF entries and every card item reach it, or
   keep `main`'s "as written, warned" rule?
9. Decision 13: a held entry that is no claims: keep it (built), or
   rewrite it as a claim of its own?
10. F2: one claim per spelling (built), or fold case variants in each
    reader and keep one claim per model?
11. F3: two URLs that differ only by a credential's value are one model
    (built); or tell them apart by a digest of the value?
12. F4: `Value` on a compare claim only when the model states several
    bases (built), or always?
13. F6: a Hub relation tag naming no stated base model: no edge carries
    it (built); or every edge, as before?
14. R1: bare `key`, `sig` and `auth` are refused names, so `?key=a` and
    `?key=b` are one base; treat them as weak for identity only?
15. R5: `user@example.com` reads as a Hub id at a revision (built); or
    keep a one-part `@` text a name unless its revision looks like one?
16. R7: GGUF `version`/`organization` in the base's name (built), or as
    stub fields once base models are more than texts?
17. R1: a package from another document named with a value left out and
    no locator matches no such base (a second stub of that name): keep?

## Known minor points (re-review, not fixed)

- A card base URL with user information keeps it in the enrichment
  annotation's `after` text; the credential scan names only the
  locator, which still warns (or refuses with `--refuse-url-credentials`).
  Goes with item 8 above.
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
