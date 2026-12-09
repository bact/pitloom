# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Report what still uses the old provenance machinery.

Walks the Python files under each root with :mod:`ast` (nothing is imported
or run) and lists every reference to the names of ``_names.ROWS``: the old
string builders and parser, ``LegacyForm`` and its licence sibling, the old
comment prefix, the ``legacy`` key, the ``fields/1`` marker and the rest of
the inventory of step 9. Each row of the table cites its inventory item.

Usage::

    python -m scripts.legacy_remainder [--root src] [--root OTHER ...]

Stdout is data only, one reference per line: ``FILE=<path> ITEM=<id>
NAME=<name> USE=<import|call|ref|def|string> LINE=<n>``, in the order path,
line, name. Stderr: a ``WARNING:`` for a file that does not parse or read
(the walk goes on) and an ``INFO:`` count summary. Exit status: 0 whenever
the walk ran (a report, not a gate), 2 for a bad argument (no such root,
or a root under ``tests/fixtures``).

See also: ``working-docs/implementation/legacy-remainder-report.md``,
``tests/scripts/test_legacy_remainder.py``.
"""

from __future__ import annotations

from ._names import ROWS, Row
from ._scan import Hit, is_fixture_path, python_files, scan_source

__all__ = ["ROWS", "Hit", "Row", "is_fixture_path", "python_files", "scan_source"]
