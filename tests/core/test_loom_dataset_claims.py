# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a run writes of a dataset's values read from its Croissant file and
its card: each value beside the claim of where it came from, at the default
detail.

See also: tests/extract/dataset/test_dataset_claims.py (the claims),
test_loom_dataset_sources.py (the values),
tests/assemble/test_provenance_minimal_claims.py (the rule of the detail).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest

from pitloom import loom
from pitloom._loom_dataset_meta import read_sources
from pitloom.assemble.spdx3._provenance_comment import claim_comment_parts
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core import invocation
from pitloom.core.claim import ClaimText
from pitloom.core.claim.entry import entry_claims
from pitloom.core.config import FragmentConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests.core._loom_dataset_sources_shared import (
    Graph,
    croissant_file,
    dir_dataset,
    enter_project,
    package_of,
    run_graph,
)

pytestmark = pytest.mark.platform  # it reads files

#: The claim record of a value read as the file states it.
_READ = {"asserter": "originator", "basis": "declared", "kind": "card"}


@pytest.fixture(name="project")
def _project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    return enter_project(tmp_path, monkeypatch)


def _maps(graph: Graph, name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The ``field`` map of the dataset *name*'s statements, and any ``legacy``
    one (none is written)."""
    subject = package_of(graph, name)["spdxId"]
    field: dict[str, Any] = {}
    legacy: dict[str, Any] = {}
    for element in graph:
        if element["type"] == "Annotation" and element["subject"] == subject:
            statement = json.loads(element["statement"])
            field.update(statement.get("field", {}))
            legacy.update(statement.get("legacy", {}))
    return field, legacy


def test_each_value_keeps_the_claim_of_its_source(project: Path) -> None:
    """The Croissant file's before the card's; none is left in
    the older form, and the keywords, which are not written, have none."""
    dir_dataset(project / "corpus", "license: mit\nversion: '3'\ntags: [x]\n")
    croissant_file(
        project / "c.json",
        **{
            "description": "described",
            "url": "https://example.org/d",
            "keywords": "a, b",
            "creator": [{"name": "ACME"}],
            "rai:dataCollection": "collected",
            "rai:dataPreprocessingProtocol": ["cleaned"],
            "rai:dataBiases": "one, two",
            "rai:personalSensitiveInformation": "true",
        },
    )
    graph = run_graph(
        project / "out.json", lambda: loom.add_dataset("corpus", croissant="c.json")
    )
    package = package_of(graph, "corpus")
    field, legacy = _maps(graph, "corpus")

    def read(source: str, location: str, **more: object) -> dict[str, object]:
        return {**_READ, "source": source, "location": location, **more}

    looked_up = {
        "asserter": "sbom-tool",
        "method": "derived",
        "technique": "code-lookup",
    }
    want = {
        "version": read("corpus/README.md", "#/version"),
        "license": read("corpus/README.md", "#/license", value="MIT", change=["form"]),
        "description": read("c.json", "#/description"),
        "download_url": read("c.json", "#/url"),
        "originated_by": read("c.json", "#/creator/0/name"),
        "data_collection_process": read("c.json", "#/rai:dataCollection"),
        "data_preprocessing": read("c.json", "#/rai:dataPreprocessingProtocol"),
        "known_bias": read(
            "c.json",
            "#/rai:dataBiases",
            method="parsed",
            technique="list-split",
            change=["split"],
        ),
        "has_sensitive_personal_information": read(
            "c.json", "#/rai:personalSensitiveInformation", **looked_up
        ),
    }
    assert {key: field[key] for key in want if key in field} == want
    assert package["dataset_knownBias"] == ["one", "two"]
    assert not legacy and "keywords" not in field
    for key in want:  # the comment line says them too
        assert f"{key}: Source: " in package["comment"]


def test_the_type_is_the_caller_s_and_never_the_file_s(project: Path) -> None:
    croissant_file(project / "c.json", **{"recordSet": {"dataType": "sc:Audio"}})
    graph = run_graph(
        project / "out.json",
        lambda: loom.add_dataset("t.txt", croissant="c.json"),
    )
    assert package_of(graph, "t.txt")["dataset_datasetType"] == ["text"]
    assert "dataset_type" not in _maps(graph, "t.txt")[0]


def test_a_merge_of_two_runs_of_one_function_keeps_each_claim_readable(
    project: Path,
) -> None:
    """The two comments share the caller's entry, the first of the line: the
    second run's others stay on a provenance line."""

    def declare(name: str) -> None:
        croissant_file(project / f"{name}.json", description=name)
        run_graph(
            project / f"{name}.spdx3.json",
            lambda: loom.add_dataset("t.txt", croissant=f"{name}.json"),
        )

    declare("a")
    declare("b")
    exporter = Spdx3JsonExporter()
    files = [FragmentConfig(path=f"{name}.spdx3.json") for name in "ab"]
    merge_fragments(project, files, exporter)
    graph = json.loads(exporter.to_json())["@graph"]
    lines = [
        claim_comment_parts(line)
        for line in package_of(graph, "t.txt")["comment"].split("\n")
    ]
    assert None not in lines
    parts = [part for line in lines if line is not None for part in line]
    assert len(parts) == len(set(parts))
    for name in "ab":
        assert any(p.startswith(f"description: Source: {name}.json") for p in parts)


@pytest.mark.parametrize("script", [True, False], ids=["script", "no-script"])
def test_a_licence_with_no_caller_found_is_of_the_calling_script(
    monkeypatch: pytest.MonkeyPatch, script: bool
) -> None:
    """No function is named; no claim is made up where no script called."""
    if not script:
        monkeypatch.setattr(invocation, "find_caller_file", lambda: "<frozen x>")
    (declared,) = read_sources(
        "d", croissant=None, license_declared="MIT", caller=None
    ).declared
    assert declared.license == "MIT"
    if not script:
        assert not declared.provenance
        return
    (claim,) = entry_claims(cast(ClaimText, declared.provenance["license"])) or ()
    assert claim.source is not None
    assert (claim.source.label, claim.source.location, claim.note) == (
        "tests/core/test_loom_dataset_claims.py",
        "license_declared",
        None,
    )
