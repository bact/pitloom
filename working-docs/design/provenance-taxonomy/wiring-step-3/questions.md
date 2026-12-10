---
Created: 2026-12-08
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: questions for the owner, and their rulings

See also: [model-readers.md](model-readers.md) (the step page),
[rulings.md](rulings.md) (the owner's answers, the source of every
"Ruled" below), [limits.md](limits.md), [locations.md](locations.md),
[claims.md](claims.md), [fields-without-entry.md](fields-without-entry.md),
[pull-requests.md](pull-requests.md).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular))
makes them singular at each output change.

A bare `Qn` in these pages is a PT2 site of
[inventory.md](inventory.md) (Q1 to Q13), unless it is written
"question Qn" (the questions of this page, Q1 to Q8).

The eight questions were drafted on 2026-12-08, before the owner
answered them. Each keeps its facts, now short, and gets its ruling
under it. The options that were not chosen are named in
[rulings.md](rulings.md) and not repeated. What no ruling answers is
in "Still open". Before a point was listed as open, these were searched
for a ruling: `source.md`, `method.md`, `basis.md`, `conflict.md`,
`value-strength.md`, `reason.md`, `change.md`, `asserter.md`,
`asserter-licence.md`, `asserter-licence-points.md`,
`handover-0-25-2.md`, `reconcile-0-25-2.md`, the folders
`wiring-step-2/`, `wiring-step-3/`, `wiring-step-4/`, and the two
measured pages.

## Map of the questions to the rulings

| Draft question | Answered by ([rulings.md](rulings.md) section) | Kind |
| --- | --- | --- |
| question Q1: a read that stops for a fault | "A model file that is broken or of an unknown version" | ruled 2026-12-08 |
| question Q2: where a field limit's reason goes | "A source read in part: the outcome `partial`" | ruled 2026-12-08 |
| question Q3: entries for fields the SBOM does not show | "An entry is about a value the SBOM holds" | ruled 2026-12-08, confirmed 2026-12-09 |
| question Q4: a JSON document inside another part | "Locations", first ruling | ruled 2026-12-08 |
| question Q5: a location that selects | "Locations", second ruling | ruled 2026-12-08; the ONNX notation ruled 2026-12-09 (OP1) |
| question Q6: licence entries: step 3 or 7 | "Taken, not ruled", first item | taken, not ruled |
| question Q7: ONNX's type of model | "The type of an ONNX model" | ruled 2026-12-09 |
| question Q8: two technique names | "Taken, not ruled", second item; and the consequence of question Q3 | `format-signature` taken, not ruled; `version-generation` not needed (follows from question Q3, no ruling of its own) |

## Question Q1. A model read that stops for a fault, not a limit

Facts (read in the code, [limits.md](limits.md), E1 to E11): 11 of the
19 "whole model" raise sites of the first measurement are no limit: a
count the file cannot hold (3), an unknown GGUF version (1), a ZIP that
`zipfile` cannot be asked about (5), a malformed central directory (2).
Each gives `WARNING: ... [model-unreadable]` and the stub, which looks
like the stub of a file over a limit.

Ruled (owner, 2026-12-08): `Outcome: failed` with one of two new
reasons, for every area: `source-malformed` (class fault: the content
was read and is not what its format requires) or `format-unsupported`
(class not able: Pitloom cannot read this version or feature of the
format) ([rulings.md](rulings.md); [../reason.md](../reason.md), last
section).

`Source: big.gguf | Kind: artifact-content | Outcome: failed | Reason: source-malformed`

Sorting each case is left to the build ([../reason.md](../reason.md),
"Not checked"): a builder's choice, not an owner question. Proposed
sort, from the code as read: E1 to E3 and E10, E11 `source-malformed`;
E4 `format-unsupported`. E5 to E9 fit neither ruled reason: the new
reason `tool-incompatible` (OP2, ruled 2026-12-09, below).

## Question Q2. Where a field limit's reason goes

Facts: the checks allow a `Reason` only on a `not-measured` claim
(`core/claim/_check.py:267`, in `_bounds`) and none on a `used`
outcome (`:346`, in `outcome_problems`). Of F1 to F10
([limits.md](limits.md)) two leave the parameter count unmeasured,
four keep a value cut short, five keep nothing. Run with the GGUF
header budget lowered: 26 entries became 25 and nothing said why.

Ruled (owner, 2026-12-08): a sixth outcome of a source, `partial`: the
source gave claims and a limit dropped something. One record per
source, with the reason of the limit; a kept value that was cut short
also has `Change: cut`; `used` keeps its rule, no record and no reason
([rulings.md](rulings.md); [../basis.md](../basis.md#outcome-of-a-source)).

`Source: stories260K.gguf | Kind: artifact-content | Outcome: partial | Reason: over-reader-field-limit | Note: GGUF header, limit 1000000 units`

(The example as corrected on the rulings page, 2026-12-09: it first
named the per-field entry limit, not the header walk's limit the run
met.) Each F row of [limits.md](limits.md) now says which record it gets.

## Question Q3. Entries for fields the SBOM does not show

Facts (run on the 27 fixtures, re-run 2026-12-09 on `main` 5b267982:
same): 26 entries on 22 SBOMs are for `format_version` (16),
`framework` (7) and `framework_version` (3); no element holds their
values.

Ruled (owner, 2026-12-08; confirmed 2026-12-09 as the rule for any
such field): an entry, and a conflict record, only for a value the SBOM
holds. The 26 entries are dropped at the output change of this area
(PR 3.3, [pull-requests.md](pull-requests.md)). Such a field may get
its value and its entry later, if an SBOM standard gets a property for
it ([rulings.md](rulings.md);
[../wiring-step-4/questions.md](../wiring-step-4/questions.md), question Q8).

It follows, with no ruling of its own: the technique
`version-generation` (question Q8) is not needed, and the qualifier
`(major version)` goes with H2's entry. The owner's note, still to do
before the build: look for a consumer of these entries (skills,
`--enrich`, tests, the user pages); [pull-requests.md](pull-requests.md),
PR 3.3.

## Question Q4. A JSON document inside another part

Facts (read; 18 sites write such a location, 11 reached by a
fixture): Keras v3, HDF5, PT2 and Safetensors joined a part and a key
by a space or a dot.

Ruled (owner, 2026-12-08): the part, `#`, and a JSON Pointer (RFC
6901): `metadata.json#/keras_version`, `config.json#/config/name`,
`/@model_config#/config/name`, `#/__metadata__/modelspec.author`.
Taken from the first ruling, not ruled on its own: a TOML source keeps
TOML's dotted keys with TOML's quoting ([rulings.md](rulings.md),
"Locations"). Every such site is rewritten in
[locations.md](locations.md).

## Question Q5. A location that selects instead of addressing

Facts (read): `layers[InputLayer]` (site K1), `signature.input_specs
user_input` (sites Q11, Q12), `general.dataset.<id>.*` (site G9),
`metadata_props.model_author` and `opset.ai.onnx` (sites O1, O3, O4).

Ruled (owner, 2026-12-08): a location addresses; it does not select.
One entry taken from a list: the index the reader used
(`/@model_config#/config/layers/0/config/batch_shape`). Several taken:
the list as the location and the selection in `Note`
(`models/model.json#/signature/input_specs`, `Note: kind user_input`)
([rulings.md](rulings.md), "Locations").

Left open by the ruling: the notation of an address inside an ONNX
file (protobuf, not JSON), "to propose with the plan". Proposed, then ruled (OP1), in
[locations.md](locations.md), "ONNX"; OP1 below (ruled 2026-12-09).

## Question Q6. The licence entries of model files: step 3 or step 7

Facts: five licence sites, site L1, site L2, site O3, site S3 and site
Q5 ([inventory.md](inventory.md)); one fixture reaches one (PT2, site
Q5).

Taken, not ruled ([rulings.md](rulings.md), "Taken, not ruled"): the
draft's option (c). The five sites are converted with the readers in
this step, with no output change; their written form changes in step
7 with every licence (R-1 of [../wiring-step-2/flip.md](../wiring-step-2/flip.md)
lets them stay in `legacy` until then). The owner did not object; it
is recorded as taken, not as a ruling.

## Question Q7. ONNX's type of model

Facts (run): 5 of 5 ONNX elements have `ai_typeOfModel` `neural
network` and no entry; `_onnx_type_of_model` (`onnx.py:246`) returns
that constant unless a node uses an `ai.onnx.ml` operator, and then
nothing. Measured 2026-12-09 (rulings page): no fixture uses
`ai.onnx.ml`; the operators present do not name an architecture.

Ruled (owner, 2026-12-09): the type is written only when it is
observed. An `ai.onnx.ml` operator gives its type (`derived`);
otherwise the property is absent. No architecture is guessed from
operators in the core; that reading belongs to the enrich skill. The
constant goes ([rulings.md](rulings.md), "The type of an ONNX model").
Its cost (stated when the question was put; read in the skill's
reference page, not run): for an ONNX file with no card, the G7 elements MDL-009 and
MDL-011 become `missing` unless hyperparameters or training
information are present. PR 3.5 ([pull-requests.md](pull-requests.md))
builds it; the technique of the observed type is OP3 below (ruled 2026-12-09).

## Question Q8. Two technique names

R-3b ([../wiring-step-2/flip.md](../wiring-step-2/flip.md)) asks each
way of reading to get a technique, named when its area is wired.

- `format-signature` (`derived`: a format told from the signature
  bytes of a file; Y3, `raw pickle`): taken, not ruled; proposed for
  this step ([rulings.md](rulings.md), "Taken, not ruled").
- `version-generation` (site H2): not needed. Site H2's entry is for
  `format_version`, dropped by the ruling of question Q3; this follows
  from that ruling and has no ruling of its own.

## The open points (all ruled 2026-12-09)

Open points were numbered OP1 to OP8, apart from the question ids Q1 to
Q8 and the site ids of [inventory.md](inventory.md). Each needed the
owner's word before the PR named; each choice below was marked
"proposed" where it was this plan's. The owner's answers, given on
2026-12-09, are under each point and in
[rulings.md](rulings.md), "The open points, ruled 2026-12-09".

- **OP1. The address inside an ONNX file** (question Q5). Proposed in
  [locations.md](locations.md): the field names of `onnx.proto`, `/`
  between them, a repeated field by its index
  (`/metadata_props/2/value`, `/graph/name`). Needed for PR 3.3.
  Ruled (owner, 2026-12-09): the field names of `onnx.proto` joined by
  `/`, a repeated field by its index (`/metadata_props/2/value`,
  `/producer_name`); a key goes in `Note` if wanted. The other options
  put to the owner, not chosen: a map entry by its key; protobuf field
  numbers. The reason given with the question (this session's): a map
  entry by its key is a selection, and `metadata_props` is a repeated
  list with possible duplicate keys.
- **OP2. A reason for the five `zipfile` cases** (E5 to E9). Sorting
  each case is the builder's ([../reason.md](../reason.md) leaves it to
  the build), but neither ruled reason fits: the archive may be sound,
  so not `source-malformed`; the format is not the cause, so not
  `format-unsupported`; and `tool-missing` is for a library that is
  absent ([../reason.md](../reason.md), the ruling of 2026-12-08),
  while here `zipfile` is present and its internals changed. Proposed:
  a new reason `tool-incompatible`, class not able (a library Pitloom
  needs is present and does not work as Pitloom requires). A new word
  of the reason list needs the owner's ruling. Needed for PR 3.4.
  Ruled (owner, 2026-12-09): a new reason `tool-incompatible`, class
  not able: a library Pitloom needs is present and does not behave as
  Pitloom requires; `Note` names the library. `tool-missing` keeps its
  meaning (absent). The other options put to the owner, not chosen:
  widening `tool-missing`; an internal error that stops the run. Added to [../reason.md](../reason.md).
- **OP3. The technique of an ONNX type read from an `ai.onnx.ml`
  operator** (question Q7). The ruling gives the class (`derived`), not
  the technique. Proposed: `code-lookup` (an operator name looked up in
  a table of types), registered today. Also open with it: the table
  itself (which operator gives which word) and the location (proposed:
  the node, `/graph/node/<i>/op_type`). Needed for PR 3.5.
  Ruled (owner, 2026-12-09): `derived`, technique `code-lookup`
  (existing), location the node, `/graph/node/<i>/op_type` (the first
  matching node). The table from operator to type word is the
  builder's, shown in the docs and the pull request. The other options
  put to the owner, not chosen: a new technique `operator-lookup`; no
  technique.
- **OP4. NumPy's constant `numpy array`** (site N5): noted by the
  owner, not asked ([rulings.md](rulings.md), "The type of an ONNX
  model"). It is no model type and is written for every NumPy file.
  Whether the ONNX rule ("only when observed") covers it, which would
  drop it, needs the owner's word. Until then [claims.md](claims.md)
  keeps it as `synthesized`, `format-implied` (proposed).
  Ruled (owner, 2026-12-09): the constant goes. One rule for every
  format: the type of model is written only when observed. The owner's
  note: a setting for a default value may be adopted later (not built
  now). Cost, stated when the question was put (read in the skill's
  reference page, not run): the same G7 elements become `missing` for a
  bare NumPy file as for a bare ONNX file.
- **OP5. The model's stand-in name** (`resolve_name`: the format word
  when there is no name and no file-name stem). The closed list of
  stand-in techniques ([../method.md](../method.md), "Stand-ins")
  names the name `unknown` of a wheel and an sdist, not a model; the
  mark's form is ruled (a map `stand_ins`,
  [../wiring-step-4/questions.md](../wiring-step-4/questions.md),
  question Q3). Question Q5 of that page (`NOASSERTION` is no
  stand-in) is about a word of the SBOM format and does not decide a
  model's name. Open: a stand-in (then `"stand_ins": {"name":
  "stand-in-name"}`, widening that technique to models) or a
  `format-implied` claim. No fixture reaches it
  ([fields-without-entry.md](fields-without-entry.md)).
  Ruled (owner, 2026-12-09): a model with no name of its own and no
  file-name stem gets the name `unknown` and the mark
  `"stand_in": {"name": "stand-in-name"}` (singular by the naming
  ruling, [../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular)),
  the same word and mark as a wheel or sdist with no name; the format
  word as a name (`gguf`) goes at this step's output change. The
  other options put to the owner, not chosen: the format word kept with
  the mark; a `format-implied` claim. Owed before the build: check whether the name feeds an element
  id or a registry key.
- **OP6. A `partial` record beside the parameter count's claim** (F7).
  The claim itself is ruled: `not-measured` with
  `over-reader-field-limit` ([../basis.md](../basis.md), "Outcome of a
  source": "`not-measured` stays for a content fact"; the finding of
  [rulings.md](rulings.md): "a `not-measured` claim says" it). Open only
  whether a `partial` record is also written for F7, where nothing else
  was dropped. Proposed: no; F10, which also drops header pairs, gets
  both. The alternative basis, not proposed: `lower-bound`
  ([../basis.md](../basis.md), the limit in `Budget`, never the partial
  value). Needed for PR 3.4.
  Ruled (owner, 2026-12-09): a limit reached inside a source always
  gives `Outcome: partial` on that source; a field that has a claim
  also says it on the claim (`not-measured` with its reason, or
  `Change: cut`). So F7 gets both, and the absence of a source record
  means the source was read in full. `partial` widens from "a limit
  dropped something" to "a limit stopped the reading of something"
  (step 5 widens it once more); the dated sentence is in
  [../basis.md](../basis.md#outcome-of-a-source) and
  [rulings.md](rulings.md). The plan's earlier proposal (no `partial`
  for F7) is replaced by this ruling.
- **OP7. The address of the GGUF datasets** (site G9): several
  datasets, but GGUF has no list to address for its numbered keys.
  Proposed in [locations.md](locations.md); to confirm with OP1.
  Needed for PR 3.3.
  Settled by an existing ruling, applied: one value from several keys
  of one file is one claim whose location is the list of keys read
  ([../source.md](../source.md), rule 4;
  [../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#ruled-for-steps-4-and-6-a-field-from-several-keys-or-sources),
  "Ruled for steps 4 and 6"). Not an owner question.
- **OP8. The variant codes of the reader limits.** By O-9 and O-12 of
  [../wiring-step-2/flip.md](../wiring-step-2/flip.md), with the two
  settings in the run record the 25 limits print
  `[over-cap/reader-model-limit]` or `[over-cap/reader-field-limit]`
  ([limits.md](limits.md), "Messages"). It follows from the rulings as
  written; to confirm, as it changes 25 message lines, the catalogue
  and the skills' message pages. Needed for PR 3.4.
  Settled by an existing ruling, applied: it follows from O-9 and O-12
  as written. Not an owner question.

The wording of a limit's `Note` is no open point: the builder takes it
from the `Cap` (proposed in [limits.md](limits.md)), and the example on
the rulings page was corrected to the limit its run met.

Writer's choices, not the owner's ([claims.md](claims.md)): site X1's
label `Pitloom generator` before PR 3.3; the `hub_dataset_id` row
for the GGUF route; whether the claim helper is shared with the Hub
route of step 6.

## Q-d. The dataset page Pitloom builds from a Hub id

Ruled (owner, 2026-12-09, the word "A"), to the corrected question; it
supersedes the form below: the entry has no `Written`: `Source: <file> |
Kind: artifact-content | Location: <the key the id is taken from, e.g.
general.dataset.0.repo_url, which holds the model-path URL> | Asserter: sbom-tool | Method: synthesized
| Technique: identifier-composition | Basis: inferred`. The reason put to
the owner: [../change.md](../change.md) defines `Written` as the value as
written whenever a step other than `form` changed it; a synthesized
value has no change step, so R13 stays and `Written` keeps one meaning;
the location names the key, so the URL the id is taken from is
findable. Not chosen:
relaxing R13; a `Note` carrying the id. Built in PR 3.3 (717); a stored
value that is already the page's URL is a plain read.

Superseded (kept visible): ruled (owner, 2026-12-09, the words "Step 3
Q-d: C"), to the option as
put: a dataset download URL Pitloom builds from a Hub id the model file
stores (GGUF `general.dataset.0.repo_url` = `squad` ->
`https://huggingface.co/datasets/squad`; that example is not a case
the code builds: llama.cpp's `repo_url` holds a model-path URL, from
which the id is taken) is no `respelled` change step.
Its entry: `Source: <file> | Kind: artifact-content | Location: <the
real key> | Asserter: sbom-tool | Method: synthesized | Technique:
identifier-composition | Basis: inferred | Written: <the id as
stored>`, no `Tool`; `respelled` stays for the same value in another
spelling. `identifier-composition` ("a value built from an identifier
by a fixed pattern") was ruled earlier the same day (step 6, Q-a).
A stored value that is already the page's URL is a plain read.

That form was not built: the check R13 (`written-form-only`,
`core/claim/_check.py`, `_change`) refuses a `Written` with no change
step other than `form` (a test pins the refusal), which led to the
corrected question above.

For step 6: the Hub and local model card route (`hub_card_dataset`,
`locate_ids`) builds the same dataset page and writes no `download_url`
provenance (here, not in `wiring-step-6/pr-701-follow-ups.md`, which PR
715 changes).

## Pitloom's own key names inside a value

Ruled (owner, 2026-12-09, the words "for inputs/outputs inside the AI property value; labels, archive_contents --> A rename"), option A as put:
the singular rule covers Pitloom's own key names outside provenance
entries too: (a) the JSON of `ai_informationAboutApplication`, keys
`inputs` -> `input`, `outputs` -> `output`; (b) `labels` -> `label`,
`archive_contents` -> `archive_content`, in the artifact-metadata record
and the provenance sub-keys together. `num_labels` and the PT2 `tags`
stay, as the file's own key names. Told to the owner: the first change
of the redesign to SBOM content outside Pitloom's Annotations; a
consumer parsing that property breaks; no backward compatibility is
owed. Built in PR 3.3 (717): one constant each
(`core/model_keys.py`) serves the record and the provenance key.

## Ruled for PR 3.5 (726)

- **OP10. A graph of mixed operators typed from one node.** Put on
  2026-12-09 with options A (the first model operator types the
  model), B, C (a claim about the node, `inferred`) and D (no type
  from operators). Example put: `Relu`, `Identity`, `Relu`,
  `LinearRegressor` gave `linear model`, `measured`, from node 3 alone.
  Ruled (owner, 2026-12-09, "ONNX B"): a type from an `ai.onnx.ml`
  operator is written only when the graph's model nodes are all of one
  ML kind; a mixed graph gets no type. The example now gives no type; a
  graph of `LinearClassifier` alone gives `linear model`, `measured`.
  As built (`extract/ai_model/onnx_type.py`, `onnx_type_of_model`):
  each node of `graph.node` is a model node (an operator of the table),
  a preparation node (one of the other 12 `ai.onnx.ml` operators, or a
  structure-only operator of the default domain, `""` or `ai.onnx`:
  `Identity`, `Cast`, `Reshape`, `Flatten`, `Squeeze`, `Unsqueeze`,
  `Concat`, `ArgMax`) or other. The type is written if and only if
  there is a model node, all model nodes give one word, and no node is
  other. The edges below were not put to the owner; each is as built,
  owner to confirm:
  - the claim's location is the first model node, one location, as
    OP3 ruled; a list of every model node, which rule 4 of
    [../source.md](../source.md) would allow, was not built;
  - the structure-only list (each moves, reshapes or selects values
    and holds no learned computation): `Cast` + `Concat` +
    `TreeEnsembleClassifier` + `ArgMax` gives `tree ensemble`;
    `Relu` or `MatMul` beside a model node gives none;
  - two operators of one word: `LinearClassifier` + `LinearRegressor`
    gives `linear model`; two words (`TreeEnsembleClassifier` +
    `LinearClassifier`) give none;
  - only preparation nodes (`Scaler`; `Identity` + `Reshape`), or no
    node at all: none;
  - a node with a graph attribute (`If`, `Loop`, or an `Identity`
    given one) is other: subgraphs are not walked;
  - a node of a custom domain (a call of a local function, `Identity`
    in `com.example`) is other; `model.functions` is not read;
  - an `ai.onnx.ml` operator no release defines, a blank `op_type`, or
    a name in another letter case (`linearclassifier`, `identity`,
    domain `AI.ONNX`) is other: compared whole and as written;
  - a node of `ai.onnx.ml` counts though the file's `opset_import` does
    not import that domain (a `LinearClassifier` node in a model whose
    only opset is the default one gives `linear model`): the node's own
    domain is read, the import list is not;
  - an unused local function is ignored: a `model.functions` entry
    holding `MatMul` and `Relu` that no node calls leaves a lone
    `LinearClassifier` typed `linear model`; a node calling it (its
    custom domain) is other and stops the type;
  - model operators of one kind chained together are typed: a
    `LinearClassifier` with `post_transform` `LOGISTIC` feeding a
    `LinearRegressor`, or with a `Binarizer` between them, is in effect a
    small multi-layer network, yet gives `linear model`. Options, no
    pick: A. as built; B. a type only when exactly one model node
    exists; C. a type only when no model node feeds another.
- **The operator table.** Ruled (owner, 2026-12-09, "Table ok"): the 7
  rows as built: `LinearClassifier`, `LinearRegressor` -> `linear
  model`; `SVMClassifier`, `SVMRegressor` -> `support vector
  machine`; `TreeEnsemble`, `TreeEnsembleClassifier`,
  `TreeEnsembleRegressor` -> `tree ensemble`.
- **The form of a coined fact word.** Ruled (owner, 2026-12-09, "A"):
  the words keep their spaces (`linear model`, `tree ensemble`,
  `support vector machine`, CRFsuite's `conditional random field`).
  The rule is on the taxonomy page
  ([../README.md](../README.md), "One casing"). The one table of every
  coined fact word is the section "Words Pitloom writes" of the user
  page "AI model formats, fields read" (`docs/ai-model-formats-fields.md`):
  the four type words, fastText's domains `natural language processing`
  and `text classification`, its quantisation `product quantization`,
  and PyTorch's property `format_detail` `raw pickle` (a label Pitloom
  coins for the file's layout). `extract/ai_model/coined_words.py`
  holds them, one name per word and a tuple per field; every reader
  takes them from there. `tests/extract/ai_model/test_coined_words.py`
  holds the page's table to that module, each word to lower-case words
  and single spaces, and the readers' source to no literal in a coined
  field (`type_of_model`, `domain`, `quantization`,
  `properties["format_detail"]`).

## Still open

- **OP9. Where in the project a model file sits** (raised 2026-12-09,
  found by manual check 3). A model found inside an archive is named by
  its path inside it, with the archive as `Container` (PR 717): `Source:
  demo/tiny.safetensors | Kind: artifact-content | ... | Container:
  demo-0.1-py2.py3-none-any.whl`. The same model found in the project
  directory (`embed-wheel --project-dir`) is named by its
  file name alone, with no `Container`: `Source: tiny.safetensors |
  Kind: artifact-content | ...`. So its provenance does not say where in
  the project the file sits; this was so before PR 717 too. Options, no
  pick: A. keep the bare file name; B. the project-relative
  `distribution_path` (`demo/tiny.safetensors`, the name inside the
  built package); C. the `physical_path` relative to the project
  (`src/demo/tiny.safetensors` for a `src/` layout). Check 3 and
  `tests/assemble/test_model_route_provenance.py` pin A today; a ruling
  for B or C changes both.

- **OP11. fastText's type of model** (raised 2026-12-09, PR 3.5). The
  file stores `args.model` as an integer; `type_of_model` is the
  fastText binding's enum name for it (`supervised`, `cbow`,
  `skipgram`), read through the binding: neither text the file holds
  nor a word Pitloom coins. Edge for the owner, no pick: is the
  binding's name for a stored integer "what the file stores"
  ([../../../implementation/model-format-mapping-parity.md](../../../implementation/model-format-mapping-parity.md))?

## Not checked

- The 26 dropped entries: whether any consumer reads them (the owner's
  note in [rulings.md](rulings.md)); only `src/pitloom` was grepped,
  in the draft, for readers of the three fields' values, not of their
  entries, and `skills/`, `tests/` and `docs/` were not.
- `partial` in other areas (a lock file past a limit, a cut Hub file
  list): the rulings page leaves it to those steps.
- E1 to E11 and OP2: sorted from the code as read, once, by one
  sub-agent; not run (no fixture is malformed in these ways, and the
  hostile fixtures were not opened).
- OP1: the ONNX notation was not tried on a file with
  `metadata_props` or `doc_string`; no fixture has one. OP3 is tried on
  `tests/fixtures/aimodels/onnx/linear-classifier-ml.onnx` (PR 3.5:
  `Scaler`, then `LinearClassifier`).
- The G7 cost of question Q7 was read in
  `skills/sbom-enrich/references/minimum-elements-g7.md`, not run
  through the enrich skill.
- That no limit in the readers is a time limit (O-17 of
  [../wiring-step-2/flip-rulings.md](../wiring-step-2/flip-rulings.md)):
  read from the list in [limits.md](limits.md), which was built from
  `raise` and `Cap(` sites, not from a search for clocks.
- PR 2.3b and PR 2.4 are not on `main`: every statement here about
  what they add is from [../wiring-step-2/flip.md](../wiring-step-2/flip.md),
  not from their code.
