# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for offline validation with the vendored SPDX model snapshot.

See also: tests/_spdx3_validate.py.
"""

# The model kept between validations is what some of these tests are for.
# pylint: disable=protected-access

from __future__ import annotations

import functools
import json
import re
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
import spdx3_validate
from rdflib import SH, Literal, URIRef
from spdx3_validate.spdx_versions import SPDX_VERSIONS

from pitloom.assemble import generate_model_sbom
from tests import _spdx3_validate as helper
from tests._spdx3_validate import SPDX_MODEL_DIR, assert_spdx3_valid, spdx3_errors

FIXTURES = Path(__file__).parent / "fixtures"
MODEL = FIXTURES / "aimodels" / "safetensors" / "phi-tiny-random.safetensors"


@pytest.fixture(name="sbom")
def _sbom(tmp_path: Path) -> Path:
    path = tmp_path / "model.spdx3.json"
    path.write_text(generate_model_sbom(str(MODEL), offline=True), encoding="utf-8")
    return path


def test_snapshot_dir_has_the_version_folder() -> None:
    assert (SPDX_MODEL_DIR / "v3.0.1" / "spdx-model.ttl").is_file()


@pytest.fixture(name="bad")
def _bad(sbom: Path, tmp_path: Path) -> Path:
    """*sbom* with a name that is no text and no creator: faults both the
    schema and the shapes find."""
    doc = json.loads(sbom.read_text(encoding="utf-8"))
    package = next(e for e in doc["@graph"] if e["type"] == "ai_AIPackage")
    package["name"] = 42  # wrong type for a string property
    info = next(e for e in doc["@graph"] if e["type"] == "CreationInfo")
    info["createdBy"] = []
    path = tmp_path / "bad.spdx3.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


@pytest.mark.parametrize("read_anew", [True, False], ids=["as-it-is", "read-once"])
def test_generated_sbom_is_valid_offline(sbom: Path, read_anew: bool) -> None:
    """``read_anew`` leaves the kept model alone."""
    helper._model.cache_clear()
    assert spdx3_errors(sbom, read_anew=read_anew) == []
    assert helper._model.cache_info().currsize == (0 if read_anew else 1)


def test_invalid_sbom_reports_errors(bad: Path) -> None:
    assert spdx3_errors(bad)
    with pytest.raises(AssertionError, match="spdx3-validate failed"):
        assert_spdx3_valid(bad)


def _findings(path: Path, *, read_anew: bool = False) -> list[str]:
    """The findings, less the blank node a message quotes: pySHACL keeps that
    text per ``id()`` of a graph, so it can be another document's, with
    ``spdx3_validate`` as it is too."""
    found = spdx3_errors(path, read_anew=read_anew)
    return sorted(re.sub(r"(?<=values on )\[ .* \]", "[...]", line) for line in found)


def test_a_validation_sees_nothing_of_the_ones_before(sbom: Path, bad: Path) -> None:
    """A broken document between two good ones, before and after them: the
    findings are those of ``spdx3_validate`` as it is, in any order."""
    alone = _findings(bad, read_anew=True)
    assert {line.split()[1] for line in alone} == {"[schema]", "[shacl]"}
    for order in ([sbom, bad, sbom], [bad, sbom, bad], [bad, bad, sbom]):
        for path in order:
            assert _findings(path) == (alone if path == bad else [])


@pytest.fixture(name="model")
def _model(sbom: Path) -> Iterator[helper._Model]:
    """The model kept for *sbom*, after one validation, of this test alone."""
    helper._model.cache_clear()
    assert_spdx3_valid(sbom)
    document = spdx3_validate.Document.load(sbom, model_dir=str(SPDX_MODEL_DIR))
    yield helper._model(document.version)
    helper._model.cache_clear()


def test_changed_shapes_are_put_back(model: helper._Model, sbom: Path) -> None:
    """*sbom* breaks the changed rule, and is valid all the same."""
    read = frozenset(model.as_read().shapes)
    created_by = URIRef(f"{SPDX_VERSIONS[-1].rdf_base}Core/createdBy")
    for shape in model.shapes.subjects(SH.path, created_by):
        model.shapes.set((shape, SH.minCount, Literal(99)))
    assert frozenset(model.shapes) != read
    assert spdx3_validate.core.check_graph(
        spdx3_validate.Document.load(sbom, model_dir=str(SPDX_MODEL_DIR)).graph,
        model.shapes,
        SPDX_VERSIONS[-1],
        True,
    )
    assert spdx3_errors(sbom) == []
    assert frozenset(model.as_read().shapes) == read


@pytest.mark.parametrize("held", ["schema", "prefixes"])
def test_a_changed_schema_or_prefix_fails(
    model: helper._Model, sbom: Path, held: str
) -> None:
    """A prefix is part of the wording of a finding."""
    if held == "schema":
        model.schema["title"] = "another"
    else:
        model.shapes.bind("another", "https://example.org/")
    with pytest.raises(AssertionError, match=f"{held} changed"):
        spdx3_errors(sbom)


def test_the_model_is_read_once(sbom: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """And the functions of ``spdx3_validate`` are put back after each call."""
    read: list[object] = []
    whole = helper._load_model

    def load(*args: Any, **kwargs: Any) -> Any:
        read.append(args)
        return whole(*args, **kwargs)

    monkeypatch.setattr(helper, "_load_model", load)
    helper._model.cache_clear()
    for _ in range(3):
        assert_spdx3_valid(sbom)
    assert len(read) == 1
    assert spdx3_validate.core.load_validation_data is whole
    assert spdx3_validate.core.schema_validator is helper._schema_validator


def test_threads_take_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    """No validation starts within another, or sees the functions it replaced."""
    core = spdx3_validate.core
    both_inside = threading.Barrier(2)
    seen: list[tuple[bool, bool]] = []

    def validate(*_: Any, **__: Any) -> SimpleNamespace:
        replaced = core.load_validation_data is not helper._load_model
        try:
            both_inside.wait(timeout=0.2)
        except threading.BrokenBarrierError:
            seen.append((False, replaced))
        else:
            seen.append((True, replaced))
        return SimpleNamespace(errors=[])

    monkeypatch.setattr(spdx3_validate, "validate", validate)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda anew: spdx3_errors(read_anew=anew), [True, False]))
    assert sorted(seen) == [(False, False), (False, True)]
    assert core.load_validation_data is helper._load_model


@pytest.mark.usefixtures("offline_spdx3_validate")
def test_offline_fixture_binds_the_model_dir(sbom: Path) -> None:
    result = spdx3_validate.validate([str(sbom)])
    assert result.valid
    bound = cast("functools.partial[object]", spdx3_validate.validate)
    assert isinstance(bound, functools.partial)
    # pylint: disable-next=no-member
    assert bound.keywords == {"model_dir": str(SPDX_MODEL_DIR)}
