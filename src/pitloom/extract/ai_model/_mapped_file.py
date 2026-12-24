# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model file memory mapped for a standard-library reader, never read
whole: the one way the TensorFlow Lite and Core ML adapters open a file,
so both turn every failure to open, read or map it into the same
``ValueError``.

See also: :mod:`pitloom.extract.ai_model.tflite` and
:mod:`pitloom.extract.ai_model.coreml` (the callers).
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from mmap import ACCESS_READ, mmap
from typing import TYPE_CHECKING

from pitloom.core.internal_error import reraise_internal
from pitloom.core.quote_source import quote_source

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from pathlib import Path
    from typing import BinaryIO

__all__ = ["mapped", "read_failure"]


def read_failure(label: str, shown: str, exc: Exception) -> ValueError:
    """The error of a *label* file (``TensorFlow Lite``, ``Core ML``),
    *shown* as :func:`~pitloom.core.quote_source.quote_source` quotes it,
    that could not be read or mapped (*exc*)."""
    return ValueError(f"Failed to read {label} file {shown}: {exc}")


def _open(path: Path) -> BinaryIO:
    """*path* opened for binary reading."""
    # pylint: disable-next=consider-using-with
    return open(path, "rb")  # closed by mapped


@contextmanager
def mapped(
    model_path: Path, label: str, opener: Callable[[Path], BinaryIO] = _open
) -> Generator[bytes | mmap, None, None]:
    """The file at *model_path* memory mapped for reading (``b""`` when it
    is empty: an empty file cannot be mapped), unmapped and closed on exit.
    *opener* opens it (one that confines it to a directory, for a file of a
    model directory); what else than an ``OSError`` it raises goes out.

    Raises:
        ValueError: The file cannot be opened or read (an ``OSError``,
            raised in the ``with`` body too), or mapped: larger than the
            address space (a file over 2 GB on a 32-bit Python:
            ``OverflowError``), or emptied since its size was looked at
            (``ValueError``). Each as :func:`read_failure` words it.
    """
    try:
        with opener(model_path) as handle:
            if not os.fstat(handle.fileno()).st_size:
                yield b""
                return
            try:
                data = mmap(handle.fileno(), 0, access=ACCESS_READ)
            except (OverflowError, ValueError) as exc:
                reraise_internal(exc)
                raise read_failure(label, quote_source(model_path), exc) from exc
            with data:
                yield data
    except OSError as exc:
        raise read_failure(label, quote_source(model_path), exc) from exc
