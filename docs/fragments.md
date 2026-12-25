---
Created: 2026-10-04
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# SBOM fragments

See also: [Command line](cli.md) for every other subcommand, and
[Configuration](configuration.md) for `[tool.pitloom.fragment]`.

A fragment is an SPDX 3 JSON-LD document that adds to an SBOM: an
enrichment (`loom enrich`), a training run (`pitloom.loom`), or one you
write. A project merges the fragments its `[tool.pitloom.fragment]` lists;
`loom merge` merges a directory of them into a document of their own.

## Merge fragments

```bash
loom merge .spdx3-fragments/ -o combined.spdx3.json
```

Merges every `*.json` file directly in the directory, in file-name order,
into one SPDX 3 document: one `SpdxDocument` with `profileConformance`
(the profiles its elements use, plus those each fragment's document
declared), an `import` entry per fragment document, rooted at what each
fragment's own `SpdxDocument`/`Sbom` rooted. Its id derives from the
fragments' names and content, not the directory, and `created` is
`SOURCE_DATE_EPOCH`, else the latest `created` of the fragments, never
the current time: the same fragments give the same bytes. The Python API is
`pitloom.assemble.generate_merged_sbom()`.

Equal elements unify, here and in a project build with
`[tool.pitloom.fragment]`: the same `spdxId` and type, the same SHA-256 and
type (files, packages, datasets), the same agent or tool, and the
same licence -- an expression or a text with the same canonical value, so
`mit` and `MIT` are one element, while an expression and a text stay two; an
expression also with the same `customIdToUri` for the references it uses.
Elements are never unified by name alone. The earlier one is kept (the
project's own, then the earlier fragment, by file name for `loom merge`),
except that for equal SHA-256 the registry-pinned `spdxId` wins: the one whose
namespace the most inputs (the project and fragments) use, since a minted
id's namespace belongs to its one fragment. A tie keeps the earlier. An
`Annotation` records each unification: a JSON statement of schema `https://bact.github.io/pitloom/provenance/unification/2` on the kept element, with `criterion` (why they are one), `unified` (the ids dropped) and `fragment` (the paths, as configured, of the fragments they came from), both lists sorted. The run records fold as [the run record](metadata-provenance-run-record.md#the-run-record) says: records equal, their scope aside, become one, a differing one stays with its scope, an element that differing ones reach leaves the scope of each (`INFO:` with `[fragment-conflict/run-record]`), and an element from a fragment with no record gets no default. A run record is checked when its fragment is opened, and
it reaches only the elements of that fragment. A record that is not well
formed (an unknown key, a wrong value, a known default that breaks its rules, an old
plural key, no `scope`) is not adopted, and a `fields/2` statement with a key
its schema lacks is unreadable (no entry is read from it); each gives a
`WARNING:` with `[fragment-invalid/provenance]`. A setting this version does
not know is kept as written when its name is snake_case (at most 64
characters) and its value printable text (at most 2048), with
`INFO: Merge: FILE=<file> ELEMENT=<spdx-id>: run record adopted; kept as written <number> setting(s) this version does not know: <entries> [fragment-unsupported/setting]`.
So is [a word this version does not know](#from-a-later-pitloom). A valid record whose scope
reaches none of its fragment's hashed files or models, those with no entry of their hashes (an empty scope, or one
naming only packages) is adopted, but warned the same way when no record of
the fragment reaches one. Every such line
names the fragment's file (`FILE=`) before `ELEMENT=`. A kept licence keeps its own `name`
and `comment`. Fields merge into the kept element: lists as a union,
`ai_hyperparameter` and `ai_metric` entries by key (a missing value is
filled, a differing one is dropped with a
`WARNING: Merge: ELEMENT=<spdx-id>: <property> key <entry-key> differs; kept <kept>, dropped <dropped> [fragment-conflict]`),
a `comment` appended after `; `, or on a new line when either
side's adjoining line is a claim string, a `Metadata provenance:` or
`Metadata provenance/2:` line, and any other field
keeps the kept element's value (an empty one takes the fragment's), with a
`WARNING: Merge: ELEMENT=<spdx-id>: <property> differs; kept <kept>, dropped <dropped> [fragment-conflict]`
naming the dropped one. A value is cut to its first 120 characters in the line.
A [conflict record](#a-field-two-files-state-differently) on the element lists
each value whole, but for a placeholder such as `UNKNOWN`.

### From a later Pitloom

A merge keeps [a word it does not know](fragments-later-pitloom.md#a-word-of-a-later-pitloom)
and leaves out [a default it does not know](fragments-later-pitloom.md#a-default-of-a-later-pitloom).

### A field two files state differently

Each such field of an element has one `conflict` Annotation (`conflict/2`),
stated by the merged document. Here the project's version is `1.0`, and two
fragments state `1.1` and `2.0`:

```json
{
  "candidate": [
    {"slot": "version", "status": "selected", "value": "1.0"},
    {"fragment": "sbom/a.spdx3.json", "kind": "fragment", "source": "a.spdx3.json",
     "status": "passed-over", "value": "1.1"},
    {"asserter": "originator", "basis": "declared", "fragment": "sbom/b.spdx3.json",
     "kind": "manifest", "location": "project.version",
     "source": "pyproject.toml", "status": "passed-over", "value": "2.0"}
  ],
  "field": "version",
  "kind": "conflict",
  "rule": {"version": "source-order"},
  "schema": "https://bact.github.io/pitloom/provenance/conflict/2"
}
```

- `fragment` is the path of the file that states the value, as configured (in
  `loom merge`, below its directory). The value of the document merged into has
  none. A record passes a later merge as it is when that adds nothing: a
  candidate with none is then of the document of the merge that made it.
- Of two files that state one value, the candidate is the first that also says
  who states it, else the first.
- A candidate with an `asserter` quotes the claim its file states of the value.
  One with none is a value whose file does not say who states it under the
  record's `field`: as the project's own version at `detail = "minimal"`.
  Pitloom assumes nobody.
- `rule` is `source-order` when the project's own value stands, or the
  fragment configured first; `tie-break` when two files of `loom merge` differ,
  which only the order of their names puts in turn. Neither says that the value
  is right.
- `field` is the name a provenance entry of the property has: `version` for
  `software_packageVersion`, `copyright_text` for `software_copyrightText`.
  A project's download location (`download_url`) and home page
  (`home_page_url`) have an [entry of another
  name](metadata-provenance-project.md), `project_url.<label>`. So such a
  value of an SBOM Pitloom made of a project has no `asserter` here.
  An entry of `ai_hyperparameter` or `ai_metric` has a record of its own:
  `hyperparameter.<key>`, `metric.<key>`.
- `UNKNOWN`, `NOASSERTION` and `noAssertion` state nothing and are no
  candidate; of a dataset, nor are `unknown` and `N/A`, in any case. When the element keeps one, no candidate is `selected`, and there
  is no `rule`. A value alone beside one has no record.
- A credential in a value is masked, in the record and wherever the SBOM has
  that value. Two values that differ in it alone look alike in the record.
- A value that is an element (`supplied_by`) is its id in the merged SBOM.

Merging an SBOM again, in any order, keeps one record of a field: the one it
has when it learns nothing new, else a new one with every value. A record a
build made of its own sources (no candidate has a `fragment`) stays as it is
beside it, and may select another value than the element now has.

### Annotations and provenance of one element

Two `Annotation`s of one id are one when they are about the same element and say the same (the same text or JSON, or a `fields` statement in both versions, below). Else both stay, the later under a new number: two SBOMs of one document id, such as a project's from before and after `git lfs pull`, may number their `Annotation`s differently. When a number is shared like that, an `Annotation` the later SBOM repeats exactly (the same `createdBy` too) under another number is kept once, except one about the project's own AI model, which stays as its fragment's own. An SBOM whose `Annotation` ids do not name their kind (`Annotation-1`, not `Annotation-fields-1`; Pitloom before 0.26.0) may share no number with a newer one, so the merge may hold a record twice: generate the older SBOM again. Two different claims of one field both stay, as in a merged comment, one of a value the merge dropped too; the value's own `[fragment-conflict]` line says which was kept.

An element can come from a fragment that holds its content facts in the older strings (`fields/1`) and from one that holds them as claims (`fields/2`). The merge keeps one form per element, without loss: the `fields/2` statement stays when it names every field the `fields/1` one names, its legacy entries equal them, and each of its claims states the same fact as the older entry of its field (the same source, and the older `Method` and `Evidence` words fit the claim); otherwise both statements stay. For a project's main package the claims are read through the new names (`author` for `authors`, `project_url.<label>` for `urls`) and labels (`PKG-INFO` in its archive for `sdist PKG-INFO`), and an older entry of a field Pitloom no longer writes (`readme`, `keywords`, `requires_python`) is not a loss. In the merged comment, an older entry goes only when a claim of its field states the same fact; an entry of a field Pitloom no longer writes goes from either line of the comment of an element two fragments hold, whichever holds the comment; a duplicate entry is kept once, and two different claims of one field both stay.

A value Pitloom generated for the project's own AI model from its file's
format, not read from it, is the other exception: the `description` of a
CRFsuite model built from its labels, the `domain` of a fastText model, the
outputs a format fixes (their claim's technique is `label-summary`
or `format-implied`). A fragment's different value for that property
replaces it, with one `INFO: Merge: ELEMENT=<spdx-id>: <property> generated from the model file replaced by a fragment's; kept <kept>, dropped <dropped> [generated-value-conflict]`,
and the property's provenance is dropped, with what a fragment that restated
the generated value says of it; a claim of the property in an
`Annotation` shared with a fragment that states it there too, and did not
restate that value, stays as that fragment's. A property whose provenance says it
was not measured, and that a fragment now gives a value, drops that entry with
one `INFO: Merge: ELEMENT=<spdx-id>: <property> now holds a value; dropped its not-measured provenance of <provenance-field> [generated-value-conflict]`. The first fragment that gives one wins; a later fragment's value
conflicts with it as above. Either provenance form (`annotation`, `comment`,
`both`) says a value was generated. The value is replaced, not merged: a
generated `domain` is not unioned with the fragment's, and the text of the
input/output description is replaced whole, the model's inputs with its
outputs. An empty fragment value replaces nothing, and neither does the same
value in another spelling (a list in another order, JSON text with other
spacing), also when a later fragment says again what was replaced, whatever
the order of the fragments. Two values (fragment against fragment, or against
the base) that are the same JSON object or array in other spacing, key order
or escape spelling (`"\u0041"` and `"A"`) do not conflict, for a text property
such as the input/output description: the first one's spelling stays. Text
that is not an object or array is compared as text, a float as its text (`1E2`
and `1e2` differ), and an integer past Python's integer-conversion limit (4300
digits by default) is not folded. This applies to a text property merged field
by field, not to lists (items are compared as text), a comment (joined) or a
model's name (a fragment's name that differs replaces it). The input/output
text counts as generated when the provenance of its JSON keys `input` and
`output` (the provenance keys of the same names) says they are; any
other key in it (an intended use) is replaced with it. Every AI model of the project SBOM
with generated provenance is covered: in `loom merge` there is no base
document, a model that `loom model` generated is an earlier fragment's, and
the earlier file's value wins as for any other field.

The `name` of the project's own AI model is the exception: fragments that
unify with it and agree on another name, as `loom.set_model(name,
path=...)` declares, rename it. One `INFO: Merge: ELEMENT=<spdx-id>: name replaced by the one the fragments agree on; kept <kept>, dropped <dropped> [generated-value-conflict]`
names both names, and the project's provenance record of the old name is
dropped; the `spdxId` and the registry key stay the model file's. Fragments
giving it two names keep the project's name, with a `fragment-conflict`
`WARNING:` (`name differs`, as above) per other name, whatever their order. `loom merge` has no project document, so there the
earlier fragment's name is kept.

A `loom enrich` fragment names a base model of its model by a package of its
own; the merge joins it to the one the SBOM already links that model to, if
exactly one is it ([Enrichment fragments](ai-model-formats-base-models.md#enrichment-fragments)).
With `--project-dir`, the fragment names the model the project's SBOM lists the
file or directory under, also when several have its name. A file that is none of
them but has the bytes of just one is taken as that one, with an `INFO:`; so is
a file the project packages at several places, as the first of them, unless its
path in the project (without a leading `src/`) is one of those packaged.
Any other is an `ERROR:` where one of them has its bytes or its name, a hard link
of two model files included. Give both the same [ID registry](id-registry.md),
or none: with one on one side only, a fragment can name another of the models,
and the merge cannot tell.

A fragment element whose `spdxId` an element of another type
already holds is not unified with it: both are kept, and the fragment's
element gets a new id in the merged document's namespace, with
`WARNING: Merge: ELEMENT=<spdx-id>: id held by a '<holder-type>', also wanted by a '<type>'; both kept, the later is now <new-id> [fragment-id-conflict]`.
The same holds for the same `spdxId` and type with a different digest of the
same algorithm and kind (disjoint digest sets: the content differs): the earlier
element keeps the id, the later gets a new one, and the line says
`id held by two '<type>' elements of different <algorithm> digests`. A digest
differing only in case, in another algorithm, or absent is not a conflict.
Two `simplelicensing_` licences of one `spdxId`, as two runs of Pitloom may
number theirs, are two: one the merged document holds under another id is that one, else the later gets
a new id, and the line says `id held by two '<type>' elements of different
licences`. A `LicenseRef-` that `customIdToUri` gives another text or address is
another licence too.
Two elements of one type that share a name but state different SHA-256 digests
both stay, with
`WARNING: Merge: ELEMENT=<spdx-id>: a '<type>' named <name> has SHA-256 <digest>, another of that name <other-digest>; both kept [fragment-hash-conflict]`.

Digests are compared by what each is of, told by its `comment`: the Merkle
root of a package's files with another root, a wheel's hash with a wheel's, an
sdist's with an sdist's, and one with no such comment (a lock file's, another
tool's) with another of its sort; two packages of one file are not compared,
nor is one whose id is taken: `fragment-id-conflict` is said of it instead.

Two packages that share a digest, or that a third SBOM's digests join, are
one; two that state only digests of different things both stay, with no line,
or are one if they have one id. Two of one id that state other versions (`1.0`
and `1.0.0` are one), or package URLs of another type, namespace, name or
version, stay two when each states a digest and they share none: no third SBOM
joins them, and the later gets a new id, with the `fragment-id-conflict` line
(`with no digest algorithm in common` when that is so).
When one of the two states no digest, they are one, with a `fragment-conflict`
line for the version.

When an id is of several packages, a further one of that id is the one it
shares a digest of any algorithm with, else the one of its version, else of
its package URL, else the first by digest: a package with no digest and no
version of its own is a guess, so give it one.

A package is found under another id by its SHA-256 only. Which packages are
one is decided from all the files before the first merges, so their order does
not matter to it, but for a file that lists one content twice: it keeps both
if it is the first with that content, else they are one.

An id that a merge dropped or replaced is not in its result: merge the inputs
again, not the result with one of them, or a package that states no SHA-256,
or that its file lists beside another of the same digest, can come back as a
second one.

A wheel and an sdist of one release are two packages, unless an ID registry
gives them one id, and so are two wheels of different files: a package of
another tool that lists the hashes of both is unified with one of them.

All fragments are loaded before the first merge, so a load warning can precede
a merge warning.
To make independent runs agree on ids in the first place, see [Loom ID
registry](id-registry.md).

A relationship stated twice, here, in a project build or within one build
(a library caller's model listing one member file under two roles, or using
one file with two accesses; an environment naming one requirement twice), is
one statement when the two share the class, `from`, `relationshipType`, the
set of `to` and, for a
`LifecycleScopedRelationship`, the `scope` (a build-time and a runtime
`dependsOn` stay two). A `dependsOn`, or another type that SPDX 3.0.1 defines
"during a LifecycleScopeType period", is read as a
`LifecycleScopedRelationship` also when a fragment (of an older version, say)
holds a plain `Relationship`; one with no `scope` is the same
statement as the one with a `scope`, and has it, when these two are the only
ones and do not conflict; else all stay, with no line for it. A `completeness`,
`startTime` or `endTime` that the one with no `scope` alone states is a conflict
here: nobody states it of that `scope`. The type `other` does not say what the
relationship is, so two `other` relationships are one statement only when their
`comment`, `name`, `description`, `summary`, `extension`, `externalIdentifier`,
`externalRef` and `verifiedUsing` are also equal (a list in any order); one that
states a value and one that does not are two. So are two whose `Annotation`s do
not say the same, or of which one alone has some; one that only records where a
fact comes from (a Pitloom provenance statement) does not count. Two that have
none of all these are two, as nothing says that they are the same. One is kept:
the project's own, else the lowest
`spdxId` (a trailing number compared as a number: `Relationship-9` before
`Relationship-10`), whatever the order of the fragments. It takes the other's
fields as a unified element does: each part of its `comment` the kept one
lacks appended, in order, after `; ` (on a new line when either side is a
claim string or a provenance line). A part is what `; ` or a line break separates, so a `; `
written inside one comment splits it into two parts too. The fold is said in
one
`INFO: Merge: ELEMENT=<spdx-id>: relationship also stated as <reference> with another comment; one kept, both comments on it [relationship-conflict]`
when a part was added; lists as a union, a value it lacks filled in;
`completeness` `noAssertion` gives way to `complete` or `incomplete`. Every
reference to the other id (an `Annotation` `subject`, another relationship's
end, a root) then names the kept one. The other's `creationInfo` (who stated
it, and when) is not kept. Two values of another property (`complete` and
`incomplete`, two `startTime` or `endTime`, two names; for `other`, also
any property named above that differs or that one alone states) are two
statements, and both stay, with
`INFO: Merge: ELEMENT=<spdx-id>: relationship also stated as <reference> with another <property>; both kept [relationship-conflict]`,
or, for `other`, with `; neither says what it is; both kept` or
`; the Annotations of the two differ; both kept` after the `<reference>`.
Within one build (`loom project`, `loom model`, `loom env`, `loom enrich`'s
fragment, the build hook and the library) the same lines start
`ELEMENT=<spdx-id>:`, without `Merge:`.

So a fragment amends a relationship of the base SBOM by stating it again: the
same `from`, `relationshipType` and `to` (and `scope`), any id of its own, and
the `comment` (and `Annotation`s on it) to add. Under an id of its own, an
`other` relationship takes no added comment or `Annotation`: both stay. Restate
it under the base's own `spdxId` to add to it. A fragment
cannot remove or replace what the base states. A fragment that restates a relationship under
the base's own `spdxId` states one element, not two: its comment joins and
`noAssertion` gives way as above, but a second `completeness`, `startTime` or
`endTime` cannot be kept beside the first, so the base's stays, with the
`fragment-conflict` `WARNING:` (`<property> differs`, as above). Use an id of
the fragment's own to keep both. Two SBOMs can number their relationships
differently, so two of one `spdxId` can be two: those of another
`relationshipType`, and dependencies (the types above with a lifecycle),
`descendantOf` and licences (`hasDeclaredLicense`, `hasConcludedLicense`) of
another `from`, `to` or `scope`. So are two of any type, `contains` too, whose
`from` had one `spdxId` in two SBOMs and is two packages or files. Both stay,
the later under a new id that its `Annotation`s and references follow, with the
`both kept` line. A `scope` that one lacks is filled in, unless they conflict as
above.

In a project build, fragment envelopes are dropped. The document's
`profileConformance` gains `ai`/`dataset` as
appropriate, and a second `software_Sbom` rooted at the merged `ai_AIPackage`
is added, so the wheel ships one connected AI-pipeline graph: the packaged
training script `generates` the model, which was `trainedOn` datasets that
trace back via `hasInput` to the raw data.

A fragment that cannot be merged is left out of the SBOM with one `WARNING:`
naming it as configured (for `loom merge`, the directory as typed joined with the
file name), and the rest are merged. When `required = true` the line ends
`; required, so the merge will fail` instead of `; not merged`, and the run then
ends with `ERROR: <number> required SBOM fragment(s) not merged: <files>; fix each as its WARNING says [fragment-missing]`
and no SBOM is written. The lines, by cause:

- `WARNING: FILE=<file>: SBOM fragment not found; not merged [input-not-found/fragment]`:
  a configured path that does not exist.
- `WARNING: FILE=<file>: SBOM fragment could not be read (<failure>); not merged [fragment-unreadable]`:
  the operating system refused it (permission, a directory in its place).
- `WARNING: FILE=<file>: SBOM fragment is not valid JSON (<failure>); not merged [fragment-invalid]`
  and `WARNING: FILE=<file>: SBOM fragment is not SPDX 3 JSON-LD Pitloom can merge (<failure>); not merged [fragment-invalid]`:
  a syntax error or an encoding other than UTF-8, UTF-16 or UTF-32, or JSON
  the SPDX 3.0.1 reader does not take (including a number the merged document
  could not be written with, such as an integer beyond +-(2**53 - 1)).
- `WARNING: FILE=<file>: SBOM fragment is the document being merged into (<spdx-id>); not merged [fragment-unusable]`:
  a configured fragment that is an earlier SBOM of the same project (the same
  `SpdxDocument` id).

`loom merge` of a directory in which no fragment could be merged writes nothing
and exits 1, with `ERROR: no SBOM fragment in '<path>' could be merged; fix each as its WARNING says [fragment-missing]`
after the `WARNING:` of each. Its `INFO: merge: merged <number> fragment(s)`
counts the fragments merged, not the files given; a file holding `[]` reads as
an empty fragment and counts. When no fragment states a creation time and
`SOURCE_DATE_EPOCH` is unset (every fragment empty), it says `WARNING: Merge: no fragment states a creation time; created set to <datetime> [datetime-missing]`
and the SBOM carries that placeholder date.

Exits non-zero (with an `ERROR:` line, after a `WARNING:` naming each
offending reference) if any element or root in the merged result
references an id absent from the merge and not imported by the merged
document (a fragment's own `import` is not carried over) -- most
commonly a fragment merged against a stale base SBOM (see the note in
[Enrich an SBOM](cli.md#enrich-an-sbom)):
`WARNING: Merge: ELEMENT=<spdx-id>: <property> names <reference>, which is not in the merged document [reference-not-found]`,
one per reference in sorted order, then
`ERROR: <number> reference(s) to elements not in the merged document; take the fragment out, regenerate the base SBOM, then run the enrichment again; for a wheel's own SBOM (build hook, embed-wheel --project-dir) of a project with a lock or pin file, set use-lockfile = false in [tool.pitloom] first [reference-not-found]`.
Take the fragment out, regenerate the base SBOM and re-run the fragment-producing
step before merging again.

The SBOM of a wheel (the [build hook](hatchling-build-hook.md), `embed-wheel
--project-dir`) reads no lock or pin file, so its ids are not those of a `loom
project` SBOM that took pins from one. `use-lockfile = false` in
`[tool.pitloom]` gives both the same ids, also for a wheel built from an sdist
that leaves the lock file out, where:

- the wheel holds only files that `loom project` lists (none that a build hook
  makes; for `embed-wheel`, no shared data);
- for `embed-wheel`, the project states its version in normal form, as the wheel
  does: `1.0`, not `v1.0`.

Its cost: the project's SBOM then lists only the direct dependencies, at the
version installed where `loom` runs, not the locked ones. To keep the lock, or
where the ids still differ, leave the fragment unregistered in the build and
give the wheel the merged SBOM (`embed-wheel --sbom`): the only way for a
fragment about a package that only the lock file names.

The ids of a model file's own SBOM (`loom model` and `loom generate`, also of a
folder with one model file or a model at a Git URL; `loom enrich` of a file,
without `--project-dir`) derive from the model's name, version and SHA-256. A fragment of
another file, or one from Pitloom 0.25.2 or older, does not match them, unless an ID registry
gives the model its id: run `loom enrich` again, which reads the whole file for
its hash. Only the file named is hashed: two models of one name and one graph file
or first shard, whose other weights are in another file (ONNX, OpenVINO, a sharded
model), have the same ids, and a fragment of one merges onto the other. A model directory (`.mlpackage`), a
Hub model and a file that cannot be read for its hash get their ids from name and
version alone.

A property that must name an object of one type (`suppliedBy` an agent,
`createdUsing` a tool) and names one of another type fails
the merge likewise:
`WARNING: Merge: ELEMENT=<spdx-id>: <property> names <reference>, which is of the type <actual-type>, not <reference-type>; correct the fragment [reference-type-invalid]`,
one per reference, then
`ERROR: <number> reference(s) to elements of the wrong type in the merged document; correct the fragments [reference-type-invalid]`.
Every line is in [Message codes: SBOM
fragments](message-codes-fragments.md), the lines of a merge in [Message
codes: SBOM fragment merges](message-codes-fragment-merges.md).

`merge`, `fragment`, and `id` each take only their own small flag set,
not the [common options](cli-flags.md#useful-flags) -- e.g.
`--offline`/`-v`/`--config`/`--enrich` don't apply to any of them (`id
generate`/`id import` do take `-o`/`--id-registry`, as an alias for their
own target-file flag -- not in the common-options sense). `merge`'s own
`--pretty` also defaults to `True` (pretty-printed), the opposite of every
other subcommand's compact default.

## Validate fragments

`loom fragment validate` checks one SPDX 3 JSON document or several, and the
graph they form together: see
[Validate an SPDX 3 document](fragments-validate.md).

## List configured fragments

```bash
loom fragment list
loom fragment list --project-dir path/to/project
```

Reads `[tool.pitloom.fragment]` from that directory's `pyproject.toml`
(default: cwd) and prints one line per configured fragment (`DESCRIBES` is
the entry's `describes` label; the earlier key `role` is no longer read):

```text
PATH=fragments/model.spdx3.json DESCRIBES=ai_model REQUIRED=false EXISTS=true ELEMENTS=42 SHA256=match MODIFIED=2026-09-10T12:00:00+00:00 SAME_DOCUMENT=false
```

`ELEMENTS` is the fragment's `@graph` entry count -- `1` for one element
alone, with no `@graph` key, `0` for a JSON object with neither, `-` if the file is
missing, unreadable, or holds no JSON object; `SHA256` is
`-`/`unknown`/`match`/`mismatch` depending on whether a `sha256` is
configured and, if so, whether the file could be checked -- display
only, not yet enforced before merge; `SAME_DOCUMENT` is `true` when the
fragment is the document a `loom project` build of the directory would
merge it into (an earlier SBOM of the project), `-` if the file could not
be read or the project's own metadata cannot be (one `WARNING:`).
A missing or broken fragment logs the same `WARNING:` as a real build
would, read by the same reader (a required fragment holding an integer
beyond +-(2**53 - 1) is rejected here too). Exits non-zero only when a
`required = true` fragment is missing, unreadable, fails to parse as valid
SPDX 3 JSON-LD, or is that same document -- the same conditions that would
also fail an actual build (see [Merge fragments](#merge-fragments) above); a
non-required missing fragment is informational only. A `SHA256` mismatch is
informational too, said once as
`WARNING: FILE=<file>: SHA-256 <sha256> does not match the configured <declared> [fragment-digest-invalid]`.
