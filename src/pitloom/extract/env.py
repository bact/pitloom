# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for deployed environments using ``pipdeptree --json``.

The two entries that name pipdeptree are typed claims written as today's
strings through :func:`~pitloom.core.legacy_entry.claim_entry`: the
root's ``dependencies`` (:func:`tree_claim`, Pitloom's own look at the
environment) and each package's ``package`` (:func:`package_claim`, the
distribution's own metadata, relayed).
"""

from __future__ import annotations

import json
import subprocess  # nosec B404
import sys
from typing import Any

from pitloom.core import claim as cm
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import PLAIN_FORM, legacy_claim_entry, stand_in_mark
from pitloom.core.project import ProjectMetadata
from pitloom.log_masking import masked_lines
from pitloom.messages.dependencies import (
    NO_DEPENDENCY_KEY,
    NO_OUTPUT,
    NO_PACKAGE_KEY,
    NOT_A_LIST,
    pipdeptree_exited,
    pipdeptree_not_json,
    pipdeptree_not_run,
    pipdeptree_shape,
)

#: The root package standing for the environment: no source gives it.
_ROOT_NAME = "deployed-environment"
_ROOT_VERSION = "0.0.0"
_ROOT_DESCRIPTION = "Deployed Python environment"
#: The labels of the tree and of each package in today's entries.
_PIPDEPTREE = "pipdeptree"
_PIPDEPTREE_PACKAGE = "pipdeptree (deployed environment)"


def tree_claim() -> cm.Claim:
    """The claim behind the root's ``dependencies``: the packages of the
    environment and the requirements between them, as pipdeptree reports
    them; ``sbom-tool``, ``measured``, ``derived``."""
    return cm.Claim(
        field="dependencies",
        source=cm.SourceRef(label=_PIPDEPTREE, kind=cm.KIND_ENVIRONMENT),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        basis=cm.MEASURED,
    )


def package_claim() -> cm.Claim:
    """The claim behind each package's ``package`` entry: the
    distribution's own metadata as pipdeptree relays it; ``originator``,
    ``declared``, read."""
    return cm.Claim(
        field="package",
        source=cm.SourceRef(label=_PIPDEPTREE_PACKAGE, kind=cm.KIND_ENVIRONMENT),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


def package_entry() -> str:
    """:func:`package_claim` as today's entry,
    ``Source: pipdeptree (deployed environment)``."""
    return legacy_claim_entry(package_claim(), PLAIN_FORM)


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


def read_environment() -> tuple[ProjectMetadata, list[dict[str, Any]]]:
    """Extract metadata for the deployed environment using pipdeptree.

    Runs ``pipdeptree --json``, which lists every installed package once
    with its direct dependencies; ``--json-tree``'s nested shape is not
    accepted.

    Returns:
        A tuple of (ProjectMetadata, list of package nodes from pipdeptree,
        sorted by ``key``).

    Raises:
        pitloom.messages.CodedRuntimeError: pipdeptree failed to run, or its
            output is not the expected ``--json`` list
            (``environment-unreadable``, a :class:`RuntimeError`).
    """
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pipdeptree", "--json"],
            capture_output=True,
            check=True,
        )  # nosec B603
    except subprocess.CalledProcessError as e:
        # The last stderr line names the cause (e.g. "No module named pipdeptree").
        raise pipdeptree_exited(e.returncode, _last_line(e.stderr)) from e
    except OSError as e:
        raise pipdeptree_not_run(e) from e
    try:
        # Bytes in: json.loads detects the encoding and skips a UTF-8 BOM.
        raw = json.loads(result.stdout)
    except ValueError as e:  # JSONDecodeError, UnicodeDecodeError
        reraise_internal(e)
        raise pipdeptree_not_json(e) from e
    tree = _canonical_order(_validated_node_list(raw))

    # Create a synthetic root package representing the environment
    metadata = ProjectMetadata(name=_ROOT_NAME, version=_ROOT_VERSION)
    metadata.description = _ROOT_DESCRIPTION

    # name, version and description are Pitloom's own stand-ins for this
    # synthetic root, no claim: not values pipdeptree reported -- only the
    # package list is. Each is marked (the `stand_in` map).
    provenance: dict[str, str] = {
        stand_in.field: stand_in_mark(stand_in) for stand_in in root_stand_ins()
    }
    provenance["dependencies"] = legacy_claim_entry(tree_claim(), PLAIN_FORM)
    metadata.provenance = provenance

    # The assembler consumes pipdeptree's flat package list directly.
    return metadata, tree
