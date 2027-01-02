# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Project-directory producer for the AI model scanner.

In a Git URL's temporary clone the formats a wheel scan does not read
either are listed without their own metadata (:func:`remote_reader_gate`)
unless the user vouches for the model files (``--trust-model-files``); a local
project, the Hatchling hook and ``embed-wheel`` read every format.

A directory of the project that is a model (:func:`project_directories`) is
found from the file list, confirmed by the marker the list places in it, and
its files are the list's files under it, with the list's digests: the list
decides, as a wheel's member list does, not one directory on disk. The files
beside a model file are the list's too, as in the wheel built from the
project (a file the build leaves out is not there for the grouping or an
OpenVINO IR's pair).

See also: :mod:`pitloom.extract.scanner`.
"""

from __future__ import annotations

import contextlib
import functools
import logging
import operator
import os
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import AbstractContextManager
from pathlib import Path, PurePosixPath
from typing import IO

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.clone_mark import (
    clone_path,
    in_remote_clone,
    remote_clone_trusted,
    remote_clone_url,
)
from pitloom.core.file_hash import HexDigests
from pitloom.core.lfs_pointer import LfsPointer, read_lfs_pointer
from pitloom.core.project import ProjectFile, project_relative_or_fallback
from pitloom.extract._beside import read_head
from pitloom.extract._model_directory import (
    DirectoryCandidate,
    directory_paths,
    is_package_root,
    members_by_directory,
    recognise_said,
    recognised_inside,
)
from pitloom.extract._model_directory_walk import LFS_POINTER, ListedFile, confined
from pitloom.extract._model_evidence import (
    CONFIG_READ_BYTES,
    config_on_disk,
    config_read_by,
    listed_beside,
)
from pitloom.extract._model_licence_files import read_project_licences
from pitloom.extract._model_link_out import project_link_out, read_marker
from pitloom.extract._usage_outcomes import script_names
from pitloom.extract.ai_model import read_ai_model_header
from pitloom.extract.ai_model.directory_formats import Marker
from pitloom.extract.ai_model.hf_config import CONFIG_FILE
from pitloom.extract.ai_model.unread_formats import beside
from pitloom.extract.scan_candidates import (
    BesideFiles,
    ModelCandidate,
    ReaderGate,
    UsageSource,
    is_scan_candidate,
)
from pitloom.extract.scanner import scan_ai_models
from pitloom.extract.scanner_wheel import reader_gate
from pitloom.messages.file_discovery import WHEEL_PATH_LINE, warn_discovery
from pitloom.messages.models import READER_UNSAFE_REMOTE

log = logging.getLogger(__name__)


def remote_reader_gate() -> ReaderGate | None:
    """The gate of model files read from a Git URL's temporary clone
    (:func:`~pitloom.core.clone_mark.reading_remote_clone`), on the model
    route and the project route alike: the formats a wheel scan does not
    read either are listed without their own metadata, and
    :meth:`~pitloom.extract.scan_candidates.ReaderGate.report` says
    ``reader-unsafe/remote``; ``None`` (every format read) elsewhere, and in
    a clone whose caller vouched for its model files
    (:func:`~pitloom.core.clone_mark.remote_clone_trusted`)."""
    if not in_remote_clone():
        return None
    return reader_gate(
        trusted=remote_clone_trusted(),
        announce=lambda _fmt: True,
        message=READER_UNSAFE_REMOTE,
    )


def _stable_path(pf: ProjectFile) -> str:
    """Project-relative path, or the distribution path for an absolute one."""
    return project_relative_or_fallback(pf.physical_path, pf.distribution_path)


def _sniffer(path: Path) -> Callable[[], bytes]:
    def _sniff() -> bytes:
        return read_ai_model_header(path)

    return _sniff


def _pointer_reader(path: Path) -> Callable[[], LfsPointer | None]:
    def _pointer() -> LfsPointer | None:
        try:
            return read_lfs_pointer(path)
        except OSError:
            return None

    return _pointer


def _materializer(path: Path) -> Callable[[], AbstractContextManager[Path]]:
    def _materialize() -> AbstractContextManager[Path]:
        return contextlib.nullcontext(path)

    return _materialize


def _opener(path: Path) -> Callable[[], AbstractContextManager[IO[bytes]]]:
    def _open() -> AbstractContextManager[IO[bytes]]:
        return path.open("rb")

    return _open


def local_model_candidate(
    path: Path, *, shown: str | None = None, gate: ReaderGate | None = None
) -> ModelCandidate:
    """A single local model file as a :class:`ModelCandidate`, for the
    surfaces that name one file (``loom model``, ``loom enrich``) and a
    folder's files (:mod:`pitloom.extract.model_target`): the one read rule
    of a scan, with *shown* (default: *path* as given) for the physical
    path, its name as the distribution path, and *gate* (none: every
    format read). The scan's suffix filter
    (:func:`~pitloom.extract.scan_candidates.is_model_candidate_name`) is not applied:
    a file named explicitly is read by its content. The files beside it are
    those on disk."""
    return ModelCandidate(
        distribution_path=path.name,
        physical_path=str(path) if shown is None else shown,
        sniff=_sniffer(path),
        materialize=_materializer(path),
        read_path=path,
        gate=gate,
        pointer=_pointer_reader(path),
        source_label=clone_path(path),
        container=remote_clone_url(),
        disk=not in_remote_clone(),
        beside=BesideFiles(
            sibling=beside(path),
            model_config=config_on_disk(path, str(path) if shown is None else shown),
        ),
    )


def _measured_in(
    digests: Mapping[str, HexDigests], distribution_path: str
) -> Callable[[str], HexDigests | None]:
    """The digests the project's file list holds of the file of a given name
    beside the file *distribution_path*: by distribution path, as the list
    has them."""
    folder = PurePosixPath(distribution_path).parent

    def measured(name: str) -> HexDigests | None:
        return digests.get((folder / name).as_posix())

    return measured


class _Listed:
    """A project's file list as the scan asks it: by distribution path, each
    file's place on disk; the list, not the disk, says which files are
    beside a model file (a file the build leaves out is not, as in the wheel
    built from it)."""

    def __init__(self, project_dir: Path, files: list[ProjectFile]) -> None:
        self.project_dir = project_dir
        self.by_name: dict[str, list[ProjectFile]] = {}
        for pf in files:
            self.by_name.setdefault(pf.distribution_path, []).append(pf)
        self.names = frozenset(self.by_name)

    def on_disk(self, pf: ProjectFile) -> Path:
        """Where the listed file *pf* is on disk."""
        # An absolute physical_path (--allow-build) drops project_dir here.
        return self.project_dir / pf.physical_path

    def place_beside(self, distribution_path: str) -> Callable[[str], Path | None]:
        """:attr:`~pitloom.extract.scan_candidates.BesideFiles.located` of
        the listed file *distribution_path*: where the list places the file
        of a name beside it (of a path listed twice, the last)."""
        folder = PurePosixPath(distribution_path).parent

        def located(name: str) -> Path | None:
            found = self.by_name.get((folder / name).as_posix())
            return self.on_disk(found[-1]) if found else None

        return located

    def config_of(self, distribution_path: str, shown: str) -> Callable[[], bool]:
        """:attr:`~pitloom.extract.scan_candidates.BesideFiles.model_config`
        of the listed file *distribution_path* (named *shown*): the listed
        ``config.json`` beside it, read where it is on disk."""
        listed = listed_beside(self.names, distribution_path)
        config = (PurePosixPath(distribution_path).parent / CONFIG_FILE).as_posix()

        def read() -> bytes | None:
            found = self.by_name.get(config, [])
            if len(found) != 1:
                return None  # none, or two that the build would clash
            path = self.on_disk(found[0])
            return read_head(path, CONFIG_READ_BYTES, path.parent)

        return config_read_by(listed, read, shown)


def project_candidates(
    project_dir: Path,
    files: Iterable[ProjectFile],
    *,
    gate: ReaderGate | None = None,
) -> Iterator[ModelCandidate]:
    """One :class:`ModelCandidate` per file, in *files* order, each under
    *gate* (none: every format read). The files beside one are those the
    list holds (:class:`_Listed`). A file of a model beside its model file
    reuses the digests the list holds of it (both of them, of its content:
    never a Git LFS pointer's), so it is hashed once. A file the scan would
    look at that lies through a link out of *project_dir* is none
    (:func:`~pitloom.extract._model_link_out.project_link_out`): its header
    is not read, so nothing is said of it but that."""
    files = list(files)
    listed = _Listed(project_dir, files)
    digests = {
        pf.distribution_path: HexDigests(pf.digest_sha256, pf.digest_sha512)
        for pf in files
        if pf.digest_sha256 is not None
        and pf.digest_sha512 is not None
        and pf.lfs_pointer is None
    }
    for pf in files:
        path = listed.on_disk(pf)
        candidate = ModelCandidate(
            distribution_path=pf.distribution_path,
            physical_path=_stable_path(pf),
            sniff=_sniffer(path),
            materialize=_materializer(path),
            read_path=path,
            gate=gate,
            pointer=_pointer_reader(path),
            source_label=clone_path(path),
            container=remote_clone_url(),
            disk=not (in_remote_clone() or Path(pf.physical_path).is_absolute()),
            beside=BesideFiles(
                sibling=listed_beside(listed.names, pf.distribution_path),
                measured=_measured_in(digests, pf.distribution_path),
                located=listed.place_beside(pf.distribution_path),
                model_config=listed.config_of(pf.distribution_path, _stable_path(pf)),
                root=project_dir,
            ),
        )
        if not (
            is_scan_candidate(candidate)
            and project_link_out(project_dir, pf.physical_path)
        ):
            yield candidate


def _listed_file(pf: ProjectFile, name: str, path: Path) -> ListedFile:
    """The record of the project file *pf*, named *name* in its model
    directory and at *path* on disk: the list's digests of its content
    (never a Git LFS pointer's) and its size."""
    try:
        size: int | None = os.stat(path).st_size
    except OSError:
        size = None
    if pf.lfs_pointer is not None:
        oid = pf.lfs_pointer.oid
        return ListedFile(name, size=size, unmeasured=LFS_POINTER, lfs_oid=oid)
    return ListedFile(name, pf.digest_sha256, pf.digest_sha512, size)


def _directory_on_disk(
    prefix: str, members: list[ProjectFile]
) -> tuple[str, str] | None:
    """The physical path of the directory whose distribution path is
    *prefix*, as each of its *members* (the files under it) places it: their
    physical paths less their path below *prefix*; ``None`` when two place
    it apart (a force-include that maps files of one package directory from
    several source directories: the directory is then one in the
    distribution only), as its raw physical spelling and its stable one."""
    found: set[str] = set()
    for pf in members:
        tail = pf.distribution_path[len(prefix) + 1 :]
        raw = pf.physical_path
        if not raw.replace(os.sep, "/").endswith("/" + tail):
            return None
        found.add(raw[: len(raw) - len(tail) - 1])
    if len(found) != 1:
        return None
    raw = found.pop()
    return raw, project_relative_or_fallback(raw, prefix)


def _one_per_path(
    listed: _Listed, paths: Iterable[str], project_dir: Path
) -> list[ProjectFile]:
    """The listed file of each of the distribution *paths*, in their order:
    of a path the list holds twice (a force-include onto a file the package
    holds, which a build refuses) the last, the one the document's file of
    that path is, said in one ``WARNING:`` (``file-discovery-conflict``)
    naming the one kept and the one left."""
    found: list[ProjectFile] = []
    for path in paths:
        *others, last = listed.by_name[path]
        found.append(last)
        for other in others:
            warn_discovery(
                log,
                WHEEL_PATH_LINE,
                dir=project_dir,
                entry=path,
                kept=last.physical_path,
                dropped=other.physical_path,
            )
    return found


def _listed_marker(
    listed: _Listed, members: Iterable[ProjectFile], prefix: str, shown: str
) -> Callable[[Marker], bytes | None]:
    """A marker of the directory *prefix* read as the list places it: the
    one of *members* directly under *prefix* (named *shown*) by the
    marker's name, spelt exactly, read bounded where it is on disk
    (:func:`~pitloom.extract._model_link_out.read_marker`: a link
    out of its directory is said, not read); ``None`` when the list holds
    none or it cannot be read. The list says which file is the marker, as a
    wheel's member list does, so a directory a force-include assembles
    from several source directories is the model its wheel holds."""
    by_path = {pf.distribution_path: pf for pf in members}

    def read(marker: Marker) -> bytes | None:
        found = by_path.get(f"{prefix}/{marker.name}")
        if found is None:
            return None
        path = listed.on_disk(found)
        return read_marker(path, marker.limit, path.parent, shown)

    return read


def _project_directory(
    listed: _Listed,
    prefix: str,
    members: list[ProjectFile],
    formats: dict[str, AiModelFormat],
) -> DirectoryCandidate | None:
    """The directory *prefix* of a project's list, whose files under it are
    *members* (one per path), as a model directory when its listed marker
    shows a format, else ``None``. Where its members place it in one
    directory on disk it is named by that one (in a Git URL's clone a link
    is no model directory), and a member listed through a link out of it is
    none of its files (:func:`~pitloom.extract._model_directory_walk.
    confined`); where they do not, by its distribution path. The format of
    each one recognised joins *formats*, by distribution path. A directory
    placed through a link out of the project is none
    (:func:`~pitloom.extract._model_link_out.project_link_out`)."""
    placed = _directory_on_disk(prefix, members)
    raw, shown = (None, prefix) if placed is None else placed
    path = None if raw is None else listed.project_dir / raw
    if path is not None and in_remote_clone() and os.path.islink(path):
        return None
    if raw is not None and project_link_out(listed.project_dir, raw):
        return None
    # By its name in the distribution: a force-include may rename it.
    name = PurePosixPath(prefix).name
    recognised = recognise_said(
        name,
        _listed_marker(listed, members, prefix, shown),
        shown,
        path or listed.project_dir / prefix,
    )
    if recognised is None:
        return None
    formats[prefix] = recognised.model_format
    rows = sorted(
        (
            _listed_file(
                pf, pf.distribution_path[len(prefix) + 1 :], listed.on_disk(pf)
            )
            for pf in members
        ),
        key=operator.attrgetter("name"),
    )
    if path is not None:  # placed in one directory: no link out of it followed
        rows = confined(path, shown, rows)
    direct = {row.name for row in rows if "/" not in row.name}
    return DirectoryCandidate(
        distribution_path=prefix,
        physical_path=shown,
        recognition=recognised,
        files=functools.partial(list, rows),
        package_root=is_package_root(direct),
        read_path=path,  # an absolute raw (--allow-build) drops project_dir
        sibling=listed_beside(listed.names, prefix),
        source_label=None if path is None else clone_path(path),
        container=remote_clone_url(),
        disk=raw is not None and not (in_remote_clone() or Path(raw).is_absolute()),
        root=listed.project_dir,
        inner_format=recognised_inside(formats, prefix),
    )


def project_directories(
    project_dir: Path, files: Iterable[ProjectFile]
) -> list[DirectoryCandidate]:
    """The directories of the project's *files* that are models
    (:func:`~pitloom.extract._model_directory.directory_paths`), each
    confirmed by its marker as the list places it
    (:func:`_listed_marker`); its files are *files* under it, gathered in
    one pass
    (:func:`~pitloom.extract._model_directory.members_by_directory`), one
    per distribution path (:func:`_one_per_path`)."""
    listed = _Listed(project_dir, list(files))
    names = sorted(listed.names)
    found: list[DirectoryCandidate] = []
    formats: dict[str, AiModelFormat] = {}
    under = members_by_directory(names, directory_paths(names))
    for prefix, paths in sorted(under.items()):
        members = _one_per_path(listed, paths, project_dir)
        candidate = _project_directory(listed, prefix, members, formats)
        if candidate is not None:
            found.append(candidate)
    return found


def project_sources(
    project_dir: Path, files: Iterable[ProjectFile]
) -> Iterator[UsageSource]:
    """One :class:`UsageSource` per file, in *files* order."""
    for pf in files:
        path = project_dir / pf.physical_path
        stable = _stable_path(pf)
        yield UsageSource(
            distribution_path=pf.distribution_path,
            physical_path=stable,
            open=_opener(path),
            names=functools.partial(script_names, path, stable, project_dir),
            container=remote_clone_url(),
        )


def scan_project_for_ai_models(
    project_dir: Path,
    files: list[ProjectFile],
    *,
    scan_usage: bool,
    usage_hint: Callable[[], bool],
) -> list[AiModelMetadata]:
    """Scan project files for AI models; with *scan_usage*, their script usages.

    *usage_hint* is asked before the one-line ``INFO:`` naming the setting (see
    :func:`pitloom.extract.scanner.scan_ai_models`).

    In a Git URL's temporary clone the formats of :func:`remote_reader_gate`
    are listed without their own metadata, said in one ``INFO:`` after a scan
    that succeeded (a failed one writes no SBOM for the line to describe).

    Models come back sorted (see
    :func:`pitloom.extract.scanner.discover_ai_models`), each with the licence
    files of its folder.
    """
    gate = remote_reader_gate()
    models = scan_ai_models(
        project_candidates(project_dir, files, gate=gate),
        project_sources(project_dir, files),
        scan_usage=scan_usage,
        usage_hint=usage_hint,
        directories=project_directories(project_dir, files),
    )
    read_project_licences(models, project_dir)
    if gate is not None:
        gate.report()
    return models
