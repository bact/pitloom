---
Created: 2026-12-05
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Talk: the provenance taxonomy of Pitloom

See also: [summary.md](summary.md) (the model on one page),
[README.md](README.md) (the full model: rules, keys, examples).

A 20-minute slot: 12 minutes of talk (slides 1 to 8), then 8 minutes of
questions. Backup slides B1 to B5 are for questions only. Each slide
stands alone, for copying into slides. Every example is copied from a
page of this folder, and the notes name it. Status is `origin/main` at
e4f1612f (2026-12-09). Nothing here is released. A string marked "cut
for the slide" is given in full under its notes.

## Slide 1: The provenance taxonomy of Pitloom

**Who says so, from what, and how sure: a record for each value in an
SPDX 3 SBOM.**

Pitloom: an SBOM generator for Python projects and AI model files,
writing SPDX 3 JSON-LD.

Notes: Hello. My talk is about the provenance taxonomy of Pitloom.
Pitloom is an SBOM generator for Python projects and AI model files. It
writes SPDX 3 in JSON-LD. Inside the project we call this taxonomy the
claim model. For each value in the SBOM, it records who says the value,
from what source, how the value was found, and how sure we can be. I
have twelve minutes, then eight minutes for your questions. This is work
in progress. I will say clearly what is built and what is only decided.

Time: 0.5 min

## Slide 2: A value with no "who" and no "how"

Real output of Pitloom before this work, one entry of a comment line:

```text
parameter_count: Source: stories260K.gguf | Field: tensor_infos | Method: tensor_element_sum
```

- Who says this number?
- Was it measured, or only stated?

Notes: Here is a real line from Pitloom's own output, from before this
work. It is the provenance of the parameter count of a small GGUF model.
It names the file and the place in the file. It does not say who states
the number. It does not say if the number was measured or only copied.
In the old form, a parameter total from the Hugging Face Hub used the
same method word, but the Hub counted, not Pitloom. A reader cannot tell
the two apart. Sources: run (i) of flip-example.md; the Hub line is in
the README worked examples.

Time: 1 min

## Slide 3: A claim, not a value

A claim is one value for one field of one element. Each facet answers
one question.

| Key | Question | Values |
| --- | --- | --- |
| `Source`, `Kind` | Where was it read? | a label; 18 kinds |
| `Asserter` | Whose statement is it? | `originator`, `sbom-tool`, `sbom-author`, `other-party`, `ai-agent` |
| `Basis` | How is it known? | `declared`, `measured`, `detected`, `inferred`, `lower-bound`, `not-measured` |
| `Method`, `Technique`, `Tool` | What did the tool do? | `read`, `parsed`, `matched`, `derived`, `synthesized` |
| `Change` | Is it as written? | `form`, `respelled`, `expanded`, `cut`, `escaped`, `split` |
| `Reason`, `Reason-Class` | Why no value? | a closed list; 6 classes |

Notes: This is the core of the model. We stop treating a value as a
bare value. We treat it as a claim. Each facet answers one question,
with one closed list. Source and Kind say where Pitloom read it.
Asserter says whose statement it is. Basis says how that party knows
it. Method says what Pitloom did. Change says how the value differs
from what was written. Reason says why a source gave nothing. Asserter,
Basis and Kind are always written. The class beside a reason is
decided, but not built yet. Source: the table of summary.md.

Time: 2.5 min

## Slide 4: Who against how

`Asserter` and `Basis` vary apart. Worked examples of the design:

| Claim | `Asserter` | `Basis` |
| --- | --- | --- |
| licence in `pyproject.toml` | `originator` | `declared` |
| content type in `[tool.pitloom]` | `sbom-author` | `declared` |
| parameter total the Hub reports | `other-party` | `detected` |
| a paper's statement | `other-party` | `declared` |

Notes: Asserter and Basis are two separate axes. The old vocabulary
held both in one word, Role. Asserter is about the party: do I trust
who brought this value in? Basis is about the information: was it said,
measured, detected or guessed? The first two rows have the same basis,
declared, but two parties: the project itself, and the SBOM author in
the configuration. The last two rows have the same party, another
party. The Hub computed its total, so it is detected. A paper only
states it, so it is declared. Source: README, "Worked examples" and
"The model". The string layout there is an illustration, not output.

Time: 1.5 min

## Slide 5: One real claim, two forms

Real output, `stories260K.gguf`, PR #694 (cut for the slide):

```text
"parameter_count":{"asserter":"sbom-tool","basis":"measured","kind":"artifact-content",...}
parameter_count: Source: stories260K.gguf | Kind: artifact-content | ... | Basis: measured
```

Line 1: a JSON statement (`fields/2`) in an `Annotation`. Line 2: the
element's `comment` (`Metadata provenance/2:`).

Notes: This is the same parameter count in the new form. It is real
output of the change that is now on main, PR 694, for the GGUF test
model stories260K. By default the claim is written twice. First, a JSON
statement in an SPDX Annotation, with a versioned schema. Second, one
line in the element's comment, for a human reader. Both say the same:
the SBOM tool derived the value from the file content, by a sum of the
tensor elements, and the basis is measured. At the release, every
version number restarts at 1: decided, not built. Source: run (iii) of
flip-example.md.

Full text, from run (iii) of
[flip-example.md](wiring-step-2/flip-example.md) (the `field` entry, then
the entry of the comment line):

```text
"parameter_count":{"asserter":"sbom-tool","basis":"measured","kind":"artifact-content","location":"tensor_infos","method":"derived","source":"stories260K.gguf","technique":"tensor-element-sum"}
parameter_count: Source: stories260K.gguf | Kind: artifact-content | Location: tensor_infos | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: measured
```

Time: 2 min

## Slide 6: When a source gives nothing

- Source not there: silence, no record.
- Source tried, not read in full: one record, `refused`, `failed`,
  `inconclusive` or `partial`, with a `Reason`.
- A reason's class (`limit`, `policy`, ...): ruled, not built.

Real output, #705 (cut for the slide):

```text
Source outcome/1: Source: sweepdemo/model.safetensors | ... | Outcome: refused | Reason: over-model-extract-size
```

Notes: An SBOM must also say what it does not know. If a source is simply not there, we write nothing: absent data
is not an error. If Pitloom tried a source and did not read it, or not
in full, we write one record for that source, with an outcome and a reason from a
closed list. This real line is from a wheel with a model file over the
extract limit. Pitloom refused to read it, and says why. Each reason
will also carry a class, here "limit". That is decided, not built, and
the class names are still provisional. Source: run (v) of
flip-example.md, PR 705.

Full text, from run (v) of
[flip-example.md](wiring-step-2/flip-example.md):

```text
Source outcome/1: Source: sweepdemo/model.safetensors | Kind: artifact-content | Container: sweepdemo-0.1.0-py3-none-any.whl | Outcome: refused | Reason: over-model-extract-size
```

Time: 2 min

## Slide 7: Beside a claim: two records

- **Run record** (`run/1`, one per SBOM): the settings in force, and a
  `default` per field. Lookup: own entry, else default, else silent.
- **Conflict record**: several claims for one field; which stood, by
  which `Rule`; a grade, `compatible` or `incompatible`.

Notes: Two more records sit beside the claims. The run record is one
per SBOM. It lists the settings in force, such as the size limits. It
can hold a default for a field. Today there is one default: the hash of
a file or a model, which Pitloom measured. So a reader looks up a field
in three steps: the element's own entry; else the default; else the
SBOM says nothing. The conflict record is for several claims about one
field. It says which claim stood, and by which rule. The run record is
built. The new conflict record is decided, not built. Sources:
default-lookup.md, run (iv) of flip-example.md, conflict.md.

Time: 1.5 min

## Slide 8: Principles and status

1. One question per facet; facets vary apart.
2. Absent is silent; a source tried and not read leaves a record.
3. Closed lists; a released term is never renamed or reused.

On `main`: content facts and model-file source outcomes. In review:
project metadata. The rest: ruled, not built. Release 0.26.0: not cut.
Open: the class names.

Notes: Three principles carry the model. First, one question per
facet, and the facets vary apart. Second, absence is silent, but a
source we tried and did not read leaves a record. Third, closed lists:
after the release, a term is never renamed and never reused. Now the
status. On main, two areas write the new form: content facts, like the
parameter count, and the source outcomes of model files. Every SBOM
also has a run record. Project metadata is in review. Licences,
conflicts and the final switch are decided, not built. Nothing is
released yet. The class names are still open. Thank you.

Time: 1 min

## Backup slide B1: All eight principles

1. One question per facet; no word in two vocabularies; facets vary
   apart.
2. `Asserter`, `Basis` and `Kind` are always written.
3. Absent is silent; a source tried and not read leaves a record.
4. A reason never travels without its class.
5. Closed lists; a released term is never renamed or reused.
6. Format-neutral words: no tool or format name in a value.
7. Keys snake_case and singular; values kebab-case.
8. The taxonomy leads; messages follow.

Notes: These are the eight principles of the one-page summary. Each
comes from a rule of the README or a dated ruling. Number two is why a
claim is never ambiguous about its party: a fragment without an
asserter is not read as the originator's. Number four is ruled and not
built: the class is not written yet. Number six means a value never
names a tool or a format; the tool goes in its own key. Number eight
means the stderr messages of Pitloom bend to the taxonomy, never the
other way. Source: summary.md, "Design principles".

Time: backup

## Backup slide B2: Status by step

| Area (step) | Built on `main` | Ruled, not built |
| --- | --- | --- |
| Content facts, run record (2) | both, new form | - |
| Source outcomes (2.4) | a refused model file | other areas |
| Model readers (3) | typed claims, same output | output |
| Project metadata (4) | typed claims, same output | output (in review) |
| Dependencies (5) | typed claims, same output | output |
| Remote routes (6) | typed claims, same output | the rest |
| Licences (7) | typed modules, not called | all |
| Conflict, other records (8) | `conflict/1` escape, `unification/2` | `conflict/2`, the rest |
| Final switch, release (9) | nothing | 16 of 18 questions |

Notes: This is the status table of the summary page. "Typed claims,
same output" means the code builds claims in the new model, but the
SBOM still shows the old words. Only steps 2 and 2.4 change the output
today. The output of project metadata is in an open pull request, not
merged. Step 9 is the final switch: the old form goes, every version
number restarts at 1, and release 0.26.0 is cut. Of its eighteen
questions, sixteen are ruled. Open: the six class names, and the class
of two reasons. Source: summary.md, "Status"; the roadmap.

Time: backup

## Backup slide B3: Where it sits in SPDX 3

- A JSON statement in an `Annotation`; one line in the element's
  `comment`.
- No new SPDX class or property.
- Gap FG-26: SPDX 3 has a justification only for VEX; nothing says why
  a field is absent, or in what class.

Notes: The taxonomy uses only what SPDX 3 already has. The claim goes
in an Annotation, as a JSON statement with a versioned schema, and in
the element's comment as one line. SPDX 3.0.1 has no property for the
provenance of one field of an element. We keep every such gap in a
ledger. Gap FG-26 says that SPDX has a justification type only for a
vulnerability status, in VEX. No property of the core or software
profiles says why a property is absent. The facets are what a
provenance profile would need: that is issue 110. Sources: summary.md;
sbom-format-gaps-provenance.md, FG-26.

Time: backup

## Backup slide B4: How a reader uses it

Three questions a consumer can now answer:

1. Was this value measured, stated, or guessed? (`Basis`)
2. Whose statement is it: the project's, a third party's, an AI
   agent's? (`Asserter`)
3. Is a missing value unknown, or was a source refused, and why?
   (source outcome, `Reason`)

Notes: Here is what a consumer gains. First, triage by the
information: keep declared and measured values, review inferred ones.
Second, triage by the party: review values from another party or from
an AI agent. These are two keys, one question each. Third, a known
unknown that says why. A field with no claim stays silent. A source
that was refused or failed leaves a record with its reason. For a
content fact, not measured with a reason is the "unknown" of the CISA
2026 minimum elements. Today the third answer is built for content facts
and for model files.
Source: README, "Use cases the model serves"; basis.md.

Time: backup

## Backup slide B5: Deliberately not in scope

- The lineage of an artefact (base model, training data, a build): that
  is SBOM elements and relationships.
- Signatures and attestations: not recorded; their formats were not
  read.
- A BSI licence stage (original, distribution, effective): deferred.

Notes: Three things are out of scope on purpose. First, this is the
provenance of a value, not the lineage of an artefact. How a model came
to exist, from a base model or a training set, is written as elements
and relationships, like trainedOn. Such a relationship is itself a
claim with its own provenance. Second, signatures and attestations are
not recorded, and we did not read attestation formats. Third, the
licence stage of BSI TR-03183-2 is deferred, with a reserved place.
Sources: README, "The model"; basis.md, "The name"; conflict.md,
"Reserved: stage".

Time: backup

## Likely questions

1. **How does this relate to SPDX 3 fields and to CycloneDX evidence?**
   In SPDX 3 the claims travel in an `Annotation` and the element's
   `comment`, because SPDX 3.0.1 has no property for the provenance of
   one field; the gaps are in a ledger. A draft SSSOM mapping in this folder
   (`mappings/pitloom-provenance.sssom.tsv`, placeholder CycloneDX
   identifiers) relates method classes and basis values to CycloneDX
   `technique` and `confidence`, as read from the 1.7 schema; the exact fit is to verify, and Pitloom writes no
   CycloneDX.
2. **What does it cost in SBOM size?** For the GGUF example, both forms
   at full detail plus the run record add 1626 bytes, 15 % over the old
   output; a refused model file adds 364 bytes. No corpus was measured,
   and the default detail level `minimal` drops a plain declared entry
   of the originator.
3. **Who decides the closed lists?** The project owner rules each term,
   with a date, and before the release one ledger of every written name
   is signed off. After the release a new word keeps the schema version,
   while a new or changed key is a new version.
4. **Can other tools adopt it?** The values are format-neutral, with no
   tool or format name in a value, and the class names are to be
   published as terms. Whether any other tool writes it today is not
   known to us; that is to verify.
5. **What is released today?** Nothing: release 0.25.2 writes the old
   vocabulary, and no release is cut from `main` before step 9. The
   first release with the new form is planned as 0.26.0.
6. **How are conflicts graded?** A pair of claims for one slot is
   `compatible` if both can be true, `incompatible` if each excludes the
   other; for a licence a closed test of two cases decides. The grade is
   not licence compatibility in the legal sense, and the new conflict
   record is ruled, not built.
7. **Why a reason class?** A reader can act on six classes (fault,
   limit, policy, ...) without knowing every reason, and an older reader
   that skips a new reason word still understands its class. The class
   is ruled and not built, and its names are provisional.
8. **Is there backward compatibility?** No: by the owner's ruling no code
   reads any old form of a provenance annotation; old forms pass a merge
   as text. Every schema version restarts at 1 in the release, so the
   first released form is version 1.

## Not checked

- The CycloneDX facts (answer 1) are as read in
  [vocabularies-considered-sbom.md](vocabularies-considered-sbom.md),
  not read again in the specification.
- Slide 4: the paper example is from the README text, not from a
  measured input; the layout of every new string there is an
  illustration.
- The size figures (answer 2) are from two runs of
  [flip-example.md](wiring-step-2/flip-example.md), one model each.
