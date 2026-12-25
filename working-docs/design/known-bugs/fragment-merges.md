---
Created: 2026-12-25
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: merging SBOMs

See also: [known-bugs.md](../known-bugs.md) (index, severity scale, rules for
adding an entry), [extraction-and-fragments.md](extraction-and-fragments.md)
(older entries about fragments) and
[fragment-relationship-amend.md](../../implementation/fragment-relationship-amend.md).

What `loom merge` and a build with fragments do with elements of one id.

## Open

- [ ] **A merge repeated with one of its parts adds an `other` relationship that
  says nothing (S).** Only for one whose `spdxId` another relationship holds in
  the other file: `loom merge` of the result and that fragment again gives one
  more each time. An `other` with no text or note is never taken for another one
  (R-82), so the renamed one is not found. Fix: find an equal one under an id
  that a merge minted. *Found 2026-12-25, review of the relationship classes.*
- [ ] **Two licence elements of one `spdxId` are folded though they are two
  licences (S).** `loom project` run twice, the second time with the metadata of
  one more dependency known, numbers its `LicenseExpression-N` differently;
  `loom merge` of the two keeps the first's expression for the id, with a
  `fragment-conflict` `WARNING:`, so packages of the second get a licence nobody
  states. Two relationships of one id are told apart since 0.26.0. Fix: a licence
  element whose canonical value differs is another one, as for a digest.
  *Found 2026-12-25, review of the relationship classes.*
- [ ] **A merge keeps one of two objects of one `spdxId` in a fragment, in
  silence (S).** The binding's reader, `spdx3.JSONLDDeserializer`, keeps one
  object per id, so the merge never sees the other. Repro: a fragment with two
  `software_Package` of `spdxId` `https://e.org/p`, named `one` and `two`; `loom
  merge DIR` exits 0 with one of them and no line. `loom fragment validate`
  fails the file. Fix: compare the ids of the raw `@graph` in `parse_fragment`
  (`_fragments_read.py`) and say one `WARNING:` (`fragment-conflict`) for a
  repeat with other content. *Found 2026-12-25, fresh read of the skills.*
- [ ] **A person's conclusion under the id of Pitloom's goes with it (S).** A
  copy of a Pitloom SBOM with the provenance taken out keeps the id of its
  `hasConcludedLicense`. Merged after the original, with a third file that
  concludes another licence for the package, the copy's conclusion is dropped
  too; merged before, it stays. Fix: once a conclusion not Pitloom's folds into
  one of Pitloom's, it is no longer Pitloom's alone (`PitloomConclusions`).
  *Found 2026-12-25, review of the relationship classes.*
- [ ] **`loom merge` fails on a licence folded, then dropped (S).** Two Pitloom
  SBOMs that conclude MIT, which nothing declares, and a file that concludes ISC
  for each package: `reference-not-found`, as the `unification` Annotation still
  names the MIT element that went with the conclusions. No SBOM is written. Fix:
  leave out the events of an element that is gone.
  *Found 2026-12-25, review of the relationship classes.*
- [ ] **An edge of an edge of an edge can name two (S).** Two files number three
  nested relationships alike and differ in the innermost: the outermost, looked
  up before the middle one has its new id, is taken for one with both. No known
  tool writes such edges. Fix: `lookup_rank` (`_fragments_annotations.py`) by
  the depth of nesting. *Found 2026-12-25, review of the relationship classes.*
