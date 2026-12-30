---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: the Git commit in an SBOM

See also: [README.md](README.md) (index of these notes),
[remote-git-sources.md](remote-git-sources.md) (reading a Git URL on any forge),
[credential-check-lessons.md](credential-check-lessons.md) (the masking used
here), [identity-and-archives.md](identity-and-archives.md) (what a package id
is made of),
[git-state.md](../../design/provenance-taxonomy/wiring-step-6/git-state.md)
(what was built, and the choices that wait for the maintainer).

An SBOM made from a Git URL did not say which commit was read. PR #826 (0.26.0)
records it. Facts marked *run* were run on `main` at eaae11b53 on 2026-12-30,
against a loopback Git server; *read* ones were read in the code or a test
there; *record* ones are from the PR or its work notes and were not run again.

## 1. Where SPDX 3 can hold a commit

- **Two fields, each short of something.** *Run*: the described package gets
  `software_downloadLocation` `git+<repository>@<commit>` and an
  `externalIdentifier` of type `swhid`,
  `swh:1:rev:<commit>;origin=<repository>`. The SWHID is typed, so a reader can
  parse it, but it does not hold the folder. The location holds the folder
  (`#subdirectory=<folder>`), but SPDX 3.0.1 fixes no syntax for a version
  control location (gap FG-24 of
  [sbom-format-gaps-provenance.md](../../design/sbom-format-gaps-provenance.md));
  this one is pip's and the PURL specification's.
  Do: write both, and record the missing syntax as a gap of the format.
- **A SWHID holds SHA-1 only.** *Read*: a repository with SHA-256 object ids
  gives 64 hex digits, which `swh:1:rev:` cannot hold. It gets no `swhid`, and
  one `INFO:` (`git-swhid-unusable`) says that the commit is in the location
  alone. Cutting or rehashing the id would name another object.
  Do: test the length of the id, and say which field lacks it.
- **The `origin` qualifier has its own escapes, on top of the URL's.** *Read*:
  `%` becomes `%25` first, then `;` becomes `%3B`; in the other order the `%` of
  `%3B` is escaped again. The rule was taken from the source of `swh.model`
  8.4.1, not guessed (*record*).
  Do: for a value inside a value, escape for the inner syntax, then the outer,
  and take the order from the reference implementation.
- **A folder name is no URL text.** *Read*: a `%` in the folder's name on disk
  is encoded; a `%` in the repository's URL is not, as that is encoded already.
  Do: know for each part whether it is a name or already encoded text.

## 2. What was asked for and what was read

- **Three questions, three answers.** A branch, a tag and "nothing named" all
  lead to a commit, and only the claim beside it tells them apart: a `Location`
  `refs/heads/<branch>` or `refs/tags/<tag>`, or `Rule: default-branch`. *Read*:
  by the general rule for plain claims these are written at `detail = "full"`
  only, so a default SBOM has the commit and not the branch. That was a
  surprise: the first end-to-end trial had both values and no claim (*record*).
  Do: look at the default output, not only at the most detailed one.
- **Keep the address asked for only when it differs.** *Read*: the run record's
  `asked` is written when the server moved the repository, or when the revision
  named is not the commit read. `http` to `https`, a trailing `/`, `.git`, a
  default port and percent-encoding are no difference. Without that list every
  GitLab address typed without `.git` would look moved.
  Do: define "the same repository" before you record a move.
- **An annotated tag has an id of its own.** *Read*
  (`test_a_tag_objects_id_is_no_commit_id`): a URL can name the 40 hex digits of
  the tag object. Git reads the commit it marks, so the id read is another than
  the id asked for. The first version recorded it as if the commit had been
  named; the second reviewer found it.
  Do: compare the id asked for with `HEAD` after the checkout.
- **An address that names nothing is worth a record.** *Record*: an Azure DevOps
  `version` can name no branch, tag or commit, and the default branch is read
  instead. The first reviewer found an internal error for a blank one and no
  record for one without a `path`; the second, one passed over without a word.
  Do: for each query key you read, test it blank, repeated, encoded and alone.

## 3. Identity

- **Two commits, one id.** *Run*: a repository of two commits that differ only
  in a file outside the wheel gives two SBOMs whose element ids are all equal
  (12 of 12), while the commit in them differs. The ids are made from what is
  packaged, so this is by design, and a fork with equal files shares them too.
  *Run*: `loom merge` of the two gives one package with one location, warned of
  as `fragment-conflict`, and with both SWHIDs, of which no line tells.
  *Run*: from 0.26.1 the merge keeps the SWHID of the commit its download
  location names, with a warning, so location and SWHID agree (#1022).
  Do: decide whether an id stands for content or for origin, and say what a
  merge does with two origins of one content.
- **New facts can move old ids.** *Read* (`test_no_other_id_moves`): the claims
  are in the last `fields` Annotation, so no such id before it changes. The
  first form of that test was too weak to show it, as a reviewer said: it did
  not check that the last Annotation is the one with the new claims.
  Do: when you test that nothing else changed, assert that something did.

## 4. Credentials in a field made from a URL

- **Dropping the user information is not enough.** *Read*: the user information,
  the query and the fragment are left out of the new fields, and a path part
  with the shape of a known access token is masked (`ghp_***`), in every
  credential mode. Such a location no longer resolves; that was the lesser harm.
  Do: for each new field made from a URL, list every part that can hold a
  secret.
- **A mask can look like a credential.** *Record*: masking a folder name gave
  text that the credential check still flagged, so the strict mode refused an
  SBOM that held no secret. The second reviewer found it. The same fault came
  back in merges ([credential-check-lessons.md](credential-check-lessons.md)).
  Do: run the detector on the masker's own output.
- **A bound for one record is a bound for its input.** *Read*: the run record
  takes printable text of at most 2,048 characters, so a longer address (its
  query and fragment aside, for Git), or one with an invisible character, is
  refused when it is read, not when it is written.
  Do: check at the entry what the last writer cannot hold.

## 5. How it was checked

- *Record*: a sweep of 38 inputs in 152 runs on each side had 0 unexplained
  differences and lost 0 inputs. It showed no other change in those inputs; it
  did not show that the commit was the server's. A test that asks the server
  does (`tests/assemble/test_generate_git_state.py`).
  Do: say what a before/after sweep cannot show, and test that apart.
- *Record*: every changed source file had full branch coverage at the end, but
  two reviews found most of the faults named above. Coverage counts lines and
  branches reached, not questions asked.
  Do: hold a review for what a URL can say, apart from the coverage gate.

## Not checked

- Mutation testing was not run for PR #826, and the live Git platforms were not
  asked again for it.
- What the commit adds to a count of minimum elements was not measured. Any such
  figure is provisional until the SBOM-MinBench rerun.
- No consumer was tested: whether other tools read this location or the SWHID is
  open.
