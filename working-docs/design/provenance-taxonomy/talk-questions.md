---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Talk: likely questions and answers

See also: [talk-outline.md](talk-outline.md) (the slides; the backups
B1 to B8 these answers point to), [summary.md](summary.md).

Short answers for the 8 minutes of questions after the talk. Status is
`origin/main` at 5bbe9e59 (2026-12-09). Licence conflicts are rare in
the benchmark data: 1 subject in 5,773 (SBOM-MinBench release 0.2, the
status table of its data card); say so if asked how common slide 7's
case is.

1. **How does this relate to SPDX 3 fields and to CycloneDX evidence?**
   In SPDX 3 the claims travel in an `Annotation` and the element's
   `comment`, because SPDX 3.0.1 has no property for the provenance of
   one field; the gaps are in a ledger. A draft SSSOM mapping in this
   folder (`mappings/pitloom-provenance.sssom.tsv`, placeholder
   CycloneDX identifiers) relates method classes and basis values to
   CycloneDX `technique` and `confidence`, as read from the 1.7 schema;
   the exact fit is to verify, and Pitloom writes no CycloneDX.
2. **What does it cost in SBOM size?** For the GGUF example, both forms
   at full detail plus the run record add 1626 bytes, 15 % over the old
   output; a refused model file adds 364 bytes. No corpus was measured,
   and the default detail level `minimal` drops a plain declared entry
   of the originator.
3. **Who decides the closed lists?** The project owner rules each term,
   with a date, and before the release one ledger of every written name
   is signed off. After the release a new word keeps the schema version,
   while a new or changed key is a new version.
4. **Can other tools adopt it?** The values are format-neutral, with no
   tool or format name in a value, and the class names are to be
   published as terms. Whether any other tool writes it today is not
   known to us; that is to verify.
5. **What is released today?** Nothing: release 0.25.2 writes the old
   vocabulary, and no release is cut from `main` before step 9. The
   first release with the new form is planned as 0.26.0.
6. **How are conflicts graded?** A pair of claims for one slot is
   `compatible` if both can be true, `incompatible` if each excludes the
   other; for a licence a closed test of two cases decides. The grade is
   not licence compatibility in the legal sense. The typed record is
   built in code (PR 714); no SBOM holds it yet.
7. **Why a reason class?** A reader can act on six classes (fault,
   limit, policy, denied, reference, unable) without knowing every
   reason, and an older reader that skips a new reason word still
   understands its class. The class is ruled and not built; the names
   were ruled 2026-12-09, recorded in PR 715.
8. **Is there backward compatibility?** No: by the owner's ruling no code
   reads any old form of a provenance annotation; old forms pass a merge
   as text. Every schema version restarts at 1 in the release.
9. **Why is Reason a facet, and not part of Basis?** It answers its own
   question: why is a value missing or partial? And it is written where
   no basis exists: a source outcome has a reason, but no value and so
   no basis. The owner ruled it the sixth facet on 2026-12-09.
10. **What about a value the user typed?** It is a claim of the SBOM
    author: kind `config`, `Asserter: sbom-author`, `Basis: declared`
    (backup B8). Ruled 2026-12-09; on `main` since #715.
11. **How do you know nothing was lost?** A sweep runs the base tree and
    the new tree over the same inputs and compares the SBOMs. Every
    difference must fall in a named class; zero may stay unexplained.
    For project metadata: 89 inputs, 1250 differences, none
    unexplained. A sweep proves only what it recorded: no loss that was
    not ruled, and the same source. The facets themselves are proved by
    tests with literal strings, which fail on the base tree.
12. **What is not done?** The licence output and the conflict record in
    SBOMs; the reason class; the final switch, which removes the old
    form; the release. The remote routes change is held for its sweep,
    a mutation pass and manual checks.

## Not checked

- The CycloneDX facts (answer 1) are as read in
  [vocabularies-considered-sbom.md](vocabularies-considered-sbom.md),
  not read again in the specification.
- The size figures (answer 2) are from two runs of
  [flip-example.md](wiring-step-2/flip-example.md), one model each.
