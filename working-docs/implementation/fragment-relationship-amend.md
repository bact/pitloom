---
Created: 2026-12-21
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Fragment merge: a relationship stated twice is amended, not dropped

See also: [fragment-merge-unification.md](fragment-merge-unification.md)
(element unification), [fragment-merge-mechanism.md](fragment-merge-mechanism.md),
`src/pitloom/assemble/spdx3/_fragments_relationships.py` (the rule),
`docs/fragments.md` (the user-facing contract).

Owner ruling (2026-12-21): "We need a proper fix: [a fragment] should amend
[the] existing edge." Trigger: `loom model` draws `model descendantOf base`
with no comment; `loom enrich` learns the relation from the card and can only
add elements, so the relation had no way onto that edge.

## What was wrong (`_dedupe_relationships`, before)

- Key `(from, relationshipType, frozenset(to))` only: a `Relationship` and a
  `LifecycleScopedRelationship`, and a build-time and a runtime `dependsOn`,
  collapsed into one.
- Every later duplicate removed with no log line; its `comment`,
  `completeness` and times lost.
- The removed element stayed in `obj_by_id` (no `create_index()`), so an
  `Annotation` on it was not flagged by the dangling-reference check: the
  merged SBOM shipped a dangling `subject`, exit 0. Probed on `a8df142b`
  with `loom merge` of a base and a fragment restating its `descendantOf`
  with a comment and a note.
- Survivor: lowest `spdxId` by the merge order (now `canonical_order`), so in a project build
  a fragment's id (`https://example.org/...`) could win over the project's
  (`https://spdx.org/spdxdocs/...`) by spelling alone.

## The rule now (`amend_relationships`)

- Identity: class, `from`, `relationshipType`, set of `to`, `scope`.
- Class (owner ruling, 2026-12-25): a type SPDX 3.0.1 defines "during a
  LifecycleScopeType period" (16 of them, `core/relationship_class.py`, tested
  against the model) is written as a `LifecycleScopedRelationship`, with no
  `scope` where no source states it. A merge reads a plain one as that class
  (`_fragments_lifecycle.py`), before any id is compared: an older SBOM of one
  project holds the edge under the same id. Once edges of
  equal scope are folded, an edge of such a type with no `scope` and one with a
  `scope` fold when they are the only two of their `from`, type and `to` and do
  not conflict: the fold adds no scope that the inputs did not state for that
  pair. With two scopes stated, or two edges without one, nothing says which, so
  all stay (merging the files one at a time can then differ from merging them
  at once). First built as one group in id order, which could give `complete`
  and `runtime` to one edge that no input stated so; for the same reason a
  `completeness`, `startTime` or `endTime` that only the edge with no `scope`
  states keeps the two apart. Under one `spdxId`, two relationships of another
  type are two, and so are two of a lifecycle type, `descendantOf` or a licence
  with other ends or scopes (`_fragments_one_edge.py`): two runs number theirs
  differently, and one class for all would else join a `dependsOn` to `b` and
  one to `c`. The later one is first looked for under another id (`HeldEdges`),
  so merging a result with one of its parts adds nothing; not under one that
  another edge of the same fragment restates (the two can conflict), nor is a
  person's conclusion found in Pitloom's of another id, or the other way round
  (under one id they are one, no more Pitloom's than in the document where it is
  least so: `PitloomConclusions.fold`). Two licence elements of one `spdxId` are
  two when their canonical values or what `customIdToUri` says of a reference
  differ (`is_another_licence`); the later one is looked for by its licence, then
  renamed, with a `fragment-id-conflict` line. The relationship line is said
  once all is folded, for the pairs still two. For the other types
  (`contains`) other ends stay a conflict of one relationship.
  Taken 2026-12-25, owner to confirm.
- Type `other` (owner ruling R-82, 2026-12-23: the fold stays in every
  builder, but two `other` relationships can be different ones, so other
  metadata is looked at): the type says nothing, so its texts (`comment`,
  `name`, `description`, `summary`) and its lists (`extension`,
  `externalIdentifier`, `externalRef`, `verifiedUsing`) must be equal too, an
  absent or empty one differing from a stated one; else both are kept (`both kept`, naming the
  first differing property). A comment is compared in the form
  `one_comment_form` leaves it, so a fold does not change what a third
  statement is compared with. One `spdxId` is still one element.
- Type `other`, stricter (owner ruling, 2026-12-25: two of them "can't be say
  the same. because 'other' tells nothing"), in
  `_fragments_relationships_other.py`:
  - nothing says what either is, no text, list or `Annotation`: two, whatever
    else is equal (`completeness`, times). Such an edge is compared with the
    first kept one only;
  - the texts, the lists and the `Annotation`s are the same: one, also when the
    `Annotation`s are all that is said;
  - one of these differs, or one side alone has it: two. `_note` compares an
    `Annotation`: its statement (JSON by content), kinds, texts and lists (in no
    order). A statement whose `schema` is Pitloom's provenance says where a fact
    comes from only, and does not count; a comment beside it does. A fragment
    adds a note to such an edge under the base's own `spdxId`.
  - only edges that say the same (`Notes.said_by`) are compared with each
    other, each other one with the first for the line, so many that differ take
    linear time;
  - Taken, owner to confirm: a comment that holds only a provenance line counts
    as a text. No builder writes one on an `other` edge.
  - Pitloom's own `other` edges always have a comment that names the role or
    the match (`dataset_roles.NO_ROLE_COMMENT` for no role), so no builder's
    output changes.
  Before, `other` "distilled from" and `other` "weight match:
  sharesWeightsWith" became one edge with both comments.
- Pitloom's writers did not rely on the join: dataset roles are grouped
  into one edge per type and dataset, with one comment, before the fold
  (`table_edges`); a weight match is drawn once per target with a fixed
  comment; the loom SDK states no `other` role. Two fragments whose `other`
  role comments differ for one dataset now give two edges.
- Survivor: the document's own relationship (ids held before any fragment
  merged, `_MergeIndex.own_relationships`), else the lowest id in natural
  order (`_natural_id`: a trailing number as an `int`, so `Relationship-9`
  before `Relationship-10`; string order made "lowest id" false). Independent
  of the fragment order (`loom merge` sorts files by name; tested both
  orders).
- Fold through `_merge_properties`, as element unification does: comments
  joined by `_merge_comment` (`; `, or a newline next to a provenance line;
  one form per field), lists unioned, a missing single value filled.
- `completeness`: `noAssertion` is a placeholder (AGENTS.md: a placeholder is
  not a claim), so an explicit `complete`/`incomplete` replaces it.
  `complete` against `incomplete`, two `startTime`/`endTime`, two
  `name`/`description`/`summary`: two statements, both kept. Rejected:
  keeping the survivor's value with a `fragment-conflict` `WARNING:` (drops a
  statement); keeping the "stronger" completeness (`complete` is not stronger
  than `incomplete`, they contradict).
- Every reference to a folded id re-pointed with `rewrite_references` (the
  same rewrite `_MergeIndex.promote` uses), then `create_index()`; the
  envelope roots `loom merge` adopts go through the returned id map too. A
  surviving id the rewrite repeats in one list (a `to` naming both folded
  edges) is kept once, at its first place.
- Repeated until nothing folds: `A -> R1` and `A -> R2` (one type) are one
  statement only once `R2` is folded into `R1`. A pair kept apart (two
  `completeness` values) is grouped again by each later pass, so only the last
  pass's pairs are said: one `INFO:` each, both ids in the document.
- Known limit: three restatements, one with no `completeness` and two that
  contradict, fold the first into the one with the lower id, so the ids decide
  which value it takes. File order does not matter.
- An extension of a type the bindings do not know is compared by its type and
  its undeclared properties (`_signature`); before, two such extensions
  counted as equal and a union dropped the second.
- Comments join per part (`_joined`, in `_merge_comment`, so element
  unification gets it too): each part of the other's comment the survivor
  lacks is appended in order (`a` + `a; b` -> `a; b`; `x; y` + `y; x` ->
  `x; y`); two new parts adjacent in the other's comment keep their
  separator, any other gets `_comment_separator`'s. The `INFO:` fires only
  when a part was added. Parts are what `; ` or a newline separates, so a
  `; ` inside one free-text comment counts as a separator (documented, not
  fixed: a comment has no structure to tell them apart).
- Attribution: the folded relationship's `creationInfo` (who stated it,
  when) is not kept, nor recorded elsewhere (no unification record, ruled).
  The comment it brought carries no author. Said in the catalogue text.
- Same `spdxId` in base and fragment: one element, folded by
  `_MergeIndex.fold` (`_merge_properties`), not by `amend_relationships`.
  The relationship rule reaches it where it can: the comment join and
  `noAssertion` giving way live in `_merge_properties`
  (`_without_placeholder`). Keeping both is impossible under one id, so two
  explicit `completeness` values or two times stay a `fragment-conflict`
  `WARNING:` (the earlier file's kept). Documented in `docs/fragments.md`
  and the `sbom-enrich` skill (use an id of the fragment's own).
- Lines: `relationship-conflict` (`INFO`); in a merge `Merge: ELEMENT=...`,
  in one build `ELEMENT=...` (the same text, no `Merge:` prefix: nothing
  merged; `amend_relationships(merge=...)` picks the line), on the new page
  "SBOM fragment merges" (the fragments page went over 30,000 bytes; the merge-conflict
  families moved with it, public module `pitloom.messages.fragment_merges`).
  The other id rides in the existing `<reference>` value (the values page is
  at 29,999 bytes: the next new value needs a split of that page).

## Inventory: who can state one relationship twice

Probe 1: `_dedupe_relationships` instrumented on `a8df142b` to log each drop
(both edges' class, comment, scope, completeness, times, and annotations on
the dropped one), the whole suite run. Every drop came from a fragment
restating an edge of the base or of another fragment, identical in every
compared field and with no annotation; no suite input made a single
`build()` state one twice.

Probe 2 (inputs the suite lacks): `build()` of one ONNX model with

| Input | Same identity twice? | Differs in |
| --- | --- | --- |
| two `usage_files` of one script, read and write (a library caller; the scanner merges them first) | yes: `hasDataFile` runtime | `comment` (`read access`, `write access`) |
| two dataset roles with no SPDX 3.0.1 type (`auditedOn`, `curatedOn`, or `finetunedOn`, `validatedOn`) on one dataset | on `a8df142b` yes: `other`, one per role; since #767 no: one edge per SPDX type, both roles in its `comment` | - |
| one file listed twice in `member_files`, under two roles (`weights`, `companion`; a library caller), the file in the project | yes: `contains` (`Relationship-member-N`) | `comment` |
| `trainedOn` twice, `trainedOn` + `testedOn` | no | - |
| one base model listed twice | no: folded upstream | - |

Probe 3 (on `00d00a4c`, main with #767 merged; each builder's fold
spied, inputs as a library caller can give them):

| Builder | Folds | Input |
| --- | --- | --- |
| `build()` | yes | `usage_files` read + write of one file (`hasDataFile`); one member file under two roles, the file in the project (`contains`) |
| `build_model()` | yes | one member file under two roles (`contains`) |
| `build_deployed()` | yes | pipdeptree naming one requirement twice (two equal `dependsOn`; nothing said) |
| `build_enrichment_fragment()` | no input found | - |

No fold on any builder: one dataset under two roles, one role twice, one
dataset by two spellings (#767 groups by dataset and SPDX type); one base
model twice, by two spellings or as id and Hub URL (folded upstream); one
weight match twice; a weight match equal to the base model, or a dataset
named as one (another type or another element); `usage_files` on
`build_model()` (written only against a project's files). No CLI reader
was seen listing one member file under two roles; the member-file and
usage-file cases are a library caller's.

Decision: a single build can state one relationship twice, and on
`c445289d` the directory build folded it (its merge runs with no
fragments) while library `build_doc()` did not, so the two disagreed.
Every builder now ends with one shared step,
`_document_finish.finish_built_document` (fold, then the display-text
escape): `build()` (library, `loom project`, hook), `build_model()`
(`loom model`), `build_enrichment_fragment()` (`loom enrich`; no input found that
repeats an edge: datasets grouped, base models and weight matches folded
upstream; kept for one route that may) and `build_deployed()` (`loom env`:
pipdeptree can list one requirement of a package twice, two markers or
extras, giving two equal `dependsOn`). Tested on each builder an input reaches (a member file under two roles on
`build()` and `build_model()`, a file used twice on `build()`, `loom env`
through the library and CLI); every builder is spied to end with the
shared step, and the step itself on a hand-built document; the later merge
finds nothing more to fold. The CLI and
hook cannot produce the usage-file case (`merge_usages` folds a file's
accesses first): only a library caller's document can. The loom SDK run
(`_loom_active_run`) writes a fragment, not a document: it emits each
dataset edge once (`dict.fromkeys`) and its fragment is folded at merge.
With #767's grouping the dataset case is one edge per type upstream and
no longer folds (probe 3).

What can reference a relationship by id: an `Annotation` `subject`
(provenance, claims, `fields/2` statements, unification records), another
relationship's `from`/`to`, a collection's `rootElement`/`element`. All go
through `_to_id_refs`. A `fields/2` statement's JSON names its subject only
through the annotation's `subject`, not in the text.

Not done (open): two equal `Annotation`s (one per edge) are both kept after
re-pointing (each still names a valid id: re-pointed, then the dangling
check); no `unification` annotation is written for a relationship fold
(it would be on every `loom merge` that restates a `contains`).

## Another approach considered (a competing branch, closed)

It folded with `completeness` and the times in the identity (two edges
whenever they differ), the survivor by lowest id only, the other fields
folded in content order into a blank so the joined comment did not depend
on which edge held the lower id, `fragment-conflict` for two names, and the
fold in `build()` too. Taken: the fold in `build()` (above), the test cases
for a `to` set in another order, a list property united, two descriptions,
and the two single-build producers. Not taken: `completeness` in the key
(`noAssertion` is a placeholder and yields, ruled); content-order folding
(the project's own edge keeps its id and its comment first, ruled; in one
build the ids follow the input order anyway, so a reordered input already
gives another document); `fragment-conflict` for two names on two ids (both
kept, ruled).

## The enrich route (built, #820)

`loom enrich` writes the amended edge (owner ruling R-12), in
`assemble/spdx3/_ai_base_model_amend.py`: the fragment states
`model descendantOf base` (the base document's `from`) with the comment
`derivation: <word>`, only the words the base document does not draw. The
relation's claim stays in the enrichment record of the model (derivation
mapping 4: the claim is on the model's field, not on the edge).

The `to` is a stub of the fragment's own, under an id of its own, with all
that identifies the base model (name, locator, version, organisation). The
fragment never guesses the id the base document gave it: a project numbers
the base models of all its models in one sequence, can draw a base model as
one of its own models, or a registry settles the id, and one model's fragment
sees none of that. (Built first by redrawing the model's bases from counter
1: the relation could land on another model's base of the same name, and a
copied stub fold into a real model. Rejected.)

The merge resolves the stubs (`assemble/spdx3/_fragments_base_stubs.py`)
after it has read every input and before it folds any element by its id. (Built
first after the folds, noting the fragment's relationships as objects: an
already merged SBOM can hold the fragment's edge id, joined, because the
lowest id is kept, so the next merge folded the two by id, `to` became a union
of the base model and the stub, and the noted object was gone. Rejected.)

- It looks at each `descendantOf` a fragment states from an element the
  fragment does not hold, and only at the targets of the *same model's*
  `descendantOf` edges in the inputs that hold the model, then of those
  another fragment added.
- Of several targets that match, the closest: spelt as the stub, then of its
  identity, then one that can be it; of two as close, one the model's own
  document states. The stubs of all fragments go in one order, those spelt as
  a target first, then those that state more, so the order of the fragments
  does not decide. A package joined once has the version of what joined it: a
  stub of another version is another.
- A target is the stub's base model by the identity every route compares by
  (`_ai_base_model_identity.py`): a stub by name, locator, version and
  organisation (`same_base`), a real model by the rule the base document drew
  that edge by (`names_base`).
- Exactly one, itself a stub: the fragment's takes its id, name and locator,
  so the merge folds the rest (a description, an organisation) by the rule of
  one element stated twice, its conflict lines included.
- Exactly one, a model the document describes: never written on. The stub goes
  and every reference names the model, as `loom project --enrich` draws it. A
  property the stub states and the model's package does not (a GGUF entry's
  version) is said, one `INFO:` (`field-not-recordable/fragment-merge`). One
  both state with another value: the stub and its edge stay, one `INFO:`
  (`relationship-conflict`, property `to`). (Built first by keeping both
  whenever the stub stated more: every GGUF entry with a version doubled the
  base model. Rejected.)
- Only references to a joined stub are rewritten. Every other link stays a
  link, so it follows an element that the merge gives a new id later.
- The two edges are then one statement and fold as above, the base document's
  kept.
- None (a base model only the card names, a document that relates the model to
  others) or several: the stub and its edge stay, a true statement, once.
  Several say one `INFO:` (`relationship-conflict`, property `to`). None says
  nothing: it cannot be told from a base model only the card names.
- Each fragment of one project's models has a document id of its own (the
  model's package id is in its seed), so two models' fragments share no id.
- Two fragments of one model (the card changed between two runs) share the
  document id, so the ids of the stubs and of the lineage relationships carry
  16 hex digits of the SHA-256 of what they state (`_ai_lineage_ids.py`):
  under a counter, `finetune` of one base and `adapter` of another had one id,
  and a fold said both of both.
- For a fragment written otherwise: two `descendantOf` under one id whose ends
  differ are never folded; the later one gets a new id (`differs_in`, one
  `INFO:`).
- A fragment names its model by the id its name gets in build order, so
  `settled_model_ids` (`_ai_batches.py`) settles the ids of every described
  model, those of both batches, before any base model is drawn: a stub of that
  name drawn earlier took the enrichment.
- Several described models of one name: `loom enrich --project-dir` reads the
  project's models as its SBOM does and takes the number that SBOM gives the
  file (`_model_in_project.py`), so each fragment names its own model. The
  rule is small on purpose: the file or directory listed at that path (of one
  file packaged at several places, the one listed by its path in the
  project (without a leading `src/`), else the first, said in an `INFO:`; two hard
  links are two files, told apart only by their own path); else, for a
  file, the only model with its bytes, said in an `INFO:`, as is a hard or
  symbolic link from elsewhere (the card beside it is another); else refused
  where one has its bytes or its name (`input-not-found/project-model`). "Its
  bytes" is also of these other files of weights (`_model_weight_files.py`): the
  OpenVINO `.bin`, the external data an ONNX model states
  (`onnx_external.py`), the other shards by their names
  (`-00001-of-00002`); one that differs or is missing on either side is no
  evidence, and a file of a model directory never shows the directory. A model
  that is none of them gets number 0 (`AIPackage-<name>-0`, `unlisted_model_id`):
  a project numbers from 1, so the id is of no element of its SBOM, a base model
  of that name above all, and the merge fails. A registry's id is used for such
  a file only by its path and SHA-256, never by its name. Tried and
  taken back: a directory as a copy by its files, a name preferred among equal
  bytes, the end of a path, the listed path of the model's main file for another of its files, any file of one inode; each gave a wrong model in silence in some case. Built first: every
  fragment named the first model, and the merge left its base models out with a `WARNING:`; no
  release wrote a fragment with base models then, so that is gone.

Known gaps:

- One base SBOM edge to `Llama` 2, one fragment naming `Llama` and another
  `Llama` 3: the first merge joins `Llama` to 2. Merged again with both
  fragments, `Llama` can be either, and gets a package of its own. Fragments
  that describe one stub in several ways (a version or an organisation in only
  some) can add packages on a second merge in the same way.
- A copy whose other weights differ is still taken as the project's model, with
  the `INFO:`, where nothing Pitloom reads names those files: HDF5 external
  storage, an ONNX Runtime `EPContext` cache, shards with no total in their
  names (`consolidated.00.pth`).
- A registry on one side only: with one that holds only the first of two
  models named `m`, the second is `AIPackage-m-1`, which without it is the
  first. A base SBOM made with it and a fragment without, or the reverse: what
  the fragment states is drawn on the other model, with no line. The merge has
  no record of the registry each side used.
- A described base model with an author, and a file that names the same author
  and an organisation, are kept apart, as are the versions `v2` and `2`; the
  `INFO:` says so. `loom project --enrich` keeps one.

The parts of a comment that say `derivation:` fold into one
(`model_derivations.fold_derivations`), each word once in the order
`derivation_edges` writes: a file's `converted` and a card's `finetune` read
`derivation: finetune, converted` by `loom model --enrich`, by a merge, and
by a merge of the two.

## Before/after SBOM diff against main (a90a028e), fold in every builder

Pinned `SOURCE_DATE_EPOCH` and `--creation-datetime`, same inputs and
interpreter, only `PYTHONPATH=src` differing; stdout/stderr also compared.

| Input | Result |
| --- | --- |
| `loom project` of this repository | byte-identical |
| `loom project` of a project holding a model folder (safetensors, config, tokenizer, card with a base model and a dataset) | byte-identical |
| `loom model` of a GGUF with a card (base model, `finetune`, datasets), with and without `--enrich` | byte-identical |
| `loom model` of a safetensors folder with member files and a card, with and without `--enrich` | byte-identical |
| `loom enrich` of the GGUF and of the safetensors file | byte-identical |
| `loom env` (the active environment, 1194 elements) | 2 elements fewer: `dependsOn` `Relationship-299` (= `-298`: Package-72 to Package-85) and `-383` (= `-382`: Package-114 to Package-25), each an equal duplicate of the edge before it (pipdeptree listing one requirement twice); nothing else changed; no reference to either |

No lost element or relationship that is not a true duplicate. At that time
`loom enrich` could not restate a base edge; the route is tested in
`tests/assemble/test_enrich_base_relation_merged.py` (see above).

Tests through the entry points: `loom merge` (library and CLI, both file
orders), the project library, CLI and Hatchling hook
(`test_fragments_relationships.py`); manual check `7b`
(`scripts/manual_cli_checks/_checks_core.py`) runs the restated-edge merge
through the real `loom` in both orders. Whole files are not byte-identical
across orders: the merged document id derives from the input order (the
edges and the note are compared). With three statements the `INFO:` names
the first kept edge and the one that clashed with every kept one
(`test_fragments_relationships_refs.py`).

## Awaiting the owner

Owner rulings on one page,
[open-rulings.md](model-claims-replay/open-rulings.md): R-12 ([lineage and
datasets](model-claims-replay/open-rulings/lineage-and-datasets.md)); R-82 to
R-84 ([output shape](model-claims-replay/open-rulings/output-shape.md)).

R-82 is ruled (above): (a) stands, with the `other` rule. The rest, built as
below: confirm or reverse.

- (a) The fold runs in every builder (`finish_built_document`: project,
  model, deployed, enrichment fragment), not only at a merge.
- (b) A conflicting `completeness` or time keeps both edges, with an `INFO:`.
- (c) A restatement under the base's own `spdxId` does not amend
  completeness or times: it is one element, and a conflict is a
  `fragment-conflict` `WARNING:`.
