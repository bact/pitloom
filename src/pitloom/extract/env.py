# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for deployed environments using ``pipdeptree --json``.

Every entry is a claim naming pipdeptree in ``Tool``: the root's
``dependencies`` (:func:`tree_claim`, Pitloom's own finding of the
packages no other requires) and each package's name, version and
``dependency`` (:func:`package_entries`).
"""

from __future__ import annotations

import dataclasses
import json
import logging
import os
import re
import stat
import subprocess  # nosec B404
import sys
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from importlib.metadata import PackageNotFoundError
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.child_cwd import child_environ, empty_dir, full_path
from pitloom.core.claim.technique_names import TECHNIQUE_INSTALLED_REQUIREMENT_MATCH
from pitloom.core.claim_entry import (
    claims_entry,
    stand_in_mark,
)
from pitloom.core.core_metadata_text import REPLACEMENT
from pitloom.core.current_dir import current_dir
from pitloom.core.dependency_claims import DEPENDENCY, environment_version_claim
from pitloom.core.field_origin import backend_tool
from pitloom.core.internal_error import reraise_internal
from pitloom.core.project import ProjectMetadata
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.core.timed_run import LIMIT_SECONDS, run_timed
from pitloom.log_masking import masked_lines
from pitloom.messages.dependencies import (
    NO_DEPENDENCY_KEY,
    NO_OUTPUT,
    NO_PACKAGE_KEY,
    NOT_A_LIST,
    environment_gone,
    environment_timed_out,
    pipdeptree_exited,
    pipdeptree_not_installed,
    pipdeptree_not_json,
    pipdeptree_not_run,
    pipdeptree_shape,
    say_environment,
    warn_environment_passed_over,
    warn_search_path_unknown,
)

log = logging.getLogger(__name__)

#: Where an environment holds its interpreter: a virtual one, a conda one.
INTERPRETERS = (
    ("Scripts/python.exe", "python.exe") if os.name == "nt" else ("bin/python",)
)

#: The root package standing for the environment: no source gives it.
_ROOT_NAME = "deployed-environment"
_ROOT_VERSION = "0.0.0"
_ROOT_DESCRIPTION = "Deployed Python environment"
#: The label of the tree and of each package's claims.
_PIPDEPTREE = "pipdeptree"
#: What pipdeptree writes to stderr when it describes the environment of
#: another interpreter than its own (``VIRTUAL_ENV``, ``CONDA_PREFIX``).
_RESOLVED = re.compile(rb"^\(resolved python: (.+?)\)\r?$", re.MULTILINE | re.DOTALL)


class Environment(NamedTuple):
    """The environment ``pipdeptree`` described: the synthetic root's
    metadata, its package nodes by ``key``, its interpreter, and what of
    ``pipdeptree``'s answer is not in them: the ``key`` of each package left
    out (*unnamed*), and of each whose version is not stated (*unversioned*)."""

    metadata: ProjectMetadata
    tree: list[dict[str, Any]]
    python: str
    unnamed: tuple[str, ...] = ()
    unversioned: tuple[str, ...] = ()


def tree_claim() -> cm.Claim:
    """The claim behind the root's ``dependencies``: the packages no other
    package of the environment requires, found by Pitloom in pipdeptree's
    report; ``sbom-tool``, ``measured``, ``derived``, no technique (a word
    for Pitloom's own walk of the tree is open for step 9).

    The basis is spelt here and in :func:`_edge_claim`: the report's edges
    are ``detected``, an input
    :func:`~pitloom.core.claim.derived_basis.derived_basis` has no order
    for."""
    return cm.Claim(
        field="dependencies",
        source=cm.SourceRef(label=_PIPDEPTREE, kind=cm.KIND_ENVIRONMENT),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        tool=pipdeptree_tool(),
        basis=cm.MEASURED,
    )


def pipdeptree_tool() -> str:
    """The ``Tool`` of pipdeptree: ``pipdeptree <version>`` as installed,
    the name alone when its version cannot be read."""
    try:
        return backend_tool(_PIPDEPTREE)
    except PackageNotFoundError:
        return _PIPDEPTREE


def _edge_claim(name: str, tool: str, *, required: bool) -> cm.Claim:
    """The claim of how the package *name* came to be listed: required by
    another package (a requirement in its installed metadata matched to
    *name* by pipdeptree: ``matched``, ``installed-requirement-match``,
    ``detected``), else listed under the root because no package requires
    it (Pitloom's own finding: ``derived``, ``measured``, no technique)."""
    claim = cm.Claim(
        field=DEPENDENCY,
        source=cm.SourceRef(label=_PIPDEPTREE, kind=cm.KIND_ENVIRONMENT),
        package=name,
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        tool=tool,
        basis=cm.MEASURED,
    )
    if required:
        claim = dataclasses.replace(
            claim,
            method=cm.MATCHED,
            technique=TECHNIQUE_INSTALLED_REQUIREMENT_MATCH,
            basis=cm.DETECTED,
        )
    return claim


def package_entries(
    written: str, name: str, version: str, *, tool: str, required: bool
) -> dict[str, str]:
    """The ``name``, ``version`` (when pipdeptree gave one: *version* not
    the stand-in ``unknown``) and ``dependency`` entries of the package
    *name* of the environment, each naming pipdeptree in ``Tool``. The name
    is the distribution's own (*written*, pipdeptree's ``package_name``),
    relayed (``originator``, ``declared``, read) and written as its PEP 503
    name: ``Change: form`` when that differs from *written*. The version is
    read from the environment (``environment-inspection``). *required*:
    another package of the environment requires it (:func:`_edge_claim`).
    *tool*: :func:`pipdeptree_tool`, asked once for all the packages."""
    named = cm.Claim(
        field="name",
        source=cm.SourceRef(label=_PIPDEPTREE, kind=cm.KIND_ENVIRONMENT),
        package=name,
        asserter=cm.ORIGINATOR,
        tool=tool,
        basis=cm.DECLARED,
    )
    if written != name:
        named = dataclasses.replace(
            named, change=cm.ChangeSteps(kinds=(cm.CHANGE_FORM,))
        )
    entries: dict[str, str] = {"name": claims_entry(named)}
    if version != UNKNOWN_VERSION:
        found = environment_version_claim(name, _PIPDEPTREE, tool)
        entries["version"] = claims_entry(found)
    entries[DEPENDENCY] = claims_entry(_edge_claim(name, tool, required=required))
    return entries


def root_stand_ins() -> tuple[cm.StandIn, ...]:
    """The stand-ins of the environment root, name, version and
    description, each marked ``stand-in-root``."""
    return tuple(
        cm.StandIn(field=field, technique=cm.STAND_IN_ROOT, value=value)
        for field, value in (
            ("name", _ROOT_NAME),
            ("version", _ROOT_VERSION),
            ("description", _ROOT_DESCRIPTION),
        )
    )


def _last_line(stderr: bytes | None) -> str:
    """The last line of *stderr* that is not blank, stripped, or
    :data:`~pitloom.messages.dependencies.NO_OUTPUT`. *stderr* is masked
    whole before its last line is picked
    (:func:`~pitloom.log_masking.masked_lines`): a password holding a line
    break is not cut to its last piece."""
    lines = masked_lines((stderr or b"").decode("utf-8", "replace").strip())
    return lines[-1].strip() if lines else NO_OUTPUT


def _validated_node_list(data: Any) -> list[dict[str, Any]]:
    """Check *data* is ``pipdeptree --json``'s flat package list.

    Each node is ``{"package": {"key": ..., ...}, "dependencies": [{"key":
    ...}, ...]}``. ``--json-tree`` output (nested, no ``package`` wrapper)
    fails here rather than degrading into packages named ``unknown``.

    Raises:
        pitloom.messages.CodedRuntimeError: It is not
            (``environment-unreadable``).
    """
    if not isinstance(data, list):
        raise pipdeptree_shape(NOT_A_LIST)
    for node in data:
        package = node.get("package") if isinstance(node, dict) else None
        if not isinstance(package, dict) or not isinstance(package.get("key"), str):
            raise pipdeptree_shape(NO_PACKAGE_KEY)
        dependencies = node.get("dependencies", [])
        if not isinstance(dependencies, list) or not all(
            isinstance(dep, dict) and isinstance(dep.get("key"), str)
            for dep in dependencies
        ):
            raise pipdeptree_shape(NO_DEPENDENCY_KEY)
    return data


def _names_one(node: dict[str, Any]) -> bool:
    """Whether the ``key`` of *node* names a package: no name holds U+FFFD."""
    key = node["package"]["key"]
    return bool(key.strip()) and REPLACEMENT not in key


def _states_version(node: dict[str, Any]) -> bool:
    """Whether the version of *node*, if any, is one: none holds U+FFFD."""
    return REPLACEMENT not in str(node["package"].get("installed_version"))


def _stated(node: dict[str, Any]) -> dict[str, Any]:
    """*node*, with no version for one that is none."""
    if _states_version(node):
        return node
    return {**node, "package": {**node["package"], "installed_version": ""}}


def _keys(nodes: Iterable[dict[str, Any]]) -> tuple[str, ...]:
    return tuple(sorted(node["package"]["key"] for node in nodes))


def _canonical_order(data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return packages and their dependencies sorted by pipdeptree ``key``.

    pipdeptree does not document its output order, and the assembler's id
    numbering and registry claims follow input order. Ties (not seen from
    pipdeptree) break on version, then name.
    """
    ordered = sorted(
        data,
        key=lambda node: (
            node["package"]["key"],
            str(node["package"].get("installed_version", "")),
            str(node["package"].get("package_name", "")),
        ),
    )
    return [
        {**node, "dependencies": sorted(deps, key=lambda dep: dep["key"])}
        if isinstance(deps := node.get("dependencies"), list)
        else node
        for node in ordered
    ]


def _listing(*options: str) -> subprocess.CompletedProcess[bytes]:
    """What ``pipdeptree --json`` prints, given *options*."""
    with empty_dir() as cwd:
        return run_timed(
            [sys.executable, "-m", "pipdeptree", "--json", *options],
            cwd=cwd,
            # It writes the interpreter's path in the locale's encoding.
            env={**child_environ(), "PYTHONIOENCODING": "utf-8"},
        )


@contextmanager
def _failures_coded() -> Iterator[None]:
    """A ``pipdeptree`` that fails in it is ``environment-unreadable``."""
    try:
        yield
    except subprocess.CalledProcessError as e:
        last = _last_line(e.stderr)
        if last.endswith(": No module named pipdeptree"):
            raise pipdeptree_not_installed() from e
        # The last stderr line names the cause.
        raise pipdeptree_exited(e.returncode, last) from e
    except subprocess.TimeoutExpired as e:
        raise environment_timed_out(sys.executable, LIMIT_SECONDS) from e
    except OSError as e:
        raise pipdeptree_not_run(e) from e


def _is_own(python: str) -> bool:
    """Whether the interpreter *python* is of the environment Pitloom runs in,
    told by its directory: the interpreters of two are links to one file when
    one Python made both."""
    own, other = (
        os.path.normcase(os.path.realpath(os.path.dirname(one)))
        for one in (sys.executable, python)
    )
    return own == other


def _unusable(folder: str) -> str | None:
    """Why *folder* cannot be an environment's directory, ``None`` when it is
    one."""
    try:
        status = os.stat(folder)
    except FileNotFoundError:
        return "there is no such directory"
    except OSError as exc:
        return f"it cannot be looked at ({exc.strerror})"
    return None if stat.S_ISDIR(status.st_mode) else "it is not a directory"


def _active_python() -> str | None:
    """The interpreter of the active environment, found as ``pipdeptree`` does,
    for one that does not name the interpreter it took (4.2.3 and 4.2.23 do
    whenever an environment is active). A ``WARNING:`` names a folder passed
    over, which holds none.

    Raises:
        pitloom.messages.CodedRuntimeError: The directory a variable names is
            not there, is no directory or cannot be looked at
            (``environment-unreadable``): no other is described in its place.
        pitloom.messages.CodedValueError: The folder is relative, and the
            current directory is gone (``file-unreadable``).
    """
    for variable in ("VIRTUAL_ENV", "CONDA_PREFIX"):
        folder = os.environ.get(variable)
        if not folder:
            continue
        if not os.path.isabs(folder):
            current_dir()  # gone: what the folder holds is not known
        if problem := _unusable(folder):
            raise environment_gone(variable, folder, problem)
        for inner in INTERPRETERS:
            # A directory too: pipdeptree tries it, and fails.
            if os.path.exists(python := os.path.join(folder, inner)):
                return full_path(python)
        warn_environment_passed_over(log, variable=variable, folder=folder)
    return None


def _say_which(active: str | None, stderr: bytes | None) -> tuple[str, bool]:
    """The interpreter of the environment that ``pipdeptree`` describes, said
    in the one ``INFO:`` of the run, and whether its *stderr* names it: else it
    is the *active* one's (:func:`_active_python`), or Pitloom's own (``""``
    where Python does not know its own path: nothing is said)."""
    python = active or sys.executable
    named = _RESOLVED.search(stderr or b"")
    if named:
        python = named[1].decode(errors="surrogateescape")
    if python:
        say_environment(log, python=python, own=_is_own(python))
    return python, named is not None


def read_environment() -> Environment:
    """Extract metadata for the deployed environment using pipdeptree.

    Runs ``pipdeptree --json``, which lists every installed package once
    with its direct dependencies; ``--json-tree``'s nested shape is not
    accepted. It decides which environment that is, and names its interpreter;
    when it names none and another environment is active, it is run again and
    told to take that one, so that the list and the interpreter are of one.
    One ``INFO:`` says which it is, before any error of the listing.

    A package with a blank name (pipdeptree lists one whose ``Name:`` is
    empty), or one that holds U+FFFD, is taken out: nothing can be stated of
    it. A version that holds one is not stated. The answer lists both, for
    :mod:`pitloom.extract.env_left_out` to say.

    Raises:
        pitloom.messages.CodedRuntimeError: pipdeptree failed to run or to
            finish within the time limit, its output is not the expected
            ``--json`` list, or the directory of the active environment cannot
            be used (``environment-unreadable``, a :class:`RuntimeError`).
        pitloom.messages.CodedValueError: The active environment is given by
            a relative path, and the current directory is gone
            (``file-unreadable``).
    """
    active = _active_python()
    with _failures_coded():
        try:
            result = _listing()
        except (subprocess.SubprocessError, OSError) as e:
            _say_which(active, getattr(e, "stderr", None))
            raise
        python, is_named = _say_which(active, result.stderr)
        if not (is_named or _is_own(python)):
            result = _listing("--python", python)
    try:
        # Bytes in: json.loads detects the encoding and skips a UTF-8 BOM.
        raw = json.loads(result.stdout)
    # Any ValueError: a JSONDecodeError, bytes that are not UTF-8, an integer
    # over Python's digit limit; a RecursionError: nesting too deep to parse.
    except (ValueError, RecursionError) as e:
        reraise_internal(e)
        cause = ValueError("not UTF-8 text") if isinstance(e, UnicodeDecodeError) else e
        raise pipdeptree_not_json(cause) from e
    nodes = _validated_node_list(raw)
    named = [one for one in nodes if _names_one(one)]
    tree = _canonical_order([_stated(one) for one in named])

    # Create a synthetic root package representing the environment
    metadata = ProjectMetadata(name=_ROOT_NAME, version=_ROOT_VERSION)
    metadata.description = _ROOT_DESCRIPTION

    # name, version and description are Pitloom's own stand-ins for this
    # synthetic root, no claim: not values pipdeptree reported -- only the
    # package list is. Each is marked (the `stand_in` map).
    provenance: dict[str, str] = {
        stand_in.field: stand_in_mark(stand_in) for stand_in in root_stand_ins()
    }
    provenance["dependencies"] = claims_entry(tree_claim())
    metadata.provenance = provenance

    # The assembler consumes pipdeptree's flat package list directly.
    return Environment(
        metadata,
        tree,
        python,
        unnamed=_keys(one for one in nodes if not _names_one(one)),
        unversioned=_keys(one for one in named if not _states_version(one)),
    )


def packages_path(
    environment: Environment, folders: Sequence[str]
) -> Sequence[str] | None:
    """Where the packages of *environment* are looked up
    (:func:`~pitloom.core.installed_packages.installed_packages_on`), so that
    what is said of each is of the one ``pipdeptree`` listed: ``None`` for the
    environment Pitloom runs in, else *folders*, the search path of its
    interpreter, with a ``WARNING:`` when there is none."""
    if _is_own(environment.python):
        return None
    if not folders:
        warn_search_path_unknown(log, python=environment.python)
    return folders
