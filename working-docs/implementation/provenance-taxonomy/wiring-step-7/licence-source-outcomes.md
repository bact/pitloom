---
Created: 2026-12-25
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the source outcomes of a licence reading, as built

See also: [output-plan-form.md](../../../design/provenance-taxonomy/wiring-step-7/output-plan-form.md) (the plan, 7.3c),
[no-record.md](../../../design/provenance-taxonomy/wiring-step-7/no-record.md) (the cases, 7a to 7d),
[../reason.md](../../../design/provenance-taxonomy/reason.md) (the reasons) and
[licence-claim-form.md](licence-claim-form.md) (the claims beside them).

**Status:** built, slice 7.3c. The choices below are **taken, owner to
confirm**. No licence, relationship, conflict record, claim or stderr line
changed: records are added, and one setting to the run record.

## What was built

- A licence file that gave no claim, and a stated value passed over, leave one
  `source_outcome` on the package. `extract/_license_root_outcomes.py` makes the
  records from the reading the stderr lines are made from
  (`_license_root_files.say_files`); one function, for the project and for a
  dependency.
- A file not read is told to the caller, not only said:
  `extract/_license_outcomes.py` (`Unread`, `tried_files`), returned by
  `_license_detect.py` and by the sdist, wheel and installed-package readers,
  and carried by `ProjectMetadata.licence_files_tried`.
- Reasons `over-license-file-limit` and `outside-project`; the setting
  `license_file_limit`, `fixed`, in every run record (question 7).
- The records follow the lines, not the candidates of the conflict record;
  `tests/assemble/test_licence_source_outcomes.py` checks that
  a passed-over candidate of the same file carries the same reason.

## Which files of a dependency

Ruled (owner, 2026-12-08,
[reason.md](../../../design/provenance-taxonomy/reason.md)): a file of the project
always; a file of a dependency only when it stopped a conclusion. Built so, for
the outcome `inconclusive`. The files that stopped one are
`Outcome.blocking` (`_license_root_files.with_blocking`), from which stderr says
`none concluded beside MIT`: each file that, put alone beside the statements that
are not in question, leaves nothing concluded. No second rule decides it.

Checked over 13 kinds of metadata and 19 files, alone and in pairs, against a
conclusion made again without each file: every file whose removal lets a licence
be concluded is in it, or is a claim (a second licence, a broken expression).
Two files that each stop it alone are both in it.

Ruled by the owner, 2026-12-25: a dependency that states no licence, and whose
file is unclear, has the record too: the file is why none is concluded. "States
no licence" is a value that names none (`Dual`) or no value; `Proprietary` and
a family (`BSD`) are statements. Nothing but the outcome is added.

## Confirmed (owner, 2026-12-25), but for item 20

1. **The files past the 32-file cap are one record**, as they are one
   `WARNING:`, under the first of them with no record or claim of its own, with
   the count of such in its `Note` (`license files, file limit 32; 8 of 40 not
   read for a licence`: a dependency's are read for their copyright notices).
   One that `license.file` names, or that is over the byte cap, has its own and
   is not counted, so the number may be below that of the `WARNING:`. When each
   has its own record or claim, or is blank and was read by its name, there is no
   record of the cap: a file that gives the licence is not `refused`.
2. **One reason for both caps**, `over-license-file-limit`; the `Note` tells
   which. stderr keeps the bare `[over-cap]`: no line may change here.
3. **`tool-missing` is `failed`** with `Note: LicenseID database`, also for a
   database that is there and cannot be used. A file that is no plain UTF-8 text
   is `failed`, `format-unsupported`; one that cannot be opened is `failed`,
   `file-unreadable`. The plan names neither of the last two.
4. **`no-match` or `names-no-license`** follows the line: a text matched against
   the database that is no licence's, or one that names licences and holds the
   text of none, is `no-match`; a text too short to match that names none is
   `names-no-license`. The line says "names no licence" of both when a licence
   is stated.
5. **A notice, a tie or a near miss of the licence concluded has its outcome
   too**, for the project: the file is not declared, and no claim names it in
   `agrees`. For a dependency it stopped nothing, and has none.
6. **A placeholder** (`UNKNOWN`) the metadata states leaves none: it is no
   statement. One a file holds beside a stated licence is
   `names-no-license`; alone it is the claim `NOASSERTION`.
7. **A blank file has none**: it has no line either.
8. **A file outside the project that `license.file` names** is the source by its
   path with `/`, its `..` collapsed (`x/../LICENSE` is `LICENSE`, one record
   with the link found by name). A path from a root or a drive (`C:x`, `\x`)
   differs between machines, so the source is then the key,
   `project.license.file`. An sdist has no such record, nor a line: it is no
   member of the archive.
9. **On the Hatchling route** the file that `license.file` names is read by
   Hatchling, before Pitloom: it is never refused there.
10. **A wheel's licence files** are read as a project's (7.2f). One refused (a cap,
    a Git LFS pointer) or that cannot be read (a link) is recorded by its path in
    the wheel, one read by its name.
11. **A dependency's file not read because its metadata states a licence** has
    none: nothing was tried. One refused when it was opened for its copyright
    notices has one.
12. **Order**: the stated values, then the files as they are read; a refused
    one stands where it was tried.
13. **`refused` and `failed` are recorded for a dependency too**, whether or not
    the file stopped a conclusion: the paragraph of the ruling is about a source
    read that gave no claim, and nobody knows what a file not read would do.
14. **A value a dependency states that is passed over** (`Dual`, an old
    classifier) is recorded always, as built: the ruling speaks of files.
15. **A dependency's file with nothing stated beside it** (one file of several
    texts, silent metadata) stopped no conclusion, as there is none without it.
    It had no outcome; **ruled by the owner, 2026-12-25: it has one** (above).
    What spoke for it:
    this is where a reader most needs the reason. The SBOM states no licence, and
    nothing in it said that a file was read, or why it gave none; stderr says it
    with `-v` only.
16. **A file `license.file` names whose text is declared has none**, whatever its
    line says (`holds several licences`): its words are declared, a claim.
17. **A file of `LICENSES/` that nothing needed**, as one at the top is the
    licence, is not matched and has no record.
18. **A credential in a path** is masked in a record, as on stderr. A claim's
    source is written as it is, and the credential check says so or refuses the
    SBOM; a record that did the same would add that line, or that refusal, for a
    file the SBOM did not name before.
19. **A Git LFS pointer past the cap that `license.file` names** has its record
    and no line of its own: the `WARNING:` of the cap is the only one, as before.

20. (Taken, owner to confirm.) **A licence file that is a link to nothing** (dangling, a loop, an overlong
    target) is a file not read: `failed`, `file-unreadable`, beside its
    `WARNING:`, on every route, in a `.zip` sdist too. A link out of an archive
    is `refused`, `outside-project`. A dependency's file in a ZIP archive on
    `sys.path` is `failed`, `file-unreadable`. The reader is `_license_link.say_unread`,
    which says the line and gives the reason. One of code the package bundles has
    a record only when the package lists it (it is opened for its notices).
    A link to a member of the archive, tar or `.zip`, is read as that member.

## Found, not changed

- Without the LicenseID database, a file that says "Licensed under either of
  Apache-2.0 or MIT" is `names-no-license` (with it, `no-match`), as its line
  says "names no licence": what a word names is asked of the database.

## Not done here

- Models, Hub cards and datasets, and a `CITATION.cff` that cannot be parsed
  (no line names a licence for it). A `codemeta.json` that cannot be parsed is
  said by a `WARNING:` ("not valid JSON for license files"), with no source
  outcome.
- `scripts/content_sweep` rule tables describe earlier runs and are unchanged.

## Links of an archive: found, not changed

- `ArchiveLinks.follow` collapses `nodir/..`, a directory the archive has not,
  and the last `/` of `real.txt/`, as Windows does. Both dangle once unpacked on
  Linux, and an sdist's `LICENSE` that is such a link is read. To tell needs
  the set of the archive's directories.
- A `LICENSE` of an sdist that links to `PKG-INFO` or `pyproject.toml` has no line, outcome or
  licence: the member is read as metadata alone.
