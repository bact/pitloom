---
Created: 2026-12-05
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Talk: the provenance taxonomy of Pitloom

See also: [summary.md](summary.md) (the model on one page),
[README.md](README.md) (the full model: rules, keys, examples),
[talk-questions.md](talk-questions.md) (likely questions and answers),
[sbom-generator-field-notes](../../implementation/sbom-generator-field-notes/README.md)
(some problems of slides 2a and 2b).

20 minutes: 12 of talk, 8 of questions. With 2a and 2b, 9 slides:
0.5, 1.25, 1.25, 1.5, 1.5, 2, 2, 1, 1 minutes. With 2a alone, 8 slides:
0.5, 1.5, 1.5, 1.5, 2, 2, 1.5, 1.5. Each line of 2a and 2b has a source
tag; the benchmark SBOM-MinBench has releases 0.1 (640 entries) and 0.2
(5,773 subjects): 2a uses only 0.2, 2b only 0.1. Backups B1 to B8 are
for questions. The talk goes from the problems Pitloom met to three
real cases: input, decision, output, each copied from a named page or
fixture. "Cut" or "wrapped" marks a block cut with `...` or broken into
lines; the full text is on the named page. **Superseded (2026-12-29):**
the status here is of 2026-12-09. Since then conflict records are written,
the reason class too, every marker is at 1, and nothing reads the old form
([removal](wiring-step-9/removal.md)). Redo slides 7, 8 and B4 first.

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

## Slide 2a: What goes wrong when you fill an SBOM

In AI model files:

- Nothing is stated: 450 of 1,744 Safetensors files carry no metadata at all. [benchmark 0.2, probe]
- Stated, but not what the field means: all 343 ONNX files are named by a tool default. [benchmark 0.2, probe]
- Someone else computed it: the Hub says 9.24 billion parameters; the file stores 2.03 billion. [paper]
- Two sources, two answers: the organisation in a GGUF file is not the repository owner in 891 of 895. [benchmark 0.2, probe]
- We could not, or would not, read it: 81 GGUF files over the safe limit; a 308-byte test file drove a loader past 5 GB. [benchmark 0.2, probe; paper]

Each needs a different answer in the record.

Notes: An SBOM looks like a list of facts. But each fact is a decision,
and the input is often poor. These five come from real files. First,
nothing is stated: 450 Safetensors files have no metadata, and 1,168
more state only their format. Second, something is stated, but it means
something else: every ONNX file we read is named `main_graph` (276),
`torch_jit` (55) or `merged` (12), the defaults of the export tools. In
one SBOM two different models were both called `torch-jit-export`.
Third, someone else computed it: for a 4-bit model the Hub counts each
packed integer as eight weights. Fourth, two sources name two parties:
the file often names the maker of an original or base model; the Hub
names the account that uploads the file.
The most frequent value is `Unsloth`. Fifth, we could not or would not
read it. Pitloom 0.24.0 refused 81 Gemma 4 GGUF headers over its limit
of 1,000,000 elements, so it read no header field (fixed in 0.25.0,
#517). And a 308-byte fastText file, a test file we built, drove the
native loader past 5 GB. We built such files to test; we did not meet
them in the wild. One more honest fact: licence conflicts are rare,
1 subject in 5,773 (benchmark 0.2, data card status table).

The answer per line, as a taxonomy page backs it: (1) silence: an
`unavailable` source leaves no record (basis.md, "Outcome of a
source"; value strength `absent`, value-strength.md); (2) source and
location: the claim names the file and the key; dropping a known
default is the reader's job, not provenance's; (3) `Asserter:
other-party`, `Basis: detected` (README, worked example "Parameter
total the Hub reports"); (4) two claims, each with its source, and a
conflict record where both are for one field (conflict.md); (5) a
source outcome with a reason (basis.md, "Outcome of a source";
reason.md; #705).

Sources: SBOM-MinBench `docs/data-card-probes.md`, "Model-file
headers" (release 0.2, Pitloom 0.24.0 readers), findings 1, 3, 6 and
"Limits" (1, 2, 4, the 81 files); its `docs/data-card.md` status table
(release 0.2: conflicts); field notes, model-file-metadata.md
(`torch-jit-export`); the paper draft, "Storage, not the model" (3) and
"The file gives identity but must be parsed" (the 308-byte file).

Time: 1.25 min (1.5 without slide 2b)

## Slide 2b: And in ordinary packages too

Skippable: the talk loses no step of its argument without it.

- A placeholder written as a value: a card's `N/A` became a licence; 95 of 1,733 licence strings are empty or placeholders. [field notes; benchmark 0.1]
- Wrong identity from a lookup by name: every setuptools 82-84 wheel was reported as `zipp 3.23.0`. [field notes]
- A stand-in taken for the content: an unpulled Git LFS pointer recorded as the licence text. [field notes]
- Changed on the way: 379 of 1,627 licence values were respelled. [benchmark 0.1]
- A library's default read as the file's value: fastText trained with `lr` 0.77 reads back 0.05. [field notes; paper]
- Agreement that is only a copy: 465 of 535 licence answers (87%) rest on one origin. [benchmark 0.1]

Three have an answer in the record; three need a better reader or more independent sources.

Notes: The same happens in ordinary packages. A placeholder like `N/A`
is not a licence. A wheel reader took the metadata of a library
vendored inside setuptools; and a dependency given as `name @ URL` once
took the licence PyPI has for that name. A Git LFS pointer file, not
pulled, was read as the licence. Many licence values need respelling
before they are identifiers. A fastText loader returns its own default
learning rate, not the one the model was trained with. And when two
registries agree, often one only copies the other.

The answer per line: (1) value strength `placeholder`
(value-strength.md); (2) not solved by provenance: the reader must take
the wheel's own metadata (fixed in the reader); (3) `Kind: pointer`
(source.md) and the reason `lfs-pointer` (reason.md); (4) `Change:
respelled` (change.md); (5) not solved by provenance: a reader records
what the file stores; (6) not solved by provenance: it needs
independent sources.

Sources: field notes: model-file-metadata.md (1, 5),
name-keyed-lookups-and-direct-references.md (2),
post-publish-verification-of-a-release.md section 2 (3);
ai-model-scan-security-lessons-transparency-and-correctness.md (2); the
paper draft, "The library's default, not the file's value" (5);
SBOM-MinBench `paper/numbers.tex`, release 0.1 (640 entries):
`nLicEmptyOrPlaceholder` (1), `nTrailRespelled` (4), `nLicenseOneOrigin`
465 and `nLicenseMultiOrigin` 70 (6).

Time: 1.25 min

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
parameter_count: ... | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: declared
```

Notes: A value is now a claim: one value for one field of one element.
Six facets describe it. Each answers one question, with one closed
list. Reason is the sixth facet: the owner ruled it today. Asserter,
Basis and Kind are always written. The same parameter count now says:
the SBOM tool derived it, by a sum of the tensor elements, and it rests
on the shapes the file declares. A claim is written twice by default: as
JSON in an SPDX Annotation, and one line in the element's comment. The six reason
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

**Ruled shape** (`conflict/2`, at 1 since step 14.6; built in code, #714; not written yet;
cut from a design sketch):

```text
{"value": "MIT", "status": "coexisting", "slot": "license_declared", "asserter": "originator", ...}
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

Time: 1 min (1.5 without slide 2b)

## Slide 8: Principles and status

1. One question per facet; facets vary apart.
2. Absent is silent; a source tried and not read leaves a record.
3. Closed lists; a released term is never renamed or reused.

- **On `main`**: output of content facts, model files, project metadata,
  dependencies, remote routes (the last two in part); most licence
  writers typed; typed conflict records, not written yet.
- **Left**: a Git address's commit and ref; the attribution text.
- **Ruled, not built**: licence output, conflict records in SBOMs, the
  reason class, the final switch, release 0.26.0.

Notes: Three principles carry the model. One question per facet.
Absence is silent, but a source we tried leaves a record. Closed lists:
after the release, a term is never renamed or reused. Now the status.
On main, five areas write the new form: content facts, model files,
project metadata, dependencies and remote routes, the last two in part.
Licences and conflicts build typed claims but still print the old words.
Left in those areas: a Git address's commit and the attribution text.
Decided, not built: licence output, the conflict record in SBOMs, the
reason class, and the final switch. Nothing is released yet. Thank you.

Time: 1 min (1.5 without slide 2b)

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

| Area (step) | On `main` | Ruled, not built |
| --- | --- | --- |
| Content facts, run record (2) | claim form | - |
| Source outcomes (2.4) | model files; a lock entry; the Hub route | other areas |
| Model readers (3) | output (#717, #726, #728) | - |
| Project metadata (4) | output in the claim form (#707) | - |
| Dependencies (5) | output, in part (#721) | the rest of 5.2 |
| Remote routes (6) | sweep drivers (#724); output, in part (#715); 6.3 | - |
| Licences (7) | most writers typed, same output (#709, #719) | output (7.2, 7.3) |
| Conflict, other records (8) | escape; `unification/2`; typed `conflict/2`, typed records (#725, #731), not written | `conflict/2` in SBOMs |
| Final switch, release (9) | three renames; old-form report; schema generator (#723) | the switch; 0.26.0 |

Notes: "Typed claims, same output" means the code builds claims in the
new model, but the SBOM still shows the old words. Licences and the
conflict record are the areas still at that stage. Step 9 is the final
switch: the old form goes, every version number restarts at 1, and
release 0.26.0 is cut. All nineteen step 9 questions are answered,
Q19 on 2026-12-21. A report counts what still uses the old form: 680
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

Ruled 2026-12-09; on `main` since #715. A Hub model with
no API answer: its name is the id the user typed.

```text
Source: command line | Kind: config | Location: target | Asserter: sbom-author | Basis: declared
```

Notes: When the Hub gives no answer, the only name we have is the one
the user typed. That is a claim too: the SBOM author's, from Pitloom's
own configuration, kind `config`. Through the library the kind is
`caller` and the source is the calling script. This text is from the
tests of PR 715 (a fixture model, `acme/model`), not from a corpus run.
Source: wiring-step-6/claim-form-report.md (#715).

## Not checked

- Slides 2a and 2b: each number was found by `grep` in the named file
  on 2026-12-09 and not computed again here. The benchmark's numbers
  are of its repository as read that day (`sbomminbench-private`), the
  paper's of `llmsc2027-model-file-metadata.tex` in the paper repository.
- Backup B1: the strings of the README worked examples are illustrations.
- Slide 5's two-file case and slide 7's case are scratch inputs, not in
  the repository; their pages give the output, not the input files.
- Status: as `git log` on `main` at c6f17f99 shows it.
