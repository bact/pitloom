# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for Python project metadata from setup.cfg and setup.py.

Supports setuptools-based projects that declare metadata in ``setup.cfg``
(configparser format) or ``setup.py`` (AST-parsed). When both files exist,
a ``setup()`` keyword overrides the same ``setup.cfg`` option unless empty,
as setuptools does; :mod:`pitloom.extract.project._setuptools_options` has
the rule and where Pitloom differs. A ``pyproject.toml [project]`` table is
read before both, upstream (:func:`~pitloom.extract.project.read_project`).
Provenance is recorded per field.

.. rubric:: Limitations (static analysis)

- Dynamic values in ``setup.py`` (variables, function calls, conditional
  expressions, ``**`` unpacking) are **not resolvable**: a keyword Pitloom
  reads with such a value has a ``WARNING:``, and no value, as a build does
  not use ``setup.cfg``'s (but for the name, which is then taken from there).
- ``version = attr: package.__version__`` is read only where setuptools
  would not import the module: its first top-level literal assignment, in the
  declared ``package_dir`` (:mod:`pitloom.extract.project._static_module`).
- Build-time metadata obtained via PEP 517
  ``prepare_metadata_for_build_wheel`` may differ from statically extracted
  values; Pitloom does not call it.

See Also:
    https://setuptools.pypa.io/en/latest/userguide/declarative_config.html
    https://peps.python.org/pep-0517/
    :mod:`pitloom.extract.project.setuptools_cfg` (setup.cfg parsing)
    :mod:`pitloom.extract.project.setuptools_py` (setup.py AST parsing)
"""

from __future__ import annotations

import logging
from pathlib import Path

from pitloom.core.config import PitloomConfig
from pitloom.core.internal_error import reraise_internal
from pitloom.core.project import ProjectMetadata
from pitloom.core.project_file import read_project_toml, say_over_cap
from pitloom.core.quote_source import quote_source
from pitloom.extract.project._pkg_info import pkg_info_version
from pitloom.extract.project._setup_cfg_directives import (
    _DIRECTIVE_RE,
    _resolve_cfg_version,
    resolve_attr_directive,
)
from pitloom.extract.project._setuptools_build import build_setuptools_project
from pitloom.extract.project._setuptools_conflicts import (
    ConflictReport,
    record_setuptools_conflicts,
)
from pitloom.extract.project._setuptools_options import (
    SetupOptions,
    known_options,
    option_value,
    overlong_options,
    unread_extras,
)
from pitloom.extract.project._unresolved_version import setuptools_version_setting
from pitloom.extract.project.setuptools_cfg import (
    _NoProjectNameError,
    _read_pitloom_config_from_cfg,
    read_setup_cfg,
    read_setup_cfg_options,
)
from pitloom.extract.project.setuptools_py import (
    _extract_setup_kwargs,
    read_setup_py,
    read_setup_py_options,
)
from pitloom.messages import CodedFileNotFoundError, CodedValueError, code_of
from pitloom.messages.files import FILE_UNREADABLE, NAME_LINE, OVER_CAP
from pitloom.messages.metadata import (
    PROJECT_NAME_MISSING,
    SETUPTOOLS_NAME_LINE,
    relay_coded_warning,
)

log = logging.getLogger(__name__)

__all__ = [
    "_DIRECTIVE_RE",
    "_NoProjectNameError",
    "_extract_setup_kwargs",
    "_read_pitloom_config_from_cfg",
    "_resolve_cfg_version",
    "backend_identifier",
    "declared_build_backend",
    "detect_build_backend",
    "read_pyproject_toml",
    "read_setup_cfg",
    "read_setup_py",
    "read_setuptools",
    "resolve_attr_directive",
]


# Top-level module name (the part before the first "." or ":" in
# `build-backend`) -> canonical short identifier, for the handful of
# well-known backends whose top-level module doesn't already match the
# identifier pitloom uses for them elsewhere (e.g. "flit_core" for flit).
_KNOWN_BACKEND_ALIASES = {
    "setuptools": "setuptools",
    "hatchling": "hatchling",
    "flit_core": "flit",
    "poetry": "poetry",
    # The plugin's backend is poetry-core's, with the version patched.
    "poetry_dynamic_versioning": "poetry",
    "pdm": "pdm",
}


def read_pyproject_toml(project_dir: Path) -> dict[str, object] | None:
    """Parse *project_dir*'s ``pyproject.toml``, or ``None`` if missing/invalid,
    which only one over its cap is a ``WARNING:`` for.

    Callers that need more than one fact out of ``pyproject.toml`` (e.g.
    both the declared build backend and setuptools' own static-config
    resolvability) should call this once and pass the result to
    :func:`detect_build_backend` rather than each re-parsing the file.
    """
    try:
        return parse_pyproject_toml(project_dir)
    except CodedValueError as exc:
        say_over_cap(exc, project_dir / "pyproject.toml")
        return None


def parse_pyproject_toml(project_dir: Path) -> dict[str, object] | None:
    """:func:`read_pyproject_toml`, one over its cap raised.

    Raises:
        pitloom.messages.CodedValueError: It is over its cap (``over-cap``).
    """
    pyproject_path = project_dir / "pyproject.toml"
    try:
        return read_project_toml(pyproject_path)
    except CodedValueError:
        raise
    # Any ValueError: TOMLDecodeError, bytes that are not UTF-8, an integer over
    # Python's digit limit; a RecursionError: nesting too deep to parse.
    except (OSError, ValueError, RecursionError) as exc:
        reraise_internal(exc)
        log.debug("Failed to parse %s: %s", quote_source(pyproject_path), exc)
        return None


def _detect_setuptools_from_legacy_files(project_dir: Path) -> str | None:
    """``"setuptools"`` when *project_dir* has a ``setup.cfg``/``setup.py``
    to back it up, else ``None`` -- the fallback when ``pyproject.toml``
    is absent or unparseable, or its ``build-system`` or
    ``build-backend`` has the wrong shape."""
    if (project_dir / "setup.cfg").exists() or (project_dir / "setup.py").exists():
        return "setuptools"
    return None


# pylint: disable-next=too-few-public-methods
class _NotGiven:
    """Sentinel distinguishing "caller passed no ``pyproject_data`` at all,
    please read the file yourself" from an explicit ``pyproject_data=None``
    ("I already tried reading it and got nothing -- don't retry")."""

    __slots__ = ()


_NOT_GIVEN = _NotGiven()


def detect_build_backend(
    project_dir: Path,
    *,
    pyproject_data: dict[str, object] | None | _NotGiven = _NOT_GIVEN,
) -> str | None:
    """Detect the build backend declared in ``pyproject.toml``.

    Reads the ``[build-system] build-backend`` field and returns a
    lower-case identifier, matched on its top-level module name (the
    part before the first ``.``/``:``) -- not a substring match, so a
    backend like ``"my_setuptools_shim.api"`` is never misdetected as
    ``"setuptools"``.

    A parsed ``pyproject.toml`` with no ``[build-system]`` table, or one
    without a ``build-backend`` key, is ``"setuptools"``: PEP 517 has
    build frontends fall back to ``setuptools.build_meta:__legacy__``
    then. With ``pyproject.toml`` absent or unparseable, a
    ``build-system`` that is not a table, or a ``build-backend`` that is
    empty or not a string, a ``setup.cfg``/``setup.py`` makes it
    ``"setuptools"``, else it is ``None``.

    *pyproject_data*, when omitted, is read and parsed here. Pass the
    result of a prior :func:`read_pyproject_toml` call instead when the
    caller already has one -- including an explicit ``None`` when that
    prior call already failed (missing/unparseable file); passing the
    already-``None`` result back avoids re-reading and re-parsing the
    same broken file a second time for the same answer.
    """
    pyproject_path = project_dir / "pyproject.toml"
    data: dict[str, object] | None
    if isinstance(pyproject_data, _NotGiven):
        if not pyproject_path.exists():
            return _detect_setuptools_from_legacy_files(project_dir)
        data = read_pyproject_toml(project_dir)
        if data is None:
            return _detect_setuptools_from_legacy_files(project_dir)
    else:
        data = pyproject_data
        if data is None:
            return _detect_setuptools_from_legacy_files(project_dir)

    build_system = data.get("build-system")
    if build_system is None or (
        isinstance(build_system, dict) and "build-backend" not in build_system
    ):
        return "setuptools"
    build_backend = declared_build_backend(data)
    if build_backend is None:
        return _detect_setuptools_from_legacy_files(project_dir)
    return backend_identifier(build_backend)


def declared_build_backend(data: dict[str, object]) -> str | None:
    """*data*'s ``[build-system] build-backend``, or ``None`` when it is
    absent, empty or not a string."""
    build_system = data.get("build-system")
    backend = (
        build_system.get("build-backend") if isinstance(build_system, dict) else None
    )
    return backend if isinstance(backend, str) and backend else None


def backend_identifier(build_backend: str) -> str:
    """The lower-case identifier of *build_backend*, matched on its
    top-level module name (``poetry.core.masonry.api`` is ``poetry``)."""
    top_level = build_backend.split(":")[0].split(".")[0].lower()
    return _KNOWN_BACKEND_ALIASES.get(top_level, top_level)


def _read_cfg_options(
    project_dir: Path, read_config: bool
) -> tuple[SetupOptions, PitloomConfig]:
    try:
        return read_setup_cfg_options(project_dir, read_config=read_config)
    except FileNotFoundError:
        return {}, PitloomConfig()


def _read_py_options(project_dir: Path, *, name: str, quiet: bool) -> SetupOptions:
    """``setup.py``'s options, or none when it is absent or cannot be read
    or parsed: a ``WARNING:`` relays why
    (:func:`~pitloom.messages.metadata.relay_coded_warning`) and the read
    goes on. Unless ``setup.cfg`` gives the *name* (``""`` for none), one the
    system refuses or one over its cap is why nothing does, so its error
    stands."""
    try:
        return read_setup_py_options(project_dir, quiet=quiet, sdist_of=name)
    except FileNotFoundError:
        return {}
    except ValueError as exc:
        reraise_internal(exc)
        if not name and code_of(exc) in (FILE_UNREADABLE.code, OVER_CAP.code):
            raise
        if not say_over_cap(exc, project_dir / "setup.py"):
            relay_coded_warning(log, exc, quiet=quiet)
        return unread_extras()


def read_setuptools(
    project_dir: Path, *, quiet: bool = False, read_config: bool = True
) -> tuple[ProjectMetadata, PitloomConfig]:
    """Read project metadata from ``setup.cfg`` and/or ``setup.py``, a
    ``setup()`` keyword overriding the ``setup.cfg`` option as setuptools
    does (:mod:`pitloom.extract.project._setuptools_options`); a real value
    overridden is recorded as a conflict. The version of an unpacked sdist
    that ``setup.py`` computes, or that setuptools-scm finds where neither
    file has a version, is that of its ``PKG-INFO``.

    ``quiet`` suppresses this read's own ``WARNING:`` lines (default
    ``False``) -- for a caller re-reading the same project a second time;
    see :func:`pitloom.extract.project.read_project`'s own ``quiet``.
    Without *read_config*, ``[tool:pitloom]`` is not parsed (see
    :func:`read_setup_cfg`); it is parsed only when ``setup.cfg`` names the
    project.

    Raises:
        FileNotFoundError: neither file names the project
            (``project-name-missing``, a
            :class:`~pitloom.messages.CodedFileNotFoundError`; ``over-cap``
            when that of ``setup.cfg`` is over a cap); a
            ``setup.py`` that could not be parsed was warned of first.
        ValueError: ``setup.cfg`` cannot be read or parsed, or cannot name
            the project where ``setup.py`` cannot be read or is over its
            cap, or its
            ``[tool:pitloom]`` settings are invalid: a
            :class:`~pitloom.messages.CodedValueError`.
    """
    cfg_options, config = _read_cfg_options(project_dir, read_config)
    name = option_value(cfg_options, "name") or ""
    py_options = _read_py_options(project_dir, name=name, quiet=quiet)
    has_version = "version" in cfg_options or "version" in py_options
    metadata, licence_from = build_setuptools_project(
        cfg_options, py_options, quiet=quiet
    )
    cfg_options, py_options = known_options(cfg_options, py_options)
    if not metadata.name:
        if (cap := overlong_options(cfg_options).get("name")) is not None:
            raise CodedFileNotFoundError(
                OVER_CAP,
                line=NAME_LINE,
                file=project_dir / "setup.cfg",
                **cap.reason_values(),
            )
        raise CodedFileNotFoundError(
            PROJECT_NAME_MISSING, line=SETUPTOOLS_NAME_LINE, dir=project_dir
        )
    record_setuptools_conflicts(
        metadata,
        cfg_options,
        py_options,
        ConflictReport(str(project_dir), quiet),
        licence_from=licence_from,
    )
    metadata.version_placeholder_files = tuple(
        str(project_dir / file) for file in metadata.version_placeholder_files
    )
    if not metadata.version:
        stated = cfg_options.get("version")
        metadata.unresolved_version = setuptools_version_setting(
            project_dir,
            read_pyproject_toml(project_dir),
            cfg_directive=stated is not None and not stated.placeholder,
        )
    if metadata.unresolved_version is not None and not has_version:
        # setuptools-scm, which reads an sdist's before it asks an SCM
        version, entry = pkg_info_version(project_dir, metadata.name)
        if version is not None and entry is not None:
            metadata.version, metadata.unresolved_version = version, None
            metadata.provenance["version"] = entry
    return metadata, config
