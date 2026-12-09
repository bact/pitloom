---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: rulings for the model readers

See also: [model-readers.md](model-readers.md) (the plan of this
step, updated to these rulings; the questions they answer in
[questions.md](questions.md)),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#step-3-model-readers)
(what was measured, and the first three rulings of this step),
[../wiring-step-2/flip-rulings.md](../wiring-step-2/flip-rulings.md)
(the run record), [../reason.md](../reason.md),
[../basis.md](../basis.md#outcome-of-a-source),
[../wiring-step-4/questions.md](../wiring-step-4/questions.md) (the
rule on entries, question Q8),
[../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular)
(the naming ruling of 2026-12-09, for every area: a Pitloom name is
always singular).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling makes them singular at each output change.

The owner's answers to the questions the plan of this step raised,
given on 2026-12-08 and 2026-12-09. The plan itself (an inventory of
84 writing sites, where the first measurement counted 71; the claims;
the pull requests) is in [model-readers.md](model-readers.md); its
numbers below are from one sub-agent's reading of the code and one run
over 27 model fixtures, re-run on 2026-12-09 with the same scripts and
the same result, not read a second time by another. Nothing here is
built.

## A source read in part: the outcome `partial`

Found: ten fixed limits act on one field, not on the whole model (the
plan's count; the first measurement had 11; one of the ten is in two
of the groups that follow). Two
leave a fact unmeasured (the parameter count), which a `not-measured`
claim says. Four keep a value cut short (the name, ONNX authors, GGUF
datasets, the raw Keras configuration). Five keep nothing (entries past
1000, labels): no claim exists to carry a reason, and the checks allow
no reason on a `used` source. Run: with the GGUF header budget lowered,
26 entries became 25 and nothing in the SBOM said so.

Ruled (owner, 2026-12-08): a sixth outcome, `partial`: the source gave
claims and a limit dropped something. One record per source:

`Source: stories260K.gguf | Kind: artifact-content | Outcome: partial | Reason: over-reader-field-limit | Note: GGUF header, limit 1000000 units`

(Example corrected 2026-12-09, the ruling unchanged: it said `limit
1000 entries`, the per-field entry limit, while the run it describes
met the GGUF header walk's limit of 1000000 units; see
[limits.md](limits.md), F1 and F10.)

A kept value that was cut short also has `Change: cut`
([../change.md](../change.md)). `used` keeps its rule: no record and no
reason. Not chosen: a reason on a `used` outcome; `Change: cut` alone,
which leaves a dropped entry with no trace. Not checked: that the word
fits the other areas (a lock file with entries past a limit, a file
list of the Hub that was cut); looked at when those steps are planned.

Ruled (owner, 2026-12-09), added to the ruling above, which is not
rewritten: `partial` widens from "a limit dropped something" to "a
limit stopped the reading of something". A limit reached inside a
source always gives `Outcome: partial` on that source; a field that has
a claim also says it on the claim (`not-measured` with its reason, or
`Change: cut`). So the absence of a source record means the source was
read in full. The definition is in
[../basis.md](../basis.md#outcome-of-a-source); step 5 widens it once
more (a source whose entries were not all used, question Q7 of
[../wiring-step-5/questions.md](../wiring-step-5/questions.md)).

## A model file that is broken or of an unknown version

Ruled (owner, 2026-12-08): `Outcome: failed` with `source-malformed`
or `format-unsupported` ([../reason.md](../reason.md), last section).

## An entry is about a value the SBOM holds

Found: 26 entries on 22 of the 27 SBOMs are for `format_version` (16),
`framework` (7) and `framework_version` (3); no element holds their
values. The plan of step 4 found the same for `readme`, `keywords`,
`requires_python` and the URL labels that are not used (102 entries).

Ruled (owner; the final word of two given on the same day, given to
the session that wrote this page and recorded, as relayed, in
[../wiring-step-4/questions.md](../wiring-step-4/questions.md), question Q8:
such entries are dropped when the area's output changes; so is a
conflict record that names such a field. (Ruled first for the record
on `requires_python`, in the words "drop it. don't take it as special
case"; confirmed by the owner on 2026-12-09 as the rule for any such
field.)
The rule holds for every area. A field of this kind may get its value
and its entry later if an SBOM standard gets a property for it. (By
the repository's own rule, not this ruling, a gap of a format is
listed in `working-docs/design/sbom-format-gaps.md`.) The owner's
note: before
the build, look for a consumer of these entries (skills, `--enrich`,
tests, the user pages). Not done yet.

It follows, with no ruling of its own: the technique proposed for the
HDF5 format generation (`version-generation`) is not needed, and the
one location that named a part of a value (`(major version)`) goes with
its entry; what [../source.md](../source.md) (rule 6) and the measured
page say of that qualifier has no case left.

## Locations

The first ruling (the measured page): a location is an address in the
notation of its format.

Ruled (owner, 2026-12-08): a value inside a JSON document that another
part holds is addressed by the part, `#`, and a JSON Pointer (RFC
6901):

| Today | Ruled |
| --- | --- |
| `metadata.json keras_version` | `metadata.json#/keras_version` |
| `config.config.name` (the member `config.json`) | `config.json#/config/name` |
| `model_config.config.name` (an HDF5 attribute holding JSON) | `/@model_config#/config/name` |
| `__metadata__.modelspec.author` (one key with a dot) | `#/__metadata__/modelspec.author` |

Not chosen: a dotted path with a key quoted as TOML does, which cannot
be split into file and key; a space as the joiner, as today. Taken
from the first ruling, not ruled on its own: a TOML source keeps
TOML's dotted keys with TOML's quoting
(`project.urls."Bug Tracker"`). Read, not run: 7 of the 18 such sites
are reached by no fixture.

Ruled (owner, 2026-12-08): a location addresses; it does not select.
Where the reader took one entry of a list, the location is the index
it used (`/@model_config#/config/layers/0/config/batch_shape`, not
`layers[InputLayer]`). Where it took several, the location is the
list and the selection is in `Note`
(`models/model.json#/signature/input_specs`, `Note: kind user_input`).
Not chosen: a filter form in the location
(`layers[?(@.class_name=='InputLayer')]`), a second notation that a
reader has to run. Open, to propose with the plan: the notation for an
address inside an ONNX file, which is protobuf and not JSON (ruled
2026-12-09: "The open points, ruled 2026-12-09", below).

## The type of an ONNX model

Found (read): the ONNX reader writes `neural network` as the type
unless a node uses an operator of `ai.onnx.ml`, and no entry says so.
Measured (2026-12-09, one run over the five ONNX fixtures, graph only):
none uses `ai.onnx.ml`; `Conv` is present in four, among them a
Whisper encoder (a transformer); the GPT-2 decoder has no operator that
tells its kind. So the operators present do not name an architecture.
Read in `skills/sbom-enrich/references/minimum-elements-g7.md`: the
type alone makes the G7 elements MDL-009 and MDL-011 `present`. From
general knowledge, not checked on a file: a tree model compiled to
tensor operators, and a graph of pre-processing only, would also get
`neural network`.

Ruled (owner, 2026-12-09): the type is written only when it is
observed. An `ai.onnx.ml` operator gives its type (`derived`);
otherwise the property is absent. No architecture is guessed from
operators in the core; that reading belongs to the enrich skill. The
constant goes. Not chosen: the constant with an entry that marks it
inferred; the constant as a weak fallback. What it costs: for an ONNX
file with no card, MDL-009 and MDL-011 become `missing` unless
hyperparameters or training information are present. Noted, not asked:
NumPy's constant `numpy array`, which is no model type; and MDL-011
reading a type as a training technique.

## Taken, not ruled

- The licence entries of model files (GGUF, ONNX, Safetensors, PT2:
  five sites) are converted with the readers in this step, with no
  output change; their written form changes in step 7, with every
  licence (R-1 of the flip page lets them stay in the old form until
  then).
- One technique name is proposed for this step: `format-signature`
  (`derived`: a format told from the signature bytes of a file).

## The open points, ruled 2026-12-09

The owner's answers to OP1 to OP8 of [questions.md](questions.md), given
on 2026-12-09 to the session that reviews the plans. Where a ruling
changes the plan, the page that holds the plan says so.

**OP1. The address inside an ONNX file.** Ruled (owner, 2026-12-09): the
field names of `onnx.proto` joined by `/`; a repeated field by its
index (`/metadata_props/2/value`, `/producer_name`); a key goes in
`Note` if wanted. The other options put to the owner, not chosen: a map
entry by its key; protobuf field numbers. The reason given with the
question (this session's): a map entry by its key is a selection, and
`metadata_props` is a repeated list that can hold duplicate keys.
Recorded in [locations.md](locations.md), "ONNX".

**OP2. A reason for the five `zipfile` cases (E5 to E9).** Ruled
(owner, 2026-12-09): a new reason `tool-incompatible`, class not able: a
library Pitloom needs is present and does not behave as Pitloom
requires; `Note` names the library. `tool-missing` keeps its meaning
(absent). The other options put to the owner, not chosen: widening
`tool-missing`; an internal error that stops the run. In [../reason.md](../reason.md), "a library that is
present and does not behave".

**OP3. The technique of an ONNX type read from an `ai.onnx.ml`
operator.** Ruled (owner, 2026-12-09): `derived`, technique
`code-lookup` (existing), location the node,
`/graph/node/<i>/op_type` (the first matching node). The table from
operator to type word is the builder's, shown in the docs and the pull
request. The other options put to the owner, not chosen: a new
technique `operator-lookup`; no technique.

**OP4. NumPy's constant `numpy array`.** Ruled (owner, 2026-12-09): it
goes. One rule for every format: the type of model is written only when
observed. The owner's note: a setting for a default value may be adopted
later (not built now). Cost, stated when the question was put (read in
the skill's reference page, not run): the same G7 elements become
`missing` for a bare NumPy file as for a bare ONNX file.

**OP5. The model's stand-in name.** Ruled (owner, 2026-12-09): a model
with no name of its own and no file-name stem gets the name `unknown`
and the mark `"stand_in": {"name": "stand-in-name"}` (the key is
singular by the naming ruling of
[../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular)),
the same word and mark as a wheel or an sdist with no name. The format
word as a name (`gguf`) goes at this step's output change. The other
options put to the owner, not chosen: the format word kept with the
mark; a `format-implied` claim. Owed
before the build: check whether the name feeds an element id or a
registry key.

**OP6. A `partial` record beside a claim.** Ruled (owner, 2026-12-09): a
limit reached inside a source always gives `Outcome: partial` on that
source; a field that has a claim also says it on the claim
(`not-measured` with its reason, or `Change: cut`). So the absence of a
source record means the source was read in full. `partial` widens from
"a limit dropped something" to "a limit stopped the reading of
something" (step 5 widens it once more); the sentence is added above
and to [../basis.md](../basis.md#outcome-of-a-source).

**OP7. The address of the GGUF datasets.** Settled by an existing
ruling, applied: one value from several keys of one file is one claim
whose location is the list of keys read ([../source.md](../source.md),
rule 4; [../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#ruled-for-steps-4-and-6-a-field-from-several-keys-or-sources),
"Ruled for steps 4 and 6").

**OP8. The variant codes of the reader limits.** Settled by an existing
ruling, applied: it follows from O-9 and O-12 of
[../wiring-step-2/flip.md](../wiring-step-2/flip.md) as written.

## PR 3.5 (726), ruled 2026-12-09

**OP10. A graph of mixed operators.** Ruled (owner, 2026-12-09, "ONNX
B"): a type from an `ai.onnx.ml` operator is written only when the
graph's model nodes are all of one ML kind; a mixed graph gets no type.
Not chosen: A (the first model operator types the model), C (a claim
about the node, `inferred`), D (no type from operators). The rule as
built and its edges, each to confirm:
[questions.md](questions.md#ruled-for-pr-35-726).

**The operator table.** Ruled (owner, 2026-12-09, "Table ok"): the 7
rows as built.

**The form of a coined type word.** Ruled (owner, 2026-12-09, "A"):
kebab-case is for provenance vocabulary. A fact value keeps the form of
its source; a word Pitloom coins for a fact is plain lower-case English,
listed in one table. The type words keep their spaces.
