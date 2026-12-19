---
Created: 2026-12-19
Last-Modified: 2026-12-19
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 5: review fix rounds

See also: [slice-5.md](slice-5.md) (what was built, decisions, the parity
sweep and the owner questions) and [README.md](README.md) (the decision
log).

The review rounds of slice 5: each round's rulings, what was changed for
them, the options not taken and the sweep that checked them.

## Fix round 2

The second review round (identity, output, security, tests), each fix
with a regression test that fails on the tree before it. Decisions 2, 4
and 5 of [slice-5.md](slice-5.md#decisions) are replaced as F2, F4 and F6 say.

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

## Fix round 4

The owner's rulings on four reviews (design, security, sweep,
mutation); each fix has a test that fails on the tree before it, but the
mutant-killing tests (M1, m1 to m5, n1), which pass there by design.

- **One-part `@` text** (closes Q15). Only `x@main` (and its encoded or
  `refs/heads/main` spelling) is a Hub id, folding into `x`; any other
  one-part `@` text is a plain name with no locator, as before R5.
  `owner/name@<rev>` and a one-part Hub page `.../tree/<rev>` keep their
  revision. *Not taken*: R5's reading (`user@example.com` as the Hub id
  `user` at a revision).
- **GGUF details** (closes Q5, Q16; decision 8). `version` and
  `organization` are a `BaseDetail` beside the text
  (`AiModelMetadata.base_model_details`, by index), never part of the
  name: the stub's `software_packageVersion`, and `originatedBy` through
  the Agent mapping a model's own organization takes
  (`_ai_originators.originator_agents`, factored out of
  `add_model_originators`). Two GGUF entries differing by them are two
  packages; beside a card's base (no detail) they fold, the version kept
  on the stub. The claim's `Location` is the tuple of keys read.
  *Not taken*: an annotation per stub field (the claim already names
  each key); a ledger entry (SPDX 3.0.1 has both properties).
- **GGUF display names.** A `name` is never a Hub id and gets no Hub
  locator; a stated `url` is its locator as stated (W-m4). It folds with
  a card's base only by `gguf-py`'s forward transform
  (`Metadata.id_to_title`, gguf 0.19.0, ported and compared in a test):
  the written key `[title(name), title(owner)]`, or by a text spelt
  exactly as it is when the entry states no organization. No display name
  is read back into an id: a `name` of `org/a` beside a `repo_url` of
  `org/a` is two packages (`gguf-py` never writes that). The kit compares
  with the card's id, not the display name. *Not taken*: a case-blind or
  reverse-guessed fold (`Mistral` as `mistralai/...`).
- **Count 0 beside a card.** Each card base is a candidate passed over in
  one `conflict/1` record of `base_model`, the file's count claim kept
  first with the value `""`; the `INFO:` stays. *Not taken*: a new
  vocabulary word for "not taken" (the conflict record says it).
- **Secrets.** Every base field of a line goes through the whole-URL
  sanitiser; a secret parameter's name matches in any letter case in the
  one shared classification; a weak value masked alike is warned of once.
  `hf.base_model` with a spaced password was already warned and masked
  (a guard test). *Not taken*: a second name list.
- **Folds and dots.** A dotted URL's two spellings find one stub by the
  identity it was drawn for. A `\` or a `;` path parameter (`..;`) counts
  as a dot segment, in this reader only. *Not taken*: changing the shared
  `hub_url_dot_segment` (it would change target refusal lines too).
- **Relation tags.** Each tag's identity is computed once per lineage;
  at most 100 tags are read, with `over-cap` naming
  `base-model-relation-tags`.
- **Messages.** `base-dot-segment` says "revision part" for a revision;
  the spelling `INFO:` says two texts "differ only in a masked value"
  when both mask alike; `base-model-conflict` names a declared base,
  "first" in the conflict record; the `card-base-models` summary says
  a card value that is neither a string nor a list gives 0.
- **Imports.** `base_model_key` and the Hub URL grammar it reads
  (`core/hub_model_url.py`) are in `pitloom.core`; five deferred imports
  are top level, both import orders checked live.

Sweep (the round-3 corpus of 322 probes, 22873c85 against this round):
81 probes change, each by a ruling. 43 one-part `@` texts (`user@x.com`,
`pkg@1.0`, `gpt2@v1`) lose the guessed Hub locator (ruling 1); 24 GGUF
probes name a base by its plain `name`, with no Hub locator, a stated
`url` as its locator, and claims at each key read (rulings 2, 3); six
GGUF-and-card probes fold by the written or exact name, one losing the
second package of `Mistral` beside `Mistral` v0.1 (ruling 2: one
package, the version kept); eight say a dotted revision as such, a weak
value once, or "differ only in a masked value" (rulings 5, 9). One GGUF
probe (`repo_url` `org/a` and `name` `org/a`) gains a package (ruling 3).
No other probe loses a package, an edge or a claim.

## Fix round 5

The owner's rulings on four reviews (GGUF, route parity, masking,
mutation). Each fix has a test that fails on 6e358518; the
mutant-killing tests (ruling 13) pass there by design.

- **One base identity** (ruling 1). `core/base_model_display.py` holds
  it: `BaseIdentity` (keys, version, organization), `same_base`,
  `joined_identity` and `fold_bases`, which folds a model's statements
  into its base models; `core/base_models.model_bases` applies it to a
  model (stripped, blanks and the model's own name set aside). The
  assembler draws one package per group, `--enrich` adds a card base
  only when it starts a group of its own, the kit lists and counts the
  group leads (two releases are two declared bases, as in the SBOM), and
  the runner's `_compared_id` is gone (`_kit_bases.compared_hub_id`). A
  fragment learns where its run starts from the enrichment result
  (`EnrichmentResult.held_bases`) and folds the whole list, drawing only
  groups that start in its run. *Not taken*: the fragment's index set
  read back from field names (its own fold of only the run's texts
  could not see the file's statements); folding in the readers (two
  spellings would lose a claim each). The statements and their lines
  moved out of `_ai_base_model.py` into `_ai_base_model_stated.py`
  (the size limit; both import orders checked live).
- **Absent is unknown** (ruling 2). A version or organization left out
  agrees with any, in either order and on every route; two stated values
  that differ never fold. Fixes `gguf-py`'s `repo_url`-only entry beside
  the full one (m/slash, m/repoonly). *Not taken*: a GGUF entry that
  leaves both out as "a release of none".
- **A statement of several** (ruling 3). A card text that meets two
  groups (two releases) adds no package and no edge; its claim stays;
  one `INFO:` in the spelling family (`... names each of <kept-bases>;
  no package of its own`). *Not taken*: folding into the lowest spdxId.
- **The lead names the package** (ruling 4). Of a group, the first
  statement naming a Hub model id leads (a card's `gpt2` over the
  display name `Gpt2`), in any order: the package takes its name and
  Hub locator; a stub drawn earlier for a display name is renamed (its
  spdxId stays). The display name stays in its claim and the spelling
  `INFO:`. A fragment cannot rename the base document's package: it
  says so (`field-not-recordable/fragment-base-model`). *Not taken*: a
  second stub in the fragment.
- **Fragment lines** (ruling 5). The fragment says the own-name
  `WARNING:` and the spelling `INFO:` as `--enrich` does, for the
  statements its run added only, once per run.
- **No empty reference** (ruling 6). A stub with no locator has no
  `ExternalRef`; the comment `Base model stub: no repository stated`
  marks it (`core/model_stub.BASE_MODEL_STUB_COMMENT`), so the ID
  registry still skips it. *Not taken*: moving every stub's mark to the
  comment.
- **`repo_url` of no model** (ruling 7). A GGUF `repo_url` on a Hub host
  that names no Hub model (`https://huggingface.co//data/m`, a dataset,
  a Space) has no locator (`BaseDetail.repo`). *Not taken*: dropping
  every non-Hub `repo_url` locator.
- **GGUF version and organization stay declared** (ruling 8): ledger
  FG-43 (the converter's guesses), owner question 13. The organization is
  never rewritten from the `repo_url`.
- **Docs** (rulings 9, 10). The count-0 conflict's `""` value; the cap
  bounds readers, a library caller's list is not cut; a library text is
  stripped before the spelling compare; the GGUF paragraph of
  `ai-model-formats-fields.md`.
- **Masking** (ruling 11). A CHANGELOG bullet; the camelCase/lower-case
  matching rule in `url-credentials.md`; docstrings of `_plain_names`,
  `is_secret_name`, `say_weak`; tests of `oauthKey` (refused),
  `modelKey`, `sortKey`, `CoDe` (weak), `sortkey` (neither).
- **Route comparison** (ruling 12). `test_ai_base_models_routes.py`:
  13 statement sets through `--enrich`, the fragment, the library, the
  Hub and the kit count.
- **Mutation gaps** (ruling 13). `id_to_title` cases, the written key's
  letter case, the organization branch, masking of the source fields,
  W01 with its swap, the stub of another run found by its plain id
  (fails with A03 reverted), the generated-reference test back to 515
  lines.

Sweep (the round-4 corpus of 322 probes, 9 extras, 17 round-5 GGUF
cases; 6e358518 against this round): 153 change. 144 only lose the
empty `ExternalRef` of a stub with no locator and gain the comment
(ruling 6). The other 9: g-one and g-merge name `gpt2`, `t5-small` by
the card's id with its Hub link (ruling 4), as do p314, p321 and
x-hubname_ver_card for a display name beside a card's one-part id;
g-slash and g-repoonly fold two packages into one (ruling 2); g-twover
says the card's `meta/llama` names both releases (ruling 3); g-abspath
loses the locator of `https://huggingface.co//data/...` (ruling 7). The
route-parity driver (144 sets) changes in 45: the fragment now says the
spelling and own-name lines (ruling 5), five `repo_url`s naming no Hub
model lose their locator (ruling 7), a stripped library text is no
spelling (ruling 10); in its GGUF sets the kit counts two releases as
two bases (ruling 1) and `name-org-card-exact` gives the fragment the
same two edges as `--enrich` (it gave three, ruling 1). No probe loses
a claim; only rulings 1 and 2 remove a package or an edge.

## Fix round 6

The owner's rulings on four reviews (health, journeys, properties,
mutation), the last round of slice 5. Each fix has a test that fails on
fae8788f; the mutant-killing tests (ruling 11) and boundary rows pass
there by design.

- **An order-independent fold** (ruling 1).
  `core/base_model_display.fold_bases` folds in two passes over an order
  of its own: statements that name one model and state the same version
  and organisation are one; then each that leaves either out joins the one
  base model it names that states more (one stating a value before one
  stating none), one naming several joins none (the existing `names each
  of` line), and one naming none is its own. A statement's identity
  carries the page it states (`BaseIdentity.locus`: a display name's
  `url`, any other text's own locator); two pages never join, which
  also keeps two Hub ids apart (case-blind). A display name meets a Hub
  id only by `id_to_title`'s spelling of it (`gpt2` as `Gpt2`, not
  `gpt2`), and a text spelt exactly as it is only when that text names
  no Hub model. The lead is the least by rank: one naming a Hub id, one
  with a locator, a stated URL over the id it names (its locator is
  never dropped), then by name, so `[Org/A, org/a]` and its reverse give
  `Org/A`. A model's drawing never reuses a stub another of its groups
  made (the fold decides). A GGUF display name `gguf-py` writes from the
  model's own id (organisation included) is the model itself. A spelling
  line is said once per text, naming the member spelt as the package's
  name (else the lead), each with its file. Tests:
  `test_ai_base_models_order.py` (every permutation of 14 sets, F's t1,
  t2, t5, `p_order`'s and `p_real`'s repros among them: packages,
  locators, versions, originators, comments, edges, kit names and the
  lines in order), `test_a_display_name_of_the_model_s_own_draws_no_stub`
  (written-from-the-id), `test_each_spelling_is_said_once_whatever_its_detail`.
  *Not taken*: a partial detail that bridges two partial ones (`(None,
  Meta)` beside `(v1, None)` stay two); a lower-case preference for the
  lead (no spelling of a Hub id is canonical); `hypothesis` (not a
  dependency).
- **The kit's verdict on a display name** (ruling 2). `_verdict` is
  `undecided` for a GGUF display name (never compared as an id); with
  several bases a claim that agrees names the Hub id it agrees with as
  `Value`. Tests: `test_a_scan_match_of_a_display_name_is_undecided`,
  `test_a_scan_match_of_one_of_several_names_the_one_it_agrees_with`.
  *Not taken*: a new location field on `Agrees`.
- **What a fragment cannot record** (ruling 3). Said only for a rename
  (not another letter case of one id), a missing link, or both, each its
  own line; a held statement as good is said as none; a held dot
  segment is not warned again. Tests:
  `test_a_fragment_says_only_what_it_cannot_record` (name-and-link, name,
  link, held-alike, letter-case),
  `test_a_fragment_does_not_re_warn_a_held_dot_segment`, the routes
  module's `display-and-its-one-part-id` case. *Not taken*: "Hugging
  Face link" in the wording (a held URL elsewhere is a link too).
- **No silent drop** (ruling 4). A card's `base_model` that is a mapping,
  a number or a boolean, and list items that are no text, are one
  `card-malformed` `WARNING:` each (two new lines). Test:
  `test_a_base_model_that_is_no_text_is_said_once`. *Not taken*: the Hub
  card's same drop (left for a follow-up: the Hub reader has its own
  path).
- **A count of 0 beside a card is a WARNING** (ruling 5): effect
  `thinner`, actor `user`, in the model table; the mirror stays `INFO:`.
- **A stated URL that cannot be a locator** (ruling 6). A GGUF entry
  whose `repo_url` cannot be a locator is named by its `name`; its stub's
  comment is `Base model stub: the stated URL is not a repository
  locator` (also a URL with a dot segment). Tests:
  `test_each_entry_states_its_detail_beside_its_text`
  (repo-url-of-a-path), `test_a_stub_says_whether_a_url_was_stated`.
- **Sortable edge ids** (ruling 7). Lineage relationship ids are
  zero-padded to three digits (`Relationship-lineage-001`; the cap is
  100 per source). Test: `test_edges_of_many_base_models_sort_in_stated_order`.
  *Not taken*: padding every generated id.
- **Clean-ups** (ruling 8). `has_dot_segment` deleted;
  `find_or_create_base_pkg` is the one finder (the weight match calls it
  with `base_model_key` and `is_own_base`; `_locator` and the Hub constant
  copy gone, `core/hub_areas.HUB_BASE_URL` shared); `each_once` replaces
  three wrappers; `written_key`, `ModelBases` and `BASE_MODEL_COUNT_KEY`
  are no longer exported; `is_hub_url` drops the redundant
  `_normal_authority` (K05); `say_spelling`'s equal-text guard is gone
  (its caller never passes one); the GGUF dataset reader's copy of
  `id_to_title` (`gguf_py_title`, the same rule) is gone.
- **Complexity** (ruling 9). `_compare_with`, `find_or_create_base_pkg`,
  `base_model_lineage_from`, `read_gguf` and the new fold within the
  CLAUDE.md targets.
- **Docs** (ruling 10). The base-model rules moved to their own page,
  `docs/ai-model-formats-base-models.md` (the fields page was over 30
  KB); the kit page, the skills' conflict wording, the CHANGELOG bullet,
  `warn_not_compared`'s docstring, `_runner.py`'s stale comment,
  "organisation" in prose. `/tree/%2E%2E` stays a path part, pinned by a
  test: a whole `%2E%2E` segment is `..` to a browser (WHATWG URL), so
  the Hub never reads it as a revision. *Not taken*: calling it a
  revision part (J-N2): the line would name a part the URL does not
  reach.
- **Mutation gaps** (ruling 11). D27, D28 (`statement_key` rows), A03
  (a stub another model drew takes the joined version), A26, R07, S03
  (a mark-like comment), P05 (a PURL qualifier weak in either reading),
  T19, T01, T07, T15; the routes module compares the spelling lines'
  text and the kit's declared statements, with a T06-shaped case. `gguf`
  is in the `ai` extra CI installs; the `id_to_title` cases are plain
  values and the real-`gguf` drift test stays `importorskip`.
- **Before/after sweep.** 1,134 probe runs (the round-4, round-5 and
  journey inputs, each as `loom model`, `--enrich` and a merged
  fragment) on fae8788f and on this round; 82 changed, every one by a
  ruling: 43 in stderr only (the spelling line now says the other
  spelling *is* the package's, the fragment line says "its link", a
  count of 0 is a `WARNING:`, a malformed card `base_model` is said);
  39 in packages or edges: a stub of a URL that cannot be a locator says
  so (ruling 6), a case-only pair is named by its stable lead (`Org/M`
  over `org/m`, ruling 1d), a stated Hub URL names its package over a
  case variant of the id, a GGUF display name whose `repo_url` names no
  Hub model names its stub by the display text, and a GGUF entry spelt
  as a Hub id (`meta-llama/Llama-3.1-8B`, version `main`) no longer
  meets the card's id: two packages (ruling 1a, pinned by the routes
  case "display-spelt-as-the-id"). The route-parity harness agrees with
  this except two sets (`gpt2`/`Gpt2`, `mistral`/`Mistral`): with the
  card's spelling only in a fragment, the model's own document keeps
  its first spelling, as the spelling line says. *Not taken*: ranking a
  model file's statement first in the lead (the statements carry no
  source in the fold).

### Follow-ups after #761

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
