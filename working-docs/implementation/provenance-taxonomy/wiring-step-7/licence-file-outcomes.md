---
Created: 2026-12-25
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# What each licence file gave: the rulings built (7.2e)

See also: [output-plan-reading.md](../../../design/provenance-taxonomy/wiring-step-7/output-plan-reading.md) (the plan) and
[questions.md](../../../design/provenance-taxonomy/wiring-step-7/questions.md).

**Review rulings built.** A dependency's own text waits for the PyPI record
(`WeakLicense.own_text`). Only plain UTF-8 text is a custom text. Beside a file
that names licences without one being read (several texts, a notice, a tie, a
near miss) no custom text is declared. At most 32 licence files are read.
Backups and file headers are no licence files.

**Second review, built.** Names: an allow-list of suffixes; a REUSE sidecar
(`logo.png.license`) is of one other file. A `license.file` table's text is
always declared and leaves none concluded, on the sdist route too (the member
is read by its path). Own words beside a file that is read, with no licence
stated, block the conclusion as a near miss does. A value whose words tell of a
licence (`GPL`) is not passed over for a custom text. To confirm by the owner:
`FONT-LICENSE.txt` and `LICENSE-docs` count as the package's, so one of another
licence costs the conclusion.
