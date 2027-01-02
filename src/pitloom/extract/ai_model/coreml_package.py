# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Core ML ``.mlpackage`` metadata extractor: the model specification in
the package, read as a ``.mlmodel`` file of its own is
(:func:`pitloom.extract.ai_model.coreml.coreml_metadata`), with the package
as the source of every claim and the specification's path in it before
each location (``Data/com.apple.CoreML/model.mlmodel#/specificationVersion``).

``Manifest.json`` names the specification: the item ``rootModelIdentifier``
points to, at ``Data/<path>``. That path is untrusted text and is never
opened, nor joined to a path that is. Its parts are looked for, each by its
exact spelling, in the listing of the directory before it
(:func:`_find`), so what is opened is a name the file system gave; no
directory reached through a link is entered. A model file that is itself a
link is read only where it stays in the package, or in the blobs of the
hub cache the package is a snapshot in, and never in a Git URL's clone; the
file opened is checked again (:func:`pitloom.extract._beside.open_regular`).

The weight file is never opened.

See also: :mod:`pitloom.extract._model_bundle_read` (the entry of a package
in an SBOM) and :mod:`pitloom.extract.ai_model.directory_formats` (its
recognition).
"""

from __future__ import annotations

import os
from collections.abc import Generator, Set
from contextlib import contextmanager
from contextvars import ContextVar
from os import scandir
from pathlib import Path
from typing import Any, BinaryIO, Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.claim import REASON_FILE_UNREADABLE, REASON_LFS_POINTER
from pitloom.core.claim.outcome_names import REASON_SOURCE_MALFORMED
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.lfs_pointer import LFS_OPENING_BYTES, opens_lfs_pointer
from pitloom.core.model_keys import property_key
from pitloom.core.path_confine import NotRegularFileError, OutsideRootError
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.quote_source import quote_source
from pitloom.extract._beside import link_leaves, open_regular, read_head
from pitloom.extract.ai_model._content_claims import (
    pointer_location,
    record_model_claim,
)
from pitloom.extract.ai_model._coreml_properties import CoremlSource
from pitloom.extract.ai_model._mapped_file import mapped, read_failure
from pitloom.extract.ai_model._stated_text import stated_text
from pitloom.extract.ai_model.coreml import coreml_metadata, load_coreml
from pitloom.extract.ai_model.directory_formats import (
    MAX_MARKER_BYTES,
    PACKAGE_MANIFEST,
    package_manifest,
)
from pitloom.extract.ai_model.limits import ModelLimitExceeded
from pitloom.extract.ai_model.unread_formats import has_coreml_prefix
from pitloom.messages.models import (
    LIMIT_PACKAGE_LINK,
    LIMIT_PACKAGE_NO_ROOT,
    LIMIT_PACKAGE_NOT_COREML,
    LIMIT_PACKAGE_POINTER,
    LIMIT_PACKAGE_UNLISTED,
)

__all__ = ["only_listed", "read_coreml_package", "root_parts"]

_LABEL: Final = "Core ML"
#: The directory of a package that every item's path is in.
_ITEMS: Final = "Data"
#: Most parts of an item's path (real ones have two).
_MAX_PARTS: Final = 15
#: What no part of an item's path holds: a separator or a drive of any
#: system, a NUL.
_NEVER_IN_PART: Final = frozenset("/\\:\0")


#: The files a read may take the specification from: their POSIX paths from
#: the package; ``None``: any (:func:`only_listed`).
_listed: ContextVar[Set[str] | None] = ContextVar("pitloom_package_files", default=None)


@contextmanager
def only_listed(names: Set[str] | None) -> Generator[None, None, None]:
    """In the block, a specification that is not one of *names* (POSIX
    paths from the package; ``None``: no such limit) is not read."""
    token = _listed.set(names)
    try:
        yield
    finally:
        _listed.reset(token)


def _no_root() -> ModelLimitExceeded:
    """The error of a package whose manifest names no model file in it."""
    return ModelLimitExceeded(LIMIT_PACKAGE_NO_ROOT, fault=REASON_SOURCE_MALFORMED)


def _is_link() -> ModelLimitExceeded:
    """The error of a package whose model file is a link not followed."""
    return ModelLimitExceeded(LIMIT_PACKAGE_LINK, fault=REASON_FILE_UNREADABLE)


def root_parts(manifest: dict[str, Any]) -> tuple[str, ...]:
    """The parts of the path, from the package, of the model file
    *manifest* (:func:`~pitloom.extract.ai_model.directory_formats.
    package_manifest`) names; pure, by the spelling alone.

    Raises:
        pitloom.extract.ai_model.limits.ModelLimitExceeded: It names none:
            no item of the root identifier, an item or path of another type,
            or a path that is absolute, holds ``.``, ``..``, an empty part,
            a backslash, a colon or a NUL, or has over :data:`_MAX_PARTS`
            parts. The same on every system.
    """
    items = manifest["itemInfoEntries"]
    item = items.get(manifest["rootModelIdentifier"])
    written = item.get("path") if isinstance(item, dict) else None
    if not isinstance(written, str):
        raise _no_root()
    parts = written.split("/", _MAX_PARTS)
    if len(parts) > _MAX_PARTS or any(
        part in ("", ".", "..") or not _NEVER_IN_PART.isdisjoint(part) for part in parts
    ):
        raise _no_root()
    return (_ITEMS, *parts)


def _read_manifest(bundle: Path) -> dict[str, Any]:
    """The ``Manifest.json`` of the package *bundle*.

    Raises:
        ValueError: It is absent, a link out of the package, over the
            marker cap or no manifest.
    """
    data = read_head(bundle / PACKAGE_MANIFEST, MAX_MARKER_BYTES + 1, bundle)
    if data is not None and len(data) <= MAX_MARKER_BYTES:
        manifest = package_manifest(data)
        if manifest is not None:
            return manifest
    raise ValueError(f"not a Core ML package: no usable {PACKAGE_MANIFEST}")


def _unlisted() -> ModelLimitExceeded:
    """The error of a package whose model file is on disk and is not one of
    the files listed for it."""
    return ModelLimitExceeded(LIMIT_PACKAGE_UNLISTED, fault=REASON_FILE_UNREADABLE)


def _find(bundle: Path, parts: tuple[str, ...]) -> Path:
    """The file at *parts* of the package *bundle*, each part an entry its
    directory lists by that exact spelling.

    Raises:
        pitloom.extract.ai_model.limits.ModelLimitExceeded: No such file, or
            it is a link.
        OSError: A directory cannot be listed.
    """
    # Here: that module imports this package.
    # pylint: disable-next=import-outside-toplevel,cyclic-import
    from pitloom.extract._model_link_out import is_junction

    found = bundle
    real_root = os.path.normcase(os.path.realpath(bundle))
    for depth, part in enumerate(parts, start=1):
        try:
            with scandir(found) as entries:
                entry = next((e for e in entries if e.name == part), None)
        except OSError as exc:
            if is_missing_errno(exc):  # gone since it was listed
                raise _no_root() from exc
            raise
        if entry is None:
            raise _no_root()
        found = Path(entry.path)
        if depth < len(parts) and (
            not entry.is_dir(follow_symlinks=False)
            or is_junction(entry.path, "/".join(parts[:depth]), real_root)
        ):
            raise _no_root()
    if os.path.islink(found) and (in_remote_clone() or link_leaves(found, bundle)):
        raise _is_link()
    if not os.path.isfile(found):
        raise _no_root()
    return found


def _open_specification(path: Path, bundle: Path) -> BinaryIO:
    """The model file *path* of the package *bundle*, opened as a regular
    file in it that opens as a Core ML specification does.

    Raises:
        pitloom.extract.ai_model.limits.ModelLimitExceeded: It is none.
        OSError: It cannot be opened or read.
    """
    try:
        handle = open_regular(path, folder=bundle)
    except NotRegularFileError as exc:
        raise _no_root() from exc
    except OutsideRootError as exc:  # swapped for a link since it was found
        raise _is_link() from exc
    try:
        head = handle.read(LFS_OPENING_BYTES)
        if opens_lfs_pointer(head):
            raise ModelLimitExceeded(LIMIT_PACKAGE_POINTER, fault=REASON_LFS_POINTER)
        if not has_coreml_prefix(head):
            raise ModelLimitExceeded(
                LIMIT_PACKAGE_NOT_COREML, fault=REASON_SOURCE_MALFORMED
            )
    except BaseException:
        handle.close()
        raise
    return handle


def read_coreml_package(bundle: Path) -> AiModelMetadata:
    """Extract metadata from the Core ML package directory *bundle*: every
    field :func:`~pitloom.extract.ai_model.coreml.read_coreml` gives of the
    model file its manifest names, and the property
    ``package_format_version``, the manifest's ``fileFormatVersion``.

    Raises:
        pitloom.extract.ai_model.limits.ModelOverCap: As ``read_coreml``.
        pitloom.extract.ai_model.limits.ModelLimitExceeded: The manifest
            names no model file in the package, or that file is a link not
            followed, not listed (:func:`only_listed`), a Git LFS pointer or
            no Core ML specification.
        ValueError: The manifest, or the model file, cannot be read.
    """
    manifest = _read_manifest(bundle)
    parts = root_parts(manifest)
    try:
        path = _find(bundle, parts)
    except OSError as exc:
        raise read_failure(_LABEL, quote_source(bundle), exc) from exc
    member, names = "/".join(parts), _listed.get()
    if names is not None and member not in names:
        raise _unlisted()
    opened = mapped(path, _LABEL, lambda found: _open_specification(found, bundle))
    fmt = AiModelFormat.COREML_PACKAGE
    source = CoremlSource(bundle.name, str(bundle), fmt, member)
    meta = coreml_metadata(load_coreml(opened, fmt), source)
    version = stated_text(manifest["fileFormatVersion"])
    if version:
        key = "package_format_version"
        location = pointer_location(PACKAGE_MANIFEST, "fileFormatVersion")
        meta.properties[key] = meta.raw_metadata[key] = version
        record_model_claim(meta.provenance, property_key(key), bundle.name, location)
    return meta
