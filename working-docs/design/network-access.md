---
Created: 2027-01-02
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Network access as a resource

See also: [releases-after-0-26-0.md](releases-after-0-26-0.md),
[evidence-levels.md](evidence-levels.md) (what is recorded of a fact not read),
[base-model-lineage-fetch.md](base-model-lineage-fetch.md) and
[osv-vulnerability-lookup.md](osv-vulnerability-lookup.md) (planned features
that ask the network for more).

Status: direction by the owner (2027-01-02), for 0.27.0 or after. Nothing here is
built, and everything under "Proposal" is open.

**The direction:** the network is a resource, like memory and time, and one that
cannot always be relied on. A cache is one answer, not the whole of it.

## Today

Each source has its own limits, and none knows of the others.

| Source | What is asked | Limits | Kept after the run |
| :--- | :--- | :--- | :--- |
| PyPI, dependencies | the JSON of each release with a gap | 20 s each, 8 at once; stops after 8 in a row or 40 in all with no answer | nothing |
| PyPI, a target URL | the wheel or sdist | a size cap | nothing |
| Hugging Face Hub | model and dataset information, cards, configuration and licence files | 120 s and a size cap for each file; licence files 30 s each, 120 s together; 20 datasets | nothing by Pitloom |
| Git | a clone | 10 minutes, a size cap | nothing |

`--offline` turns all of it off. There is nothing between that and "ask for
everything".

What follows from it:

- The same release is asked for again in every run, on every CI job. What PyPI
  states of a release hardly changes.
- Projects share many of their dependencies (`numpy`, `requests`), yet each
  project asks for them anew (owner, 2027-01-02).
- Two runs of one project can give two SBOMs when a server answers only
  one of them. The source outcome says so, but the SBOM is still poorer.
- The names of a project's dependencies are sent each time.

## Proposal

1. **Ask less.** Ask only for what no local source states (planned for the
   PyPI lookups in 0.26.2), and for each thing once in a run.
2. **One place that decides.** Every request goes through one component that
   holds the limits of the run (number, bytes, time, how many at once), the rule to
   stop asking a server that does not answer, and the waiting a server asks for
   (`Retry-After`). It fits the time limit for a whole run (0.26.3).
3. **Keep answers.** A cache on disk, told apart by how the answer can change:
   - never: a file named by its hash, a Git commit, a Hub file at a revision;
   - seldom: the JSON of one release, which can be yanked or gain a file;
   - often: the latest version, a branch, a model without a revision.
4. **More than on and off.** For example: cache only; cache first; always ask.
5. **Say where a fact came from.** From the network or the cache, and when it was
   fetched, without making two equal builds differ.
6. **Work without it.** A run with no network still gives a valid SBOM, and
   states what is missing.

## What a cache can tell a dependency walk

Asked by the owner (2027-01-02): does it help to know from the cache how many
packages are below a package (N), and how deep they go (D)?

Today Pitloom walks no dependencies over the network: a lock file or the installed
packages give the whole graph, else only the direct ones are listed. For a walk
that asks an index, level by level:

- **Keep the list, not only the numbers.** What one release requires hardly
  changes, so its requirement list can be kept. N and D cannot be kept as facts of
  a release: they depend on the versions chosen, the Python version, the system and
  the extras, and two packages that share a dependency count it twice. From the
  lists they are worked out for the case at hand.
- **With the lists, the walk needs no request for what is known**, and what is not
  known can be asked for at once in place of level by level. A walk takes at least
  D rounds, and at least N divided by the requests at once.
- **The numbers alone help to plan:** to say beforehand that a walk is large, to
  share out the time and requests of a run, to take the deepest branch first, and to
  show progress.
- **They help to notice a gap:** far fewer packages found than expected is a reason
  to look again. It is no proof.
- **They are a hint only.** They never stop or permit a read, and are never written
  as the number of dependencies ([evidence-levels.md](evidence-levels.md)).

### Guessing from another version

A release not in the cache can be guessed from one that is, of the same package
(owner, 2027-01-02). Measured on PyPI that day: the direct requirements of 720
releases of 40 popular packages, extras left out, each release against the next
one looked at:

| Next release | Pairs | Same number | Within 1 | Same names |
| :--- | ---: | ---: | ---: | ---: |
| another patch version | 282 | 98% | nearly all (most: 2) | 97% |
| another minor version | 282 | 71% | 87% | 66% |
| another major version | 80 | 44% | 72% | 32% |

- A guess from the same minor version is good, from another minor version rough,
  from another major version poor. Take the nearest version, and say nothing of it
  in the SBOM.
- These are direct requirements; a guess of the whole tree is less sure, as each
  level adds its own error. Not measured.
- Old releases were sampled with gaps, so two real neighbours may be closer.
- The names are worth more than the number: those of the nearest version can be asked
  for at once, before the answer for the real one is there. A wrong name costs one
  request, and never enters the SBOM.

## What a cache must not break

- **The same input gives the same SBOM.** A cached answer and a fresh one that are
  equal give equal bytes, so the time of the fetch cannot simply go in.
- **No secret on disk:** no token, no URL with a password, no answer that needed
  a login unless the user asks for it.
- **A cached file is not trusted more than a fetched one:** it is checked against
  its hash where there is one, read under the same limits, and a damaged entry is
  asked for again.
- **Bounded:** a size, an age and a way to empty it.
- **Safe to share** between runs at the same time, on Windows too.
- **A failure is not kept** as an answer, or only for a short time.

## Open for the owner

1. On by default, or only when asked for?
2. Where: the user's cache folder, or the project's (easy to keep in CI)? Shared
   dependencies speak for the user's: one answer then serves every project on the
   machine. CI can keep that folder too.
3. May an old answer be used when the server does not answer, with a `WARNING:`?
4. Use the cache of `huggingface_hub` for Hub files, or one of Pitloom's own?
5. Which release: 0.27.0, or after it?

## First steps

Measure before building: the requests, bytes and waiting of a run for a project of
100 dependencies, a model with a card and a Git URL, cold and repeated; how
many dependencies ten real projects have in common; and which fields of an SBOM
come only from the network.
