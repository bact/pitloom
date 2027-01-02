---
Created: 2026-12-11
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID 0.10.2: what it answers, what Pitloom has not adopted

Status: the licence families are built (2026-12-23, #819,
[licence-families-built.md](../implementation/licenseid/licence-families-built.md)),
with the requirement `licenseid>=0.10.4,<0.11` (0.10.5 since 2026-12-24,
[floor-0-10-5.md](../implementation/licenseid/floor-0-10-5.md); 0.11.1 since
2026-12-29, [floor-0-11-1.md](../implementation/licenseid/floor-0-11-1.md); 0.11.3 since
2027-01-01, [floor-0-11-3.md](../implementation/licenseid/floor-0-11-3.md); 0.11.4
since 2027-01-02, [floor-0-11-4.md](../implementation/licenseid/floor-0-11-4.md)); the
exception texts are not.
Measured 2026-12-11 with 0.10.1 and 0.10.2: no public name is
removed or renamed, and the wheel and environment SBOMs below are the same
under both releases apart from the `Tool: licenseid==` string. Pitloom never
edits the LicenseID repository.

0.10.3 and 0.10.4 (2026-12-23) add no API Pitloom lacks and move no SBOM
licence fact; the items below still hold. See
[findings-0-10-4.md](../implementation/licenseid/findings-0-10-4.md).

See also: [roadmap.md](roadmap.md),
[licenseid-0-10-1-adoption.md](licenseid-0-10-1-adoption.md) (the several-texts
ruling),
[licenseid-handoff.md](licenseid-handoff.md),
[known-bugs/licences-and-licenseid.md](known-bugs/licences-and-licenseid.md),
[licence-families-handoff.md](../implementation/licenseid/licence-families-handoff.md).

## Source

LicenseID's `working-docs/handoffs/pitloom.md` (last modified 2026-12-10), which
lists what each Pitloom handoff item became upstream. Its claims are declared;
the "Measured" column below is Pitloom's own run.

## Handoff items against a real run

Method: LicenseID 0.10.1 and 0.10.2 in separate virtual environments, each with
its own `HOME` (so its own database, built with `licenseid update --source
packaged`); `loom wheel` on ten PyPI wheels (certifi 2026.11.20, mdurl 0.1.2,
tqdm 4.70.1, ruff 0.17.7, sympy 1.14.0, mypy 2.4.1, librt 0.17.0,
exceptiongroup 1.3.2, numpy 2.5.5, typing_extensions 4.16.0) and `loom env`, both
with `--creation-datetime 2026-01-01T00:00:00Z`; `licenseid detect --json` on
the licence files of certifi, mdurl, tqdm and numpy; one project whose `LICENSE`
is the Apache-2.0 text then the LLVM exception text; Pitloom's tests selected
by `-k licen`.

| Item | LicenseID 0.10.2 says | Measured | Pitloom state |
| --- | --- | --- | --- |
| D1: a whole text inside a longer file | answered since 0.10.1 | mdurl, tqdm: `MIT`, same as 0.10.1 | resolved (0.25.2) |
| D2: several texts | no answer, `REASON=several texts` | numpy `LICENSE.txt`: no answer; `TEXTS` = BSD-3-Clause, BSD-3-Clause-Open-MPI, GPL-3.0-only | unchanged, by design |
| D3, C6: certifi's MPL-2.0 notice | notice alone answers; certifi still not | certifi `LICENSE`: no answer, `REASON=below threshold`, as 0.10.1 | **not resolved**; read certifi from its declared value |
| C5, D4: exception texts | new `EXCEPTIONS` field, new `REASON=exception text` | numpy: `EXCEPTIONS=GCC-exception-3.1`; Apache-2.0 then LLVM exception: no answer (0.10.1: `Apache-2.0`) | **Pitloom does not read it**: see "The exception text" |
| Licence families | `family_of()`, `in_family()`; no `relation()` | the API answers as the note says (`0BSD` is `BSD License`, `MIT OR Apache-2.0` is `None`, `GPL-2.0-only` against `GPLv2+` is `None`) | adopted 2026-12-23 |
| Findings 2 to 10, one `SPDX-License-Identifier` line | resolved 0.10.1 | nothing to run | resolved |

Output: the ten wheel SBOMs and the `loom env` SBOM differ from 0.10.1 only in
the tool string. Pitloom's licence tests (`-k licen`) fail the same set under
both releases (144 failures and 14 collection errors from this sandbox's
missing network and test dependencies, not from LicenseID).

## What is left to do

1. **The exception text (new, open).** `Detection["exceptions"]` is read
   nowhere in `src/pitloom` (`grep exceptions`), and the new refusal reaches
   Pitloom as a detection with no expression. A project whose licence file is
   the Apache-2.0 text beside the LLVM exception gave `Apache-2.0` with 0.10.1
   (the exception dropped) and now gives **no licence and no message** (no
   `license-ambiguous`, nothing on stderr): a silent change of the SBOM. LicenseID
   changed 12 of 4,539 popular licence files, all Apache-2.0 beside
   LLVM-exception. Needed: say it (a message code by cause, `exception text`),
   record `EXCEPTIONS` beside `TEXTS` as the note asks (a declared
   `Apache-2.0 WITH LLVM-exception` is backed by both), and never join an
   exception to a licence with `WITH` from a file alone (LicenseID does not).
   Ledger entry: [licences-and-licenseid.md](known-bugs/licences-and-licenseid.md).
2. **Licence families.** Use `family_of()` and `in_family()` for the
   classifier-narrowing case of #569. Today `loom env` still annotates
   `colorama`, `pyelftools`, `rfc8785`, `semantic-version` and
   `trove-classifiers` with a licence conflict, the same five under 0.10.1, as
   the ledger entry says. `relation()` is not built upstream: widening
   (`-only` stated, `-or-later` found) and the other relations stay Pitloom's
   (`extract/_license_relation.py`, whose docstring still says LicenseID has no
   family data: correct it when a call is added). Rules of the 2026-12-08
   notes: a family is a name-and-steward line, never obligations; a licence
   WITH an exception is read as its licence; the bare deprecated GNU ids stand
   for both twins, so `in_family("GPL-2.0", ... "(GPLv2+)")` is `None`.
3. **The requirement.** Raise the floor to `>=0.10.2,<0.11` in the change that
   calls `family_of()`, `in_family()` or `exceptions()` (an absent name is an
   `ImportError` on 0.10.1), and grep every spelling of the floor then:
   `pyproject.toml`, `README.md`, `docs/github-action.md`,
   `docs/metadata-provenance-licences.md`, `skills/sbom-generate/` (three
   files) and the CHANGELOG entry. A database built by 0.10.1 reports
   `build v11 outdated`; `license-db-unusable` already tells the user to run
   `licenseid update --source packaged`, so no new text is needed.
4. **Certifi.** Nothing to build: a licence file of prose with an MPL notice
   stays unanswered, and the declared value is read.
5. **The 301-file sweep.** Not re-run: the LicenseID note says some answers
   move (GNU and MPL notices, a licence text beside an exception text), so the
   next change that depends on a file's answer runs the sweep of
   [adoption-0-10-1.md](../implementation/licenseid/adoption-0-10-1.md) with
   0.10.2 first.

## Not measured

- A GNU notice without "or later": the note says it still gives no answer;
  not run here.
- The `-only` or `-or-later` variant of a notice: no new claim in the note.
- Windows and macOS: the run was Linux only.
