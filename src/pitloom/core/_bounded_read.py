# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What is kept of a program's piped outputs as they are read, each in a
thread of its own: its standard output up to a cap, the first or the last
bytes of its standard error. What is kept may be asked while the read still
runs (a program that has exited and left a helper holding its pipe open):
each keeps its chunks under a lock, and reads what the pipe holds as it
comes (:func:`blocks`), never waiting for a full chunk the program will not
write.

See also: :mod:`pitloom.core.bounded_run` (the run that reads them).
"""

from __future__ import annotations

import threading
from collections import deque
from collections.abc import Iterator
from typing import IO, Final, Literal

__all__ = ["READ_CHUNK", "Head", "Sink", "StderrKeep", "blocks"]

#: Bytes read from a pipe at a time.
READ_CHUNK: Final = 64 * 1024

#: Which bytes of a standard error over its cap are kept: the first ones
#: (``head``) or the last ones (``tail``, where a failing program says why).
StderrKeep = Literal["head", "tail"]


def blocks(stream: IO[bytes]) -> Iterator[bytes]:
    """The bytes of *stream* to its end, in blocks of at most
    :data:`READ_CHUNK`, each as soon as the stream holds some (``read1`` of
    a buffered pipe; ``read`` would wait for a whole chunk, which a pipe
    held open after its writer's end never gives)."""
    read = getattr(stream, "read1", stream.read)
    while block := read(READ_CHUNK):
        yield block


class Head:
    """The standard output of a program, read up to *limit* bytes: past
    them the read stops and :attr:`over` is set."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.chunks: list[bytes] = []
        self.size = 0
        self.over = False
        self._lock = threading.Lock()

    def read(self, stream: IO[bytes]) -> None:
        """Read *stream* to its end, or until it holds more than
        :attr:`limit` bytes."""
        for block in blocks(stream):
            self.size += len(block)
            if self.size > self.limit:
                self.over = True
                return
            with self._lock:
                self.chunks.append(block)

    def data(self) -> bytes:
        """The bytes read so far."""
        with self._lock:
            return b"".join(self.chunks)


class Sink:
    """The first or the last *limit* bytes read from a stream (*keep*), and
    a count of the rest."""

    def __init__(self, limit: int, keep: StderrKeep = "head") -> None:
        self.limit = limit
        self.keep: StderrKeep = keep
        self.chunks: deque[bytes] = deque()
        self.kept = 0
        self.total = 0
        self._lock = threading.Lock()

    def drain(self, stream: IO[bytes]) -> None:
        """Read *stream* to its end, keeping :attr:`limit` bytes of it, its
        first or its last: a program cannot fill the disk or memory with its
        messages (kept as ``tail``, at most one read chunk more than
        :attr:`limit` is held at a time)."""
        for block in blocks(stream):
            with self._lock:
                self._keep(block)

    def _keep(self, block: bytes) -> None:
        """Count *block*, and keep what of it the limit has room for."""
        self.total += len(block)
        if self.keep == "tail":
            self.chunks.append(block)
            self.kept += len(block)
            # The oldest chunk goes once the others hold the limit.
            while self.chunks and self.kept - len(self.chunks[0]) >= self.limit:
                self.kept -= len(self.chunks.popleft())
            return
        room = max(self.limit - self.kept, 0)
        if room:
            self.chunks.append(block[:room])
            self.kept += min(room, len(block))

    @property
    def dropped(self) -> int:
        """How many bytes read are not in :meth:`data`."""
        return max(self.total - self.limit, 0)

    def data(self) -> bytes:
        """The bytes kept so far: the first :attr:`limit`, or the last."""
        with self._lock:
            joined = b"".join(self.chunks)
        return joined[max(len(joined) - self.limit, 0) :]
