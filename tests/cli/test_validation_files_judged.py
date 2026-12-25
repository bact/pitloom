# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a file ``spdx3-validate`` checks with is told from another one, and
that the steps run are those of its own ``validate``.

See also: :mod:`tests.cli.test_validation_files` (what a command says).
"""

from __future__ import annotations

import json
import logging
import re
import warnings
from collections.abc import Callable
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import rdflib
import spdx3_validate

from pitloom.cli.commands import _spdx3_validation as checking
from pitloom.messages.fragments import ValidationFileReplacedError
from tests._small_sbom import CONTEXT, small_sbom, write_json
from tests._spdx3_validate import SPDX_MODEL_DIR

# pylint: disable=protected-access

pytestmark = pytest.mark.platform

_CORE: Any = spdx3_validate.core
_SHAPES = (SPDX_MODEL_DIR / "v3.0.1" / "spdx-model.ttl").read_text(encoding="utf-8")


_PREDICATES = ("rdfs:subClassOf", "sh:class", "sh:path")


def _naming_none(predicate: str, text: str) -> str:
    """The shapes *text* where one *predicate* names what they do not have."""
    none = f"{predicate} <https://spdx.org/rdf/3.0.1/terms/Core/none>"
    changed, found = re.subn(rf"{predicate} (<[^>]+>|\S+)", none, text, count=1)
    assert found
    return changed


@pytest.mark.parametrize(
    ("change", "usable"),
    [
        (lambda text: text, True),
        (lambda text: text.replace("sh:message", "  sh:message") + "\n\n", True),
        (lambda text: text[: text.index("\n\n") + 2], False),
        (lambda text: text[: text.rindex(" .\n", 0, len(text) * 2 // 3) + 3], False),
        (lambda text: text.replace("/3.0.1/", "/3.0.0/"), False),
        *((partial(_naming_none, predicate), False) for predicate in _PREDICATES),
    ],
    ids=[
        "whole",
        "reformatted",
        "prefixes-only",
        "cut-between-two",
        "other-version",
        *_PREDICATES,
    ],
)
def test_the_shapes_are_judged_by_what_they_describe(
    change: Callable[[str], str], usable: bool
) -> None:
    graph = rdflib.Graph()
    graph.parse(data=change(_SHAPES), format="turtle")
    version = _CORE.find_version(CONTEXT)
    assert checking._shapes_are_usable(graph, version) is usable


@pytest.mark.parametrize(
    ("schema", "usable"),
    [
        (None, True),
        ({}, False),
        ({"required": ["@context"]}, False),
        ({"required": ["none"]}, False),
        ({"properties": {"@graph": {"items": {"required": ["type"]}}}}, False),
    ],
    ids=["real", "empty", "any-element", "refuses-all", "no-context-needed"],
)
def test_the_schema_is_judged_by_what_it_refuses(
    schema: dict[str, Any] | None, usable: bool
) -> None:
    if schema is None:
        file = SPDX_MODEL_DIR / "v3.0.1" / "spdx-json-schema.json"
        schema = json.loads(file.read_bytes())
    validator = _CORE.schema_validator(schema)
    version = _CORE.find_version(CONTEXT)
    assert checking._schema_is_usable(validator, version) is usable


def test_a_schema_that_is_no_object_is_another_file() -> None:
    """A released validator hands over whatever JSON came."""
    version = _CORE.find_version(CONTEXT)
    core = SimpleNamespace(load_validation_data=lambda _version: (5, rdflib.Graph()))
    with pytest.raises(ValidationFileReplacedError):
        checking._rules(core, version)


def test_the_libraries_are_quiet_only_meanwhile(
    capsys: pytest.CaptureFixture[str],
) -> None:
    logger, top = logging.getLogger("rdflib.term"), logging.getLogger("rdflib")
    before = (top.propagate, top.handlers[:])
    with pytest.raises(ValueError, match="x"), checking._libraries_quiet():
        logger.warning("a page is no URI")
        warnings.warn("empty", UserWarning, stacklevel=1)
        raise ValueError("x")
    assert capsys.readouterr().err == ""
    assert (top.propagate, top.handlers) == before


def _importing() -> dict[str, Any]:
    """An SBOM whose document names an element that is in another SBOM."""
    sbom = small_sbom()
    far = "https://example.org/far"
    sbom["@graph"] += [
        {
            "type": "SpdxDocument",
            "spdxId": "https://example.org/d",
            "creationInfo": "_:c",
            "import": [{"type": "ExternalMap", "externalSpdxId": far}],
            "rootElement": ["https://example.org/p"],
        },
        {
            "type": "Relationship",
            "spdxId": "https://example.org/r",
            "creationInfo": "_:c",
            "from": "https://example.org/p",
            "relationshipType": "contains",
            "to": [far],
        },
    ]
    return sbom


def _other(name: str) -> dict[str, Any]:
    """A valid SBOM that shares no id with another."""
    text = json.dumps(small_sbom()).replace("example.org/", f"example.org/{name}/")
    sbom: dict[str, Any] = json.loads(text.replace("_:c", f"_:{name}"))
    return sbom


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize("check_merged", [True, False])
@pytest.mark.parametrize(
    ("names", "found"),
    [
        (["valid"], (0, 0)),
        (["shacl"], (1, 1)),
        (["schema"], (1, 1)),
        (["valid", "later"], (1, 0)),
        (["valid", "shacl", "schema", "later"], (1, 1)),
        (["far"], (0, 0)),
        (["valid", "b", "later"], (1, 0)),
    ],
    ids=lambda value: "+".join(value) if isinstance(value, list) else "",
)
def test_the_findings_are_those_of_the_validators_own_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    check_merged: bool,
    names: list[str],
    found: tuple[int, int],
) -> None:
    """:func:`validate_documents` runs the steps of ``validate`` itself: both
    must agree. *found*: whether there are findings, merged and not."""
    later = small_sbom()
    later["@graph"][0]["created"] = "2026-01-02T00:00:00Z"
    sboms = {
        **{kind: small_sbom(kind) for kind in ("valid", "shacl", "schema")},
        "later": later,
        "far": _importing(),
        "b": _other("b"),
    }
    paths = [write_json(tmp_path, f"{name}.json", sboms[name]) for name in names]
    flags: list[bool] = []
    whole = _CORE.check_graph

    def check_graph(graph: Any, shapes: Any, version: Any, external: bool) -> Any:
        flags.append(external)
        return whole(graph, shapes, version, external)

    monkeypatch.setattr(_CORE, "check_graph", check_graph)
    ours = checking.validate_documents(_CORE, paths, check_merged=check_merged)
    theirs = spdx3_validate.validate(paths, check_merged=check_merged).errors
    assert flags[: len(flags) // 2] == flags[len(flags) // 2 :]
    assert sorted(ours) == sorted((e.source, e.kind, e.message) for e in theirs)
    assert bool(ours) == found[not check_merged]
