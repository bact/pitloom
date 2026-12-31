# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file in words of its own beside a model that states a licence, by
each source of that licence; a licence stated by a name that is no SPDX id; and
the folder that a library caller gives.

See also: tests/assemble/test_model_licences.py (the rules, case by case).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.messages import CodedFileNotFoundError, CodedTypeError
from tests._author_routes import isolate
from tests._code_records import coded
from tests._license_graph import license_targets
from tests._root_licence import APACHE_TEXT, MIT_TEXT
from tests._wheel_models import safetensors_bytes
from tests.extract.ai_model.gguf_builders import gguf_file, text_kv

pytestmark = pytest.mark.platform  # files written and read

_OWN = b"Acme model terms.\n" + b"Acme lets you use the weights at Acme only. " * 15
_KINDS = ("hasDeclaredLicense", "hasConcludedLicense")


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)


def _safetensors(folder: Path, own: str | None = "MIT") -> Path:
    """The folder of a model that states the licence *own*, with a LICENSE in
    its own words."""
    folder.mkdir(parents=True)
    stated = {} if own is None else {"modelspec.license": own}
    data = safetensors_bytes(metadata={"k": "v", **stated})
    (folder / "m.safetensors").write_bytes(data)
    (folder / "LICENSE").write_bytes(_OWN)
    return folder


def _by_card(tmp: Path, own: str | None) -> str:
    folder = _safetensors(tmp / "m", own)
    (folder / "README.md").write_text("---\nlicense: mit\n---\n", encoding="utf-8")
    return generate_model_sbom(folder, enrich=True)


def _by_gguf(tmp: Path) -> str:
    pytest.importorskip("gguf")
    folder = tmp / "m"
    folder.mkdir()
    stated = {"general.architecture": "llama", "general.license": "mit"}
    body = b"".join(text_kv(*one) for one in stated.items())
    (folder / "m.gguf").write_bytes(gguf_file(0, len(stated), body))
    (folder / "LICENSE").write_bytes(_OWN)
    return generate_model_sbom(folder)


def _in_a_project(tmp: Path) -> str:
    _safetensors(tmp / "p" / "demo" / "weights")
    (tmp / "p" / "demo" / "__init__.py").write_bytes(b"")
    (tmp / "p" / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1"\n',
        encoding="utf-8",
    )
    return generate_project_sbom(tmp / "p", offline=True)


@pytest.mark.parametrize(
    ("route", "file"),
    [
        (lambda tmp: generate_model_sbom(_safetensors(tmp / "m")), "LICENSE"),
        (lambda tmp: _by_card(tmp, None), "LICENSE"),
        (lambda tmp: _by_card(tmp, "MIT"), "LICENSE"),
        (_by_gguf, "LICENSE"),
        (_in_a_project, "demo/weights/LICENSE"),
    ],
    ids=["header", "card", "header-and-card", "gguf", "project"],
)
def test_none_is_concluded_beside_a_text_of_its_own(
    route: Callable[[Path], str],
    file: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = json.loads(route(tmp_path))["@graph"]
    assert [license_targets(graph, (kind,)) for kind in _KINDS] == [["MIT"], []]
    warned = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert warned == [
        f"FILE={file}: no known licence's text; none read from it, and none "
        "concluded beside MIT"
    ]
    outcomes = [
        one
        for e in graph
        if e["type"] == "Annotation"
        for one in json.loads(e["statement"]).get("source_outcome", ())
    ]
    assert [one.split(" | ")[0] for one in outcomes] == [f"Source: {file}"]


_DIFFERS = "license-conflict/license-file"


@pytest.mark.parametrize(
    ("own", "files", "declared", "concluded", "said"),
    [
        ("llama3", [APACHE_TEXT], ["Apache-2.0", "llama3"], [], [_DIFFERS]),
        (
            "llama3",
            [APACHE_TEXT, MIT_TEXT],
            ["Apache-2.0", "MIT", "llama3"],
            [],
            [_DIFFERS],
        ),
        ("llama3", [APACHE_TEXT, _OWN], ["Apache-2.0", "llama3"], [], [_DIFFERS]),
        ("apache", [APACHE_TEXT], ["Apache-2.0"], ["Apache-2.0"], []),
        ("Apache License 2.0", [APACHE_TEXT], ["Apache-2.0"], ["Apache-2.0"], []),
        ("see LICENSE", [APACHE_TEXT], ["Apache-2.0"], ["Apache-2.0"], []),
    ],
    ids=["differs", "two-files", "own-text-too", "bare-name", "full-name", "pointer"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_name_that_is_no_id_beside_a_known_text(
    own: str,
    files: list[bytes],
    declared: list[str],
    concluded: list[str],
    said: list[str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    folder = _safetensors(tmp_path / "m", own)
    for name, text in zip(("LICENSE", "LICENSE-B"), files, strict=False):
        (folder / name).write_bytes(text)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = json.loads(generate_model_sbom(folder))["@graph"]
    assert sorted(license_targets(graph, _KINDS[:1])) == declared
    assert license_targets(graph, _KINDS[1:]) == concluded
    warned = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert [getattr(r, "pitloom_code", None) for r in warned] == said


def test_the_licence_folder_a_caller_gives(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Read by a ``str`` too; refused when it is no directory."""
    model = _safetensors(tmp_path / "m", None) / "m.safetensors"
    other = tmp_path / "terms"
    other.mkdir()
    (other / "LICENSE").write_bytes(MIT_TEXT)
    for folder in (other, str(other)):
        graph = json.loads(generate_model_sbom(model, licence_folder=folder))["@graph"]
        assert license_targets(graph, _KINDS[1:]) == ["MIT"]
    for wrong in ("", tmp_path / "gone", other / "LICENSE"):
        with pytest.raises(CodedFileNotFoundError, match="^model directory not found"):
            generate_model_sbom(model, licence_folder=wrong)
    with pytest.raises(CodedTypeError, match="^licence_folder: must be a path"):
        generate_model_sbom(model, licence_folder=3)  # type: ignore[arg-type]
    assert not [code for code, _ in coded(caplog) if code == "file-unreadable"]
