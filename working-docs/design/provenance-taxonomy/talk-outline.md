---
Created: 2026-12-05
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Talk: the provenance taxonomy of Pitloom

See also: [summary.md](summary.md) (the model on one page),
[README.md](README.md) (the full model: rules, keys, examples),
[sbom-generator-field-notes](../../implementation/sbom-generator-field-notes/README.md)
(the problems of slide 2).

A 20-minute slot: 12 minutes of talk (slides 1 to 8), then 8 minutes of
questions. Backup slides B1 to B8 are for questions only. The talk
starts from the problems Pitloom met, then shows three real cases:
input, what Pitloom decided, output. Every example is copied from a page
of this repository or a fixture, and the notes name it. Status is
`origin/main` at 5bbe9e59 (2026-12-09). Nothing here is released. "In
review" means an open pull request, not merged. A block marked "cut" or
"wrapped" is cut with `...` or broken into lines for the slide; the full
text is on the named page.

## Slide 1: The provenance taxonomy of Pitloom

**Who says so, from what, and how sure: a record for each value in an
SPDX 3 SBOM.**

Pitloom: an SBOM generator for Python projects and AI model files,
writing SPDX 3 JSON-LD.

Notes: Hello. My talk is about the provenance taxonomy of Pitloom.
Pitloom makes SBOMs for Python projects and AI model files, in SPDX 3.
Inside the project we call the taxonomy the claim model. I will start
with the problems we met, then show three real cases. I will say
clearly what is built and what is only decided.

Time: 0.5 min

## Slide 2: The problem: an SBOM is full of decisions

What Pitloom met while writing SBOMs (one line each):

- **Missing**: no GGUF key holds a parameter count; 11 dependencies name no SPDX licence in their metadata.
- **Placeholder read as a value**: a Hub card's `license: N/A` became the licence text `N/A`.
- **Whose statement?**: the Hub's parameter count was written like Pitloom's own sum.
- **Silent absence**: over a size cap, "no hash" meant both "unknown" and "skipped on purpose".
- **Hostile input**: a wheel is often someone else's; model formats are made for loading, not inspection.
- **Facts in conflict**: a stated licence against the licence file: 0 to 10 conflicts in one `loom env` SBOM.

Notes: An SBOM looks like a list of facts. But each fact is a decision.
These six problems are real; they are in our field notes. First, data
is missing: a GGUF file has no key for the parameter count, so we must
compute it. Of 11 installed dependencies with no usable licence in their
metadata, the licence files identified 8. Second, a placeholder is not a
value: `N/A` on a model card was written as a licence. Third, who says
it: the Hub counts parameters, and we wrote that count with the same
method word as our own count. Fourth, an absence with no reason: over a
size limit the hash was just missing. Fifth, hostile input: a wheel in
CI may come from anyone, and a pickle file can run code. Sixth,
conflicts: when dependency licences became declared, one environment
SBOM went from 0 to 10 licence conflicts. Sources (field notes):
model-file-metadata.md; dependency-licences-declared-and-concluded.md,
sections 1 and 3; evidence-levels-and-provenance-of-absence.md, section
1; ai-model-scan-security-lessons.md, section 1.

Time: 1.5 min

## Slide 3: What a reader cannot see

Real output of Pitloom before this work:

```text
parameter_count: Source: stories260K.gguf | Field: tensor_infos | Method: tensor_element_sum
```

Provenance must capture:

- the **source**, and who says the value;
- **how** the value was got;
- the **decision**, and the rule that made it;
- the **reason**, when nothing was got.

Notes: This is a real line from Pitloom's old output. It is the
provenance of the parameter count of a small GGUF model. It names the
file and the place in the file. It does not say who states the number.
It does not say if the number was measured or only copied. A parameter
total from the Hugging Face Hub used the same method word, but the Hub
counted, not Pitloom. A reader cannot tell the two apart. So provenance
must say four things: the source and who says it; how the value was
got; the decision and its rule; and, when we got nothing, why. Sources:
flip-example.md, run (i); field notes, model-file-metadata.md, "The
Hub's default model information already carries the count".

Time: 1.5 min

## Slide 4: The model: six facets, one question each

| Facet | Question | Values |
| --- | --- | --- |
| `Source`, `Kind` | Where was it read? | a label; 18 kinds |
| `Asserter` | Who brought it in? | `originator`, `sbom-tool`, `sbom-author`, `other-party`, `ai-agent` |
| `Basis` | How is it known? | `declared`, `measured`, `detected`, `inferred`, `lower-bound`, `not-measured` |
| `Method`, `Technique`, `Tool` | What did the tool do? | `read`, `parsed`, `matched`, `derived`, `synthesized` |
| `Change` | Is it as written? | `form`, `respelled`, `expanded`, `cut`, `escaped`, `split` |
| `Reason`, `Reason-Class` | Why no value, or only part? | reason words in 6 classes |

The same value, new form (#694; cut):

```text
parameter_count: ... | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: measured
```

Notes: A value is now a claim: one value for one field of one element.
Six facets describe it. Each answers one question, with one closed
list. Reason is the sixth facet: the owner ruled it today. Asserter,
Basis and Kind are always written. The same parameter count now says:
the SBOM tool derived it, by a sum of the tensor elements, and it is
measured. A claim is written twice by default: as JSON in an SPDX
Annotation, and as one line in the element's comment. The six reason
classes are fault, limit, policy, denied, reference and unable. They
are ruled, not written yet. Sources: summary.md; flip-example.md, run
(iii); rulings-2026-12-09-late.md, item 4.

Time: 1.5 min

## Slide 5: Example A: missing and competing sources

**Input** (`tests/fixtures/projects/sampleproject-flit`):

```text
pyproject.toml                      dynamic = ["version", "description"]
src/sampleproject_flit/__init__.py  __version__ = "0.1.0"
```

**Resolution**: the manifest has no version. Pitloom asks the build
backend, flit-core. It parses the module and takes `__version__`; it
never imports it.

**Output** (#707, on `main`; wrapped; `asserter`, `basis` cut on the page):

```text
before  "version": {"method": "flit_dynamic_metadata", "source": "pyproject.toml"}
after   "version": {"kind": "package-file", "location": "__version__", "method": "parsed",
                   "source": "src/sampleproject_flit/__init__.py",
                   "technique": "module-attribute", "tool": "flit-core 4.2.0"}
```

Notes: Here the information is missing from the manifest. The
`pyproject.toml` of this test project says the version is dynamic.
Pitloom calls flit-core as a library. flit-core parses the module with
Python's `ast` and takes the `__version__` line. It never imports the
module. Before, the record said only "pyproject.toml", which is not
where the value is. Now it names the real file, the place, the way,
and the tool with its version. Competing sources work the same way.
When `setup.py` and `setup.cfg` both give the author, each file is its
own claim. And `setup.py` is read, never run: the technique is
`call-keyword`, a literal keyword of the `setup()` call. Sources:
output-change-examples.md (step 4), "Computed by a backend" and
"Several keys of one file, and two files" (a scratch input, not in the
repository); computed-fields.md; docs/cli.md.

The two-file case, before and after (wrapped):

```text
before  "authors": {"location": "setup(author=...), metadata.author/author_email",
                    "source": "setup.py, setup.cfg"}
after   "author": [{"kind": "manifest", "location": "author", "method": "parsed", "source": "setup.py",
                    "technique": "call-keyword"},
                   {"kind": "manifest", "location": "metadata.author_email", "source": "setup.cfg"}]
```

Time: 2 min

## Slide 6: Example B: too big, or unsafe

**Input**: a wheel holding a model file (`flip-example.md`, run (v)):

- `sweepdemo/model.safetensors`, run with the extract limit set to 1 byte;
- `sweepdemo/model.pth`, a pickle-based PyTorch file.

**Resolution**: Pitloom does not read the first: it is over the limit.
It does not run a model reader on the second: not by default on a
wheel's files. Each source leaves one record, with a reason.

**Output** (#705, on `main`; wrapped):

```text
Source outcome/1: Source: sweepdemo/model.safetensors | Kind: artifact-content
  | Container: sweepdemo-0.1.0-py3-none-any.whl | Outcome: refused | Reason: over-model-extract-size
Source outcome/1: Source: sweepdemo/model.pth | Kind: artifact-content
  | Container: sweepdemo-0.1.0-py3-none-any.whl | Outcome: refused | Reason: reader-not-run
```

Notes: An SBOM must also say what it does not know. If a source is
simply not there, we write nothing: absent data is not an error. If we
tried a source and did not read it, we write one record. The first
model is a Safetensors fixture in a wheel. For the demo the limit is
set to one byte, so the file is over it. Pitloom also warns on stderr.
The second is a PyTorch file. Its format uses pickle, which can run
code. It is never unpickled: the gate reads its header only. The user
can pass `--trust-model-files` for a wheel they trust. Each reason has a
class: here "limit" and "policy". The class is decided, not written
yet. Sources: flip-example.md, run (v) and its last block; PR 705;
`REASON_TO_CLASS` in `core/claim/_reasons.py`.

The warning of the first run (one line in the output; wrapped):

```text
WARNING: FORMAT=safetensors FILE=sweepdemo/model.safetensors: larger than the 1-byte
  max-model-extract-bytes cap; metadata not read [over-cap/model-extract-size]
```

Time: 2 min

## Slide 7: Example C: facts in conflict

**Input**: `license = "MIT"` in `pyproject.toml`; a `LICENSE` file with
the BSD-3-Clause text (mousebender's).

**Resolution today**: declared MIT, concluded BSD-3-Clause, a conflict
record, nothing on stderr. **Ruled**: both are the project's
declarations; nothing is concluded; grade `compatible`.

**Output today** (`conflict/1`; cut):

```text
{"kind": "conflict", "field": "license", "candidates": [
 {"value": "MIT", "role": "declared", "source": "Source: pyproject.toml | Field: project.license", ...},
 {"value": "BSD-3-Clause", "role": "detected",
  "source": "Source: LICENSE | Method: licenseid_detection | ...", ...}]}
```

**Ruled shape** (`conflict/2`; built in code, #714; not written yet;
cut from a design sketch):

```text
{"value": "MIT", "status": "coexisting", "slot": "declared_license", "asserter": "originator", ...}
"grade": [{"pair": [0, 1], "grade": "compatible"}]
```

Notes: The last problem: two sources disagree. The project says MIT.
Its licence file holds the BSD text. Today Pitloom writes a conflict
record in the old form, with both values and where each came from. The
new record is ruled: a licence file shipped in the package is the
project's own declaration, so both are declared, side by side, and
nothing is concluded. A grade says if both can be true. The typed
record, its printer, parser and checks are built (PR 714). No writer
puts it in an SBOM yet. Sources: wiring-step-7/agreement-conflict.md,
"Two cases run at site 1" (a scratch case, run at 00c1801);
conflict.md, the `conflict/2` sketch (its values are an illustration).

Time: 1.5 min

## Slide 8: Principles and status

1. One question per facet; facets vary apart.
2. Absent is silent; a source tried and not read leaves a record.
3. Closed lists; a released term is never renamed or reused.

- **On `main`**: content facts, model-file outcomes, project metadata
  output; typed claims in the other areas; the typed conflict record.
- **In review**: output of model readers, dependencies, remote routes;
  the other licence writers.
- **Ruled, not built**: licence output, conflict records in SBOMs, the
  reason class, the final switch, release 0.26.0.

Notes: Three principles carry the model. One question per facet.
Absence is silent, but a source we tried leaves a record. Closed lists:
after the release, a term is never renamed or reused. Now the status.
On main, three areas write the new form: content facts, the outcomes of
model files, and project metadata. The other areas build typed claims
but still print the old words. In review: the output of model readers,
dependencies and remote routes, and the rest of the licence writers.
Decided, not built: licence output, the conflict record in SBOMs, the
reason class, and the final switch. Nothing is released yet. Thank you.

Time: 1.5 min

## Backup slide B1: Who against how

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
declared, but two parties. The last two rows have the same party. The
Hub computed its total, so it is detected. A paper only states it, so
it is declared. Source: README, "Worked examples" and "The model". The
string layout there is an illustration, not output.

## Backup slide B2: Beside a claim: two records

- **Run record** (`run/1`, one per SBOM): the settings in force, and a
  `default` per field. Lookup: own entry, else default, else silent.
- **Conflict record**: several claims for one field; which stood, by
  which `Rule`; a grade, `compatible` or `incompatible`.

Notes: The run record is one per SBOM. It lists the settings in force,
such as the size limits. It can hold a default for a field. Today there
is one default: the hash of a file or a model, which Pitloom measured.
So a reader looks up a field in three steps: the element's own entry;
else the default; else the SBOM says nothing. The conflict record says
which claim stood, and by which rule. The run record is built. The new
conflict record is built in code, but not written to SBOMs yet.
Sources: default-lookup.md, flip-example.md run (iv), conflict.md.

## Backup slide B3: All eight principles

1. One question per facet; no word in two vocabularies; facets vary
   apart.
2. `Asserter`, `Basis` and `Kind` are always written.
3. An entry is about a value the SBOM holds; absent is silent; a source
   tried and not read leaves a record.
4. A reason never travels without its class.
5. Closed lists; a released term is never renamed or reused.
6. No tool or format name in a value; a technique says how, the source
   where.
7. Keys snake_case and singular; values kebab-case.
8. The taxonomy leads; messages follow.

Notes: These are the eight principles of the one-page summary. Each
comes from a rule of the README or a dated ruling. Number two: a
fragment without an asserter is not read as the originator's. Number
three: a field no element carries gets no entry. Number four is ruled
and not built. Number six: the tool goes in its own key. Number eight:
Pitloom's messages bend to the taxonomy, never the other way. Source:
summary.md, "Design principles".

## Backup slide B4: Status by step

| Area (step) | On `main` | In review | Ruled, not built |
| --- | --- | --- | --- |
| Content facts, run record (2) | claim form | - | - |
| Source outcomes (2.4) | a refused model file | - | other areas |
| Model readers (3) | typed claims, same output | output (#717) | 3.4, 3.5 |
| Project metadata (4) | output in the claim form (#707) | - | - |
| Dependencies (5) | typed claims, same output | output (#721) | the rest of 5.2 |
| Remote routes (6) | typed claims, same output | output (#715) | 6.0, 6.3 |
| Licences (7) | typed modules; 7 of 15 writers typed | the other writers (#719) | output (7.2, 7.3) |
| Conflict, other records (8) | escape; `unification/2`; typed `conflict/2`, not written | - | `conflict/2` in SBOMs |
| Final switch, release (9) | three renames; old-form report | - | the switch; 0.26.0 |

Notes: "Typed claims, same output" means the code builds claims in the
new model, but the SBOM still shows the old words. The remote routes
change waits for an offline sweep, a mutation pass and manual checks
before it merges. Step 9 is the final switch: the old form goes, every
version number restarts at 1, and release 0.26.0 is cut. All eighteen
step 9 questions are answered: Q1 to Q16 on main, Q17 and Q18 recorded
in PR 715. A report counts what still uses the old form: 680
references on main at a4b5c845 (PR 716). Source: summary.md, "Status".

## Backup slide B5: Where it sits in SPDX 3

- A JSON statement in an `Annotation`; one line in the element's
  `comment`.
- No new SPDX class or property.
- Gap FG-26: SPDX 3 has a justification only for VEX; nothing says why
  a field is absent, or in what class.

Notes: The taxonomy uses only what SPDX 3 already has. SPDX 3.0.1 has
no property for the provenance of one field of an element. We keep
every such gap in a ledger. Gap FG-26: SPDX has a justification type
only for a vulnerability status, in VEX. Nothing in the core or
software profiles says why a property is absent. The facets are what a
provenance profile would need: that is issue 110. Sources: summary.md;
sbom-format-gaps-provenance.md, FG-26.

## Backup slide B6: How a reader uses it

1. Was this value measured, stated, or guessed? (`Basis`)
2. Whose statement is it: the project's, a third party's, an AI
   agent's? (`Asserter`)
3. Is a missing value unknown, or was a source refused, and why?
   (source outcome, `Reason`)

Notes: First, triage by the information: keep declared and measured
values, review inferred ones. Second, triage by the party: review
values from another party or from an AI agent. Third, a known unknown
that says why. For a content fact, not measured with a reason is the
"unknown" of the CISA 2026 minimum elements. Source: README, "Use cases
the model serves"; basis.md.

## Backup slide B7: Deliberately not in scope

- The lineage of an artefact (base model, training data, a build): that
  is SBOM elements and relationships.
- Signatures and attestations: not recorded; their formats were not
  read.
- A BSI licence stage (original, distribution, effective): deferred.

Notes: This is the provenance of a value, not the lineage of an
artefact. How a model came to exist is written as elements and
relationships, like trainedOn; such a relationship is itself a claim.
Signatures and attestations are not recorded. The licence stage of BSI
TR-03183-2 is deferred, with a reserved place. Sources: README, "The
model"; basis.md, "The name"; conflict.md, "Reserved: stage".

## Backup slide B8: Example D: a value the user typed

Ruled 2026-12-09; in review (PR 715), not on `main`. A Hub model with
no API answer: its name is the id the user typed.

```text
Source: command line | Kind: config | Location: target | Asserter: sbom-author | Basis: declared
```

Notes: When the Hub gives no answer, the only name we have is the one
the user typed. That is a claim too: the SBOM author's, from Pitloom's
own configuration, kind `config`. Through the library the kind is
`caller` and the source is the calling script. This text is from the
tests of PR 715 (a fixture model, `acme/model`), not from a corpus run.
Source: wiring-step-6/claim-form-report.md on the branch of PR 715.

## Likely questions

1. **How does this relate to SPDX 3 fields and to CycloneDX evidence?**
   In SPDX 3 the claims travel in an `Annotation` and the element's
   `comment`, because SPDX 3.0.1 has no property for the provenance of
   one field; the gaps are in a ledger. A draft SSSOM mapping in this
   folder (`mappings/pitloom-provenance.sssom.tsv`, placeholder
   CycloneDX identifiers) relates method classes and basis values to
   CycloneDX `technique` and `confidence`, as read from the 1.7 schema;
   the exact fit is to verify, and Pitloom writes no CycloneDX.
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
   not licence compatibility in the legal sense. The typed record is
   built in code (PR 714); no SBOM holds it yet.
7. **Why a reason class?** A reader can act on six classes (fault,
   limit, policy, denied, reference, unable) without knowing every
   reason, and an older reader that skips a new reason word still
   understands its class. The class is ruled and not built; the names
   were ruled 2026-12-09, recorded in PR 715.
8. **Is there backward compatibility?** No: by the owner's ruling no code
   reads any old form of a provenance annotation; old forms pass a merge
   as text. Every schema version restarts at 1 in the release.
9. **Why is Reason a facet, and not part of Basis?** It answers its own
   question: why is a value missing or partial? And it is written where
   no basis exists: a source outcome has a reason, but no value and so
   no basis. The owner ruled it the sixth facet on 2026-12-09.
10. **What about a value the user typed?** It is a claim of the SBOM
    author: kind `config`, `Asserter: sbom-author`, `Basis: declared`
    (backup B8). Ruled 2026-12-09; in review, PR 715.
11. **How do you know nothing was lost?** A sweep runs the base tree and
    the new tree over the same inputs and compares the SBOMs. Every
    difference must fall in a named class; zero may stay unexplained.
    For project metadata: 89 inputs, 1250 differences, none
    unexplained. A sweep proves only what it recorded: no loss that was
    not ruled, and the same source. The facets themselves are proved by
    tests with literal strings, which fail on the base tree.
12. **What is not done?** The licence output and the conflict record in
    SBOMs; the reason class; the final switch, which removes the old
    form; the release. The remote routes change is held for its sweep,
    a mutation pass and manual checks.

## Not checked

- The CycloneDX facts (answer 1) are as read in
  [vocabularies-considered-sbom.md](vocabularies-considered-sbom.md),
  not read again in the specification.
- Backup B1: the paper example is from the README text, not from a
  measured input; the layout of every new string there is an
  illustration.
- The size figures (answer 2) are from two runs of
  [flip-example.md](wiring-step-2/flip-example.md), one model each.
- Slide 2: each line is as the field notes state it, not run again
  here. Slide 5's two-file case and slide 7's case are scratch inputs,
  not in the repository; their pages give the output, not the input
  files.
- The status of the open pull requests (715, 717, 719, 721) is as their
  branches and the coordinator stated it on 2026-12-09.
