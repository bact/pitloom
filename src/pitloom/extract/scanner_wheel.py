# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Built-wheel producer for the AI model scanner.

A model is copied out of the wheel one member at a time, into a file named
``{member index}{suffix}`` in a temporary directory: nothing else of the
archive name reaches the file system, and no temporary path reaches the SBOM
or a log line.
The copy is bounded per model by a ceiling, and per wheel by a budget of
several ceilings; neither trusts the archive's declared size.

See also: :mod:`pitloom.extract.scanner` (the shared policy),
:mod:`pitloom.extract.scanner_project` (the project producer) and
:mod:`pitloom.core.archive_member_names` (member names).
"""

from __future__ import annotations

import contextlib
import logging
import os
import zipfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager
from pathlib import Path, PurePosixPath
from typing import IO, NoReturn

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.build_signals import MODEL_SCAN_ACTIVITY, TerminationGuard
from pitloom.core.lfs_pointer import (
    LFS_POINTER_MAX_BYTES,
    LfsPointer,
    parse_lfs_pointer,
)
from pitloom.core.model_extract_limit import (
    MAX_MODEL_EXTRACT_BYTES_KEY,
    require_max_model_extract_bytes,
)
from pitloom.core.run_settings import SETTING_MODEL_EXTRACT_SIZE
from pitloom.core.temp_dirs import registered_temp_dir
from pitloom.core.wheel_canonical_name import (
    MAX_WHEEL_NAME_CHARS,
    WHEEL_KIND,
    same_wheel_name,
    wheel_canonical_name,
)
from pitloom.core.wheel_dist_info import (
    MEMBER_READ_ERRORS,
    resolve_own_dist_info,
    wheel_members,
)
from pitloom.extract.ai_model import SNIFF_BYTES
from pitloom.extract.ai_model.limits import (
    ModelOverCap,
    ScanBudgetExceeded,
    charging_reads,
)
from pitloom.extract.scanner import (
    ModelCandidate,
    ReaderGate,
    UsageSource,
    scan_ai_models,
)
from pitloom.messages import SCAN_FRAME, Message, emit
from pitloom.messages.config import Parameter
from pitloom.messages.files import (
    Cap,
    warn_over_cap,
)
from pitloom.messages.models import (
    READER_UNSAFE,
    READER_UNSAFE_REMOTE,
    USAGE_TARGET_WHEEL,
)
from pitloom.messages.wheels import WHEEL_NAME_CONFLICT

log = logging.getLogger(__name__)

_CHUNK_BYTES = 8192


_Member = tuple[str, zipfile.ZipInfo]


class MemberReadError(OSError):
    """A wheel member that could not be read or copied out: the
    system's own description of the failure, never the temporary path, as
    the detail of the scanner's ``file-unreadable`` or
    ``model-unreadable`` line."""


#: Formats whose reader is not run on a wheel's files unless the caller
#: trusts the model files (``--trust-model-files``): a native parser (fastText,
#: HDF5, ONNX), a pickle parser (PyTorch ``.pt``/``.pth``, through
#: fickling) or a per-element Python loop (GGUF) that a hostile file can
#: crash, hang or exhaust memory in. Add a
#: format here to gate it; nothing else changes. A project scan is gated
#: in a Git URL's temporary clone only
#: (:func:`pitloom.extract.scanner_project.remote_reader_gate`), by the same
#: :func:`reader_gate`.
WHEEL_GATED_FORMATS = frozenset(
    {
        AiModelFormat.FASTTEXT,
        AiModelFormat.GGUF,
        AiModelFormat.HDF5,
        AiModelFormat.ONNX,
        AiModelFormat.PYTORCH,
    }
)


def reader_gate(
    *,
    trusted: bool,
    announce: Callable[[AiModelFormat], bool],
    message: Message = READER_UNSAFE,
    file: str | None = None,
) -> ReaderGate | None:
    """The gate of the formats in :data:`WHEEL_GATED_FORMATS` for a wheel
    scan, a Git URL's clone and a wheel downloaded from a PyPI URL alike:
    ``None`` (every format read) when the user vouches for the model files
    (*trusted*, ``--trust-model-files``), else a
    :class:`~pitloom.extract.scanner.ReaderGate` saying *message*, naming
    *file* when given. *announce* is the gate's own (see
    :class:`~pitloom.extract.scanner.ReaderGate`)."""
    if trusted:
        return None
    return ReaderGate(WHEEL_GATED_FORMATS, announce, message=message, file=file)


def _wheel_gate(
    trusted: bool,
    announce: Callable[[AiModelFormat], bool],
    downloaded_as: str | None,
) -> ReaderGate | None:
    """:func:`reader_gate` for a wheel scan: a local wheel's says
    ``reader-unsafe``, one downloaded as *downloaded_as* (its file name) says
    ``reader-unsafe/remote``'s PyPI URL line, naming it."""
    if downloaded_as is None:
        return reader_gate(trusted=trusted, announce=announce)
    return reader_gate(
        trusted=trusted,
        announce=announce,
        message=READER_UNSAFE_REMOTE,
        file=downloaded_as,
    )


#: The wheel's overall extraction budget, in multiples of the per-model ceiling.
BUDGET_FACTOR = 4

#: :data:`~pitloom.core.wheel_canonical_name.MAX_WHEEL_NAME_CHARS` as its
#: warning names it.
_NAME_CAP = Cap(MAX_WHEEL_NAME_CHARS, "character", "wheel-name")


class _Scratch:
    """What one wheel scan copies into: a temporary directory made on first
    use (a wheel without models creates none and arms no signal handler),
    and the budget of bytes it may copy and read in all (the bounded reads
    of archive members inside a model count too)."""

    def __init__(self, guard: TerminationGuard, max_bytes: int, wheel: str) -> None:
        self.guard = guard
        self.wheel = wheel
        self.max_bytes = max_bytes
        self.ceiling = Cap(
            max_bytes,
            "byte",
            MAX_MODEL_EXTRACT_BYTES_KEY,
            setting=SETTING_MODEL_EXTRACT_SIZE,
        )
        self.budget_cap = Cap(
            BUDGET_FACTOR * max_bytes, "byte", "per-wheel model-scan budget"
        )
        self.budget = self.budget_cap.limit
        self.spent = 0
        self.exhausted = False
        self._path: Path | None = None
        self._remove: Callable[[], None] | None = None

    def path(self) -> Path:
        """The directory, created (inside a hold) on the first call."""
        if self._path is None:
            with self.guard.hold(MODEL_SCAN_ACTIVITY):
                self._path, self._remove = registered_temp_dir(
                    self.guard, "pitloom-model-scan-", frame=SCAN_FRAME
                )
        return self._path

    def remove(self) -> None:
        """Remove the directory when it was made."""
        if self._remove is not None:
            self._remove()

    def spend(self, size: int) -> None:
        """Count *size* bytes copied or read.

        Raises:
            ScanBudgetExceeded: The budget is spent (logged once).
        """
        self.spent += size
        if self.spent > self.budget:
            self.exhaust()

    def exhaust(self) -> NoReturn:
        """Stop copying for the rest of the wheel, saying so once."""
        if not self.exhausted:
            self.exhausted = True
            warn_over_cap(
                log,
                self.budget_cap,
                self.wheel,
                "the model that would pass it and the models not yet read are "
                "listed without metadata",
            )
        raise ScanBudgetExceeded


def _sniffer(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> Callable[[], bytes]:
    def _sniff() -> bytes:
        try:
            with zf.open(info) as fh:
                return fh.read(SNIFF_BYTES)
        except MEMBER_READ_ERRORS as exc:
            raise MemberReadError(str(exc)) from exc

    return _sniff


def _pointer_reader(
    zf: zipfile.ZipFile, info: zipfile.ZipInfo
) -> Callable[[], LfsPointer | None]:
    def _pointer() -> LfsPointer | None:
        if info.file_size >= LFS_POINTER_MAX_BYTES:
            return None
        try:
            with zf.open(info) as fh:
                return parse_lfs_pointer(fh.read(LFS_POINTER_MAX_BYTES))
        except MEMBER_READ_ERRORS:
            return None

    return _pointer


def _opener(
    zf: zipfile.ZipFile, info: zipfile.ZipInfo
) -> Callable[[], AbstractContextManager[IO[bytes]]]:
    def _open() -> AbstractContextManager[IO[bytes]]:
        return zf.open(info)

    return _open


def _copy_out(
    zf: zipfile.ZipFile, info: zipfile.ZipInfo, target: Path, scratch: _Scratch
) -> None:
    """Copy the member to the new file *target*. The declared size is only a
    prefilter: the copy stops once it reads more than the per-model ceiling,
    or the wheel's budget is spent."""
    # The member first: one that cannot be read leaves no file behind.
    with zf.open(info) as src, open(target, "xb") as dst:
        copied = 0
        while chunk := src.read(_CHUNK_BYTES):
            scratch.guard.raise_if_pending()
            copied += len(chunk)
            if copied > scratch.max_bytes:
                raise ModelOverCap(scratch.ceiling)
            scratch.spend(len(chunk))
            dst.write(chunk)


def _unlink_quietly(target: Path | None) -> None:
    """Delete *target*; a failure is left to the directory's removal."""
    if target is None:
        return
    try:
        os.unlink(target)
    except FileNotFoundError:
        pass
    except OSError as exc:
        log.debug("could not remove a copied model: %s", exc.strerror)


def _materializer(
    zf: zipfile.ZipFile, member: _Member, index: int, scratch: _Scratch
) -> Callable[[], AbstractContextManager[Path]]:
    name, info = member
    suffix = PurePosixPath(name).suffix.lower()

    @contextlib.contextmanager
    def _materialize() -> Iterator[Path]:
        if info.file_size > scratch.max_bytes:
            raise ModelOverCap(scratch.ceiling)
        if scratch.exhausted or scratch.spent + info.file_size > scratch.budget:
            scratch.exhaust()
        target: Path | None = None
        try:
            # Held as a whole: a signal waits for the copy to end or stop.
            with scratch.guard.hold(MODEL_SCAN_ACTIVITY):
                try:
                    target = scratch.path() / f"{index}{suffix}"
                    _copy_out(zf, info, target, scratch)
                except OSError as exc:
                    # Its text would name the temporary path.
                    raise MemberReadError(
                        exc.errno, exc.strerror or type(exc).__name__
                    ) from None
            with charging_reads(scratch.spend):
                yield target
        finally:
            _unlink_quietly(target)

    return _materialize


# One per part of a candidate: the archive, its members, the budget, the
# gate and the container's name.
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _wheel_candidates(
    zf: zipfile.ZipFile,
    members: list[_Member],
    scratch: _Scratch,
    gate: ReaderGate | None,
    container: str,
) -> Iterator[ModelCandidate]:
    """One :class:`ModelCandidate` per member; no member is read here. A
    source outcome names the member by its install-location name inside
    the wheel, the wheel by *container* (:func:`_container`), never by the
    file name as given or a local path."""
    for index, member in enumerate(members):
        name, info = member
        yield ModelCandidate(
            distribution_path=name,
            physical_path=info.orig_filename,
            sniff=_sniffer(zf, info),
            materialize=_materializer(zf, member, index, scratch),
            gate=gate,
            pointer=_pointer_reader(zf, info),
            source_label=name,
            container=container,
        )


def _container(zf: zipfile.ZipFile, members: list[_Member], archive: str) -> str:
    """The wheel's name in a source outcome: the file name its own metadata
    gives (:func:`~pitloom.core.wheel_canonical_name.wheel_canonical_name`),
    else :data:`~pitloom.core.wheel_canonical_name.WHEEL_KIND`, also for a
    name longer than :data:`_NAME_CAP` (said with one ``WARNING:``)."""
    canonical = wheel_canonical_name(zf, members, archive)
    if canonical is None:
        return WHEEL_KIND
    if len(canonical) > _NAME_CAP.limit:
        warn_over_cap(log, _NAME_CAP, archive, f"named {WHEEL_KIND} in the SBOM")
        return WHEEL_KIND
    return canonical


def _say_container(models: list[AiModelMetadata], given: str, container: str) -> None:
    """One ``INFO:`` when a model of the wheel has a source outcome and
    the wheel's file name *given* names another wheel than *container*, the
    name its metadata gives, as the ecosystem compares them
    (:func:`~pitloom.core.wheel_canonical_name.same_wheel_name`: tags in
    another order are the same name); none for the kind word (the wheel's
    reader says why)."""
    if container == WHEEL_KIND or same_wheel_name(given, container):
        return
    for model in models:
        if model.source_outcome:
            emit(
                log,
                WHEEL_NAME_CONFLICT,
                logging.INFO,
                archive=given,
                name=container,
            )
            return


def _own_dist_info(archive: str, members: list[_Member]) -> tuple[str, ...]:
    """The ``.dist-info`` directory the scan skips: the wheel's own, as
    read_wheel() chooses it from the archive
    (:func:`~pitloom.core.wheel_dist_info.resolve_own_dist_info`: one top-level
    directory is it whatever the file name; of several, the one the file
    name names); with none, every member is scanned."""
    choice = resolve_own_dist_info(archive, [name for name, _ in members])
    if choice.prefix is None:
        return ()
    return (choice.prefix,)


def _wheel_sources(
    zf: zipfile.ZipFile, members: Iterable[_Member]
) -> Iterator[UsageSource]:
    """One :class:`UsageSource` per member; no member is read here."""
    for name, info in members:
        yield UsageSource(
            distribution_path=name,
            physical_path=info.orig_filename,
            open=_opener(zf, info),
        )


# Keyword-only: the gate's three (trust, gate_hint, downloaded_as) are one
# concern, each with a default.
# pylint: disable-next=too-many-arguments
def scan_wheel_for_ai_models(
    wheel_path: Path,
    *,
    scan_usage: bool,
    usage_hint: Callable[[], bool],
    max_bytes: int,
    trust: bool = False,
    gate_hint: Callable[[AiModelFormat], bool] = lambda _fmt: True,
    downloaded_as: str | None = None,
) -> list[AiModelMetadata]:
    """Scan a built wheel's files for AI models; with *scan_usage*, their
    script usages.

    Members are the wheel's install-location names as
    :func:`pitloom.extract.wheel.read_wheel` records them, minus the
    wheel's own ``.dist-info`` directory (the one its file name names, where
    exactly one does; every member otherwise). A
    model's ``distribution_path`` is that name and its ``physical_path`` the
    raw archive name.

    A model larger than *max_bytes*, declared or actually read, or met once
    the wheel's budget (:data:`BUDGET_FACTOR` times *max_bytes*) of bytes
    copied and read is spent, stays in the result without metadata, with one
    ``WARNING:`` (per model for the ceiling, one per wheel for the budget).

    A model in a :data:`WHEEL_GATED_FORMATS` format is not read unless
    *trust*: it stays in the result without metadata, and one ``INFO:``
    line per scan names the switch as the surface spells it and lists the
    gated formats met that
    *gate_hint* accepts (called once per format; a batch makes it claim a
    once-per-run slot for that format, so each format is named once). The
    line is ``reader-unsafe``'s, or for a wheel downloaded from a PyPI URL
    (*downloaded_as*, its file name, which the line names)
    ``reader-unsafe/remote``'s; *trust* lifts either.

    *usage_hint*: see :func:`pitloom.extract.scanner.scan_ai_models`.

    Models come back sorted; see
    :func:`pitloom.extract.scanner.discover_ai_models`.
    """
    # Only a library PitloomConfig reaches here unvalidated.
    require_max_model_extract_bytes(
        max_bytes, Parameter("PitloomConfig.max_model_extract_bytes")
    )
    with zipfile.ZipFile(wheel_path) as zf, TerminationGuard() as guard:
        # No logger: read_wheel() already reported every member name.
        all_members = wheel_members(zf, wheel_path.name)
        own = _own_dist_info(wheel_path.name, all_members)
        members = [m for m in all_members if not m[0].startswith(own)]
        wheel_name = wheel_path.name
        if downloaded_as is not None:  # a download is named as published
            wheel_name = downloaded_as
        scratch = _Scratch(guard, max_bytes, wheel_name)
        gate = _wheel_gate(trust, gate_hint, downloaded_as)
        container = _container(zf, all_members, wheel_name)
        try:
            models = scan_ai_models(
                _wheel_candidates(zf, members, scratch, gate, container),
                _wheel_sources(zf, members),
                scan_usage=scan_usage,
                usage_hint=usage_hint,
                usage_target=USAGE_TARGET_WHEEL,
            )
        finally:
            scratch.remove()
        # Only a scan that succeeded lists its gated models: on failure no
        # SBOM is written, and the line would describe one that is not.
        if gate is not None:
            gate.report()
        _say_container(models, wheel_name, container)
        return models
