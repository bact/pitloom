# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence a ``pyproject.toml`` ``[project]`` table states.

See also: :mod:`pitloom.extract.project.pyproject` (the reader that calls
this) and :mod:`pitloom.extract._core_metadata` (the classifier rule a
wheel and an sdist share).
"""

from __future__ import annotations

import os
import posixpath
from collections.abc import Callable, Iterable
from pathlib import Path, PurePath, PureWindowsPath
from typing import Any

from pyproject_metadata import License

from pitloom._toml_io import load_toml_file
from pitloom.core.claim import KIND_PACKAGE_FILE, SourceOutcome, SourceRef
from pitloom.core.file_identity import file_id
from pitloom.core.internal_error import reraise_internal
from pitloom.core.lfs_pointer import is_pointer_text, say_license_pointer
from pitloom.core.path_below import below, on_disk_parts
from pitloom.core.project import project_relative_or_fallback
from pitloom.core.stated_licence import (
    LicenceFilesTried,
    StatedLicence,
    stated_licences,
)
from pitloom.extract._core_metadata import (
    license_or_classifier,
    stated_licence_classifiers,
)
from pitloom.extract._license import (
    licence_file_text,
    stated_license_entry,
    warn_unless_expression,
)
from pitloom.extract._license_detect import (
    LICENSE_FILE_CAP,
    LICENSE_FILE_MAX_BYTES,
    decode_text,
    read_license_bytes,
    read_license_file,
    refuse_over_cap,
)
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
from pitloom.extract._license_file_name import holds_the_licence
from pitloom.extract._license_outcomes import (
    OUTSIDE,
    POINTER,
    Unread,
    over_cap,
    tried_files,
)
from pitloom.extract.project._pyproject_fields import (
    PROJECT_LICENSE_KEY,
    drop_outside_file,
    pyproject_licence_origin,
    pyproject_source,
)
from pitloom.logging_config import once_path

_CLASSIFIERS_FIELD = "project.classifiers"
_LICENSE_FILE_FIELD = "project.license.file"
_LICENSE_TEXT_FIELD = "project.license.text"
#: A ``project.license`` string (PEP 639), as a warning names it.
PEP_639_LICENSE_FIELD = PROJECT_LICENSE_KEY


def confine_license_file(
    data: dict[str, Any], project_dir: Path, *, quiet: bool = False
) -> tuple[dict[str, Any], LicenceFilesTried | None]:
    """*data* (with a ``[project]`` table) without ``project.license`` when
    its ``file`` is outside *project_dir*
    (:func:`~pitloom.extract.project._pyproject_fields.drop_outside_file`) or over
    the size cap, with the record of that file, not read; else as it is, and
    ``None``."""
    license_table = data["project"].get("license")
    name = license_table.get("file") if isinstance(license_table, dict) else None
    if not isinstance(name, str) or not name:
        return data, None
    file = (name, _LICENSE_FILE_FIELD)
    kept = drop_outside_file(
        data,
        project_dir,
        "license",
        file,
        quiet=quiet,
        licence_open=holds_the_licence(name),
    )
    if kept is not data:
        return kept, _outside_file(name)
    path = _on_disk(project_dir / name, project_dir)
    if _is_over_cap(path):
        label = _file_label(path, project_dir)
        if not quiet:  # once, as where the project's files are read
            refuse_over_cap(path, label, licence_open=holds_the_licence(label))
        fields = {k: v for k, v in data["project"].items() if k != "license"}
        tried = tried_files((), {label: over_cap(LICENSE_FILE_CAP)})
        return {**data, "project": fields}, tried._replace(labels=())
    return data, None


def unread_license_file(project_dir: Path) -> LicenceFilesTried | None:
    """The record of the file that ``license.file`` of *project_dir*'s
    ``pyproject.toml`` names when it is there and cannot be read, said once; for a
    caller whose read of the whole project failed, maybe for that."""
    try:
        data = load_toml_file(project_dir / "pyproject.toml")
        project = data.get("project")
        table = project.get("license") if isinstance(project, dict) else None
        name = table.get("file") if isinstance(table, dict) else None
        if not isinstance(name, str) or not name:
            return None
        tried = confine_license_file(data, project_dir)[1]
        if tried is not None:
            return tried
        path = _on_disk(project_dir / name, project_dir)
        label = _file_label(path, project_dir)
        is_open = holds_the_licence(label)
        why = read_license_bytes(path, project_dir, shown=label, licence_open=is_open)
    except (OSError, ValueError) as exc:  # the caller has said why
        reraise_internal(exc)
        return None
    if not isinstance(why, Unread):
        return None
    if why == POINTER:
        say_license_pointer(label, once=once_path(path), licence_open=is_open)
    return tried_files((), {label: why})._replace(labels=())


def _on_disk(path: Path, project_dir: Path) -> Path:
    """*path*, which a table names below *project_dir*, with its ``..`` collapsed and
    in the letter case its directory lists it in, so that one file has one name; as
    given when it is not below it, or is another file so (a ``..`` after a link)."""
    found = below(PurePath(os.path.normpath(path)), project_dir)
    if found is None:
        return path
    spelt = Path(project_dir, *on_disk_parts(*found))
    return spelt if file_id(spelt) == file_id(path) else path


def _is_over_cap(path: Path) -> bool:
    """Whether the licence file *path* is over the size cap; one that cannot be
    asked is left for ``pyproject-metadata`` to report."""
    try:
        return path.stat().st_size > LICENSE_FILE_MAX_BYTES
    except (OSError, ValueError) as exc:
        reraise_internal(exc)
        return False


def _file_label(path: Path, project_dir: Path, *, in_archive: bool = False) -> str:
    """The name in an SBOM of *path*, a file the ``license`` table names: below
    *project_dir*, its ``..`` collapsed, never the path of this machine. One
    *in_archive* is looked for on no disk: a file there may have its name."""
    path = project_dir / path
    path = _as_written(path if in_archive else _on_disk(path, project_dir), project_dir)
    return project_relative_or_fallback(posixpath.normpath(path.as_posix()), path.name)


def _outside_file(name: str) -> LicenceFilesTried:
    """The record of the file *name* that ``project.license.file`` names, not
    read because it is outside the project: its path with ``/`` and its ``..``
    collapsed, so that one file has one name however the table spells it; or,
    for one from the root or a drive (``C:x``), which differs between
    machines, the key that names it."""
    path = PureWindowsPath(name)
    if path.drive or path.root:
        source = pyproject_licence_origin(_LICENSE_FILE_FIELD).ref
        outcome = SourceOutcome(
            source=source, outcome=OUTSIDE.outcome, reason=OUTSIDE.reason
        )
        return LicenceFilesTried(outcomes=(outcome,), is_open=holds_the_licence(name))
    # no label: where it stands among the project's files is theirs to say
    return tried_files((), {posixpath.normpath(path.as_posix()): OUTSIDE})._replace(
        labels=()
    )


def _resolve_license_hint(
    license_obj: Any, project_dir: Path | None, container: str | None = None
) -> tuple[str | None, LicenceOrigin, str | None]:
    """Extract ``(hint, origin, fallback)`` from a raw license object.

    *hint* is the text or string to attempt detection on, *origin* where
    the manifest states it. *fallback* is the licence to return when
    detection finds nothing new: the ``text`` itself, never a file's name.
    Returns ``hint=None`` when the object format is unrecognised or the
    referenced file cannot be read or is no text (or there is no
    *project_dir*): the
    licence is then unstated. A ``text`` that is a whole Git LFS pointer is
    the unpulled ``file`` that ``pyproject-metadata`` read, so it is
    treated as that unreadable file.

    A ``file`` table is one source, the manifest's claim at
    ``project.license.file``. The manifest is inside *container* (an sdist)
    when given.
    """
    base = pyproject_licence_origin(PEP_639_LICENSE_FIELD, container)
    if isinstance(license_obj, str):
        return license_obj, base, None
    text = getattr(license_obj, "text", None)
    if text and not is_pointer_text(text):
        # pyproject-metadata reads a ``file`` table's content into ``text``:
        # only a ``{text = ...}`` table is ``project.license.text``.
        if getattr(license_obj, "file", None):
            text = licence_file_text(text)
            origin = pyproject_licence_origin(_LICENSE_FILE_FIELD, container)
        else:
            origin = pyproject_licence_origin(_LICENSE_TEXT_FIELD, container)
        return text, origin, text
    if text and (project_dir is None or getattr(license_obj, "file", None) is None):
        return None, base, None
    if project_dir is not None and getattr(license_obj, "file", None):
        path = _as_written(Path(license_obj.file), project_dir)
        raw = read_license_file(project_dir / path, project_dir)
        if raw is None:
            return None, base, None
        origin = pyproject_licence_origin(_LICENSE_FILE_FIELD, container)
        return licence_file_text(decode_text(raw, "replace")), origin, None
    return None, base, str(license_obj)


def _as_written(path: Path, project_dir: Path) -> Path:
    """*path*, which ``pyproject-metadata`` joined onto *project_dir*,
    relative to it again; unchanged when it is not below it as spelled."""
    return path.relative_to(project_dir) if path.is_relative_to(project_dir) else path


def stated_pyproject_license(
    license_obj: Any,
    classifiers: Iterable[str],
    project_dir: Path | None,
    container: str | None = None,
) -> tuple[str | None, str | None]:
    """Return ``(license_id, provenance_override)`` for the licence a
    ``[project]`` table states, the manifest inside *container* (an sdist)
    when given.

    ``project.license`` first (*license_obj*: a PEP 639 string, or a
    ``text``/``file`` table whose text LicenseID may identify), then,
    when that states no licence or only ``UNKNOWN``/``NOASSERTION``, a
    ``License ::`` classifier
    (:func:`~pitloom.extract._core_metadata.license_or_classifier`, the rule
    a wheel and an sdist use). A PEP 639 string that is no SPDX
    expression is text, with a ``WARNING:``
    (:func:`~pitloom.extract._license.warn_unless_expression`); a ``text``
    table is free text, quiet. The project's own licence files are not read
    here: :func:`~pitloom.extract._license.apply_in_package_license_files` adds
    them once every metadata source is settled, on every route alike.

    Returns a 2-tuple:

    * ``license_id`` -- SPDX License ID, SPDX License Expression,
      the licence as written, or ``None``.
    * ``provenance_override`` -- non-``None`` when provenance differs from the
      default ``pyproject.toml`` field string (e.g. detected from a file).
    """
    license_id, provenance = (
        _license_from_field(license_obj, project_dir, container)
        if license_obj
        else (None, None)
    )
    license_id, from_classifier = license_or_classifier(license_id, classifiers)
    if from_classifier:
        origin = pyproject_licence_origin(_CLASSIFIERS_FIELD, container)
        return license_id, stated_licence_entry(origin)
    if isinstance(license_obj, str):  # PEP 639: an SPDX expression only
        warn_unless_expression(license_id, PEP_639_LICENSE_FIELD)
    return license_id, provenance


def pyproject_licences(
    license_obj: Any, classifiers: Iterable[str], container: str | None = None
) -> tuple[StatedLicence, ...]:
    """What ``project.license`` and the ``License ::`` classifiers of a
    ``[project]`` table each say of the licence, both and not only the one
    :func:`stated_pyproject_license` picks; its parameters. A ``file``
    table's text is the one ``pyproject-metadata`` read: no file is read
    here."""
    key, value = PEP_639_LICENSE_FIELD, license_obj
    if not isinstance(license_obj, str):
        value = getattr(license_obj, "text", None)
        named = getattr(license_obj, "file", None)
        key = _LICENSE_FILE_FIELD if named else _LICENSE_TEXT_FIELD
        value = licence_file_text(value) if named else value
    return stated_licences(
        (value, pyproject_source(key, container)),
        (
            stated_licence_classifiers(classifiers),
            pyproject_source(_CLASSIFIERS_FIELD, container),
        ),
    )


def license_table_file(
    text: object, file: object, project_dir: Path, container: str | None = None
) -> StatedLicence | None:
    """The file *file* that a ``license`` table names, holding *text*, below
    *project_dir* or in *container* (an sdist); ``None`` when the table names
    none or it was not read."""
    if not isinstance(text, str) or not isinstance(file, (str, Path)) or not text:
        return None
    label = _file_label(Path(file), project_dir, in_archive=container is not None)
    source = SourceRef(label=label, kind=KIND_PACKAGE_FILE, container=container)
    return StatedLicence(text, source, is_file=True)


def _license_from_field(
    license_obj: Any, project_dir: Path | None, container: str | None
) -> tuple[str | None, str | None]:
    """``(license_id, provenance_override)`` from a stated ``project.license``;
    a method is recorded only when LicenseID identified its text."""
    hint, origin, fallback = _resolve_license_hint(license_obj, project_dir, container)
    if hint is None:
        return fallback, None
    detected, entry = stated_license_entry(hint, origin)
    if entry is not None:
        return detected, entry
    if detected != hint:
        # An id once stripped: the value read.
        return detected, stated_licence_entry(origin)
    if fallback is not None:
        return fallback, stated_licence_entry(origin)
    return detected, None


def project_classifiers(project: dict[str, Any]) -> list[str]:
    """The classifiers of a raw ``[project]`` or ``[tool.poetry]`` table,
    what is no text left out."""
    classifiers = project.get("classifiers")
    if not isinstance(classifiers, list):
        return []
    return [one for one in classifiers if isinstance(one, str)]


def _table_licence(
    project: dict[str, Any], read_file: Callable[[str], bytes | None]
) -> tuple[Any, list[str]]:
    """``(license object, classifiers)`` of a raw ``[project]`` table, as
    ``pyproject-metadata`` gives them: a ``project.license`` string, or a
    table with exactly one of ``text`` or ``file`` (*read_file* gives that
    file's bytes, ``None`` when it has none); any other shape states
    nothing."""
    raw = project.get("license")
    license_obj: Any = raw if isinstance(raw, str) else None
    if isinstance(raw, dict) and bool(raw.get("text")) != bool(raw.get("file")):
        text, file = raw.get("text"), raw.get("file")
        if isinstance(file, str):
            content = read_file(file)
            text = None if content is None else decode_text(content, "replace")
        if isinstance(text, str) and text:  # an empty file states nothing
            named = Path(file) if isinstance(file, str) else None
            license_obj = License(text, named)
    return license_obj, project_classifiers(project)


def license_from_project_table(
    project: dict[str, Any],
    read_file: Callable[[str], bytes | None],
    container: str | None = None,
) -> tuple[str | None, str | None]:
    """:func:`stated_pyproject_license` for a raw ``[project]`` table, read
    without ``pyproject-metadata`` (an sdist with no ``PKG-INFO``):
    :func:`_table_licence`. ``project.classifiers`` follow as for a
    directory. *container* names the archive the manifest is in."""
    license_obj, names = _table_licence(project, read_file)
    return stated_pyproject_license(license_obj, names, None, container)


def licences_from_project_table(
    project: dict[str, Any],
    read_file: Callable[[str], bytes | None],
    container: str | None = None,
) -> tuple[StatedLicence, ...]:
    """:func:`pyproject_licences` for a raw ``[project]`` table, read as
    :func:`license_from_project_table` reads it."""
    return pyproject_licences(*_table_licence(project, read_file), container)
