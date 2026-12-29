---
Created: 2026-12-23
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence families: a stated family and its member

> Superseded in part: the `conflict/1` records named below are those of the
> time of building. 0.26.0 writes no `conflict/1`.

See also: [licence-families-handoff.md](licence-families-handoff.md) (the
ask), [findings-0-10-4.md](findings-0-10-4.md),
[reconcile-0-25-2.md](../../design/provenance-taxonomy/reconcile-0-25-2.md#how-two-licence-statements-relate)
(the relation), `docs/metadata-provenance-licences.md`, "Families of
licences" (what a user reads).

## Ruling (owner, 2026-12-23)

When a project states only a family (`License :: OSI Approved :: BSD
License`) and its licence file's text is a member (`BSD-3-Clause`), Pitloom
concludes the member, records no conflict, and the provenance says the
stated value named only the family. A file outside the family stays a
conflict. `in_family` returning `None` is "cannot tell", never a member.

## The one mechanism

`extract/_license_family.py` is the only caller of `licenseid.in_family()`:

- `named_family(value)`: the value, when it is no SPDX expression, LicenseID
  reads it as no id, and LicenseID knows it as a family with members;
- `in_named_family(value, licence)`: `True`, `False` or `None`;
- `narrowing(first, second)`: which of two values is the family and which
  the member, either way round; `None` unless LicenseID answers `True`.

| Site | Before | Now |
| --- | --- | --- |
| `build_license_elements`, main package (directory, sdist, hook, `embed-wheel --project-dir`) | declared `BSD License`, concluded `BSD-3-Clause`, a `conflict/1` | the same two relationships, no conflict, the note on `hasConcludedLicense` |
| the same, a dependency (project SBOM, `loom env`) | two declared, a `conflict/1` | two declared, no conflict, plus `hasConcludedLicense` to the member with the note |
| `settle_family` (the static against the installed metadata; `setup.py` against `setup.cfg`) | `WARNING:` and `conflict/1` | the member is declared with the note, one `INFO:` |
| `core/dataset_merge` (two references to one dataset) | `WARNING:`, the first kept | the same as the row above |
| typed `_license_relation`, `_license_conclude`, `_license_claims` (not wired) | the family value left out | `silent` at the member (rule `narrowed`), `differs` at the family |

A Hub model, a model folder and `loom wheel` compare no two licences today:
nothing changed there. Wiring step 7, PR 7.2, adds the comparison and calls
the typed modules, which know the families.

The note is the provenance key `Narrowed-From: BSD License` after the
member's entry. It sits on the package's relationship to the member (comment
and Annotation), because the licence element is shared by every package with
that licence: `get_or_create_license_element` takes it off an entry before
it makes the element (`split_narrowed_from`). It is kept at `detail =
"minimal"`.

Two sources are not settled when the family was already kept over a third
source's licence (that conflict's record then lists all three), nor two dataset
references of which one lists several licences: replacing the family's value
would drop the others.

## Sweeps

- **LicenseID 0.10.3 against 0.10.4, the code before this change** (701
  records of `scripts/licence_sweep`): no licence fact moved; one probe
  (`probe/dual-pointer`) lost candidate rows. Of 239 installed licence
  files, one answer moved: numpy 2.5.5 `numpy/random/LICENSE.md`,
  `BSD-3-Clause` (0.9402) to none (`several texts`). So the raised floor
  alone changes no SBOM licence here.
- **This change against `main`, both on 0.10.4**: 447 licence files and 1,156 records
  (projects, sdists, built cases, a model, the installed environment). 13
  conflicts are gone and 12 dependency elements gain a concluded licence
  (colorama, pip-audit, rfc8785, safetensors, trove-classifiers; colorama in
  seven more SBOMs); the 13th is the built case of a project. No declared
  or concluded licence is lost or changed, no conflict gained, no stderr line
  moved. The typed modules, over 164 distributions, conclude the same
  licence for each; 25 now say `narrowed` where they left the classifier out

## Taken, owner to confirm

1. **A header `License: BSD` beside the classifier `BSD License`** (mpmath,
   nodeenv, semantic-version) stays a conflict with the file: the header is
   read first and `BSD` names no family LicenseID knows.
2. **A dependency gets `hasConcludedLicense` in this one case.** The ruling
   says "concludes"; both stated and detected licence stay declared, as #569
   ruled for a dependency.
3. **Two metadata sources**: the member takes the declared licence whichever
   source came first, with an `INFO:`, not a silent choice. A family kept
   over a third source's licence stays; that conflict lists all three.
4. **The key's name**, `Narrowed-From`, after `Normalized-From`.
5. **A family beside an expression of several licences** (`BSD-3-Clause OR
   MIT`) stays a conflict: `in_family()` answers `None`. The typed relation
   is `unknown`, which ends no conclusion: as before, the family is left out
   and the expression concluded.

## Left open

In the ledger, "A licence name LicenseID knows as no family still
conflicts"
([licences-and-licenseid.md](../../design/known-bugs/licences-and-licenseid.md)):
a short header that hides the classifier, a
family's name LicenseID reads as an id (`LGPLv2`), several classifiers, and a
notice or a tie a stated family could settle. Also:

- a classifier beside an SPDX expression in `pyproject.toml` is dropped with
  `license-conflict`, a family of that expression too;
- the typed level of two ids of one family is still "family or member", not
  told apart (`family_of()` of both would tell).
