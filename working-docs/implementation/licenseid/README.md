---
Created: 2026-11-06
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID implementation notes

How Pitloom adopted LicenseID (Pitloom 0.23.0) and what it found
upstream.

See also:
[roadmap-completed.md](../roadmap-completed.md#shipped-in-0230-prs-434-446),
[license-pipeline.md](../license-pipeline.md),
[licenseid-handoff.md](../../design/licenseid-handoff.md)
(the asks to LicenseID),
[licenseid-0-10-1-adoption.md](../../design/licenseid-0-10-1-adoption.md)
(what is left of the 0.10.1 plan),
[license-layers.md](../../design/license-layers.md),
[license-resolution-categories.md](../../design/license-resolution-categories.md),
[license-rules.md](../../design/license-rules.md),
[licences-and-licenseid.md](../../design/known-bugs/licences-and-licenseid.md)
(open entries).

- [adoption-plan.md](adoption-plan.md): the plan, its rulings and
  measurements.
- [adoption-built.md](adoption-built.md): what was built, the final gate and
  the 0.22.1 to 0.23.0 sweep.
- [upstream-issues.md](upstream-issues.md): findings for LicenseID, with
  reproducers, ready to file as one issue.
- [floor-0-9-4-sweep.md](floor-0-9-4-sweep.md): the licence answers under
  LicenseID 0.9.3 and 0.9.4, before the 0.25.0 floor raise.
- [adoption-0-10-1.md](adoption-0-10-1.md): the 0.10.1 floor, what it
  made needless, the 301-file and SBOM sweeps.
- [licence-families-handoff.md](licence-families-handoff.md): the ask for
  licence families (`in_family`, `family_of`, `relation`) so a generic
  trove classifier can narrow to its file's licence without a conflict
  (#569).
- [licence-families-built.md](licence-families-built.md): what was built on
  `in_family`, the 0.10.4 floor, its sweeps, decisions to confirm.
- [licenseid-0-10-2-adoption.md](../../design/licenseid-0-10-2-adoption.md):
  what 0.10.2 answers of Pitloom's handoff items, measured with real runs
  (2026-12-11), and what Pitloom has not adopted.
- [findings-0-10-4.md](findings-0-10-4.md): the sweep and test comparison of
  0.10.1 with 0.10.4, and what to report to the LicenseID maintainer.
- [floor-0-10-5.md](floor-0-10-5.md): the 0.10.5 floor, its sweep, and the
  notice beside a whole text that Pitloom asks for itself.
- [licence-relation-handoff-prompt.md](licence-relation-handoff-prompt.md):
  the prompt to paste into a LicenseID session (2026-12-05): families,
  the relation by level and kind, a variant the input does not state,
  a tag beside a text. Not handed over yet.
- [floor-0-11-1.md](floor-0-11-1.md): the 0.11.1 floor, its sweep, and a wish for
  `compare()`.
- [floor-0-11-4.md](floor-0-11-4.md): the 0.11.4 floor: what changes, and why no
  database is built again.
- [floor-0-11-3.md](floor-0-11-3.md): the 0.11.3 floor: what its release candidates
  changed, and how altered licence texts found faults in them.
