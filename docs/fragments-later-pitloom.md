---
Created: 2026-12-25
Last-Modified: 2026-12-26
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Fragments of a later Pitloom

See also: [SBOM fragments](fragments.md) and
[the run record](metadata-provenance-run-record.md#the-run-record).

A fragment that a later Pitloom wrote can hold what this version does not
know: a setting of its run record, which a merge
[keeps as written](fragments.md#merge-fragments), a word of a closed list or a
default of another field.

## A word of a later Pitloom

A later Pitloom may add a word to a closed list: a reason, a technique, a
candidate status, an asserter, a basis or another. A merge keeps the word as
written, and says once for each fragment:

```text
INFO: Merge: FILE=<file> ELEMENT=<spdx-id>: provenance merged; kept as written <number> word(s) this version does not know: <key>=<word>, ... [fragment-unsupported/word]
```

What the merged document supersedes goes, whatever its words: once a fragment
concludes a licence, a reason for having no conclusion, or Pitloom's own
conclusion with its rule. If such a word went with it, a line of the same code
says `provenance superseded in the merge` and names it.

Such a word is kebab-case, at most 64 characters and in no list this version
has. Any other wrong word, and any second fault, is treated as before. A
[reason class](metadata-provenance-reasons.md#reason-classes) beside an
unknown reason is not checked. A record of
[a difference](fragments.md#a-field-two-files-state-differently) that an earlier merge wrote
stays as it is if this version cannot write its words back. No entry is written
out for hashes that only a run record whose default holds one stood for.

`loom fragment validate` is not so lenient: it warns about a claim string
with an unknown asserter, basis, method or source kind, so that a misspelt
word in a hand-written fragment is seen. Its exit status is unchanged.

## A default of a later Pitloom

A later Pitloom may write a run-record default for another field. A merge
leaves that default out, keeps the rest of the record (its settings and its
other defaults) and says once for each fragment:

```text
INFO: Merge: FILE=<file> ELEMENT=<spdx-id>: run record adopted; left out <number> default(s) this version does not know: <field>, ... [fragment-unsupported/default]
```

The record's scope is kept only for the kinds of element that its known
defaults apply to. A record whose defaults are all unknown is therefore kept
with an empty scope (`scope: {}`), which reaches nothing.

In the merged document, a value of such a field with no entry of its own has
no default: the document does not say where it came from. The default is not
copied, because a merge moves elements between scopes and folds them, and it
can keep a default true only for a field it knows. The fragment's file is not
changed, so a merge of the fragments with that later Pitloom still has it.

Such a field's name is snake_case, with dots between the parts of a nested
one (`extra_data.hf.url`), at most 64 characters, and its default is a map.
Anything else, or a wrong value in the default of a field this version knows,
makes the record malformed as [Merge fragments](fragments.md#merge-fragments)
says.

`loom fragment validate` does not check run records, so it says nothing of
such a default, or of a malformed record.

## An earlier Pitloom

A dataset's creator is its `originatedBy`, and a `loom.run` output dataset is
`descendantOf` its inputs. Two SBOMs that name different creators for one
dataset (one `spdxId`) give one list of both. Earlier Pitloom wrote a
`publishedBy` relationship for the creator and `hasInput` for the inputs: a
merge keeps those as they are, beside the new form, so one fact can be said
twice.
