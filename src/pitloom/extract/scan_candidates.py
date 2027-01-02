# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a producer hands the AI model scanner: the names a scan looks at,
each file that may be a model (:class:`ModelCandidate`) with the gate of the
formats it does not read (:class:`ReaderGate`), and each file that may use
one (:class:`UsageSource`).

See also: :mod:`pitloom.extract.scanner` (the shared policy that reads
them), :mod:`pitloom.extract.scanner_project` and
:mod:`pitloom.extract.scanner_wheel` (the producers) and
:mod:`pitloom.extract._model_directory` (a directory that is a model).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from pathlib import Path, PurePath, PurePosixPath
from typing import IO

from pitloom.core.ai_metadata import AiModelFormat, model_file_suffixes
from pitloom.core.file_hash import HexDigests
from pitloom.core.lfs_pointer import LfsPointer
from pitloom.core.source_path import SourceNames
from pitloom.extract.ai_model.unread_formats import could_be_unread_model
from pitloom.messages import Message, emit
from pitloom.messages.models import READER_UNSAFE, READER_UNSAFE_TWINS

__all__ = [
    "BesideFiles",
    "ModelCandidate",
    "ReaderGate",
    "UsageSource",
    "is_model_candidate_name",
    "is_scan_candidate",
    "plausible_model_names",
]

# The scanner's: a gate's line is the scan's.
log = logging.getLogger("pitloom.extract.scanner")

# Extensions that might genuinely be AI models.
_ALLOWED_EXTS: frozenset[str] = model_file_suffixes() | {".zip"}


def is_model_candidate_name(distribution_path: str) -> bool:
    """Whether *distribution_path*'s suffix could be an AI model file of a
    format Pitloom reads."""
    return PurePosixPath(distribution_path).suffix.lower() in _ALLOWED_EXTS


def _plausible(name: str, listed: Callable[[str], bool]) -> bool:
    """Whether the file *name* (a bare name) could be an AI model file by
    its name alone, *listed* saying which bare names are beside it:
    :func:`is_model_candidate_name`, or a format with no reader
    (:func:`~pitloom.extract.ai_model.unread_formats.could_be_unread_model`:
    an ``.xml`` only beside its ``.bin``). The one name rule of a project
    or wheel scan, the ID registry's walk and a folder target."""
    return is_model_candidate_name(name) or could_be_unread_model(name, listed)


def plausible_model_names(names: Iterable[str]) -> list[str]:
    """The *names* (the bare names of a folder's files, the folder's whole
    listing) that could be AI model files by their names alone, sorted as
    plain ``str`` (:func:`_plausible`). What a folder target counts toward
    its cap and sniffs; nothing is read here."""
    listed = frozenset(names)
    return sorted(name for name in listed if _plausible(name, listed.__contains__))


@dataclass(frozen=True)
class ReaderGate:
    """Formats a producer does not read, because their reader can crash,
    hang or exhaust memory on a hostile file, and Ctrl-C cannot interrupt
    it. Such a model keeps a format-only entry.

    Attributes:
        formats: The gated formats.
        announce: Called by :meth:`report` once per gated format met, with
            that format; returns whether to name it in the ``INFO:`` line. The
            producer makes it claim a once-per-run slot for the format.
        met: The gated formats met so far.
        message: The ``reader-unsafe`` entry :meth:`report` says: a
            wheel's (the default) or a download's (``reader-unsafe/remote``).
        file: The downloaded wheel its line names, which picks the PyPI
            URL's line of ``reader-unsafe/remote``; ``None`` for the others.
    """

    formats: frozenset[AiModelFormat]
    announce: Callable[[AiModelFormat], bool]
    met: set[AiModelFormat] = field(default_factory=set)
    message: Message = READER_UNSAFE
    file: str | None = None

    def report(self) -> None:
        """Log one :attr:`message` line naming the gated formats met
        (sorted) that *announce* allows; nothing when it allows none."""
        named = [str(fmt) for fmt in sorted(self.met, key=str) if self.announce(fmt)]
        if not named:
            return
        line = READER_UNSAFE_TWINS[(self.message.code, self.file is not None)]
        if self.file is None:
            emit(log, self.message, logging.INFO, line=line, formats=named)
        else:
            emit(
                log,
                self.message,
                logging.INFO,
                line=line,
                file=self.file,
                formats=named,
            )


@dataclass(frozen=True)
class BesideFiles:
    """What a producer knows of the files in a candidate's directory.

    Attributes:
        sibling: Whether a file of a given name (a bare name) is in the
            file's directory, spelt exactly so; ``None``: unknown, so a
            format that needs a file beside it (an OpenVINO IR's ``.bin``) is
            not confirmed, and no file beside it is grouped with it
            (:mod:`pitloom.extract._model_grouping`). Never raises.
        measured: The digests the producer already measured of the file of a
            given name (a bare name) in the file's directory (a project's
            file list), else ``None``; ``None`` here: none known, so a file
            of the model beside it is hashed when it is listed
            (:func:`~pitloom.extract._unread_entry.measure_beside`).
            Never raises.
        located: Where the file of a given name (a bare name) in the file's
            directory is on disk, by the producer's list (a project's, where
            a force-include can place it in another directory than the
            model file's), ``None`` for a name the list does not hold;
            ``None`` here: beside the model file on disk. Never raises.
        model_config: Whether the file's directory holds a ``config.json``
            that is a Hugging Face model's
            (:func:`~pitloom.extract.ai_model.hf_config.is_model_config`),
            read bounded and quietly: the one evidence that files there are
            serialisations of one model
            (:mod:`pitloom.extract._model_grouping`); ``None``: unknown, so
            no. Never raises.
        root: The directory a claim names the file's directory from, when
            it names it as what holds a file beside the model (a project's
            directory); ``None`` (a file named on its own): by its name
            alone.
    """

    sibling: Callable[[str], bool] | None = None
    measured: Callable[[str], HexDigests | None] | None = None
    located: Callable[[str], Path | None] | None = None
    model_config: Callable[[], bool] | None = None
    root: PurePath | None = None


@dataclass(frozen=True)
class ModelCandidate:
    """A file that may be an AI model, as seen by one producer.

    Attributes:
        distribution_path: POSIX in-distribution path. Decides the suffix
            filter, the suffix check on the header and ``file_name``.
        physical_path: Stable display/lookup path: project-relative
            (``distribution_path`` for an absolute one), or the raw archive
            member name in a wheel. Never a temporary path; the shared code
            trusts this. Printed as ``FILE=`` in warnings.
        sniff: Returns at most ``SNIFF_BYTES`` leading bytes, ``b""`` when
            the file is absent. Raises :class:`OSError` when it exists but
            cannot be read; a scan warns and skips the candidate,
            :func:`read_model_candidate` lets it propagate.
        materialize: Returns a context manager yielding a real path for
            :func:`pitloom.extract.ai_model.read_ai_model`. May raise.
        read_path: The file ``sniff`` reads, when it is one; the scanner
            removes it, in every spelling, from the messages it logs.
        gate: Formats left unread (see :class:`ReaderGate`); the
            header sniff alone decides, and nothing is materialised.
        pointer: Returns the Git LFS pointer the whole file is (reading at
            most the pointer's size), else ``None``; ``None`` here: unknown,
            so a pointer-like header is a defect. Never raises.
        source_label: The file's path inside :attr:`container` (POSIX), the
            label of its source outcome; ``None``: its base name.
        container: The name of what holds the file (a wheel's canonical
            file name, a Git URL's repository URL), when its source outcome
            names one;
            ``None`` otherwise.
        container_note: The ``Note`` of its source outcome: the limit a
            name of :attr:`container` reached; ``None``: none reached.
        disk: Whether :attr:`read_path` is the user's own file on disk
            (a project's, or one named), not a copy Pitloom made: its
            claims then name it in NFC, with its ``Listed``.
        beside: What the producer knows of the files in the file's
            directory (:class:`BesideFiles`); nothing by default.
    """

    distribution_path: str
    physical_path: str
    sniff: Callable[[], bytes]
    materialize: Callable[[], AbstractContextManager[Path]]
    read_path: Path | None = None
    gate: ReaderGate | None = None
    pointer: Callable[[], LfsPointer | None] | None = None
    source_label: str | None = None
    container: str | None = None
    container_note: str | None = None
    disk: bool = False
    beside: BesideFiles = BesideFiles()


@dataclass(frozen=True)
class UsageSource:
    """A file that may reference model files by name.

    Attributes:
        distribution_path: Path recorded in ``usage_files``; the ``.py``
            filter applies to it.
        physical_path: Stable path (never a temporary one), printed as
            ``FILE=`` in warnings.
        open: Returns a context manager yielding a binary stream. May raise.
        names: How a source outcome names the file (``None``: by its
            physical path); asked only for one that is not read in full.
        container: What holds the file, as a source outcome names it: a
            wheel, a fetched repository.
        container_note: What the outcome's ``Note`` says of *container*.
    """

    distribution_path: str
    physical_path: str
    open: Callable[[], AbstractContextManager[IO[bytes]]]
    names: Callable[[], SourceNames] | None = None
    container: str | None = None
    container_note: str | None = None

    def source_names(self) -> SourceNames:
        """The names of the file in a source outcome."""
        if self.names is None:
            return SourceNames(self.physical_path)
        return self.names()


def is_scan_candidate(candidate: ModelCandidate) -> bool:
    """Whether a project or wheel scan, or the ID registry's walk, looks at
    *candidate*: by its name, the rule a folder target applies
    (:func:`plausible_model_names`), asked of the files its producer lists
    beside it (:attr:`BesideFiles.sibling`; unknown: none), so the same
    file is a candidate on every route. Its content then confirms it."""
    listed = candidate.beside.sibling
    return _plausible(
        PurePosixPath(candidate.distribution_path).name,
        (lambda _name: False) if listed is None else listed,
    )
