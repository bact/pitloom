---
Created: 2026-12-09
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: the Git URL route and the PyPI address route

See also: [remote-routes.md](remote-routes.md) (the step page),
[claims.md](claims.md) (the Hub claims, the technique names),
[failures-and-limits.md](failures-and-limits.md) (every failure of both
routes ends the run), [questions.md](questions.md) (Q3, Q6, Q8; Q9 in its second page),
[../source.md](../source.md) ("A source that can change", rules A to D,
and "Where SPDX 3 can hold a Git commit").

Who ran what. Every "seen" on this page is from one sub-agent, once:
three PyPI runs on the tests' loopback fake index
(`tests/_fake_pypi_server.py`, `tests/assemble/_pypi_dists.py`) and two
Git runs on the tests' stand-in fetch (the fixtures of
`tests/assemble/test_generate_git_url.py` and `test_generate_git_model.py`),
with `SOURCE_DATE_EPOCH=1767225600` and provenance `both`, `full`; it
also ran the five PyPI and three Git test files (155 and 116 passed).
Re-read by this plan's author from the sub-agent's saved SBOMs: the
main package of the wheel run (its properties), and a count, in each of
the three PyPI SBOMs, of where the release page, the file URL, the
digest and the status words occur (only in the acquisition record).
The Git SBOMs and the test runs were not re-read or re-run. Nothing
reached a real host.

## The PyPI address route

The target is a release page (`https://pypi.org/project/<name>/[<version>/]`);
Pitloom reads the JSON API, downloads one wheel or sdist, checks its
SHA-256 against the API's (a difference ends the run) and hands the
file to the wheel or sdist reader. The record of the download is one
provenance map on the main package (`acquisition_provenance`,
`assemble/spdx3/provenance_acquisition.py`, set from
`assemble/_generators_pypi.py`, `_acquisition_of`). The package's own
fields come from the wheel or sdist reader (step 4: `wheel METADATA`,
`sdist PKG-INFO`, each with `File: <archive>`; seen).

### The acquisition record, today

Seen in three runs: a wheel URL naming `1.0.0`; an sdist URL naming no
version; a yanked pre-release `2.0rc1`, no version named, reason
`broken build`. `Normalized-From` was not run; the test
`test_a_url_spelling_of_the_release_is_kept` holds it.

| Id | Entry | Today | Test |
| --- | --- | --- | --- |
| A1 | `project_url` | `Source: PyPI \| Value: https://pypi.org/project/demo/1.0.0/` | `test_generate_pypi_provenance.py` (`_located`, the record tests) |
| A2 | `download_location` | `Source: PyPI \| File: <file> \| Value: <file URL>` | the same |
| A3 | `sha256` (W9) | `Source: downloaded file \| File: <file> \| Value: <hex> \| Evidence: measured_read` | `test_the_digest_entries_exactly` |
| A4 | `sha256_declared` (W9) | `Source: PyPI JSON API \| File: <file> \| Value: <hex> \| Evidence: declared` | the same |
| A5 | `release_version` | `Source: PyPI JSON API \| Value: 1.0.0`; no version named: `\| Method: latest-release \| Value: <v>`; another spelling in the URL: `\| Normalized-From: <as given>` | `test_an_unpinned_yanked_pre_release`, `test_a_url_spelling_of_the_release_is_kept` |
| A6 | `release_status` | `Source: PyPI JSON API \| Value: prerelease, yanked \| Note: broken build` | `test_an_unpinned_yanked_pre_release` |
| A7 | `wheel_tags` | `Source: wheel filename \| File: <file> \| Value: py3-none-any` | `test_a_pinned_wheels_record` |
| A8 | `compatible_wheels_skipped` | `Source: PyPI JSON API \| Method: running-environment \| Value: 0` | `test_a_pinned_wheels_record`, `test_the_skipped_wheels_are_counted` |

A3 and A4 are typed claims already (PR 2.2); PR 2.3b prints them in
the claim form (W9 of [content-facts.md](../wiring-step-2/content-facts.md)).
At `minimal` the whole record is kept today (no label of it is in
`TRANSPARENT_SOURCES`; `test_minimal_and_full_detail_keep_the_whole_record`).

Which of the eight values an element holds (seen in the wheel run, and
counted in all three): the main package has name, version, package URL,
copyright text, primary purpose and a Merkle root in `verifiedUsing`.
The release page, the file URL, the two digests, the status words, the
tags and the count occur only inside the record. So only A5 names a
value an element holds: the release (`1.0.0`, `2.0rc1`) is the
package's `software_packageVersion`.

### What each becomes

The rule for every area: an entry is about a value the SBOM holds, and
entries for values it does not hold are dropped when the area's output
changes ([README.md](../README.md#keys);
[../wiring-step-4/questions.md](../wiring-step-4/questions.md), Q8;
[../wiring-step-3/rulings.md](../wiring-step-3/rulings.md)). Read in
`extract/remote/pypi.py` (`_yank_reason`, the `PypiDownload` fields) and
`pypi_url.py` (`project_page_url`).

| Id | At PR 6.2 |
| --- | --- |
| A5 | stays, as a claim on the package's `version`, beside the wheel's or sdist's own (step 4): `Source: PyPI JSON API \| Kind: registry \| Location: #/info/version` (the notation of Q2, ruled A) `\| Asserter: originator \| Basis: declared` (`info.*` row of [asserter.md](../asserter.md)), and `Rule: latest` when the URL named no version (the legacy row of `latest-release`). The spelling as given (`Normalized-From`) goes to the run record's `asked` (Q9, ruled) |
| A2 | stays, as the claim of the package's `software_downloadLocation`, which becomes the exact file URL fetched (Q6, ruled C, 2026-12-09): `Source: PyPI JSON API \| Kind: registry \| Location: #/urls/<i>/url \| Asserter: other-party`, and `Rule: running-environment` when the wheel was picked among several. Today the package's download location is the project URL labelled `Source`, else `Homepage`, of the archive's metadata (`_document_main_package.py`, line 84), or none: an output value change on this route |
| A1, A6, A7, A8 | dropped: no element holds the value |
| A3, A4 (W9) | written in the claim form by PR 2.3b; dropped at 6.2 for the same reason (no element holds the file's digest; the package's hash is a Merkle root, with no entry by the hash default); the values are back since 2026-12-25, below |

The selection rule `running-environment` (the wheel picked for this
environment), which today sits only on A8, moves to A2's claim (Q6).
`Rule: latest` survives on A5. The field key of A2's claim is the
builder's (today's entry key is `download_location`).

Before the build, the owner's note on the ruling applies: look for a
consumer of these entries. Found by `grep` (sub-agent, the list in
[pull-requests.md](pull-requests.md)): the user pages
`docs/pypi-urls.md` and `docs/metadata-provenance.md`; the skill
references `pypi-url.md` (sbom-generate) and `pypi-url-base.md`
(sbom-enrich); `skills/sbom-validate/SKILL.md` lines 238 and 241
(`sha256_declared`); the tests `test_generate_pypi_provenance.py` and
the legacy-mapping tests. Not looked for: `--enrich`, fragments merged
by `loom merge`.

Built on its own branch, 2026-12-25, for the file's SHA-256: a second
`Hash` on the main package, after the Merkle root, with a measured claim
(`Agrees` the index's) and the index's own
(`assemble/spdx3/_archive_hash.py`).

A later idea, outside this redesign, which adds values to the SBOM:
write the others SPDX has a property for as properties (the file's
SHA-256 is the one built, above), with their entries,
as the owner's ground at step 4 allows ("may be recorded in the future
if it has a proper key"). The file URL is no longer part of it: Q6
writes it at 6.2. Proposed, not made: a line added to FG-15 of
`working-docs/design/sbom-format-gaps.md` ("No property says how a
package's archive was obtained and verified", which exists) saying the
record's entries go at step 6. The download location on the other
routes, to review by the same test (an element that describes an
artefact): FG-23 of
[sbom-format-gaps-provenance.md](../../sbom-format-gaps-provenance.md),
planned work, not ruled.

What 6.1 prints: today's strings for all eight; every entry has a row
for its `Method` and `Evidence` words, or none
([claims.md](claims.md), "The legacy lookup").

## The Git URL route

The target is a repository, a branch, tag or commit page, or a folder
page of GitHub, GitLab and other hosts. Pitloom clones into a temporary
folder (`extract/remote/git.py`, `fetch_git_project`), resolves the
commit checked out (`_head`: `git rev-parse --verify HEAD`, into
`GitCheckout.commit`), picks a model file or a project folder
(`git_target.py`, `resolve_git_target`) and hands it to the local model
or project generator (`assemble/_generators_git.py`).

### What it writes today

No provenance of its own (0 provenance nodes in the 8 Git files of
`extract/remote/` and in `_generators_git.py`, by the script of
[inventory.md](inventory.md)). Every entry comes from the reader the
checkout is handed to (seen):

- a project URL (a tag page, a stand-in commit): `name` and `version`,
  `Source: pyproject.toml | Field: project.name` (`project.version`),
  as for a local project (step 4);
- a model URL (a branch page, folder `models`): the Safetensors
  reader's entries, `Source: phi-tiny-random.safetensors | ...`, and
  `name: Source: Pitloom generator | Method: file_name_stem` (step 3).

Neither SBOM holds the host, the repository URL, the commit, the ref
asked for (`main`, `v1.2`) or the folder: each was searched for in the
whole SBOM text and none was found (sub-agent, seen). Nothing reads
`GitCheckout.commit` outside `git.py` (`grep` of `src/pitloom` for
`.commit`, read). So [source.md](../source.md) ("A source that can
change", the Git row: "nothing of the fetch") still holds at 5b267982.
Stderr has an `INFO:` naming the URL, repository, branch, tag, commit
and folder (`_git_say.py`, read), which the SBOM does not keep.

### The facts the route has

| Fact | Where it is | Credentials |
| --- | --- | --- |
| the URL given, and the repository URL cloned (after redirects) | `GitPage`, `resolve_git_url` | user information is kept for the clone on the same origin only (`_git_redirect.py`); a URL written in the SBOM must go through the masking helper (`shown_url`), and the safest form drops the user information whole |
| what was asked for: a branch, a tag, a commit, or nothing | `GitTarget` (`ref`, `commit`, `tag`) | - |
| the folder (and a file a page named) | `GitTarget.subdir`, `.file` | - |
| the commit read | `GitCheckout.commit` | - |

### The claims they become

By the rulings of [source.md](../source.md) (A to D, "Rule C: the form
for a branch or a tag") and [asserter.md](../asserter.md) ("A commit
that a ref names is the originator's declared statement ... kind
`repository` with method `read`"):

| Case | Claim on the element's commit |
| --- | --- |
| a branch asked for | `Source: <repository URL> \| Kind: repository \| Location: refs/heads/<branch> \| Asserter: originator \| Basis: declared` |
| a tag asked for | the same with `Location: refs/tags/<tag>` |
| a commit asked for | the same with no `Location` and no `Rule` (C: "the id was asked for") |
| nothing asked for | `Rule: default-branch`, the branch's name not written (C1) |

Where the commit itself is written on the element (rule B), a
code-stage choice [source.md](../source.md) left open: in both places
(Q8, ruled C, 2026-12-09), `externalIdentifier` of type `swhid`
(`swh:1:rev:<commit>;origin=<URL>`) and `software_downloadLocation`
(`git+https://<host>/<path>@<commit>#subdirectory=<folder>`), with a
format-gap entry for the syntax (FG-24 of
[sbom-format-gaps-provenance.md](../../sbom-format-gaps-provenance.md)).
On this route the download location then no longer comes from the
project's `Source` or `Homepage` URL. This session's note, not ruled: a
repository that uses SHA-256 gets no `swhid`, and the run says so. What
`Source` and `Container` say for a claim of a file read from the
checkout (`pyproject.toml`, a model file): `Container:` the repository
URL cloned (user information dropped, masked), the label the file's
path in the repository (`models/phi-tiny-random.safetensors`, not the
bare file name) (Q3, ruled B).

These are new values in the SBOM, not a conversion of entries: they
come in their own PR (6.3, [pull-requests.md](pull-requests.md)), after
Q9 (ruled: the run-record key `asked`). Built 2026-12-23
([git-state.md](git-state.md)), but for the label of a claim of a file
read from the checkout (Q3, ruled B), which is as before.
