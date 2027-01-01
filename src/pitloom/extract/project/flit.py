# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Flit-core-backed dynamic-metadata resolution.

Flit-core is PEP 621-native -- ``read_pyproject()``'s generic
``StandardMetadata.from_pyproject`` path already handles a Flit project's
``[project]`` table on its own. The one gap this module closes is PEP 621
``dynamic = ["version", "description"]``: Flit resolves those from the
target module itself (a ``__version__ = "..."`` assignment and the
module's docstring), which only flit-core's own resolution logic knows
how to find -- the same reason :mod:`pitloom.extract.project.poetry` exists
alongside the generic path, just for a narrower field set.

See also: :mod:`pitloom.core._models_wheel_flit` (the sibling wheel
file-discovery module, sharing the same ``flit_core.config.read_flit_config``
+ ``flit_core.common.Module`` lookup); :mod:`pitloom.extract.project.pyproject_dynamic`
(the caller, ``prepare_dynamic_version``).
"""

from __future__ import annotations

import logging
from functools import partial
from pathlib import Path
from typing import Any, cast

from pitloom.core import claim as cm
from pitloom.core.claim_entry import claims_entry
from pitloom.core.field_origin import backend_tool
from pitloom.core.internal_error import reraise_internal
from pitloom.extract.project._license_files_check import REFUSED_KEY, refusing
from pitloom.extract.project._setup_cfg_directives import (
    listed_file_readable,
    project_file_source,
)
from pitloom.extract.python_parse import parse_source, with_room_to_parse_files
from pitloom.messages import emit
from pitloom.messages.dynamic_fields import DYNAMIC_FIELD_UNUSABLE, FLIT_FAILED_LINE

log = logging.getLogger(__name__)


def _version_files_inside(files: list[Path], project_dir: Path) -> bool:
    """Whether flit-core may read each of *files* (under *project_dir*,
    named relative to it): none that exists is outside it, not a regular
    file or over the cap
    (:func:`~pitloom.extract.project._setup_cfg_directives.listed_file_readable`,
    which warns about it); flit-core decodes them itself (PEP 263)."""
    return all(
        listed_file_readable(
            project_dir, path.relative_to(project_dir).as_posix(), "tool.flit.module"
        )
        for path in files
    )


def _version_file(module: Any) -> Path:
    """The file of flit-core's *module* (a ``flit_core.common.Module``)
    whose ``__version__`` flit-core takes: the last of its version files
    with a literal assignment (later ones take precedence, as
    ``get_docstring_and_version_via_ast`` reads them), by flit-core's own
    test of the assignment; the last file when none has one."""
    # pylint: disable-next=import-outside-toplevel
    from flit_core.common import is_version_str_assignment

    files: list[Path] = list(module.version_files)
    found = files[-1]
    for path in files:
        tree = parse_source(path.read_bytes(), path.name)
        if any(is_version_str_assignment(child) for child in tree.body):
            found = path
    return found


def _flit_claim(
    field: str, path: Path, project_dir: Path, technique: str, tool: str
) -> str:
    """The entry of *field* that flit-core read from the module file *path*
    by *technique* (``module-attribute`` at ``__version__``,
    ``module-docstring``), *tool* the program."""
    label = path.relative_to(project_dir).as_posix()
    location = None
    if technique == cm.TECHNIQUE_MODULE_ATTRIBUTE:
        location = "__version__"
    return claims_entry(
        cm.Claim(
            field=field,
            source=project_file_source(label, project_dir, location),
            asserter=cm.ORIGINATOR,
            method=cm.PARSED,
            technique=technique,
            tool=tool,
            basis=cm.DECLARED,
        )
    )


def _flit_module(
    pyproject_path: Path, data: dict[str, Any] | None, refused: str | None
) -> str | None:
    """The module flit-core reads from the file, or from *data* in its place,
    whose ``license-files`` patterns it refuses with the text *refused*, if any.

    Raises:
        flit_core.config.ConfigError: It refuses them, or another setting.
    """
    # pylint: disable-next=import-outside-toplevel
    from flit_core.config import ConfigError, prep_toml_config, read_flit_config

    if data is None:
        config = read_flit_config(pyproject_path)
    elif refused is None:
        config = prep_toml_config(data, pyproject_path)
    else:
        try:
            config = prep_toml_config(refusing(data), pyproject_path)
        except ConfigError as exc:
            if f"[{REFUSED_KEY}]" in str(exc):
                exc.args = (refused,)
            raise
    return cast("str | None", config.module)


def resolve_flit_dynamic_metadata(
    pyproject_path: Path,
    dynamic_fields: list[str],
    *,
    quiet: bool = False,
    said: set[str] | None = None,
    data: dict[str, Any] | None = None,
    refused: str | None = None,
) -> dict[str, tuple[str, str]]:
    """Resolve Flit's dynamic ``version``/``description`` fields.

    Uses flit-core's own ``read_flit_config()`` + ``Module`` +
    ``get_docstring_and_version_via_ast()`` -- an AST-only scan for a
    ``__version__`` assignment and the module's docstring, matching
    flit-core's exact resolution rules for the literal-value case.

    Deliberately does **not** call flit-core's own ``make_metadata()``/
    ``get_info_from_module()``: those fall back to *importing* --
    executing -- the target module whenever the AST scan can't find a
    literal ``__version__``/docstring (e.g. a version computed by a
    function call). That fallback is out of scope here for the same
    reason :mod:`pitloom.extract.project.setuptools` never executes
    ``setup.py`` -- matching the same no-execution guarantee
    :mod:`pitloom.core._models_wheel_flit`'s ``discover()`` already
    implements for the identical data. A dynamic field that isn't
    AST-resolvable is left unresolved (falls through to the caller's
    generic heuristic) rather than resolved by running project code.

    Returns a ``{field: (value, entry)}`` mapping for whichever of
    ``"version"``/``"description"`` were both requested (in
    *dynamic_fields*) and successfully resolved via the AST scan, *entry*
    the claim that the module file (``package-file``) states it, read by
    flit-core (``Tool``) -- an empty dict on any
    failure (not a Flit project, malformed config, module not found, or
    an AST-unresolvable dynamic field), logged as a ``WARNING:`` rather
    than raised, since the caller falls back to its own generic
    dynamic-version heuristic either way.

    ``quiet`` suppresses this resolution's own ``WARNING:`` line (default
    ``False``) -- for a caller re-reading the same file a second time; see
    :func:`pitloom.extract.project.read_project`'s own ``quiet``. *said*
    gets the fields that line tells of, *quiet* or not. *data* is the file's
    content to read in its place, if given, without its ``license-files``
    patterns, which flit-core refuses with the text *refused*, if any.
    """
    wanted = [f for f in ("version", "description") if f in dynamic_fields]
    if not wanted:
        return {}

    # pylint: disable-next=import-outside-toplevel
    from flit_core import common, versionno

    project_dir = pyproject_path.parent.absolute()
    try:
        # flit-core's LoadedConfig starts with module = None;
        # reading the file always sets it.
        module = common.Module(
            cast("str", _flit_module(pyproject_path, data, refused)), project_dir
        )
        if not _version_files_inside(module.version_files, project_dir):
            return {}
        docstring, version = with_room_to_parse_files(
            partial(common.get_docstring_and_version_via_ast, module),
            module.version_files,
        )
        version_path = _version_file(module)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        (said if said is not None else set()).update(wanted)
        if not quiet:
            emit(
                log,
                DYNAMIC_FIELD_UNUSABLE,
                logging.WARNING,
                line=FLIT_FAILED_LINE,
                file=pyproject_path,
                failure=exc,
            )
        return {}

    tool = backend_tool("flit-core")
    result: dict[str, tuple[str, str]] = {}
    if "version" in wanted and version:
        result["version"] = (
            versionno.normalise_version(version),
            _flit_claim(
                "version",
                version_path,
                project_dir,
                cm.TECHNIQUE_MODULE_ATTRIBUTE,
                tool,
            ),
        )
    if "description" in wanted and docstring and docstring.strip():
        # The docstring is the last version file's (flit-core's loop).
        result["description"] = (
            docstring.lstrip().splitlines()[0],
            _flit_claim(
                "description",
                module.version_files[-1],
                project_dir,
                cm.TECHNIQUE_MODULE_DOCSTRING,
                tool,
            ),
        )
    return result
