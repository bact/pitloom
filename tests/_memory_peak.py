# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The peak memory a block of a test allocates, by :mod:`tracemalloc`,
whether tracing is on already (``PYTHONTRACEMALLOC``, ``-X tracemalloc``)
or not: the peak is reset at the start and measured from the memory traced
then, and tracing is stopped only when this helper started it.
"""

from __future__ import annotations

import tracemalloc
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass


@dataclass
class Peak:
    """What a block allocated at most, in bytes, over what was traced when
    it started; set when the block ends."""

    allocated: int = 0


@contextmanager
def memory_peak() -> Generator[Peak, None, None]:
    """Trace the allocations of the block; the :class:`Peak` yielded holds
    its peak once the block ends (also when it raises)."""
    started = not tracemalloc.is_tracing()
    if started:
        tracemalloc.start()
    tracemalloc.reset_peak()
    before = tracemalloc.get_traced_memory()[0]
    peak = Peak()
    try:
        yield peak
    finally:
        peak.allocated = tracemalloc.get_traced_memory()[1] - before
        if started:
            tracemalloc.stop()
