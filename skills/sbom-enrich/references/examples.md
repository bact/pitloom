---
Created: 2026-07-05
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom's `sbom-enrich` skill: copy-paste recipe

Companion to `../SKILL.md`. This recipe is meant to be run as-is or
adapted with minimal edits. Snippets are POSIX shell; on Windows use
`python` or `py` for `python3`, and PowerShell equivalents (PowerShell 5.1
has no `&&`: run the commands one per line).

The scenario: Pitloom's static extraction produced `sbom.spdx3.json` for a
project whose `model.safetensors` has an adjacent `README.md` with YAML
frontmatter (`license: apache-2.0`, `datasets: [imagenet-1k]`) plus prose
stating the model was also evaluated on "imagenet-val" -- a relationship only
the prose states, not the frontmatter. Two enrichment passes run in sequence:
the deterministic `loom enrich` command picks up the frontmatter, then an agent
reads the prose for the `imagenet-val` relationship the frontmatter never
mentioned. The base SBOM came from `loom project . -o sbom.spdx3.json`, without
`--enrich`. With `--enrich` the SBOM already holds the frontmatter's dataset and
licence, so step 1 is skipped: merging its fragment too would duplicate each
dataset and `trainedOn`.

## Contents

- [1. Run the deterministic pass](#1-run-the-deterministic-pass)
- [2. Draft a fragment for what prose adds](#2-draft-a-fragment-for-what-prose-adds)
  - [Licence claims: confirmed or not](#licence-claims-confirmed-or-not)
  - [Interactive example: asking the SBOM author](#interactive-example-asking-the-sbom-author)
  - [Model producer: a typed agent beside the generic `Agent`](#model-producer-a-typed-agent-beside-the-generic-agent)
  - [Adding to a base relationship](#adding-to-a-base-relationship)
- [3. Pre-merge check (mandatory)](#3-pre-merge-check-mandatory)
- [4. Register both fragments](#4-register-both-fragments)
- [5. Re-generate the SBOM](#5-re-generate-the-sbom)
- [6. Post-merge check (mandatory)](#6-post-merge-check-mandatory)
- [7. Report back to the user](#7-report-back-to-the-user)
- [See also](#see-also)

## 1. Run the deterministic pass

```bash
loom enrich model.safetensors --project-dir . -o model.enrich.spdx3.json
```

`--project-dir .` matters here: `sbom.spdx3.json` is a **project-level** SBOM
(from `loom project .`, step 5 below), and a project-level document assigns this
model's `ai_AIPackage` a different id than a standalone `loom model
model.safetensors` run would. Without `--project-dir`, the fragment would
reference an id absent from `sbom.spdx3.json` and the merge in step 5 would fail
(a dangling-reference `WARNING:`, then an `ERROR:` and a non-zero exit). A `loom
model` base cannot be merged into at all (`loom model` ignores registered
fragments, silently): draft, then hand the fragment over unmerged. Pass the same
`--config`, `--id-registry` and `--use-lockfile` as the base run if it used
them. `-o` is always explicit: without it the fragment lands in the current
directory as `<model file name>.enrich.spdx3.json`.

This parses only `README.md`'s YAML frontmatter and writes a standalone
fragment -- no prose reading, no reasoning, no network. The fragment holds the
`imagenet-1k` `dataset_DatasetPackage` with its `trainedOn` relationship, and an
`Annotation` logging every change, the `license` included (the fragment writes
no licence element: for the licence, regenerate the base with `--enrich`
instead of this step). Read it to see what it filled, so step 2 below doesn't
re-propose the same field:

```bash
python3 -c "import json; print(json.load(open('model.enrich.spdx3.json'))['@graph'])"
```

(Standard library only: any Python 3 works, not only Pitloom's own.)

## 2. Draft a fragment for what prose adds

The frontmatter enrichment already covered `datasets:` (and logged `license`);
it never runs on prose, so the "evaluated on imagenet-val" relationship stated
in the README body is still an agent-only finding. A `Relationship` must start
from the model's real id, so first read it from the base SBOM:

```bash
python3 -c "import json,sys; print(*[o['spdxId'] + ' ' + o['name'] for o in json.load(open(sys.argv[1]))['@graph'] if o.get('type') == 'ai_AIPackage'], sep='\n')" sbom.spdx3.json
```

It prints an id and a name for each. Nothing printed: the model is not among the
build's files, so nothing can attach to it; say so and stop. Several: take the
one with this model's name, never a base model's (a fragment that restates the
wrong one renames it, with only an `INFO:`). Put the printed id where
`<AIPackage-spdxId>` appears below.
`fragments/agent-enrichment.spdx3.json`:

```json
{
  "@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld",
  "@graph": [
    {
      "@id": "_:creationinfo-agent",
      "created": "2026-07-05T00:00:00Z",
      "createdBy": [
        "https://spdx.org/spdxdocs/pitloom-agent/SoftwareAgent/agent-01"
      ],
      "specVersion": "3.0.1",
      "type": "CreationInfo"
    },
    {
      "creationInfo": "_:creationinfo-agent",
      "name": "AI coding agent",
      "spdxId": "https://spdx.org/spdxdocs/pitloom-agent/SoftwareAgent/agent-01",
      "type": "SoftwareAgent"
    },
    {
      "creationInfo": "_:creationinfo-agent",
      "comment": "Source: README.md | Kind: card | Asserter: ai-agent | Basis: inferred | Note: name and role from the prose \"Evaluation\" section, not the YAML frontmatter (loom enrich covered that)",
      "dataset_datasetAvailability": "directDownload",
      "dataset_datasetType": ["image"],
      "description": "Evaluation dataset referenced in the project README's prose.",
      "name": "imagenet-val",
      "spdxId": "https://spdx.org/spdxdocs/pitloom-agent/DatasetPackage/imagenet-val-01",
      "type": "dataset_DatasetPackage"
    },
    {
      "creationInfo": "_:creationinfo-agent",
      "comment": "Source: README.md | Kind: card | Asserter: ai-agent | Basis: inferred | Note: the prose \"Evaluation\" section states the model was evaluated on imagenet-val",
      "from": "<AIPackage-spdxId>",
      "relationshipType": "testedOn",
      "spdxId": "https://spdx.org/spdxdocs/pitloom-agent/Relationship/imagenet-val-tested-on-01",
      "to": [
        "https://spdx.org/spdxdocs/pitloom-agent/DatasetPackage/imagenet-val-01"
      ],
      "type": "Relationship"
    }
  ]
}
```

### Licence claims: confirmed or not

Suppose the README's prose contradicted the frontmatter -- `license:
apache-2.0` in frontmatter (the SBOM states it because the base run used
`--enrich`), but the body text says "note: as of v2 this model is actually
MIT-licensed, the header above is stale". The MIT reading is yours, from
prose, so it is not a licence of the model until the SBOM author says so
(`provenance-roles.md`, "A licence"). In an interactive session, show the
licence and the evidence, and ask, for example:

> `README.md`, section "Licence", says: "as of v2 this model is actually
> MIT-licensed, the header above is stale". The header, and the SBOM, say
> `apache-2.0`. Is `MIT` the licence of this model? (yes / no)

**Confirmed.** A licence is a `simplelicensing_LicenseExpression` element
linked to the model by a `hasConcludedLicense` relationship: a pair of
`@graph` entries, with `<AIPackage-spdxId>` filled in as above and your own
name and version in `Tool`:

```json
{
  "creationInfo": "_:creationinfo-agent",
  "comment": "Source: README.md | Kind: card | Asserter: sbom-author | Tool: <agent> <version> | Basis: inferred | Note: confirmed by the SBOM author, overrides apache-2.0 (frontmatter): the README body says MIT as of v2 and the header is stale",
  "simplelicensing_licenseExpression": "MIT",
  "spdxId": "https://spdx.org/spdxdocs/pitloom-agent/LicenseExpression/mit-01",
  "type": "simplelicensing_LicenseExpression"
},
{
  "creationInfo": "_:creationinfo-agent",
  "comment": "Source: README.md | Kind: card | Asserter: sbom-author | Tool: <agent> <version> | Basis: inferred | Note: confirmed by the SBOM author, overrides apache-2.0 (frontmatter): the README body says MIT as of v2 and the header is stale",
  "from": "<AIPackage-spdxId>",
  "relationshipType": "hasConcludedLicense",
  "spdxId": "https://spdx.org/spdxdocs/pitloom-agent/Relationship/mit-concluded-01",
  "to": ["https://spdx.org/spdxdocs/pitloom-agent/LicenseExpression/mit-01"],
  "type": "Relationship"
}
```

The base's `hasDeclaredLicense` to `apache-2.0` stays: it is what the model's
own card states.

On the project's main package or a dependency, Pitloom may already have a
`hasConcludedLicense` of its own. A confirmed fragment that concludes another
licence replaces it, with `INFO: Merge: ELEMENT=<spdx-id>: licence concluded
by Pitloom replaced by a fragment's; kept <kept>, dropped <dropped>
[generated-value-conflict]`. Report that line: which licence was kept and which
was dropped.

**Not confirmed, or no one to ask.** Write no licence element and no
relationship. Restate the model with its base `spdxId` and `name`, copied
exactly (here `probe-net`), and put the claim on a
`Metadata provenance/2: license:` line:

```json
{
  "creationInfo": "_:creationinfo-agent",
  "comment": "Metadata provenance/2: license: Source: README.md | Kind: card | Asserter: ai-agent | Tool: <agent> <version> | Basis: inferred | Value: MIT | Note: not confirmed, contradicts apache-2.0 (frontmatter): the README body says MIT as of v2 and the header is stale",
  "name": "probe-net",
  "spdxId": "<AIPackage-spdxId>",
  "type": "ai_AIPackage"
}
```

Restate the model only once in a fragment: of two objects with one `spdxId` the
second is lost, silently. To add an `originatedBy` too (below), put it in this
object, and its claim string first in the same `comment`, then `\n`, then the
`Metadata provenance/2:` line.

The merge appends that line to the model's `comment`. Put no `;` in it: `;`
separates the entries of such a line. In the final report give the licence
found, its evidence and that it is not recorded as the model's licence.

The same holds when the SBOM states no licence at all, and for a package or a
dataset (restate it with its own `type`).

A licence relationship accepts only these ends: `from` a
`software_SoftwareArtifact` (package, file or snippet), `to` a
`simplelicensing_AnyLicenseInfo` or one of its subclasses, such as the
`LicenseExpression` above. Text
that is no SPDX expression is not a `to` itself: put it in a
`simplelicensing_SimpleLicensingText` and point the relationship at a
`LicenseExpression` whose `simplelicensing_licenseExpression` is one
`LicenseRef-...` and whose `simplelicensing_customIdToUri` maps that key to the
text element's `spdxId`.

The merge enforces this. A wrong end logs one of `WARNING: RELATIONSHIP=<name>:
a licence relationship goes to <target>, which is not an AnyLicenseInfo; point
it at a LicenseExpression [license-relationship-invalid]` or `WARNING:
RELATIONSHIP=<name>: a licence relationship starts at <target>, which is not a
package, file or snippet; start it at one [license-relationship-invalid]`, then
`ERROR: loom <command>: Fragment merge left a licence relationship of the wrong
type; fix the fragment [license-relationship-invalid]` (the command is the one
running the merge: `loom project` here, `loom merge` for a direct merge). Fix the fragment you drafted;
regenerating the base does not help.

If the base already has an `MIT` expression, the merge keeps the base's
element (an `Annotation` records the unification), so the note survives on the
relationship's `comment`, not the shared licence.

### Interactive example: asking the SBOM author

Say neither frontmatter nor prose says what the model was actually
*trained* on -- only what it was evaluated on. In an interactive session,
the agent asks the SBOM author directly, and marks the answer
`sbom-author`, not `ai-agent` -- the agent didn't derive this, it
was told. Two more `@graph` entries (a dataset and the `trainedOn`
relationship to it):

```json
{
  "creationInfo": "_:creationinfo-agent",
  "comment": "Source: SBOM author | Kind: session | Asserter: sbom-author | Basis: declared | Note: fine-tuned on an internal, unpublished dataset that no project file describes",
  "dataset_datasetType": ["other"],
  "description": "Training dataset per the SBOM author, not documented in any project file.",
  "name": "internal-finetune-set",
  "spdxId": "https://spdx.org/spdxdocs/pitloom-agent/DatasetPackage/internal-finetune-set-01",
  "type": "dataset_DatasetPackage"
},
{
  "creationInfo": "_:creationinfo-agent",
  "comment": "Source: SBOM author | Kind: session | Asserter: sbom-author | Basis: declared | Note: same answer",
  "from": "<AIPackage-spdxId>",
  "relationshipType": "trainedOn",
  "spdxId": "https://spdx.org/spdxdocs/pitloom-agent/Relationship/internal-finetune-set-trained-on-01",
  "to": [
    "https://spdx.org/spdxdocs/pitloom-agent/DatasetPackage/internal-finetune-set-01"
  ],
  "type": "Relationship"
}
```

Skip this kind of question entirely in a non-interactive run -- there is
no one to answer it.

### Model producer: a typed agent beside the generic `Agent`

Pitloom records a model's producer as a generic `Agent` (name only) in
the `ai_AIPackage`'s `originatedBy`, never as a `Person` or `Organization`
(see `minimum-elements-g7.md`, "Model producer"). When the model card says
which it is, or names a producer the file does not, add the typed agent
and restate the package with its base `spdxId` and `name`, copied exactly
(here `probe-net`):

```json
{
  "creationInfo": "_:creationinfo-agent",
  "comment": "Source: README.md | Kind: card | Asserter: ai-agent | Basis: inferred | Note: the \"Model details\" section calls Acme Labs a company",
  "name": "Acme Labs",
  "spdxId": "https://spdx.org/spdxdocs/pitloom-agent/Organization/acme-labs-01",
  "type": "Organization"
},
{
  "creationInfo": "_:creationinfo-agent",
  "comment": "Source: README.md | Kind: card | Asserter: ai-agent | Basis: inferred | Note: originatedBy added from the model card",
  "name": "probe-net",
  "originatedBy": [
    "https://spdx.org/spdxdocs/pitloom-agent/Organization/acme-labs-01"
  ],
  "spdxId": "<AIPackage-spdxId>",
  "type": "ai_AIPackage"
}
```

What the merge does (checked with `loom project` on a fragment like
this):

- `originatedBy` is a union: the base's generic `Agent` named `Acme Labs`
  stays, and the `Organization` follows it. A fragment cannot remove or
  retype it. Giving the `Organization` the generic `Agent`'s `spdxId`
  does not replace it either: `WARNING: Merge: ELEMENT=<spdx-id>: id held by a
  'Agent', also wanted by a 'Organization'; both kept, the later is
  now <new-id> [fragment-id-conflict]`. Give the typed agent its own id, and
  say in the final report that both are listed: the `Agent` is the name the file
  states, the typed one your reading of the card. An ONNX `model_author` such
  as `Doe, Jane` is two `Agent`s (the format's list is split on commas); add
  `Jane Doe` as a `Person` the same way and report the split.
- `name` on a restated package: the base's wins with `WARNING: Merge:
  ELEMENT=<spdx-id>: name differs; kept <kept>, dropped <dropped>
  [fragment-conflict]`, except on the project's own model, which takes the
  fragment's name (`INFO: Merge: ELEMENT=<spdx-id>: name replaced by the one
  the fragments agree on; kept <kept>, dropped <dropped>
  [generated-value-conflict]`). Restate the base's name exactly unless
  renaming the model is the point.
- `suppliedBy` (one value) is taken from the fragment: Pitloom sets none on
  a model it read from a file, and a Hugging Face base is never merged
  into. Set it only for a distributor the card or the user names.
- A `parameters` entry in the package's `ai_hyperparameter` (a count the card
  states) is added only where the base has none; a base entry with another value
  wins, with `WARNING: Merge: ELEMENT=<spdx-id>:
  ai_hyperparameter key <entry-key> differs; kept <kept>, dropped <dropped>
  [fragment-conflict]` (the same for any `ai_hyperparameter`/`ai_metric` key).
  The merge adds Pitloom's count note itself: do not type it into the
  `comment`; say in the package's own provenance `comment` that the entry is
  the card's figure, not a sum of tensor elements. A `comment` on a restated package is appended to the base's after
  a `;` and a space, or on a new line when either side's adjoining line is a
  claim string, a `Metadata provenance:` or `Metadata provenance/2:` line.
- A restated `spdxId` the base no longer has (the source changed after the
  fragment was drafted) adds a second `ai_AIPackage`, with no warning, and
  the result still validates. Before registering the fragment, list its
  `ai_AIPackage` ids that the base lacks; an id printed means regenerate
  the base and redraft (a base may hold two models of one name, so do not
  compare names):

```bash
python3 -c "import json,sys; ids=lambda p:{o['spdxId'] for o in json.load(open(p))['@graph'] if o.get('type')=='ai_AIPackage'}; [print(i) for i in sorted(ids(sys.argv[2])-ids(sys.argv[1]))]" sbom.spdx3.json fragments/agent-enrichment.spdx3.json
```

Notes:

- `comment` on the inferred element carries the required claim string, with a
  short `Note:` on how the value was derived. Most examples leave `Tool` out;
  add your own `Tool: <agent> <version>` when you know it.
- Only include elements/fields the agent actually inferred -- do not
  restate what Pitloom already extracted.
- IDs (`spdxId`) must be unique; namespacing them under a distinct path
  (e.g. `.../pitloom-agent/...`) avoids collisions with the main SBOM.

### Adding to a base relationship

To add to a relationship the base SBOM already has (a `comment` on its
`descendantOf`), restate it: the same `from`, `relationshipType` and `to`
(and `scope`), with an id of your own. Not the base's id: under it a second
`completeness` or time is a `fragment-conflict` and dropped. The merge keeps
one relationship with both comments. Not for `relationshipType` `other`: a
property (comment, name, description, summary, `externalRef`, ...) or an
`Annotation` that differs makes it a second relationship, and one that has none
of these always is. To add to it, restate it under the base's own id.

## 3. Pre-merge check (mandatory)

Read both fragments -- `model.enrich.spdx3.json` from step 1 and
`fragments/agent-enrichment.spdx3.json` from step 2 -- with the SPDX 3
JSON-LD deserialiser `merge_fragments()` itself uses, as `../SKILL.md`'s
step 7 describes: run the one-line snippet in `pre-merge-check.md` (with the
interpreter Pitloom is installed in; `uvx --from "pitloom>=0.25.2" python` for
a `uvx` run) on those two files. Exit 0 is a pass.

Do not run `loom fragment validate` on a fragment: it names the base
SBOM's ids without an `ExternalMap`, so it usually fails SHACL on its own, even
when correct. The merged SBOM is validated in step 6.

## 4. Register both fragments

In the project's `pyproject.toml` (list only fragments that exist: a `required`
one that does not fails the run):

```toml
[tool.pitloom.fragment]
files = [
  { path = "model.enrich.spdx3.json", required = true },
  { path = "fragments/agent-enrichment.spdx3.json", required = true },
]
```

- A `[tool.pitloom.fragment]` table already there: add your entries to its
  `files`. A second table of the name is a TOML error.
- A base run with `--config FILE` does not read the project's own
  `[tool.pitloom]`: register in `FILE`, each `path` relative to `FILE`'s
  directory. Fragments registered in `pyproject.toml` are then left out,
  silently.
- Keep the fragments out of the folders the wheel packages: a new file there
  changes the base's ids and the merge fails (`dangling-references.md`).

`required = true` makes a missing or unparsable fragment fail the run
(`ERROR: loom <command>: <number> required SBOM fragment(s) not merged: <files>;
fix each as its WARNING says [fragment-missing]`) instead of being skipped with a
`WARNING:` that ends `; not merged`. Check the registration from the
project directory (it reads `pyproject.toml` only, not a `--config` file):
`loom fragment list` prints one `PATH=... DESCRIBES=...
REQUIRED=... EXISTS=... ELEMENTS=... SHA256=... MODIFIED=... SAME_DOCUMENT=...`
line per registered fragment
(`EXISTS=false` is a wrong path; none registered is `INFO: fragment list: no
fragments configured`; a fragment the merge would leave out gets the merge's
own `WARNING:`).

## 5. Re-generate the SBOM

Re-run the exact command that produced the base SBOM (same target, `-o`
and flags):

```bash
loom project . -o sbom.spdx3.json
```

Exit 1 with `[reference-not-found]`: nothing is written, and the file at `-o` is
still the old one; follow `dangling-references.md`.

The merged output now contains the `imagenet-1k` dataset and `trainedOn`
relationship from `loom enrich`, and the `imagenet-val` `dataset_DatasetPackage`
element and `testedOn` relationship the agent inferred, alongside everything
Pitloom extracted directly. Each carries its provenance: the deterministic ones
a `pitloom.enrich.readme` tool and an enrichment `Annotation`, the
agent-inferred ones their `comment`.

## 6. Post-merge check (mandatory)

Use the `sbom-validate` skill on `sbom.spdx3.json` -- this catches
SPDX-shape/SHACL problems (e.g. a missing required property or the wrong
relationship type) that plain JSON-syntax validity would miss. Minimal fallback:
`pip install "pitloom[validate]>=0.25.2"` then
`loom fragment validate sbom.spdx3.json`.

## 7. Report back to the user

Summarise what came from which pass (e.g. "`loom enrich` added the `imagenet-1k`
training dataset from the README's frontmatter; separately, I added an
`imagenet-val` dataset reference based on the README's prose 'Evaluation'
section -- please review before treating this as authoritative"). If any value
was overridden, or a licence is left unconfirmed (see "Licence claims"
above), name it explicitly. Never
present agent-inferred fragment content as if it were Pitloom's own extraction.

## See also

- `../SKILL.md` -- operating instructions for this skill.
  <https://github.com/bact/pitloom/blob/main/skills/sbom-enrich/SKILL.md>
- The sibling `sbom-generate` skill -- generates the base SBOM this
  recipe enriches.
  <https://github.com/bact/pitloom/blob/main/skills/sbom-generate/SKILL.md>
- The sibling `sbom-validate` skill -- used for the mandatory post-merge
  check above.
  <https://github.com/bact/pitloom/blob/main/skills/sbom-validate/SKILL.md>
- <https://bact.github.io/pitloom/cli/#enrich-an-sbom> and
  <https://bact.github.io/pitloom/configuration/> -- `loom enrich`, and the
  `enrich` and `[tool.pitloom.fragment]` settings.
- `docs/resources.md` -- SPDX 3 spec, ontology, and JSON Schema links.
  <https://bact.github.io/pitloom/resources/>
