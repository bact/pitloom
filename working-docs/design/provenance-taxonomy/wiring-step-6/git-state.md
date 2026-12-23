---
Created: 2026-12-23
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# PR 6.3 as built: the Git state

See also: [pull-requests.md](pull-requests.md#pr-63-the-git-state) (the
plan), [questions.md](questions.md) (Q8),
[questions-9-to-11.md](questions-9-to-11.md) (Q9),
[git-and-pypi.md](git-and-pypi.md),
[source-revision.md](../source-revision.md), and FG-24 of
[sbom-format-gaps-provenance.md](../../sbom-format-gaps-provenance.md). The
user's page: `docs/git-urls-behaviour.md`, "The commit in the SBOM".

## Built

| Part | Where |
| --- | --- |
| the state of a checkout (repository cloned, commit, ref asked for, folder, address asked for), no credential in it | `core/git_state.py`, `extract/remote/_git_state.py`, `core/asked_address.py` |
| the two values and their claims, on the project's package or the model | `assemble/spdx3/provenance_git.py` |
| `asked` for a Git address and a Hub revision | `asked_of_git`, `asked_of_hub_url` (`core/hub_model_url.py`) |
| the refusal of an invisible character or an address over 2,048 characters, on the Git and Hub routes | `extract/remote/_git_read_url.py`, `_hub_url.py` |
| the `INFO:` for a repository with SHA-256 commit ids | `git-swhid-unusable` |

The claims are the last Annotation, so no other id moves. The claim of
the project's `Source` or `Homepage` URL goes with the value it was of,
which the Git location replaces.

## Taken, owner to confirm

Each was taken while the owner was away, the reversible choice preferred.

- **A. The claims are written at `detail = "full"` only.** Q7 A makes a
  plain `repository` claim transparent, so neither the default detail nor
  the comment form holds the branch or tag asked for, nor
  `Rule: default-branch`; the values are written at every detail. Keeping
  them (a claim with a `Rule`, or a ref as its `Location`, is high signal)
  would also keep each Hub card and file claim read at the default branch:
  left to the "high signal" decision after step 9. R-3 as amended allows
  keeping more later, not less.
- **B. A Hub `asked.target` is the model's address without the page part**
  (`/tree/<rev>`), as Q9's example has it, host and scheme as typed; on the
  Git and PyPI routes it is the whole address typed. There is no `asked`
  when the revision named is the commit read.
- **C. The query and fragment are left out of `asked.target`**, as on the
  PyPI route: a query may hold a token, and the revision it names is in
  `asked.revision` or the claim.
- **D. An Azure DevOps `version` that names no branch, tag or commit** gives
  `asked` with `revision`, as written: the default branch was read instead.
  So does the id of an annotated tag object given as a commit: the commit it
  marks was read.
- **E. What counts as the same repository**: Q9 names `http` to `https`; a
  trailing `/`, `.git`, a default port and percent-encoding count as no
  difference too, else every GitLab address without `.git` would have an
  `asked`.
- **F. Names**: the claim's field `swhid`; the code `git-swhid-unusable`,
  level `INFO:`.
- **G. An address over 2,048 characters is refused** on the Git and Hub
  routes too (the run record's limit; ruled for PyPI), and so is one with an
  invisible or control character. On the Git route the query is not counted:
  it is not kept.
- **H. A token's shape in the path is masked** in the values, the claims and
  `asked` (`ghp_***`), in every credential mode: the location then does not
  resolve, but no credential is written.
- **I. The ids do not hold the commit.** The document's id is made from the
  content (name, version, dependencies, the digests of the packaged files),
  so two commits, or a fork, whose packaged files are byte-identical share
  every id, as before this change, and as a local checkout of the same tree
  does. `loom merge` of the two folds them into one package: one download
  location is kept with a `[fragment-conflict]` warning, and both `swhid`s
  are kept with no message (a merge joins every list). Putting the commit in
  the seed would move the ids of every Git SBOM, against this step's plan. A
  message on two `swhid`s of one element could be added later.

## The sweep

`python scripts/content_sweep --remote`
([remote-routes-sweep.md](../../../implementation/remote-routes-sweep.md))
gained the cases `git-moved` and `git-tag-folder` and four classes
(`scripts/content_sweep/_cs_remote_git_rules.py`), each checked whole
against what the case's repository and typed address give: `git-commit` (a
new `swhid` and its claim), `git-download-location` (new, or in place of
the project's own URL, and its claim), `git-url-claim-replaced` (the claim
of the project's `Source` URL, gone with the value) and `address-asked` (a
new `asked`). They do not prove that the commit is the one the server
held; `tests/assemble/test_generate_git_state.py` does. `main` at c41daec
against this change: 38 inputs, 152 runs for each tree, 0 differences
unexplained, 0 inputs lost.

## Not built

- Q3 B, the label (path in the repository) and `Container` of a claim of a
  file read from the checkout.
- Reading a Hub model at the revision named ([roadmap.md](../../roadmap.md)).
- The id of a moved Hub repository
  ([pr-701-follow-ups.md](pr-701-follow-ups.md), W5).
