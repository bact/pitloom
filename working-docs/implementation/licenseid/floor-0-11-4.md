---
Created: 2027-01-02
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID 0.11.4: the floor and its sweep

Status: requirement `licenseid>=0.11.4,<0.12`; Linux, Python 3.14. Compared with
0.11.3, each with its own database, on one Pitloom tree (0.26.2 before the release).

See also: [README.md](README.md), [floor-0-11-3.md](floor-0-11-3.md).

- **No licence database has to be built again.** 0.11.3 and 0.11.4 both write build 14,
  and 0.11.4 reads one of 0.11.3 (tried). One built before 0.11.3 is refused.
- **Pitloom's own check for the Commons Clause stays**, as a second line of defence.

| Set | Result, 0.11.3 to 0.11.4 |
|---|---|
| 457 wheels | one: simplejson 4.3.0, none concluded before, now `AFL-2.1 OR MIT` as declared |
| 9,308 licence texts | no licence gained or lost; 3 give another reason for none |
| Licence and model tests | no expected answer changed |
