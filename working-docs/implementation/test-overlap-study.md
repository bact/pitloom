---
Created: 2027-01-01
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Do the dearest tests overlap? A study

See also: [testing-and-review-policy.md](testing-and-review-policy.md),
[ci-test-speed.md](ci-test-speed.md),
[faster-spdx3-validation.md](../design/faster-spdx3-validation.md).

Result: no test was removed. Tests that run the same code still catch
different faults, and most of the time is not in spare tests.

## Method

1. Each test case of a group ran with its own coverage context. Two cases
   "share" when they take exactly the same branches of the group's own code.
2. The test times are those of the Linux 3.14 leg in CI.
3. For merging, 30 faults were planted in the merge code, one at a time, and the
   five dearest test files (186 cases) ran on each one that they reach.
4. The dear cases were read and compared by hand for what differs: system,
   Python version, surface, boundary value.

## Numbers

| Group | Cases | Time | Cases that share | Ceiling |
| --- | --- | --- | --- | --- |
| Merging fragments, with licences | 2,226 | 2,116 s | 889 | 556 s |
| URL masking | 2,847 | 909 s | 1,602 | 239 s |
| Files to validate with | 226 | 291 s | 154 | 153 s |

**The ceiling is not a proposal.** It is the time that would go if one case of
each sharing set stayed. The study shows that this would lose faults.

`tests/messages/test_drift_sources.py` was not compared: asking its cheap
question first takes its dearest test from about 60 s to 1 s.

## Findings

- **Equal branches, different faults.** Of 35 sets of cases with the same
  branches, 4 caught different planted faults. The other 31 are not proved
  equal: the five files caught only 8 of the 30 faults, too few to tell.
  Whether other test files catch the remaining 22 was not checked.
- **Merging:** the dear cases differ in order, form of provenance or id, which
  are boundary values. Validation took 464 of 484 s, and none of the 528
  documents was validated twice, so the gain is in the validator.
- **Masking:** no two shapes of the two big linear-time tests give the same
  text, and for none of the 83 shapes does the path mode run only branches that
  the line mode runs.

## Left for later

`test_a_replaced_file_is_no_verdict`: 108 cases, 60 s, 10 distinct sets of
branches. A case is a file, a fault, an SBOM kind and a validator build. It may
be cut only with a planted fault for each case that goes, which the case that
stays also catches.
