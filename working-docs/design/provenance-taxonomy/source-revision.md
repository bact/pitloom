---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Source: a source that can change

See also: [source.md](source.md) (the source facet, its kinds and rules;
this page was split out of it for size, its text unchanged),
[README.md](README.md) (the claim model).

## Rules A to D (ruled 2026-11-23)

Raised by the OWASP AIBOM Foundations Guide v1.0
([vocabularies-considered-sbom.md](vocabularies-considered-sbom.md)): a name can be
pointed at a newer snapshot with no release on the reader's side (p. 7,
24); an approval has to bind to a version or hash of a definition, not to
its name (p. 29); a change on the supplier's side is the one kind that
comes with no local release (p. 37). This page had no rule for it.

A source is in one of three cases:

| Case | Same read, same bytes | Examples | What fixes it |
| --- | --- | --- | --- |
| held | yes: Pitloom has the bytes | a project file, a wheel, a downloaded model file | a digest of the bytes |
| fixed by an id | yes, by the service's promise | a Git commit; a Hub repository at a commit; a file of a PyPI release (PyPI does not let a file name be used again, also after a project is deleted and made again; a file can only be removed: PyPI documentation, "Publishing", "Troubleshooting", read 2026-11-22) | the id |
| moving | no | an environment; a Hub read after `model_info` failed; a branch or `latest` only where no id can be had for it (else rule A makes the read one of the case above) | nothing; the claim is of the moment of the read |

What the code does. Read at this branch's base 257b7260 (0.24.0) and
checked 2026-11-22: the lines the table rests on are also on `main` at
a4aa51cd (#506; this checkout's copy of the remote branch, not fetched
again); the Git route was run with the fetch stood in for; the Hub
revision tests were run (18 pass). No route was run against the network.

| Route | Read at | Written in the SBOM |
| --- | --- | --- |
| Hub model | `model_info` with no revision, so the head of the default branch; then the card, three config files and each licence file at that answer's `sha`. The list of licence files was not at that state at the draft's base (`list_repo_files` with no revision, so the head); on `main` (dd31412b, read 2026-11-23) it is the `siblings` of the same `model_info` answer, so it is. Not at that state: every file when `model_info` fails or states no `sha` (no revision, one `WARNING:` each). On `main` dfa11c14 a model the Hub does not know (`RepositoryNotFoundError`, not its gated subclass) is refused instead, with no file fetched and no SBOM (982f3e84; `input-not-found/hub`); other failures keep the warnings (commit message read, code not re-read). A URL that names a revision (`/tree/<rev>`, `/blob/<rev>/...`, `/commit/<sha>`) is still read at the default branch, now with one `WARNING:` `hub-revision-unpinned/url` (5f48eb5f; `log_hf_url_revision` in `extract/remote/huggingface.py`, read in the diff) | the commit as the element's version and in its PURL, when it is a 40-digit hash, with a claim `Field: model_info sha`. Not written: the name asked for (the default branch). The API fields (tags, parameter total) are the answer of that moment |
| Hub dataset | `dataset_info` with no revision; then the card at that answer's `sha`; no other file | the commit as the version, with a claim `Field: dataset_info sha` |
| PyPI URL | the release the URL names, else the latest; one file | the acquisition record: version (`Method: latest-release` when none was named), file name, digest measured and digest declared, status |
| PyPI lookup for a dependency | the pinned version; with no version, the latest | the claim names the service and the package (`Source`, `Package`), no release. With no version, the licence and originator of the latest release are written on the dependency; a digest only when the version is known |
| Git URL | a branch, tag or commit; the commit checked out is resolved (`GitCheckout.commit`) | nothing of the fetch. A run of `loom project` on a URL gave an SBOM with no commit, no ref name and no host of the URL; no code reads the commit (the model route was not run) |
| project tree, environment | the files as they are | not looked at for this page |

Four rules, all ruled 2026-11-23.

- **A. One read, one state** (ruled 2026-11-23). All claims of one
  element that come from one container are read at one state of it.
  Pitloom resolves a name (a branch, `latest`, a default) to an id
  first, then reads by the id. The Hub routes do this today, but for
  the two reads the table names: the code does not meet the rule there
  yet (code stage, list below).
- **B. The state is written once, on the element** (ruled 2026-11-23).
  As its version (a Hub commit), its acquisition record (a PyPI file),
  its digest (a held file) or, for a Git commit beside a version that is
  taken, one of the places of the subsection below; a claim's
  `Container` leads there. A claim names a state of its own only when it
  was read at another one: a licence taken from the latest release for a
  dependency whose version is not known. Today that claim names no
  release (table). Not taken: the state on each claim. It would repeat
  one id on every claim of an element, and two claims of one element
  could then name two states with nothing to say which is the
  element's. Open under B: the name of the key for the exception; and
  an element fed by more than one container (a dependency read from a
  lock file and from a registry), where only one state can be the
  element's. Both are taken up below ("Rule B: the two open points").
- **C. A name asked for is written beside the id it resolved to**
  (ruled 2026-11-23): `latest` and the release, a branch and the commit.
  Then the next SBOM shows that the name moved. Not taken: the id
  alone, where a reader of two SBOMs cannot tell a name that moved from
  a user who asked for another thing. Done for a PyPI release today, by
  `Method`; here the pick of a release is the conflict rule `latest`
  ([conflict.md](conflict.md)). Not done for the default branch of a
  Hub repository or for a Git branch (code stage, list below). Ruled
  2026-11-28 (C8 of [resweep-rulings.md](resweep-rulings.md)): when a
  revision was asked for and another was read, both are recorded
  (table under "Rule C", below); `Rule: default-branch` is written also
  when no commit is known. Today a Hub URL's revision is read at the
  default branch with a `WARNING:` and no record in the SBOM. Open
  under C: the form for a branch, and where on the element it sits
  (rule B); taken up below ("Rule C: the form for a branch or a tag"). PAV has this
  pair: `pav:hasCurrentVersion` relates a resource with no version to
  the one snapshot that holds its content now (a sub-property of
  `pav:hasVersion`); in PROV-O the snapshot is a `prov:specializationOf`
  the resource.
- **D. A source is moving only where no id could be had; it has no pin,
  no key says so (one exception, below), and no time is written on a
  claim** (ruled
  2026-11-23; "no time on a claim" stands, ruled again 2026-11-28, C8
  of [resweep-rulings.md](resweep-rulings.md)). An id comes first (rule A): with a commit or a release
  named, a time adds nothing about the state. What is left is a read
  with no id: an environment, and a read where the service gives no id
  or the call that gives it fails. A reader tells it by the kind
  (`environment`) and by no state on the element. The exception is
  ruling C8 ([resweep-rulings.md](resweep-rulings.md), ruled
  2026-11-28): where the default branch was read, `Rule:
  default-branch` is written also when no commit is known, so that
  case is said by a key. No time, because the
  output is deterministic (the same input gives the same bytes), and a
  clock value differs on each run also when the source did not move.
  When the clock gives the document's `created`, that is the moment of
  the run; under `SOURCE_DATE_EPOCH` or `--creation-datetime` it is
  not, and then no time of the read is in the SBOM (a known loss). This goes against PAV, which has a time for this case:
  `pav:sourceAccessedOn`, for a source that was consulted (its text says
  the time can be crucial for a source such as a weather forecast), and
  `pav:retrievedOn`. Open under D: whether each API field of the Hub
  answer follows from the commit alone, or is an answer of the moment
  (checked 2026-11-23, below: "Rule D: registry fields beside a
  commit"); and, until the code meets rules A and B, no state on an
  element also means the code did not write one (the Git route).

With B, no key is on every claim (`Revision`, `Snapshot`, `Retrieved`).
A revision in PROV-O (`prov:wasRevisionOf`: an entity that is a revised
version of an original) is what [Change](change.md) records.

### Rule B: the two open points (ruled 2026-11-23)

**B1. How a claim names a state of its own** (ruled 2026-11-23). One
case was found in the code (the table above; not an audit of every
reader): the lookup of a dependency whose version is not known, which
reads the latest release of the registry. No new key. `Package` already names the
record read in a registry or a lock file; for this claim it names the
release too, in the ecosystem's own spelling, and rule C's name goes in
`Rule`:

```text
Source: PyPI JSON API | Kind: registry | Package: requests==2.32.3 | Rule: latest | Asserter: originator | Basis: declared
```

Not taken: a key of its own (`Revision`, `State`, `At`), which one
case does not pay for; or the release inside `Container`, against
rule 7 (a registry is no container of the record). When a second case
comes that `Package` cannot hold (a repository at a commit that is not
the element's), the key is looked at again.

**B2. An element fed by more than one container** (ruled 2026-11-23).
A state belongs to the thing that was read, and is written on the
element that is that thing. An element has one state of its own, that of the thing
it is: a release (its version), a file (its digest), a repository (its
commit). The containers of its claims do not compete for it:

| The claim's container | Its state is | Example |
| --- | --- | --- |
| the element itself | the element's | a wheel's `METADATA`; a Hub repository's card |
| another element of the SBOM | on that element | a lock file of the project says which version of a dependency is used: the state is the project's, not the dependency's |
| a registry record of the element | the element's version, when the record read is of that version; else B1 | the PyPI record of release 2.32.3 for a dependency pinned at 2.32.3 |
| no element, and no id (rule D) | none | the environment |

So a dependency read from a lock file, a registry and an environment
has one state, its version; nothing of the lock file's or the
environment's state is written on it. Not settled by B2: a thing that
two elements could both be (a model described from a weight file and
from its hosting repository). Read here as two elements, a repository
with its commit and a file with its digest; whether a route puts both
on one element was not checked.

### Rule C: the form for a branch or a tag (ruled 2026-11-23)

What the Git route knows of the name asked for (`GitTarget`, read
2026-11-23): a branch, a tag, a commit, or nothing. With nothing the
default branch is read, and Pitloom does not learn its name; the Hub
route asks with no revision, the same case. A PyPI release has two of
the four cases only: a version named (the id itself) or nothing
(`Rule: latest`).

| Asked for | Written beside the commit | Why |
| --- | --- | --- |
| a commit | nothing | the id was asked for |
| nothing | `Rule: default-branch` | **C1** (ruled 2026-11-23). Pitloom picked no name; the repository's default was read. The name of that branch is not written: Pitloom does not learn it today. Rule 8 in the closed list of [conflict.md](conflict.md), beside `latest`: of several branches, the one the repository names as its default, when none was asked for |
| a branch | `Location: refs/heads/` and the name | **C2** (ruled 2026-11-23). The ref is where in the repository the commit was read, which is what `Location` holds. Git's full spelling tells a branch from a tag, and the route knows which |
| a tag | `Location: refs/tags/` and the name | as a branch |
| a revision, and another was read | the revision asked for and the one read, both | ruled 2026-11-28 (C8 of [resweep-rulings.md](resweep-rulings.md)): the case of a Hub URL that names a revision while the default branch is read. A reader then sees that the SBOM does not describe what was asked for |

`Rule: default-branch` is written also when no commit is known (ruled
2026-11-28, C8): the claim then says that a default was read, though
not which state of it. The row labels C1 and C2 above are those of
2026-11-23, not the rulings of 2026-11-28.

Where: on the claim of the field that holds the commit (rule B; which
SPDX place that is, is a code-stage choice, below). Not taken for
C2: a key of its own (`Ref`), or `Written` with a new `Change` step
(the name is the user's input, not what a source wrote).

Open with C2: on the Hub route the commit's claim has
`Location: sha`, the API field. Should that route take a named
revision one day (whether it can today was not checked), the two uses
of `Location` meet, and the claim's source becomes the repository's
ref, not the API field. The kind of a Git host's refs is
`repository` (ruled 2026-11-23; the kind's definition was widened
from "a file of the hosting repository" for it).

### Rule D: registry fields beside a commit (checked 2026-11-23)

What the Hub's library says of the fields of `model_info`
(`huggingface_hub` 2.2.0, the docstring of `ModelInfo`, read from the
installed package), and what Pitloom does with each (code at the
branch base):

| Field | The library says | Follows from the commit alone | Pitloom |
| --- | --- | --- | --- |
| `sha` | the repository's SHA "at this particular revision" | it is the commit | the element's version |
| `tags` | the model's tags; beside the card's, "extra tags computed by the Hub" | no | read for dataset ids and the like |
| `last_modified` | the date of the last commit "to the repo" | no: of the repository, not of a revision | written as the release time of the revision |
| `created_at` | the date the repository was made | no, but it does not change | kept as `hf.created_at` |
| `author` | the author of the model | no: of the repository | originator and supplier |
| `downloads` | downloads over the last 30 days | no | read; no use of it was found |
| `safetensors`, `gguf` | the model's Safetensors or GGUF information; nothing on a revision | not stated | the parameter total |

So an element with a commit still has claims of the moment: a field
the service computes or keeps for the whole repository. Rule D holds
for them (no key, no time); what was missing is where a reader learns
which they are.

Ruled 2026-11-23 (**D2**): the field table of
[asserter.md](asserter.md) has one more column, "fixed by the element's
state": yes for a field that follows from the release or the commit
(the uploader's Core Metadata, a file digest, the card's front
matter), no for one the service computes or keeps apart (the tags it
adds, a repository's owner, `yanked`, the release list). No key on the
claim. For the code stage: `last_modified` is written as the
revision's time, and the library gives it for the repository.

Not checked: the same for `dataset_info` (the `DatasetInfo` page words
`sha`, `last_modified` and `downloads` alike); whether the Hub
computes the Safetensors total from the files of the revision asked
for.

### Where SPDX 3 can hold a Git commit (read 2026-11-22)

For rule B, when the element's version is taken (a Python project
fetched from Git has the version of its `pyproject.toml`). SPDX 3.0.1 and
3.1 have no property for a commit and no external identifier type made
for one (every term of both Python bindings was searched; the 3.0.1
pages of `downloadLocation`, `contentIdentifier` and the PURL annex were
read through a summary). What can hold it:

| Place | What its specification says | Form | Fit |
| --- | --- | --- | --- |
| `externalIdentifier`, type `swhid` | SPDX: an identifier for files, directories, commits and other objects of version control. SWHID 1.2: `rev` is a recorded copy of a project's root directory, its hash computed as Git computes a commit's ("compatible" with today's Git, not promised to stay so); the qualifier `origin` is the URI where the object was found | `swh:1:rev:` and the 40 digits, then `;origin=` and the repository URL | the one typed form; one string holds the commit and the repository; not the folder read |
| `software_contentIdentifier`, type `swhid` | an identifier of the artefact's content, for identity or integrity | `swh:1:dir:` and the Git tree id of the folder read | fits "content" better than a commit, which also holds history; Pitloom does not resolve the tree id today |
| `software_packageUrl`, qualifier `vcs_url` | SPDX annex: an extra URL of the package's version control system, no format. PURL specification, Annex B (informative): tool and transport, host, path, then `@` and a commit, tag or branch, then `#` and a sub-path; a commit is recommended | `pkg:pypi/demo@1.0?vcs_url=` and the encoded `git+https` URL with `@commit` | holds repository, commit and folder; but a fact of one fetch goes into the string that identifies the package |
| `software_downloadLocation` | SPDX 3.0.1: the URI to download the package at the time the document was made; no format for a version control location | a `git+https` URL with `@commit`, by the PURL or pip syntax | the natural place; SPDX 3 fixes no syntax, so a reader cannot rely on it (a format gap) |
| `externalRef`, type `vcs` | a reference to a version control system related to the artefact | the repository URL | names the system, not a state |
| `software_packageVersion` | the version of a package | the commit | done for a Hub model; taken for a Python project |

Not fit: `verifiedUsing` with a `sha1` hash (a commit id is the hash of
the commit object, not of the artefact's bytes); `gitoid` (an identifier
of a file's bytes, by the OmniBOR specification, not of a commit). Not
read: the SPDX 2.3 clause on a download location in a version control
system; whether SWHID covers a Git repository that uses SHA-256.

So rule B needs no key of Pitloom's own for a Git commit: an external
identifier of type `swhid` holds it. Which of the places is
used is a choice of the code stage, with an entry in
[sbom-format-gaps.md](../sbom-format-gaps.md) for the download location
syntax.

For the code stage, not this page: the Git commit that is resolved and
not written; the default branch not named on the Hub route; the list of
licence files and the files after a failed `model_info`, read at no
state; the release a dependency lookup read.

Terms read for this (2026-11-22). PAV 2.3.1, its RDF file: the terms
above, and `pav:version` (a free-text version number). PROV-O, through a
summary of the page, its last quarter not read: times of an entity
(`prov:generatedAtTime`) and of an activity (`prov:startedAtTime`,
`prov:endedAtTime`), `prov:atTime` on an instantaneous event (its
definition not read), and no term for a version number, a snapshot or
the time of a retrieval; the time of a read is there the time of the act
that `prov:used` the source. Wikidata's P813 "retrieved" (below) is the
time of a read; other Wikidata, SOSA and CycloneDX terms were not looked
up.

