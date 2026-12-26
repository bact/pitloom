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
import dataclasses
import functools
import inspect
import logging
import os
import sys
from collections.abc import Callable
from pathlib import Path

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.__about__ import __version__
from pitloom._loom_claims import LOOM_TOOL, LoomCaller
from pitloom.core import claim as cm
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.file_hash import HexDigests, hashes_text
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.lfs_pointer import LfsPointer, pointer_entry
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import file_hashes, lfs_pointer_hashes
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    DATASET_PACKAGE_TYPE,
    FILE_TYPE,
    IdRegistry,
    IdRegistrySession,
    model_key_case_variants,
    model_name_key,
)
from pitloom.messages import Line, Message, emit
from pitloom.messages.datasets import (
    CALLER_INFO_LINE,
    CALLER_INFO_UNREADABLE,
    CALLER_SCRIPT_LINE,
)
from pitloom.messages.id_registry_ids import (
    HASH_CHANGED_CASE_LINE,
    HASH_CHANGED_WARNING_LINE,
    KEY_CASE_LINE,
    KEY_CASE_PIN_LINE,
    KEY_CASE_PIN_RECORDED_LINE,
    KEY_CASE_RECORDED_LINE,
    NOT_FOUND_LINE,
    REGISTRY_CONFLICT_TYPE,
    REGISTRY_ENTRY_MISSING,
    REGISTRY_ENTRY_MISSING_KEY_CASE,
    REGISTRY_HASH_CONFLICT,
    REGISTRY_HASH_MISSING,
    TYPE_LINE,
    UNHASHED_CASE_LINE,
    UNHASHED_LINE,
)

log = logging.getLogger("pitloom.loom")

#: loom is a standalone SDK invoked from ad hoc scripts/notebooks, not
#: through a pyproject.toml-based [tool.pitloom.provenance] config -- so
#: provenance is always recorded both ways (Annotation + comment)
#: rather than threading a format setting through the whole SDK surface.
LOOM_PROVENANCE_CONFIG = ProvenanceConfig(format="both")

#: The provenance field of an element's ``verifiedUsing``: a hash loom
#: measured or copied from a Git LFS pointer's ``oid``
#: (:func:`hash_provenance`), or why there is none
#: (:class:`~pitloom.core.evidence.Fact`).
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


def _is_loom_file(filename: str) -> bool:
    """Whether *filename*, a stack frame's, is a loom module, by its bare
    name."""
    return Path(filename).name in _SKIPPED_LOOM_FILENAMES


def _is_interpreter_file(filename: str) -> bool:
    """Whether *filename*, a stack frame's, is the interpreter's own code: a
    frozen module (the import system), or the runner of ``python -m``
    (frozen from Python 3.11, a file before). It is looked up, never
    imported: a script may have a ``runpy.py`` beside it, and a frozen one
    may have no ``__file__``. A search for the caller ends there: what is
    below only started or imported the file above."""
    runner = getattr(sys.modules.get("runpy"), "__file__", None)
    return filename.startswith("<frozen ") or filename == runner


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
        return _bare_name(text, text)
    try:
        return Path(absolute).relative_to(base).as_posix()
    except ValueError as exc:
        reraise_internal(exc)
        return _bare_name(text, absolute)


def _bare_name(given: str, path: str) -> str:
    """The name of *path*, *given* made absolute, for its label. ``..``
    alone names no file, only where the project lies, so it is kept; a root
    has no name (``/``)."""
    if Path(given).name == "..":
        return ".."
    return Path(path).name or ("/" if Path(path).anchor else ".")


def _get_caller() -> LoomCaller | None:
    """The first caller frame outside of the pitloom.loom module; ``None``,
    said, when there is none or the stack cannot be read."""
    failure: Exception = LookupError("no caller outside pitloom.loom on the stack")
    try:
        for frame_info in inspect.stack():
            if _is_loom_file(frame_info.filename):
                continue
            if _is_interpreter_file(frame_info.filename):
                break
            label = cwd_relative_label(frame_info.filename)
            return LoomCaller(label, str(frame_info.function))
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        failure = exc
    # WARNING once per process, DEBUG after: a per-process condition (a
    # sandboxed or frozen interpreter, a script named as a loom module), so
    # it would otherwise repeat on every loom call in a training loop.
    emit(
        log,
        CALLER_INFO_UNREADABLE,
        logging.WARNING,
        line=CALLER_INFO_LINE,
        once="caller_info",
        failure=failure,
    )
    return None


def _get_caller_script_path() -> str | None:
    """The path of the script that opened the active Run as it was invoked
    (its frame's file name, never resolved through a symlink): the run
    names it with :func:`cwd_relative_label`, as caller provenance does,
    and opens it as given."""
    try:
        for frame_info in inspect.stack():
            filename = frame_info.filename
            if _is_loom_file(filename) or filename == contextlib.__file__:
                continue
            if filename.startswith("<") or _is_interpreter_file(filename):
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


#: What a loom message calls an element of each registry type.
_TYPE_WORDS = {
    AI_PACKAGE_TYPE: "model",
    DATASET_PACKAGE_TYPE: "dataset package",
    FILE_TYPE: "file",
}


def _key_case_line(
    held: dict[str, str | None], digest: str | None, recorded: bool
) -> tuple[Message, Line, list[str]]:
    """What to say of the keys *held* in another letter case
    (:func:`~pitloom.id_registry.model_key_case_variants`, not empty), and
    which of them: those a rename to lower case would make the lookup hit,
    with the advice to; else the hash they record, as the cause.

    With *digest* (the SHA-256 of the model's file): the entries recording
    it (several, or one would have been reused); else those recording
    none, which hit a hashed model only once given its SHA-256; else
    ``registry-hash-conflict``. With none (no content hashed): the entries
    recording none; else ``registry-hash-missing``."""
    pins = [name for name, sha256 in held.items() if sha256 is None]
    if digest is None:
        if pins:
            return REGISTRY_ENTRY_MISSING_KEY_CASE, KEY_CASE_LINE, pins
        return REGISTRY_HASH_MISSING, UNHASHED_CASE_LINE, list(held)
    same = [name for name, sha256 in held.items() if sha256 == digest.lower()]
    if same:
        line = KEY_CASE_RECORDED_LINE if recorded else KEY_CASE_LINE
        return REGISTRY_ENTRY_MISSING_KEY_CASE, line, same
    if pins:
        line = KEY_CASE_PIN_RECORDED_LINE if recorded else KEY_CASE_PIN_LINE
        return REGISTRY_ENTRY_MISSING_KEY_CASE, line, pins
    return REGISTRY_HASH_CONFLICT, HASH_CHANGED_CASE_LINE, list(held)


def warned_key_case(
    registry: IdRegistry,
    key: str,
    session: IdRegistrySession | None,
    *,
    digest: str | None = None,
    recorded: bool = False,
) -> bool:
    """Say the one ``WARNING:`` for a model *key* that *registry* does not
    hold but in another letter case
    (:func:`~pitloom.id_registry.model_key_case_variants`), once per key
    in *session* (each time without one); whether it was said. No
    held entry is reused or moved. *digest* is the SHA-256 of the model's
    file (``None``: no content was hashed). The line
    (:func:`_key_case_line`) advises a rename only for entries the lookup
    would then hit (``registry-entry-missing/key-case``); entries that
    record another SHA-256, or one when none was hashed, are said as that
    (``registry-hash-conflict``, ``registry-hash-missing``). With
    *recorded*, the caller records the model under *key* in this run: the
    line says so (its own once), since a rename onto *key* then needs that
    new entry deleted first."""
    if registry.get(AI_PACKAGE_TYPE, key) is not None:
        return False  # held: the miss is that entry's, not a key's case
    held = model_key_case_variants(registry, key)
    if not held:
        return False
    message, line, names = _key_case_line(held, digest, recorded)
    topic = "model-key-case-recorded" if recorded else "model-key-case"
    if session is not None and not session.first_said(topic, key):
        return False
    emit(log, message, logging.WARNING, line=line, entity=key, entities=names)
    return True


# pylint: disable-next=too-many-arguments
def warn_registry_miss(
    registry: IdRegistry,
    type_name: str,
    name: str,
    *,
    by_path: bool = False,
    unhashed: bool = False,
    digest: str | None = None,
    session: IdRegistrySession | None = None,
) -> None:
    """The one line for a loom lookup of *name* under *type_name*
    that missed in *registry*: an entry under that type whose SHA-256 no
    longer matches (content changed); for a model, its key held only in
    another letter case (said once per key in *session*,
    :func:`warned_key_case`, by what those entries record and *digest*,
    the SHA-256 of the model's file when one was hashed), or *name* held
    only under another type (each a ``WARNING:``); else untracked (an
    ``INFO:``, as on any first run). A dataset is not told about other types:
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
    in lower case) and shown as given. That key is never the name of a
    model's file, but a path-shaped *name* in mixed case folds to one that
    misses the file's own entry: with *unhashed*, an entry recording a
    SHA-256 under *name* as given says so too, and a model held under
    *name* as given is never said to be held under another type (looked
    for as given and as that key)."""
    model = type_name == AI_PACKAGE_TYPE and not by_path
    key = model_name_key(name) if model else name
    entry = registry.get(type_name, key, path=by_path)
    as_given = None
    if entry is None:
        as_given = registry.get(type_name, name, path=by_path)
    kind = _TYPE_WORDS.get(type_name, "entity")
    unvouched = unhashed and as_given is not None and as_given.sha256 is not None
    if entry is not None or unvouched:
        message, line = (
            (REGISTRY_HASH_MISSING, UNHASHED_LINE)
            if unhashed
            else (REGISTRY_HASH_CONFLICT, HASH_CHANGED_WARNING_LINE)
        )
        emit(log, message, logging.WARNING, line=line, element_kind=kind, entity=name)
        return
    if model and warned_key_case(registry, key, session, digest=digest):
        return
    if (
        model
        and as_given is None
        and any(
            registry.has_name(spelling, other_than=AI_PACKAGE_TYPE)
            for spelling in (name, key)
        )
    ):
        emit(log, REGISTRY_CONFLICT_TYPE, logging.WARNING, line=TYPE_LINE, entity=name)
        return
    emit(
        log,
        REGISTRY_ENTRY_MISSING,
        logging.INFO,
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


def hash_provenance(label: str, digests: HexDigests, pointer: LfsPointer | None) -> str:
    """The provenance of *digests*, the hashes of the file *label* names
    (:func:`cwd_relative_label`, taken when the path was given), for
    :data:`HASH_PROVENANCE_FIELD`: measured, each named in the ``Value``, or
    copied from *pointer* when the file is a Git LFS pointer. A loom
    fragment has no run record, whose default would say the hash is
    measured, so its own entry says it."""
    if pointer is not None:
        return pointer_entry(label)
    return claim_entry(hash_claim(label, digests))


def hash_claim(
    label: str,
    digests: HexDigests,
    technique: str = cm.TECHNIQUE_CONTENT_HASH,
    basis: cm.Basis = cm.MEASURED,
) -> cm.Claim:
    """The claim of *digests*, hashes loom computed from what *label* names.
    Its ``Tool`` tells it from the entry a merge writes out for an element
    that left the scopes of its run records
    (:mod:`pitloom.assemble.spdx3._run_record_write_out`), else alike."""
    return dataclasses.replace(
        derived_claim(HASH_PROVENANCE_FIELD, label, technique, basis),
        value=hashes_text(digests.named()),
        tool=LOOM_TOOL,
    )


def derived_claim(
    field: str,
    label: str,
    technique: str = cm.TECHNIQUE_CONTENT_HASH,
    basis: cm.Basis = cm.MEASURED,
    reason: str | None = None,
) -> cm.Claim:
    """The claim of a fact loom took from the file system or a read of
    the file *label* names (as read, not cleaned)."""
    return cm.Claim(
        field=field,
        source=cm.SourceRef(label=label, kind=cm.KIND_ARTIFACT_CONTENT),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=technique,
        basis=basis,
        reason=reason,
    )
