# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Caller inspection, provenance, hash and registry-miss helpers for Loom
runs.

See also: :mod:`pitloom._loom_active_run` for active run lifecycle and graph
building, :mod:`pitloom._loom_dataset` for dataset and file elements,
:mod:`pitloom._loom_model` for models.
"""

from __future__ import annotations

import contextlib
import functools
import inspect
import logging
import os
from collections.abc import Callable
from pathlib import Path

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.__about__ import __version__
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.file_hash import HexDigests
from pitloom.core.internal_error import reraise_internal
from pitloom.core.lfs_pointer import LFS_POINTER_METHOD, LfsPointer
from pitloom.core.provenance import (
    ProvenanceConfig,
    provenance_segment,
    provenance_source,
)
from pitloom.export.spdx3_json import file_hashes, lfs_pointer_hashes
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    DATASET_PACKAGE_TYPE,
    FILE_TYPE,
    IdRegistry,
    IdRegistrySession,
    model_name_key,
)
from pitloom.messages import emit
from pitloom.messages.datasets import (
    CALLER_INFO_LINE,
    CALLER_INFO_UNREADABLE,
    CALLER_SCRIPT_LINE,
)
from pitloom.messages.id_registry_ids import (
    HASH_CHANGED_WARNING_LINE,
    NOT_FOUND_LINE,
    REGISTRY_CONFLICT_TYPE,
    REGISTRY_ENTRY_MISSING,
    REGISTRY_ENTRY_MISSING_KEY_CASE,
    REGISTRY_HASH_CONFLICT,
    REGISTRY_HASH_MISSING,
    TYPE_LINE,
    UNHASHED_LINE,
)

log = logging.getLogger("pitloom.loom")

#: loom is a standalone SDK invoked from ad hoc scripts/notebooks, not
#: through a pyproject.toml-based [tool.pitloom.provenance] config -- so
#: provenance is always recorded both ways (Annotation + comment)
#: rather than threading a format setting through the whole SDK surface.
LOOM_PROVENANCE_CONFIG = ProvenanceConfig(format="both")

#: The provenance field of a package's ``verifiedUsing``: a hash copied from
#: a Git LFS pointer's ``oid`` (:func:`pointer_provenance`), or why there is
#: none (:class:`~pitloom.core.evidence.Fact`).
HASH_PROVENANCE_FIELD = VERIFIED_USING_FIELD

#: Pitloom's own modules on the stack of a loom call; caller provenance
#: names the first frame outside them.
_SKIPPED_LOOM_FILENAMES = frozenset(
    {
        "loom.py",
        "_loom_active_run.py",
        "_loom_caller.py",
        "_loom_dataset.py",
        "_loom_dataset_keys.py",
        "_loom_model.py",
    }
)


def cwd_relative_label(location: str | os.PathLike[str]) -> str:
    """*location* as provenance names it: a POSIX path from the current
    directory when it lies below it, else its bare name, so no machine path
    is recorded and the label does not depend on where the project lies. A
    ``..`` is resolved as the OS opens the path (through symlinks), any
    other path lexically. A current directory that is gone gives the bare
    name too. A label only: open *location* as given."""
    text = os.fspath(location)
    try:
        if ".." in Path(text).parts:
            absolute, base = os.path.realpath(text), os.path.realpath(os.getcwd())
        else:
            absolute, base = os.path.abspath(text), os.getcwd()
    except OSError:
        return Path(text).name
    try:
        return Path(absolute).relative_to(base).as_posix()
    except ValueError as exc:
        reraise_internal(exc)
        return Path(absolute).name


def _get_caller_info() -> str:
    """Find the first caller frame outside of the pitloom.loom module."""
    try:
        for frame_info in inspect.stack():
            frame_path = Path(frame_info.filename)
            if frame_path.name not in _SKIPPED_LOOM_FILENAMES:
                source = provenance_source(cwd_relative_label(frame_info.filename))
                return provenance_segment(
                    source,
                    "Method",
                    "inspect_caller (tool: pitloom.loom, "
                    f"function: {frame_info.function})",
                )
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        # WARNING once per process, DEBUG after -- inspect.stack() failing
        # is a per-process environment condition (sandboxed/frozen
        # interpreter), not a one-off, so it would otherwise repeat on
        # every loom call in a training loop.
        emit(
            log,
            CALLER_INFO_UNREADABLE,
            logging.WARNING,
            line=CALLER_INFO_LINE,
            once="caller_info",
            failure=exc,
        )
    return "Source: unknown | Method: inspect_caller (tool: pitloom.loom)"


def _get_caller_script_path() -> str | None:
    """The path of the script that opened the active Run as it was invoked
    (its frame's file name, never resolved through a symlink): the run
    names it with :func:`cwd_relative_label`, as caller provenance does,
    and opens it as given."""
    try:
        for frame_info in inspect.stack():
            filename = frame_info.filename
            if (
                Path(filename).name in _SKIPPED_LOOM_FILENAMES
                or filename == contextlib.__file__
            ):
                continue
            if filename.startswith("<"):
                return None
            return filename if Path(filename).is_file() else None
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        emit(
            log,
            CALLER_INFO_UNREADABLE,
            logging.WARNING,
            line=CALLER_SCRIPT_LINE,
            once="caller_script_path",
            failure=exc,
        )
    return None


def _default_run_comment() -> str:
    """Default CreationInfo.comment for a fragment."""
    return f"Generated via Pitloom loom SDK v{__version__} (script/notebook capture)"


def _record_hyperparameter_provenance(
    provenance: dict[str, str], hyperparameters: dict[str, str], caller_info: str
) -> None:
    """Record exact per-key provenance for hyperparameters, in key order."""
    for key in sorted(hyperparameters):
        provenance[f"hyperparameters.{key}"] = provenance_segment(
            caller_info, "Field", str(key)
        )


#: What a loom message calls an element of each registry type.
_TYPE_WORDS = {
    AI_PACKAGE_TYPE: "model",
    DATASET_PACKAGE_TYPE: "dataset package",
    FILE_TYPE: "file",
}


def _case_variants(registry: IdRegistry, key: str) -> list[str]:
    """The keys *registry* holds a model under that
    :func:`~pitloom.id_registry.model_name_key` folds to *key* in another
    letter case (``Org-A/Llama`` for ``org-a/llama``), sorted: never an
    entry recording a SHA-256, nor a key naming a path below the registry's
    root (a model file's key, never looked up by a name), and none when
    that root cannot be read."""
    found = sorted(
        name
        for (type_name, name), entry in registry.elements.items()
        if type_name == AI_PACKAGE_TYPE
        and name != key
        and entry.sha256 is None
        and model_name_key(name) == key
    )
    if not found:
        return found
    try:
        root = registry.root_dir()
    except OSError:
        return []
    return [name for name in found if not os.path.lexists(root / name)]


def _warned_key_case(
    registry: IdRegistry, key: str, session: IdRegistrySession | None
) -> bool:
    """Say the one ``WARNING:`` (``registry-entry-missing/key-case``) for
    a model *key* that *registry* holds only in another letter case
    (:func:`_case_variants`), once per key in *session* (each time without
    one); whether it was said. Nothing is reused or moved."""
    variants = _case_variants(registry, key)
    if not variants or (
        session is not None and not session.first_said("model-key-case", key)
    ):
        return False
    emit(
        log,
        REGISTRY_ENTRY_MISSING_KEY_CASE,
        logging.WARNING,
        entity=key,
        entities=variants,
    )
    return True


# pylint: disable-next=too-many-arguments
def warn_registry_miss(
    registry: IdRegistry,
    type_name: str,
    name: str,
    *,
    by_path: bool = False,
    unhashed: bool = False,
    session: IdRegistrySession | None = None,
) -> None:
    """The one ``WARNING:`` for a loom lookup of *name* under *type_name*
    that missed in *registry*: an entry under that type whose SHA-256 no
    longer matches (content changed); for a model, its key held only in
    another letter case (said once per key in *session*,
    :func:`_warned_key_case`), or *name* held only under another type; else
    untracked. A dataset is not told about other types:
    its own file shares its name under ``software_File``. With *by_path*,
    *name* is a path key, which a model's own ``software_File`` shares:
    never told about other types either. The changed-content line names
    the element's type: a dataset's package and file share a name. With
    *unhashed* (no content was hashed), an entry recording a SHA-256 says
    so instead: it cannot be vouched for. Each is its cause's code:
    ``registry-hash-missing``, ``registry-hash-conflict``,
    ``registry-entry-missing/key-case``, ``registry-conflict/type`` or
    ``registry-entry-missing``. A model's *name*, as given, is looked up by
    its :func:`~pitloom.id_registry.model_name_key` (a Hub id with an owner
    in lower case), looked for under another type as given and as that
    key, and shown as given."""
    model = type_name == AI_PACKAGE_TYPE and not by_path
    key = model_name_key(name) if model else name
    entry = registry.get(type_name, key)
    kind = _TYPE_WORDS.get(type_name, "entity")
    if entry is not None:
        message, line = (
            (REGISTRY_HASH_MISSING, UNHASHED_LINE)
            if unhashed
            else (REGISTRY_HASH_CONFLICT, HASH_CHANGED_WARNING_LINE)
        )
        emit(log, message, logging.WARNING, line=line, element_kind=kind, entity=name)
        return
    if model and _warned_key_case(registry, key, session):
        return
    if model and any(
        registry.has_name(spelling, other_than=AI_PACKAGE_TYPE)
        for spelling in (name, key)
    ):
        emit(log, REGISTRY_CONFLICT_TYPE, logging.WARNING, line=TYPE_LINE, entity=name)
        return
    emit(
        log,
        REGISTRY_ENTRY_MISSING,
        logging.WARNING,
        line=NOT_FOUND_LINE,
        element_kind=kind,
        entity=name,
    )


def registry_miss_callback(
    session: IdRegistrySession,
    type_name: str,
    name: str,
    *,
    by_path: bool = False,
    unhashed: bool = False,
) -> Callable[[], None] | None:
    """The *on_miss* of a loom lookup: :func:`warn_registry_miss` for
    *session*'s registry, or ``None`` when no registry is loaded (nothing
    is looked up)."""
    registry = session.registry
    if registry is None:
        return None
    return functools.partial(
        warn_registry_miss,
        registry,
        type_name,
        name,
        by_path=by_path,
        unhashed=unhashed,
        session=session,
    )


def stated_hashes(digests: HexDigests, pointer: LfsPointer | None) -> list[spdx3.Hash]:
    """The ``verifiedUsing`` of a file loom hashed, or of the package
    standing for it: *pointer*'s when the file is a Git LFS pointer, else
    *digests*."""
    if pointer is not None:
        return lfs_pointer_hashes(pointer)
    return file_hashes(digests)


def pointer_provenance(label: str) -> str:
    """The provenance of a hash copied from the Git LFS pointer *label*
    names (:func:`cwd_relative_label`, taken when the path was given), for
    :data:`HASH_PROVENANCE_FIELD`."""
    return provenance_segment(provenance_source(label), "Method", LFS_POINTER_METHOD)
