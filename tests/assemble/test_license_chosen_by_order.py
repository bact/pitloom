# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence text of the metadata that stands before a classifier of another
licence: the claim that stands says the rule.

See also: test_license_claims_made.py (which claim stands) and
test_metadata_conflict_written.py (the records and their rule).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.provenance import ProvenanceConfig
from tests._installed_dependency import (
    header_text,
    install,
    library_graph,
    package_id,
)
from tests._raw_archive import write_raw_tar
from tests._root_licence import MIT_TEXT, graph_of_sbom, main_package
from tests.provenance_helpers import licence_claims

from ._licence_claims_shared import MATCHED

# Project files and an archive.
pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_BSD = "License :: OSI Approved :: BSD License"
_TEXT = MIT_TEXT.decode()
_CITATION = b"cff-version: 1.2.0\ntitle: x\nlicense: MIT\n"
_SETUP = (
    "from setuptools import setup\n"
    f"setup(name='demo', version='1', license={_TEXT!r}, classifiers=[{_BSD!r}])\n"
)
_TABLE = (
    '[project]\nname = "demo"\nversion = "1"\n'
    f"license = {{text = {json.dumps(_TEXT)}}}\nclassifiers = [{json.dumps(_BSD)}]\n"
)
_PKG_INFO = (
    "Metadata-Version: 2.1\nName: demo\nVersion: 1\nLicense: "
    + "\n        ".join(_TEXT.splitlines())
    + f"\nClassifier: {_BSD}\n"
)


def _project(tmp: Path, name: str, text: str, files: dict[str, bytes]) -> Path:
    """The folder ``demo`` with *text* as the file *name*, or an sdist."""
    held = {name: text.encode(), **files}
    if name == "PKG-INFO":
        return write_raw_tar(
            tmp / "demo-1.tar.gz", {f"demo-1/{key}": data for key, data in held.items()}
        )
    (tmp / "demo").mkdir()
    for key, data in held.items():
        (tmp / "demo" / key).write_bytes(data)
    return tmp / "demo"


def _conflicts(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    held = [json.loads(e["statement"]) for e in graph if e["type"] == "Annotation"]
    return [one for one in held if one["kind"] == "conflict"]


@pytest.mark.parametrize("cited", [False, True], ids=["alone", "agrees"])
@pytest.mark.parametrize(
    ("name", "text"),
    [("setup.py", _SETUP), ("PKG-INFO", _PKG_INFO), ("pyproject.toml", _TABLE)],
)
def test_the_licence_kept_says_its_rule_on_the_claim_that_stands(
    name: str, text: str, cited: bool, tmp_path: Path
) -> None:
    """The reader of ``pyproject.toml`` matched its text; that of the others
    is matched when the licences are read."""
    files = {"CITATION.cff": _CITATION} if cited else {}
    sbom = generate_project_sbom(
        _project(tmp_path, name, text, files),
        offline=True,
        provenance=ProvenanceConfig(detail="full"),
    )
    graph = graph_of_sbom(sbom)
    (conflict,) = _conflicts(graph)
    found = [(one["value"], one["status"]) for one in conflict["candidate"]]
    assert found == [("MIT", "selected"), ("BSD License", "passed-over")]
    (claim,) = licence_claims(graph, main_package(graph))
    assert (claim["value"], claim["rule"]) == ("MIT", "source-order")
    match = claim["agrees"][0] if cited else claim
    assert claim["source"] == ("CITATION.cff" if cited else name)
    assert match["source"] == name and MATCHED.items() <= match.items()


def test_a_dependencys_licence_kept_says_its_rule(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers = header_text(MIT_TEXT) + f"Classifier: {_BSD}\n"
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", headers, {})))
    graph = library_graph(tmp_path)
    (conflict,) = _conflicts(graph)
    assert [(one["value"], one["status"]) for one in conflict["candidate"]] == [
        ("MIT", "selected"),
        ("BSD License", "passed-over"),
    ]
    claims = licence_claims(graph, package_id(graph))
    assert [(one["value"], one.get("rule")) for one in claims] == [
        ("MIT", "source-order")
    ]
