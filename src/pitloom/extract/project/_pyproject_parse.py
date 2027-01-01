# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``[project]`` of a ``pyproject.toml`` parsed by ``pyproject-metadata``
(:func:`parse_standard_metadata_with_retry`), with the one conflict it is
allowed to relax (a PEP 639 licence expression beside ``License ::``
classifiers) and the refusal of an overlong version number.

pyproject-metadata warns, through Python's :mod:`warnings`, about a value
it accepts: a :class:`pyproject_metadata.ConfigurationWarning` (a
``project.description`` of several lines, an invalid extra name,
``License ::`` classifiers beside ``license-files``, ...). Unrelayed,
Python prints it in its own format (the library's file path and a source
line, no tag), and a ``-W error`` (or pytest's ``filterwarnings =
["error"]``) raises it, which refuses a project the plain run accepts.
Every ``StandardMetadata.from_pyproject`` call, the retry included, runs
in :func:`_relayed_configuration_warnings` instead: any such warning is
never raised, ignored or printed by Python, whatever the filters; it is
said as one ``WARNING:``, once per file and text per process, so the retry
and a re-read of the same file do not say it again:
``metadata-invalid/kept`` when the parse succeeds (the value stays as
written), ``metadata-invalid`` before the error when it fails.

See also: :mod:`pitloom.extract.project.pyproject` (the caller).
"""

from __future__ import annotations

import logging
import warnings
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

from pyproject_metadata import ConfigurationError, StandardMetadata
from pyproject_metadata.errors import ConfigurationWarning

from pitloom.core.claim import SourceRef
from pitloom.core.internal_error import reraise_internal
from pitloom.core.pep440 import MAX_VERSION_NUMBER_DIGITS, has_overlong_number
from pitloom.core.quote_source import quote_source
from pitloom.core.stated_licence import StatedLicence
from pitloom.core.warning_capture import WARNINGS_LOCK, recorded_in_thread
from pitloom.extract._core_metadata import (
    license_from_classifiers,
    stated_licence_classifiers,
)
from pitloom.extract._license import classify_license
from pitloom.extract._license_compare import (
    adds_variant,
    source_licences,
    unnamed_of,
)
from pitloom.extract.project._license_files_check import REFUSED_KEY, refusing
from pitloom.messages import CodedValueError, emit
from pitloom.messages.licence_conflicts import CONFLICT_LINE, LICENSE_CONFLICT
from pitloom.messages.metadata import (
    METADATA_INVALID,
    METADATA_INVALID_KEPT,
    NUMBER_LINE,
    PROJECT_LINE,
    PROJECT_WARNED_LINE,
    PROJECT_WARNED_REFUSED_LINE,
)

log = logging.getLogger(__name__)


def _is_license_classifier_conflict(exc: ConfigurationError) -> bool:
    """Whether *exc* is pyproject-metadata's "SPDX license expression is
    not compatible with 'License ::' classifiers" validation error --
    the one specific, narrow case :func:`read_pyproject` relaxes, not a
    stand-in for treating arbitrary ``project.license`` errors as
    recoverable.

    pyproject-metadata raises ``ConfigurationError`` with
    ``key == "project.license"`` for *two* distinct validation failures
    (this classifier conflict, and a separate pre-2.4-metadata-version
    SPDX-string error) -- ``.key`` alone can't tell them apart, so this
    also matches the full distinguishing phrase from the classifier-
    conflict message specifically. pyproject-metadata exposes no more
    stable discriminator than message text for this, so a reworded message
    stops matching."""
    return (
        exc.key == "project.license"
        and "not compatible with 'License ::' classifiers" in str(exc)
    )


def _drop_placeholder_license(data: dict[str, Any]) -> dict[str, Any] | None:
    """*data* without ``project.license`` when that is only an
    ``UNKNOWN``/``NOASSERTION`` placeholder, else ``None``. The placeholder
    is weak, so the ``License ::`` classifier it conflicts with wins anyway
    (:func:`~pitloom.extract._core_metadata.license_or_classifier`): it is
    the classifiers that carry the licence, never redundant."""
    project_data: dict[str, Any] = data.get("project", {})
    license_value = project_data.get("license")
    classified = (
        classify_license(license_value, warn=False)
        if isinstance(license_value, str)
        else None
    )
    if classified is None or classified.kind != "noassertion":
        return None
    kept = {k: v for k, v in project_data.items() if k != "license"}
    return {**data, "project": kept}


def _drop_redundant_license_classifiers(data: dict[str, Any]) -> dict[str, Any]:
    """Strip ``License ::`` trove classifiers from a parsed
    ``pyproject.toml`` mapping, leaving every other classifier and
    ``[project]`` field untouched."""
    project_data: dict[str, Any] = data.get("project", {})
    classifiers = project_data.get("classifiers", [])
    if not isinstance(classifiers, list):
        return data
    kept = [
        c
        for c in classifiers
        if not (isinstance(c, str) and c.startswith("License ::"))
    ]
    return {**data, "project": {**project_data, "classifiers": kept}}


def _refuse_overlong_numbers(project: dict[str, Any], pyproject_path: Path) -> None:
    """Fail, as on any invalid value, on a ``[project]`` ``version`` or
    ``requires-python`` with an overlong number: ``packaging`` raises a
    plain ``ValueError`` on it while parsing (``version``; 25) or later,
    printing it (``requires-python``, 26). *project* is the ``[project]``
    table (:func:`hold_deep_requirements` has read it as one) of
    *pyproject_path*."""
    for key in ("version", "requires-python"):
        value = project.get(key)
        if isinstance(value, str) and has_overlong_number(value):
            raise CodedValueError(
                METADATA_INVALID,
                line=NUMBER_LINE,
                file=pyproject_path,
                field=f"project.{key}",
                number=MAX_VERSION_NUMBER_DIGITS,
            )


def _invalid_project(pyproject_path: Path, exc: Exception) -> CodedValueError:
    """The ``metadata-invalid`` error for the ``[project]`` table of
    *pyproject_path* that *exc* (pyproject-metadata's) refuses."""
    return CodedValueError(
        METADATA_INVALID, line=PROJECT_LINE, file=pyproject_path, failure=exc
    )


def _is_configuration_warning(message: Warning | str) -> bool:
    return isinstance(message, ConfigurationWarning)


@contextmanager
def _relayed_configuration_warnings(
    pyproject_path: Path, *, quiet: bool
) -> Iterator[None]:
    """Say each pyproject-metadata warning given in the block, in this
    thread, as one coded ``WARNING:`` about *pyproject_path* (nothing when
    *quiet*), also when the block raises, then without "kept"; see the
    module docstring.

    One filter, ``always`` for a
    :class:`pyproject_metadata.ConfigurationWarning`, is put first inside
    :func:`warnings.catch_warnings`, under
    :data:`pitloom.core.warning_capture.WARNINGS_LOCK`, so no other block of
    Pitloom that changes the warning state overlaps this one, and the
    filters are restored on exit (a change Python marks by resetting every
    "once per location" record). The filters are process-wide: meanwhile a
    ``ConfigurationWarning`` of another thread is given under ``always``
    too and goes on to the ``showwarning`` in force, not into this record
    (:func:`pitloom.core.warning_capture.recorded_in_thread`). Any other
    warning keeps the host's filters."""
    caught: list[warnings.WarningMessage] = []
    kept = False
    try:
        with WARNINGS_LOCK, warnings.catch_warnings():
            warnings.filterwarnings("always", category=ConfigurationWarning)
            with recorded_in_thread(_is_configuration_warning) as caught:
                yield
        kept = True
    finally:
        for warning in [] if quiet else caught:
            emit(
                log,
                METADATA_INVALID_KEPT if kept else METADATA_INVALID,
                logging.WARNING,
                line=PROJECT_WARNED_LINE if kept else PROJECT_WARNED_REFUSED_LINE,
                once=f"{quote_source(pyproject_path)}: {warning.message}",
                file=pyproject_path,
                failure=warning.message,
            )


def _from_pyproject(
    data: dict[str, Any], pyproject_path: Path, dynamic_fields: list[str]
) -> StandardMetadata:
    """``StandardMetadata.from_pyproject`` on *data*."""
    return StandardMetadata.from_pyproject(
        data,
        project_dir=str(pyproject_path.parent),
        dynamic_metadata=dynamic_fields or None,
        allow_extra_keys=True,
    )


def _states_licence(project: Mapping[str, Any]) -> bool:
    """Whether the classifiers of the ``[project]`` table *project*, a list of
    text (its validator read it), state a licence, not a category alone."""
    return bool(license_from_classifiers(project["classifiers"]))


def say_same_licence(
    project: Mapping[str, Any], pyproject_path: Path, *, once: bool = False
) -> None:
    """The ``WARNING:`` (``license-conflict``) that the ``[project]`` table
    *project* of *pyproject_path* states one licence twice, in an SPDX license
    expression and in its classifiers; *once* per file and process. The file is
    named from the project's root, as those rules' own lines name it. Nothing
    when it does not, or when the two differ: the project's licence rules say
    that (:mod:`pitloom.extract._license_root_list`)."""
    if _states_licence(project) and _states_the_same(project):
        key = f"license-stated-twice|{pyproject_path}" if once else None
        emit(
            log,
            LICENSE_CONFLICT,
            logging.WARNING,
            line=CONFLICT_LINE,
            once=key,
            file=pyproject_path.name,
        )


def _states_the_same(project: Mapping[str, Any]) -> bool:
    """Whether the ``license`` of *project* is an SPDX license expression that
    names the licence of each of its classifiers, and says as much."""
    if not isinstance(project.get("license"), str):
        return False
    label = SourceRef(label="pyproject.toml")
    listed = tuple(project["classifiers"])
    held = source_licences(
        [
            StatedLicence(
                project["license"], replace(label, location="project.license")
            ),
            StatedLicence(stated_licence_classifiers(listed), label),
        ]
    )
    if not any(field.is_expression for field in held.fields):
        return False
    reads = [field.read for field in held.fields]
    return not unnamed_of(held.classifiers, held.fields, certain=True) and not any(
        adds_variant(one.read, reads) for one in held.classifiers
    )


def parse_standard_metadata_with_retry(
    data: dict[str, Any],
    pyproject_path: Path,
    dynamic_fields: list[str],
    *,
    quiet: bool = False,
    refused: Exception | None = None,
) -> tuple[StandardMetadata, dict[str, Any]]:
    """Parse *data* via ``StandardMetadata.from_pyproject()``, retrying once
    if the failure is the PEP 639 transitional classifier conflict.

    Returns ``(std, data)`` -- *data* is returned too since the retry path
    rewrites it (:func:`_drop_redundant_license_classifiers`), and
    :func:`read_pyproject` needs that rewritten mapping for its own later
    ``data.get("project", {})``/``_try_read_poetry()`` calls, not the
    original.

    *quiet* suppresses the PEP 639 transitional-state ``WARNING:`` -- for a
    caller that already emitted it once for this same file and is re-parsing
    only to apply a different, unrelated setting (e.g.
    :func:`pitloom.extract.project.resolve_project_with_lockfile`'s
    peek-then-reread), not because anything about the license/classifier
    data changed.

    *refused*: the error of the ``license-files`` patterns, matched before and
    not in *data* (:mod:`pitloom.extract.project._license_files_check`), raised
    where the parser would raise it.

    Raises:
        ValueError: The metadata is not valid, its ``version`` or
            ``requires-python`` has an overlong number too
            (:func:`pitloom.core.pep440.has_overlong_number`).
    """
    _refuse_overlong_numbers(data["project"], pyproject_path)
    with _relayed_configuration_warnings(pyproject_path, quiet=quiet):
        if refused is None:
            return _parse_with_retry(data, pyproject_path, dynamic_fields, quiet=quiet)
        try:
            return _parse_with_retry(
                refusing(data), pyproject_path, dynamic_fields, quiet=quiet
            )
        except CodedValueError as exc:
            if getattr(exc.__cause__, "key", None) != REFUSED_KEY:
                raise  # of a field read before
            raise _invalid_project(pyproject_path, refused) from refused


def _parse_with_retry(
    data: dict[str, Any],
    pyproject_path: Path,
    dynamic_fields: list[str],
    *,
    quiet: bool,
) -> tuple[StandardMetadata, dict[str, Any]]:
    """The body of :func:`parse_standard_metadata_with_retry`."""
    try:
        return (
            _from_pyproject(data, pyproject_path, dynamic_fields),
            data,
        )
    except ConfigurationError as exc:
        if not _is_license_classifier_conflict(exc):
            raise _invalid_project(pyproject_path, exc) from exc
        # Classifiers that state no licence (a category alone) lose to
        # any `license`, a placeholder too, and are dropped silently.
        states_licence = _states_licence(data["project"])
        placeholder_dropped = (
            _drop_placeholder_license(data) if states_licence else None
        )
        # PEP 639: an SPDX `license` expression together with `License ::`
        # trove classifiers is a hard error in pyproject-metadata, yet
        # projects mid-migration declare both. Retry once without the
        # classifiers; the SPDX expression stays authoritative.
        if placeholder_dropped is not None:
            data = placeholder_dropped
        else:
            if not quiet:
                say_same_licence(data["project"], pyproject_path)
            data = _drop_redundant_license_classifiers(data)
        try:
            return (
                _from_pyproject(data, pyproject_path, dynamic_fields),
                data,
            )
        except Exception as retry_exc:
            reraise_internal(retry_exc)
            raise _invalid_project(pyproject_path, retry_exc) from retry_exc
    except Exception as exc:
        reraise_internal(exc)
        raise _invalid_project(pyproject_path, exc) from exc
