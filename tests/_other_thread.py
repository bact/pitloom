# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Another thread's call let in between two steps on a shared table."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor, wait
from typing import Any

#: Seconds the reader waits for the other thread: only one that waits for the
#: reader (a lock) needs them.
LET_IN = 5

_NONE_GIVEN = object()


class TableReadTwice(OrderedDict[Any, Any]):
    """A table whose first read, once :meth:`let_in` is called, runs a call in
    another thread before it goes on."""

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self._pool: ThreadPoolExecutor | None = None
        self._call: Callable[[], object] | None = None
        self._other: Future[object] | None = None

    def let_in(self, call: Callable[[], object]) -> None:
        """Run *call* in another thread at the next read."""
        self._call = call

    def others(self) -> object:
        """What the other thread's call returned; raises what it raised, and
        fails when no read let it in."""
        assert self._pool is not None and self._other is not None
        with self._pool:
            return self._other.result(30)

    def _read(self) -> None:
        call, self._call = self._call, None
        if call is not None:
            self._pool = ThreadPoolExecutor(1)
            self._other = self._pool.submit(call)
            wait([self._other], LET_IN)

    def __contains__(self, key: object) -> bool:
        found = super().__contains__(key)
        self._read()
        return found

    def get(self, key: Any, default: Any = None) -> Any:
        """The value of *key*, read before the other thread's call."""
        found = super().get(key, default)
        self._read()
        return found

    def pop(self, key: Any, default: Any = _NONE_GIVEN) -> Any:
        """The value of *key*, or *default*, taken before the other thread's call."""
        given = () if default is _NONE_GIVEN else (default,)
        found = super().pop(key, *given)
        self._read()
        return found

    def items(self) -> Any:
        """The items, as they are after the other thread's call."""
        self._read()
        return super().items()

    def __iter__(self) -> Iterator[Any]:
        keys = super().__iter__()
        self._read()
        return keys
