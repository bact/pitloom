---
Created: 2026-12-08
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the pull requests and their proof

See also: [model-readers.md](model-readers.md) (the step page),
[inventory.md](inventory.md), [claims.md](claims.md),
[limits.md](limits.md), [questions.md](questions.md) (what each PR
waits for), [rulings.md](rulings.md),
[../wiring-step-2/typed-claims.md](../wiring-step-2/typed-claims.md)
and [../wiring-step-2/flip.md](../wiring-step-2/flip.md) (the pattern),
[../wiring-step-4/pull-requests.md](../wiring-step-4/pull-requests.md)
(the same need in step 4),
[content-facts-sweep.md](../../../implementation/content-facts-sweep.md)
(the sweep tool of step 2).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular))
makes them singular at each output change.

A plan; PR 3.3 built, not merged ([output-change.md](output-change.md)); PR 3.0 (in part) and PR 3.1 built and merged (699; section
"Built", below), PR 3.0a (in part) and PR 3.2 built and merged (706;
the two "Built" sections). The order follows step 2: every writer first builds
a typed `Claim` and prints today's exact string, proved by byte
identity; then the output changes once, proved by the content sweep.
No release from `main` in between, as for every step.

## The state of step 2 (2026-12-09)

PR 2.3b (the `fields/2` writer, the run record, snake_case JSON keys;
694) and PR 2.4 (the source outcomes `refused` on the model stub, the
`Outcome` writer; 705) are merged since. Checked once, when neither was
on `main`, on `main` 5b267982, on 2026-12-09, by one sub-agent (grep) and the
writer of this page (`_records.py`): `FIELDS_SCHEMA_V2` is defined
(`core/claim/_fields.py:67`) and read by `parse_fields_statement_v2`,
but the only writers use `FIELDS_SCHEMA_V1`
(`assemble/spdx3/_provenance_encoders.py:269`,
`export/_spdx3_credentials/_fields.py:130`); nothing in `src` builds
a run record; `KEY_ORDER` (`core/claim/_string.py:89`) has no
`Outcome`; `SourceRef.location` (`core/claim/_records.py:68`) is one
string. What the two PRs add is taken from
[../wiring-step-2/flip.md](../wiring-step-2/flip.md), not from their
code; each step-3 PR that depends on them is re-read against them as
merged.

## In order

| PR | Content | Output | Needs PR 2.3b | Needs PR 2.4 | Proof |
| --- | --- | --- | --- | --- | --- |
| 3.0 | shared pieces in `core/claim` | none | no by content; touches the same files (`_reasons.py`, `_vocab.py`) | the string form of `Outcome: partial` needs its `Outcome` writer | byte identity |
| 3.0a | the content sweep learns model entries | none (a script) | yes: builds on its change to the sweep (claim records, `legacy`) | no | the sweep on base against base; seeded changes |
| 3.1, 3.2 | the writers, output-neutral | none | yes: the shape of `claim_entry` after it (below) | no | byte identity |
| 3.3 | the output change of the claims | changes | yes: `fields/2`, `legacy`, the `/2` comment line | no | content sweep |
| 3.4 | limits and failures as source records | changes | yes: the run record lists the two settings | yes: `sources` on `AiModelMetadata`, the `Outcome` writer | content sweep, with `sources`, run record, stderr |
| 3.5 | the type of a model only when observed (ONNX, NumPy) | changes | yes: the new claim is written in the claim form | no | content sweep, with property values |

### Why 3.1 and 3.2 need 2.3b's final shape

Today `claim_entry(claim, LegacyForm(...))`
(`core/legacy_entry.py:122`) prints the old string, which makes a
conversion output-neutral. PR 2.3b, as planned, makes `claim_entry`
return the claim form ([../wiring-step-2/flip.md](../wiring-step-2/flip.md),
PR 2.3b, first item). So:

- merged before 2.3b, 3.1 and 3.2 are output-neutral, and 2.3b then
  turns every model entry to the claim form with the content facts:
  step 3's output change would happen inside 2.3b, unswept for this
  area;
- merged after 2.3b, they need a function that still prints today's
  string from a claim for an area not yet wired. Step 4's PR 4.1 has
  the same need; one function serves both.

Proposed: 3.1 and 3.2 after 2.3b, with that shared printer. Which name
and file it has is read from 2.3b when it is merged.

## PR 3.0: shared pieces, no output change

- Vocabulary (`core/claim/_vocab.py`, `_reasons.py`; none exists on
  `main` 5b267982): the outcome `partial`; the reasons
  `over-reader-field-limit` and `over-reader-model-limit` (class limit),
  `source-malformed` (class fault), `format-unsupported` and
  `tool-incompatible` (class not able; `Note` names the library).
  `outcome_problems` (`core/claim/_check.py`) accepts the limit
  reasons for `partial` and `refused`, the three others for `failed`;
  `_bounds` keeps a `Reason` on a `not-measured` claim (F7).
- The technique `format-signature` (`derived`), with no `was`
  ([rulings.md](rulings.md), taken, not ruled). `code-lookup` for the
  ONNX type (OP3, ruled 2026-12-09) is registered already.
- Legacy rows: a `hub_dataset_id` variant with kind `artifact-content`
  for the GGUF route (both rows of today have kind `card`; without it
  `claim_entry` raises on D1, [claims.md](claims.md)).
- A location of several keys: `SourceRef.location` takes a tuple,
  `claim_record` writes a JSON list, `claim_string` joins with a comma
  (ruled form); `parse_claim_record` and `parse_fields_statement_v2`
  read it. Step 4 needs the same; whichever PR comes first builds it.
- One helper for a model reader's claim (field, label, location,
  facets, old `Field` text) giving `(Claim, LegacyForm)`, beside the
  factories of `extract/ai_model/_content_claims.py`; and a claim
  version of `record_dict_field_provenance`
  (`extract/_extract_utils.py`). That helper is shared with the Hub
  route (`extract/remote/huggingface_field.py`, step 6): either it
  takes the kind and the Hub keeps its string path until step 6, or the
  Hub calls stay on the old helper. A choice of the writer.

Proof (byte identity): the 27 fixture SBOMs bit-for-bit equal to
`main`'s; the golden file unchanged; unit tests of the record and
string forms of a list location and of each new word;
`claim_problems` on a claim per new technique and reason.

## Built: PR 3.0 (in part) and PR 3.1 (2026-12-09)

Merged as 699 (branch `model-reader-typed-claims`, from `main` 4b589ae3). Built before PR 2.3b, as `main` has the shared printer since
PR 694: `legacy_claim_entry(claim, LegacyForm)` prints today's string
(the section "Why 3.1 and 3.2 need 2.3b's final shape" above predates
it).

PR 3.0, built: `SourceRef.location` takes a tuple (a JSON list in
`claim_record`, read back by `parse_claim_record` and
`parse_fields_statement_v2`; joined by `, ` in the string, which reads
back as one string; `location_text`); `format-signature` (`derived`,
no old word) and `tool-incompatible` (class not able, not provisional);
the `hub_dataset_id` rows `GGUF name` and `GGUF location` (kind
`artifact-content`); in `extract/ai_model/_content_claims.py`
`model_claim` (the `(Claim, LegacyForm)` pair), `record_key_claims`
(the claim version of `record_dict_field_provenance`; the Hub route
keeps the old helper until step 6), `measured_claim`, `json_pointer`,
`keys_location`, `archive_contents_claim`. Not built: the outcome `partial`, the reasons
`over-reader-field-limit`, `over-reader-model-limit`,
`source-malformed`, `format-unsupported` and the `outcome_problems` and
`_bounds` changes (PR 2.4 changes the outcomes now; they wait for it,
and no 3.1 claim needs them).

PR 3.1, converted, every site of the list: GGUF G1 to G4, G6, G7, G9,
L1, L2, D1 to D4; Safetensors S2, S3, S4 (not its `framework`), S5;
ONNX O1 to O4, O6 to O11; the archive listing A1 (every caller). Not
converted, by the plan: G10, O5 and S4's `framework` (no claim; the
entries go at PR 3.3). Locations: the GGUF key as written, the header
counts `header/version`, `header/tensor_count`, `header/kv_count`
(proposed in [locations.md](locations.md), not ruled);
`#/__metadata__/<key>` (JSON Pointer, `~0`, `~1`); ONNX by OP1,
`/metadata_props/<i>/value` and `/opset_import/<i>/version` at the
entry kept; G4 and G9 a list of the keys read (OP7; G9: the keys each
kept dataset was read from, its later spellings too; for an entry named
by the Hub id `gguf-py` wrote, its `name` key with its `repo_url`, as the
name shows the URL is `gguf-py`'s; a Hub dataset page's entry reads its
`repo_url` only). G3 is `derived`,
`code-lookup`, except a code the enum does not know (its number, read);
O9 with the SemVer flag `packed-version`; O4 split `list-split` with
`Change: split`; D1's name `url-path`; A1 `Change: cut` over 20 names.

Deferred, with the reason (facets that need an output or model change,
or a later PR):

| Site | Facet | Why | To |
|---|---|---|---|
| G9 | `Change: cut` past 1000 datasets (F8) | a limit's record | 3.4 |
| O4 | `Change: cut` past the parts bound (F6) | a limit's record | 3.4 |
| D1 | `download_url` from the id: `Written` and `Change: respelled` | rule R9 needs a `Tool` on `respelled`; no tool is named | 3.3 |
| O1, O3, O4 | a key in `Note` | optional by OP1; no note written | 3.3 |
| L1, L2, O3, S3 | the licence's written form | step 7 (question Q6) | step 7 |

Proof: `loom model <file> --offline`, `SOURCE_DATE_EPOCH=1767225600`,
the 27 fixtures named one by one, three configurations (`annotation`
`full`, `comment` `full`, `annotation` `minimal`), base (`git archive`
of `origin/main`) and head: 81 pairs, SBOM bytes, stderr and exit code
equal (stdout differs only by the output path); entries per site equal
in both trees (297 on the model elements; reached converted sites: A1
4, G1 7, G3 3, G6 29, G7 57, O1 13, O2 2, O6 4, O7 3, O10 5, O11 5, S5 5;
S4's 5 are its `framework`); the golden file unchanged. The sites no
fixture reaches (G2, G4, G9, L1, L2, D1 to D4, S2, S3, S4's other
fields, O3, O4, O8, O9) are pinned by the strings of
`tests/extract/ai_model/test_model_reader_claims*.py`, whose string
tests pass on the base tree too and whose facets tests fail there.

## Built: PR 3.0a (in part) and PR 3.2 (2026-12-09)

On the branch `model-reader-claims-rest`, from `main` c0b35115, not
merged. Output-neutral.

PR 3.2, converted: HDF5 H3, H4 (`Change: cut` when the raw text is
cut); the model config K1, K2, K3a (`element-count`), K3b to K3d, K4;
Keras KC1, KT1, KT2; NumPy N2 (`code-lookup`), N3, N4
(`element-count`); PyTorch Y2, Y4 (`parsed`, `Tool` fickling) and Y3
(`format-signature`, its first user); PT2 Q1 to Q7, Q10 to Q12;
fastText T1 to T7; CRFsuite C3, C4, C6, C7. Not converted, by the plan:
H1, H2, the Keras `keras_version` entry, N1, N5, C1, C2, Q8, Q9, Q13
(`format_version`, `framework`, `framework_version` and the composed
type: no claim; the entries go at PR 3.3). No word was registered: the
techniques `label-summary` and `format-implied` exist already. One
helper for each shape of entry, in
`extract/ai_model/_content_claims.py`: `record_model_claim`,
`record_measured_claim`, `record_looked_up`, `record_format_implied`,
`pointer_location` (with `inferred_claim`, `cut_claim`). The `Tool`
text is `core/installed_tool.py` (new); `licenseid_tool()` keeps its
own copy of that line, as `extract/_license_claims.py` is held by the
licence work, and is to call it after (its copy does not catch a
missing distribution; the helper does). The names `format-implied` and
`label-summary` stay constants of `_content_claims.py`, not of
`core/claim/_techniques.py`: a name there is exported by
`core/claim/__init__.py`, which is at 498 of its 500 lines. No file of
`core/claim/` or `core/legacy_entry.py` changed.

Locations as written: HDF5 `/@model_config#<pointer>`,
`/@training_config#<pointer>`, `/@backend`; Keras
`config.json#<pointer>`, `config.json#/compile_config/...`,
`metadata.json#/date_saved`; a layer by its index
(`/config/layers/<i>/...`); NumPy `header/version[bytes 6-7]`,
`header/shape`, `header/descr`; fastText `args/<name>`, `quant_input`,
`dictionary`; CRFsuite `header/type`, `header/num_attrs`,
`header/num_labels`, `FEAT/num`, `labels`; PT2 the member path, with a
JSON Pointer for a key of a JSON member.

Open questions for the owner: where the code differs from a ruling, or
writes a form no ruling covers. Each is written as picked, in no output
yet (the locations and the tool are first written at PR 3.3).

| # | Question | Ruled or planned | Picked, and why |
|---|---|---|---|
| 1 | the `Tool` of Y2 and Y4 | "fickling <version>" | `fickling==<version>`: the form `licenseid_tool()` writes, one form for every tool; the name alone when the distribution has no metadata |
| 2 | the pointer of Q11 and Q12 | the example `#/signature/input_specs` | `#/graph_module/signature/input_specs` (and `output_specs`): where the file holds the list, so the pointer resolves; the kind taken is in `Note` |
| 3 | a PT2 member's location | the member path | with the archive's root folder (`<root>/extra/license`): the name the archive lists, not the path below the root |
| 4 | N2's location | not ruled | `header/version[bytes 6-7]`: the bracketed part says which bytes, as the header has no named field; `header/version` alone is the other choice |

Owner's rulings of 2026-12-09 (ruled, not built; they bind step 3's output change, not PR 706):

| # | Ruling |
|---|---|
| 1 | A: the space form `<name> <version>` for every tool (`fickling 0.1.3`, later `licenseid 0.10.1`). Owner: "A for now. we may revisit this in the future, using a more standardized way to express version - for example, VERS from ECMA" (a revisit, not planned) |
| 2 | A: the pointer is the real path in the file, `#/graph_module/signature/input_specs`; the ruled example path was an illustration, the notation is the ruling |
| 3 | A: a PT2 member's location is the full member name as the ZIP lists it, root folder included |
| 4 | A, with a general rule: a fixed-offset binary field is written `<part>/<label>[bytes a-b]`, bytes counted from 0, inclusive (so `header/version[bytes 6-7]`) |

Deferred, with the reason:

| Site | What | Why | To |
|---|---|---|---|
| X1 | the generated description | prints `Source: Pitloom generator`, a label its claim cannot have, and `LegacyForm` has no label override | 3.3 |
| X2 | the cut of a name | adds a `Note` to a string after the readers; `core/model_name_cap.py` is held by another branch | 3.3 |
| C5, P1 | locations `FEAT.num` and the PT2 weights config | step-2 claims, not sites of this list; a change of their location changes no string | not planned |
| Q5 | the licence's written form | step 7 (question Q6) | step 7 |
| all | `partial`, `over-reader-*`, `source-malformed`, `format-unsupported`, the `outcome_problems` and `_bounds` changes | no claim here needs them; the outcomes are being changed elsewhere | 3.4 |

PR 3.0a, built: `scripts/content_sweep/_cs_entries.py` (a new file; no
other file of the sweep changed), run on the `OUT` folder of a finished
sweep. It reads every entry of every element, whatever its key and
whether or not the field has a value in the SBOM, in each form apart
(`fields`, `field`, `legacy`, `comment`, `comment/2`), and reports
`entry-lost`, `entry-changed` and `entry-added`. A comment line is read
as it is written (entries apart by `; `, the key to the first `: `; a
test holds it against `build_provenance_comment`); a key written twice
is an entry each time (`INDEX`), and an Annotation of no element keeps
its entries. Not built: the
seeded kinds "a source record added" and "a property value removed"
(the sweep reads `sources` at PR 3.4 and property values at PR 3.5, by
the last section), and the entry counts in the sweep's own
`summary.md`.

Proof: as for PR 3.1, 81 pairs (27 fixtures, three configurations),
SBOM bytes, stdout, stderr and exit code equal; 297 entries on the
model elements in both trees, equal fixture by fixture; the golden
file unchanged. Entries of the converted sites the fixtures reach:
HDF5 6 and Keras 6 (name, type, inputs, `trainable`, `layer_count`,
and `backend` or `date_saved`), NumPy 10 (N2 3, N3 6, N4 1), PyTorch
Y2 2, PT2 8, fastText 32 (T1 20, T2 to T7 2 each), CRFsuite 16 (C3 2,
C4 10, C6 2, C7 2). The sites no fixture reaches (among them H4, KT1,
KT2, Y3, Y4 and Q1) are pinned by the strings of
`tests/extract/ai_model/test_model_reader_claims_keras.py` and
`test_model_reader_claims_formats.py`: the 19 string tests pass on the
base tree too, the 18 facets tests fail there. The sweep, model cases
only (`--only 'model-*'`, 112 runs with an SBOM a side): base against
base and base against the tree, no file differs and no entry moved
(816 `legacy`, 93 `field`, 816 `comment`, 93 `comment/2` entries on
the model elements a side); a head copy with one entry removed and one
changed gives one `entry-lost` and one `entry-changed`, exit 1. No
dataset element of these runs carries an entry. Not run: the sweep's
project, wheel and merge cases; Windows and macOS.

## PR 3.0a: the sweep reads every model entry

Today the sweep collects a fact only for a digest, a size or a count
(`scripts/content_sweep/_cs_facts.py`, `COUNT_FIELDS` in
`_cs_constants.py`, read). Before 3.1 it must read what the last
section of this page lists. It builds on 2.3b's change to the sweep
(read claim records and `legacy` first, by
[../wiring-step-2/flip.md](../wiring-step-2/flip.md)), which is being
built now; not checked against that work. Proof: a run of base
against base reports nothing; a seeded change of each kind (an entry
changed, an entry lost, a source record added, a property value
removed) is reported.

## PR 3.1 and PR 3.2: the writers, output-neutral

70 sites (80 unconverted, less the ten that write only a field the
SBOM does not hold, which are removed in 3.3, not converted:
[claims.md](claims.md)), split by format so that each diff can be
read; the step-2 PR 2.2 converted 9 writers in one pull request.

- 3.1: GGUF (G1 to G4, G6, G7, G9, L1, L2, D1 to D4; G8 is W3), Safetensors (S2 to S5),
  ONNX (O1 to O4, O6 to O11), the archive listing (A1) and the map
  helper's callers in these formats.
- 3.2: HDF5 and Keras (H3, H4, K1 to K4, KC1, KT1, KT2), NumPy (N2 to
  N4; N5 goes, OP4), PyTorch (Y2 to Y4), PT2 (Q1 to Q7, Q10 to Q12), fastText (T1
  to T7), CRFsuite (C3, C4, C6, C7), and `core/ai_metadata.py` (X1,
  X2). X1 prints `Source: Pitloom generator`, a label its claim cannot
  have: it stays a constant string until PR 3.3, or `LegacyForm` gains
  a label override.

The licence sites L1, L2, O3, S3 and Q5 are converted here and keep
today's string until step 7 (question Q6, taken). Each site passes its old
`Field` text in `LegacyForm.field` and its old `Method` word in
`LegacyForm.method`, so the claim is checked against the legacy row of
that word and today's string is printed. A site whose facets differ
from today's plain read (the `code-lookup` and `element-count`
corrections of [claims.md](claims.md)) writes no `Method` today and is
checked by `claim_problems` only.

Proof, for each (byte identity):

- The 27 fixture SBOMs bit-for-bit equal to the base; the golden file
  `tests/fixtures/aimodels/provenance-golden.json` unchanged (277
  strings, recounted 2026-12-09).
- The sweep of 3.0a: no difference, base against head.
- A differential run of each converted writer on both trees with
  generated inputs, as the step-2 review did (15,189 inputs there):
  26 sites have no fixture, and their strings are pinned only where a
  reader's own test asserts them (not checked which do).
- `tests/_provenance_methods.py` and
  `tests/test_provenance_builders_lint.py` pass (the method-word guard
  reads `LegacyForm(...)` literals: a word passed as a variable is
  listed as unseen, [../wiring-step-2/typed-claims.md](../wiring-step-2/typed-claims.md),
  "Known limits").

Corpus needed before 3.1 (the fixtures reach 54 of the 80
unconverted sites): a GGUF file with `general.version`,
`general.author`, `general.organization`, `general.license` (an
expression and a placeholder with `general.license.name`) and datasets
(numbered, listed, a Hub dataset page, a `gguf-py` id); an ONNX file
with `doc_string`, a SemVer `model_version`, `model_license` and a
`model_author` with a comma; a Safetensors file with
`modelspec.author` and a licence key; an HDF5 file with an unparsed
`model_config` and a `training_config`; a Keras v3 file with
`build_config` and a `compile_config`; a raw pickle `.pt`; a PT2 file
with a metadata JSON `name`, `extra/name`; a model whose name is over
1024 characters. Each would enter the golden file (its test lists
every fixture). The CRFsuite folder has a generator script; the other
folders were not checked for one.

## PR 3.3: the output change of the claims

Built, not merged: [output-change.md](output-change.md). The plan:
Before it: the owner's note, a search for a consumer of the dropped
entries (skills, `--enrich`, tests, the user pages); OP1, OP5 and OP7
answered (2026-12-09). Owed for OP5: check whether a model's name
feeds an element id or a registry key.

- The model readers' entries leave `legacy` for `fields` in the
  `fields/2` statement; the comment line moves them to the `/2` line
  (R-2s, O-3). The licence entries stay in `legacy` (question Q6).
- The claims of a file inside a wheel or an archive take its path inside
  it as `Source` and the container's name as `Container`, as PR 2.4's source
  outcomes already do (ruled 2026-12-09, "Use D";
  [../wiring-step-2/flip.md](../wiring-step-2/flip.md)); until then they keep
  the base name, an interim mismatch the owner accepted.
- Dropped (ruled, question Q3): the 26 entries of `format_version` (16),
  `framework` (7) and `framework_version` (3) on 22 of the 27 corpus
  SBOMs; the ten sites that write only these fields stop writing an
  entry; sites S4 and KC1 stop for that field. The values stay in
  `AiModelMetadata`. A line per field in
  `working-docs/design/sbom-format-gaps.md` (none there today).
- Locations: the addresses of [locations.md](locations.md): the part,
  `#` and a JSON Pointer; an index for one entry, the list and `Note`
  for several; the ONNX notation (OP1, ruled); the brackets by kind (P-4b,
  here for every model-reader claim); `(fickling)` to `parsed` plus
  `Tool: fickling <version>`.
- Classes: the `code-lookup` and `element-count` corrections;
  `format-signature` on Y3; `Change: cut` on A1, H4, X2 (`Note: cut to
  1024 characters` goes) and `split` on O4.
- Readers of the old words: `GENERATED_METHODS`
  (`core/provenance.py:63`) and `_fragments_generated` read
  `generated_from_labels` and `derived_from_format`; after the change
  they read the technique (`label-summary`, `format-implied`) of a
  claim. PR 2.3b makes them read both versions for content facts;
  here the two words move.
- `resolve_name` (`core/ai_metadata.py:510`) adds X2's cut to a claim,
  not to a string. A model with no name of its own and no file-name
  stem gets the name `unknown` and the mark `"stand_in": {"name":
  "stand-in-name"}`, not the format word (OP5, ruled 2026-12-09).
- Docs: the notation table per format in
  `docs/ai-model-formats-fields.md`; `docs/metadata-provenance.md`;
  the skills' references that quote a model entry (grep `skills/` for
  `Field:` and the method words); CHANGELOG, one bullet.

Proof (content sweep): `--expect-diff`, every change classed; the
records lost are exactly the 26 ruled drops, listed by field and
fixture, and nothing else; the golden file regenerated and its diff
read (277 strings less the 26: 251 expected, to confirm); ids and
`Annotation-n` counters unchanged; `loom fragment validate` on the
changed SBOMs; document sizes before and after for one GGUF run (the
owner sees them before the pull request, as for PR 2.3b); a merge of a
fragment of the base with the head; `scripts/manual_cli_checks` in
full.

## PR 3.4: limits and failures

Before it: OP2, OP6 and OP8 answered (2026-12-09).

- The run record lists `reader_field_limit` and `reader_model_limit`,
  value `fixed` (ruled; snake_case by O-14).
- M1 to M8. Read from the plan of PR 2.4
  ([../wiring-step-2/flip.md](../wiring-step-2/flip.md)), not from its
  code: the scanner's one `except ModelOverCap` branch returns a stub
  carrying a `SourceOutcome` `refused` with `over-model-extract-size`,
  so a stub of M1 to M8 already gets `Outcome: refused` there, with
  the extract limit's reason, unless 2.4 tells the two apart. Left for
  3.4: `Reason: over-reader-model-limit` and the `Note` with the limit
  for a cap raised inside a reader, told apart by the `Cap` that every
  `ModelOverCap` carries; a test that the extract limit keeps its own
  reason ([limits.md](limits.md), "Do the outcomes cover all").
- F1 to F10: `Outcome: partial` with `over-reader-field-limit`, one
  record per model file, and `Change: cut` on a kept value cut short;
  F7 and F10's parameter count a `not-measured` claim with the same
  reason, and F7 also the `partial` record (OP6, ruled 2026-12-09;
  [limits.md](limits.md)).
- E1 to E11, and every other read failure of a reader that reaches
  `say_unread`: `Outcome: failed` with `source-malformed` or
  `format-unsupported`; E5 to E9: `tool-incompatible` (OP2, ruled
  2026-12-09); `Note` names the library (the ruling), which for E5 to
  E9 is `zipfile` (the plan's application).
- Message codes take the setting as variant (O-9, O-12): 25 limits'
  lines change their code; the message inventory, the generated
  reference and the skills' message pages with them.
- Docs: `docs/ai-model-scan-limits-caps.md` (a column for the
  outcome and reason), the skills' `known-limitations-ai-models.md`.

Proof (content sweep): the sweep reads `sources`, the run record and
stderr by code, which it does not today (read: `_cs_facts.py` reads
the graph's facts only); `sources` added on the limit and failure
cases only, every other record unchanged; a corpus case per limit
class, made by lowering a constant in process (as
`run_lowered_limit.py`), since a real file over most of these limits
is large or hostile, and the hostile folder is not read by the sweep
(`refuse_hostile`, defined in `scripts/licence_sweep/_sweep_corpus.py`
and called by `scripts/content_sweep/_cs_corpus.py`); a malformed file
per E case, made the same way or by hand, outside the hostile folder.

## PR 3.5: the type of a model, only when observed

Before it: OP3 answered (2026-12-09); an ONNX fixture with an `ai.onnx.ml` node
(none exists; to be made or found, with its licence checked).

- `_onnx_type_of_model` (`extract/ai_model/onnx.py:246`) no longer
  returns `neural network`; with an `ai.onnx.ml` operator it returns
  the type the operator gives, with the claim O12 of
  [claims.md](claims.md): `derived`, `code-lookup`, location the first
  matching node, `/graph/node/<i>/op_type` (OP3, ruled); the table from
  operator to type word is the builder's, shown in the docs and the pull
  request. No
  architecture is guessed from operators.
- NumPy's constant `numpy array` (site N5) goes too (OP4, ruled
  2026-12-09): the type is written only when observed, in every format.
- `skills/sbom-enrich/references/minimum-elements-g7.md`: MDL-009 and
  MDL-011 for an ONNX file with no card; the enrich skill may read the
  operators, as the ruling leaves to it.
- Docs: `docs/ai-model-formats-fields.md` (the ONNX type row);
  CHANGELOG, one bullet (with 3.3's or its own).

Proof (content sweep): `ai_typeOfModel` removed on exactly the 5 ONNX
and the 4 NumPy corpus elements, nothing else changed; on the new fixture, the type
and its claim present; `loom fragment validate` on one changed SBOM.

## What a sweep for step 3 must read that `scripts/content_sweep` does not

| What | Why | PR |
|---|---|---|
| every entry of a model element, every key, in `fields` and `legacy` | 267 of the 297 entries are not content facts | 3.0a |
| a dataset element's entries | D1 to D4 | 3.0a |
| the comment line's entries for the same fields | the two forms must move together | 3.0a |
| entries whose field has no value in the SBOM | the 26 ruled drops must be the only loss | 3.0a |
| the source records (`sources`: `refused`, `partial`, `failed`) and the run record's settings | PR 3.4 | 3.4 |
| stderr, by code | the limits and their variant codes | 3.4 |
| an element's property values (`ai_typeOfModel`) | PR 3.5 removes a value, not an entry | 3.5 |
| fields with a value and no entry | the composed-value defaults; the ONNX type | 3.5 |

The sweep's list of counts also holds five fields whose value the
header states rather than Pitloom counts (`properties.GGUF.kv_count`,
`properties.GGUF.tensor_count`, CRFsuite `num_attributes`,
`num_features`, `num_labels`; read in `_cs_constants.py`). By
[../method.md](../method.md) they are `read` claims; the sweep's name
"count" for them is a label of the sweep and needs no change, but a
report must not call their entries content facts.

The same list holds two counts Pitloom does make, `layer_count` (K3a)
and `array_count` (N4), whose writers step 2 did not convert (they
write a plain read today). After PR 2.3b they stay in `legacy`; they
become `element-count` claims in PR 3.2 and are written so in PR 3.3.
