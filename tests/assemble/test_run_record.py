# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The run record (``run/1``): its statement, its names and words (O-14 to
O-16), the settings in force by route, its place among the Annotations,
and how a merge folds the records of several runs (RR-3, RR-4, O-11).

See also: tests/assemble/_run_record.py (reading it from an SBOM).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._run_record import (
    HASH_DEFAULT_APPLIES_TO,
    add_run_record,
    hash_default,
    run_statement,
)
from pitloom.core import claim as cm
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.internal_error import InternalError
from pitloom.core.models import _clear_doc_counters, generate_spdx_id
from pitloom.core.run_settings import (
    APPLIES_TO_WORDS,
    RUN_SETTING_NAMES,
    RunSettings,
    model_readers_in_force,
    setting_reason,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.messages._field_tables import ELEMENT_KINDS

_SNAKE = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")
_DOC = "https://spdx.org/spdxdocs/root-0"
_FRAG = "https://spdx.org/spdxdocs/frag-1"
_OTHER = "https://spdx.org/spdxdocs/frag-2"


def test_the_statement_is_the_ruled_one() -> None:
    assert run_statement(RunSettings()) == {
        "schema": "https://bact.github.io/pitloom/provenance/run/1",
        "kind": "run",
        "setting": {
            "dataset_hash_size": "4294967296 B",
            "model_extract_size": "536870912 B",
            "model_reader": "all",
            "reader_field_limit": "fixed",
            "reader_model_limit": "fixed",
            "size_number_limit": "fixed",
        },
        "default": {
            "verified_using": {
                "applies_to": ["file", "model"],
                "asserter": "sbom-tool",
                "basis": "measured",
                "method": "derived",
                "technique": "content-hash",
            }
        },
    }


def test_every_name_is_snake_case_and_every_word_kebab_case() -> None:
    """O-14: a key is a property name, a value a word (a size keeps its
    unit); O-16: ``applies_to`` is sorted, from the closed list."""
    statement = run_statement(RunSettings(model_readers="safe-only"))
    settings = statement["setting"]
    assert list(settings) == list(RUN_SETTING_NAMES) == sorted(RUN_SETTING_NAMES)
    default = statement["default"]["verified_using"]
    for name in [*settings, *statement["default"], *default]:
        assert _SNAKE.fullmatch(name), name
    for value in settings.values():
        assert re.fullmatch(r"[0-9]+ B", value) or cm.is_kebab_case(value)
    words = default["applies_to"]
    assert words == sorted(words) and set(words) <= set(APPLIES_TO_WORDS)
    assert all(cm.is_kebab_case(w) for w in APPLIES_TO_WORDS)


def test_the_words_the_id_registry_shares_are_its_own() -> None:
    """The element kinds the registry's lines name are the same words."""
    shared = set(APPLIES_TO_WORDS) & set(ELEMENT_KINDS)
    assert shared == {"dataset", "file", "model"}
    assert set(HASH_DEFAULT_APPLIES_TO) <= shared


def test_the_default_is_a_claim_with_no_source() -> None:
    """O-2: a record as in ``fields``; only the missing source is allowed."""
    record = {k: v for k, v in hash_default().items() if k != "applies_to"}
    parsed = cm.parse_claim_record(record, field="verified_using")
    assert not parsed.problems and parsed.claim.source is None
    assert not cm.default_problems(parsed.claim)
    assert [p.code for p in cm.claim_problems(parsed.claim)] == ["source-missing"]


@pytest.mark.parametrize(
    ("name", "reason"),
    [
        ("dataset_hash_size", "over-dataset-hash-size"),
        ("model_extract_size", "over-model-extract-size"),
        ("reader_field_limit", "over-reader-field-limit"),
        ("reader_model_limit", "over-reader-model-limit"),
        ("size_number_limit", "over-size-number-limit"),
    ],
)
def test_a_limit_names_its_reason(name: str, reason: str) -> None:
    assert setting_reason(name) == reason


@pytest.mark.parametrize("name", ["model_reader", "network_access", ""])
def test_only_a_limit_has_a_reason(name: str) -> None:
    with pytest.raises(InternalError):
        setting_reason(name)


@pytest.mark.parametrize(
    ("trust", "clone", "clone_trusted", "expected"),
    [
        (True, False, False, "all"),
        (False, False, False, "safe-only"),
        (None, False, False, "all"),
        (None, True, False, "safe-only"),
        (None, True, True, "all"),
        (False, True, True, "safe-only"),
    ],
    ids=["wheel-trusted", "wheel", "no-gate", "clone", "clone-trusted", "given"],
)
def test_the_model_readers_in_force(
    trust: bool | None, clone: bool, clone_trusted: bool, expected: str
) -> None:
    if clone:
        with reading_remote_clone(trust_model_files=clone_trusted):
            assert model_readers_in_force(trust) == expected
    else:
        assert model_readers_in_force(trust) == expected


def _document(uuid: str = "u-1") -> tuple[Spdx3JsonExporter, spdx3.CreationInfo]:
    _clear_doc_counters(uuid)
    exporter = Spdx3JsonExporter()
    info = spdx3.CreationInfo(
        specVersion="3.0.1", created=datetime(2026, 1, 1, tzinfo=timezone.utc)
    )
    info.createdBy = ["urn:agent"]
    return exporter, info


def test_its_id_moves_no_annotation_counter() -> None:
    exporter, info = _document()
    before = generate_spdx_id("Annotation", "d", "u-1")
    record = add_run_record(exporter, _DOC, info, "d", "u-1")
    after = generate_spdx_id("Annotation", "d", "u-1")
    assert str(record.spdxId).endswith("#RunRecord-1")
    assert (before[-2:], after[-2:]) == ("-1", "-2")
    assert record.subject == _DOC


def _with(
    exporter: Spdx3JsonExporter,
    info: Any,
    subject: str,
    settings: RunSettings,
    scope: dict[str, Any] | None = None,
) -> spdx3.Annotation:
    """A run record of *settings* on the document *subject*, reaching
    *scope* (default: its namespace)."""
    name = subject.rsplit("/", 1)[1]
    record = add_run_record(exporter, subject, info, name, "u-1", settings)
    statement = run_statement(
        settings, {"namespace": subject} if scope is None else scope
    )
    record.statement = json.dumps(statement, sort_keys=True)
    return record


def _element(exporter: Spdx3JsonExporter, spdx_id: str, info: Any) -> str:
    exporter.object_set.add(spdx3.software_File(spdxId=spdx_id, creationInfo=info))
    return spdx_id


def _statements(exporter: Spdx3JsonExporter) -> dict[str, dict[str, Any]]:
    return {
        str(a.subject): json.loads(str(a.statement))
        for a in exporter.object_set.objects
        if isinstance(a, spdx3.Annotation)
    }


def test_a_record_built_states_its_runs_scope() -> None:
    """The namespace, and by id an element outside it (a registry's)."""
    exporter, info = _document()
    _element(exporter, f"{_DOC}#File-1", info)
    _element(exporter, "urn:pinned", info)
    record = add_run_record(exporter, _DOC, info, "root", "u-1")
    scope = json.loads(str(record.statement))["scope"]
    assert scope == {"namespace": _DOC, "element": ["urn:pinned"]}
