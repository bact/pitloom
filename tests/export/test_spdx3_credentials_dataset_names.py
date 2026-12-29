# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential in the name of a dataset a model card lists, any text: said
or refused whatever its shape, an address with no scheme too, and shown in no
line, its pointer included, when the SBOM is made and when it is given
(``embed-wheel --sbom``); no other string is read with no scheme.

See also: tests/export/test_spdx3_credentials_statements.py (the pointers).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    ConfigOverrides,
    embed_wheel_sbom,
    enrich_model,
    generate_model_sbom,
)
from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.export._spdx3_credentials import find_graph_credentials
from pitloom.export._spdx3_credentials._places import (
    pointer_text,
)
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import code_of
from tests._author_routes import CREATED, write_wheel
from tests.cli.shared import SAFETENSORS_FIXTURE

_SECRET = "SEKRIT1"
_NAMES = {
    "scp": f"bob:{_SECRET}@h.example:d",
    "user": f"//bob:{_SECRET}@h.example/d",
    "parameter": f"//h.example/d?token={_SECRET}",
    "one-separator": f"/bob:{_SECRET}@h.example/d",
    "backslashes": f"\\\\bob:{_SECRET}@h.example/d",
    "control": f"\u202e//bob:{_SECRET}@h.example/d",
    "escaped-control": f"\u202ebob:{_SECRET}@h.example/d",
    "c0-control": f"\x07//bob:{_SECRET}@h.example/d",
    "url": f"https://bob:{_SECRET}@h.example/d",
}


def _statement(**statement: Any) -> list[dict[str, Any]]:
    return [
        {
            "spdxId": "urn:a",
            "type": "Annotation",
            "contentType": "application/json",
            "statement": json.dumps(statement),
        }
    ]


def _model_sbom(model: Path, policy: CredentialPolicy) -> str:
    return generate_model_sbom(
        model, enrich=True, creation_metadata=CREATED, credentials=policy
    )


def _fragment(model: Path, policy: CredentialPolicy) -> str:
    return enrich_model(model, creation_metadata=CREATED, credentials=policy)


def _given(model: Path, policy: CredentialPolicy) -> str:
    """The SBOM of *model*, whose lines are not kept, given to a wheel."""
    logging.disable()
    try:
        text = _model_sbom(model, CredentialPolicy())
    finally:
        logging.disable(logging.NOTSET)
    sbom = model.with_name("given.json")
    sbom.write_text(text, encoding="utf-8")
    wheel = write_wheel(
        model.parent, "Metadata-Version: 2.4\nName: model\nVersion: 1.0\n"
    )
    embed_wheel_sbom(
        wheel, sbom_path=sbom, overrides=ConfigOverrides(credentials=policy)
    )
    return text


@pytest.mark.platform
@pytest.mark.parametrize(
    "route", [_model_sbom, _fragment, _given], ids=["model", "enrich", "given"]
)
@pytest.mark.parametrize("shape", _NAMES)
def test_a_credential_in_a_dataset_s_name_is_told_and_never_shown(
    shape: str,
    route: Callable[[Path, CredentialPolicy], str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    model = tmp_path / "model.safetensors"
    shutil.copyfile(SAFETENSORS_FIXTURE, model)
    # Another credential's line shows none of it.
    names = [_NAMES[shape], "https://h.example/x?token=OTHER"]
    card = f"---\ndatasets: {json.dumps(names)}\n---\n"
    (tmp_path / "README.md").write_text(card, encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert _SECRET in route(model, CredentialPolicy())
    told = [
        r
        for r in caplog.records
        if getattr(r, CODE_ATTR, "") == "credentials-unsafe/written"
    ]
    # One line a name: no statement is read as one value.
    assert len(told) == 2
    assert all("/statement/field/dataset." in r.getMessage() for r in told)
    with caplog.at_level(logging.WARNING), pytest.raises(ValueError) as caught:
        route(model, CredentialPolicy(refuse=True))
    assert code_of(caught.value) == "credentials-unsafe/refused"
    assert _SECRET not in caplog.text and "***" in caplog.text


@pytest.mark.parametrize("shape", _NAMES)
def test_each_key_of_a_pointer_is_masked(shape: str) -> None:
    for head in ("", "dataset."):
        text = pointer_text([head + escape_display_controls(_NAMES[shape])], {})
        assert _SECRET not in text and text.startswith("/" + head) and "***" in text


def test_a_masked_parameter_with_no_scheme_is_told_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The name masked and its key as read are one address."""
    model = tmp_path / "model.safetensors"
    shutil.copyfile(SAFETENSORS_FIXTURE, model)
    (tmp_path / "README.md").write_text(
        f"---\ndatasets: ['//h.example/d?code={_SECRET}']\n---\n", encoding="utf-8"
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        text = _model_sbom(model, CredentialPolicy())
    assert _SECRET not in text + caplog.text
    assert sum("code=***" in r.getMessage() for r in caplog.records) == 1


@pytest.mark.parametrize(
    ("key", "token"),
    [
        ("license", "license"),
        ("general.base_model.0.name", "general.base_model.0.name"),
        ("a/b~c", "a~1b~0c"),
        ("/src/a/b.py", "~1src~1a~1b.py"),
        ("@scope/pkg", "@scope~1pkg"),
        ("dataset.org/d", "dataset.org~1d"),
        ("project_url.Home Page", "project_url.Home Page"),
        ("o/a\\u202eb", "o~1a\\u202eb"),
    ],
)
def test_a_key_with_no_credential_is_as_written(key: str, token: str) -> None:
    assert pointer_text([key, "0"], {}) == f"/{token}/0"


_URL = _NAMES["user"]


@pytest.mark.parametrize(
    ("statement", "pointer"),
    [
        (
            {
                "schema": ENRICHMENT_SCHEMA_URL,
                "field": {"dataset.d": [{"value": "d"}, {"value": _URL}]},
            },
            "/statement/field/dataset.d/1/value",
        ),
        (
            {"schema": ENRICHMENT_SCHEMA_URL, "field": {f"dataset.{_URL}": {}}},
            "/statement/field/dataset.https:~1~1***:***@h.example~1d",
        ),
        (
            {
                "schema": ENRICHMENT_SCHEMA_URL,
                "field": {"dataset.d": {"source": _URL}},
            },
            "/statement/field/dataset.d/source",
        ),
        (
            {"schema": ENRICHMENT_SCHEMA_URL, "field": {"license": {"value": _URL}}},
            "/statement/field/license/value",
        ),
        (
            {"schema": ENRICHMENT_SCHEMA_URL, "other": {f"dataset.{_URL}": {}}},
            None,
        ),
        ({"schema": ENRICHMENT_SCHEMA_URL, "field": "dataset"}, None),
        ({"schema": ENRICHMENT_SCHEMA_URL, "field": {f"other.{_URL}": {}}}, None),
        (
            {
                "schema": ENRICHMENT_SCHEMA_URL,
                "field": {
                    "dataset.a": {"value": "//server/share/a@b"},
                    "dataset.b": {"value": "/data/me@work/d"},
                    "license": {"value": "// a comment, see a@b"},
                },
            },
            None,
        ),
    ],
    ids=[
        "value-no-key-names",
        "key-only",
        "path-of-a-source",
        "another-field",
        "another-map",
        "field-a-name",
        "another-key",
        "paths-and-comment",
    ],
)
def test_a_url_with_no_scheme_is_read_but_in_another_key(
    statement: dict[str, Any], pointer: str | None
) -> None:
    found = find_graph_credentials(_statement(**statement))
    assert [item.pointer for item in found] == ([] if pointer is None else [pointer])
    for item in found:
        assert item.value == item.shown == _URL
