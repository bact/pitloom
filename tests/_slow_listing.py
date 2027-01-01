# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Costly file patterns, and a time limit for a test that
an ordinary listing keeps on the machine that runs it.

Which pattern is slow depends on what matches it: ``fnmatch`` and the ``glob``
of Python 3.12 and older do not go back over ``*a*a*b``, the ``glob`` of 3.13
and pathspec do; ``**/d/**/d`` below a deep folder is slow for every ``glob``.
"""

from __future__ import annotations

import time
from collections.abc import Callable

#: Slow for pathspec (Hatchling) against :data:`LONG_NAME`.
STARS = "*a" * 14 + "*b"
LONG_NAME = "a" * 100
#: Slow for ``glob`` above :data:`DEEP`, on every Python version.
FOLDERS = "**/d/" * 14 + "no.x"
DEEP = "/".join(["d"] * 30) + "/f.txt"


def limit_past(ordinary: Callable[[], object]) -> float:
    """A limit that what *ordinary* does keeps well, start of its process and
    imports included: what passes it was stopped for its patterns."""
    started = time.monotonic()
    ordinary()
    return 2 * (time.monotonic() - started) + 1
