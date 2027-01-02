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
from pitloom.extract._license_text_match import ask_detector
from pitloom.messages import CodedFileNotFoundError, CodedTypeError
from tests._author_routes import isolate
from tests._code_records import coded
from tests._license_graph import license_targets
from tests._root_licence import APACHE_TEXT, MIT_TEXT, graph_of_sbom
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


_BLOCKED = "license-ambiguous/custom-text"
_MORE = "MIT \u975e\u5546\u7528"
_LONG = _OWN.decode().strip()


@pytest.mark.parametrize(
    ("own", "text", "declared", "concluded", "said"),
    [
        # a line that declares a licence, or one that cannot be read, is one
        ("MIT", b"Proprietary", ["MIT", "Proprietary"], [], _DIFFERS),
        ("MIT", b"MIT OR Foo", ["MIT", "MIT OR Foo"], [], _DIFFERS),
        # the name of the licence stated agrees
        ("BSD-3-Clause", b"BSD License", ["BSD-3-Clause"], ["BSD-3-Clause"], None),
        ("GPL-3.0-only", b"GPL", ["GPL-3.0-only"], ["GPL-3.0-only"], None),
        (
            "Apache-2.0",
            b"Apache Software License",
            ["Apache-2.0"],
            ["Apache-2.0"],
            None,
        ),
        ("MIT", b"GPL", ["GPL", "MIT"], [], _DIFFERS),
        # its name and more, in another script
        ("MIT", _MORE.encode(), ["MIT"], [], _BLOCKED),
        (_MORE, MIT_TEXT, ["MIT", _MORE], [], _DIFFERS),
        # the text that the model holds itself
        (_LONG, _OWN, [_LONG], [], None),
        (_LONG, _OWN.replace(b"\n", b"\r\n"), [_LONG], [], None),
        # nothing but copyright lines
        ("MIT", b"Copyright 2024 Acme\nAll rights reserved.\n", ["MIT"], ["MIT"], None),
        ("MIT", b"# Copyright 2024 Acme\n", ["MIT"], ["MIT"], None),
        ("MIT", b"---\n", ["MIT"], ["MIT"], None),
        ("MIT", b"<!-- -->\n", ["MIT"], ["MIT"], None),
        ("MIT", b"Copyright 2024 Acme\nNo use at all.\n", ["MIT"], [], _BLOCKED),
    ],
    ids="proprietary broken family bare-name full-name other-name more-file more-model "
    "same-text same-crlf reserved heading rule comment condition".split(),
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_file_that_is_not_in_words_of_its_own(
    own: str,
    text: bytes,
    declared: list[str],
    concluded: list[str],
    said: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    folder = _safetensors(tmp_path / "m", own)
    (folder / "LICENSE").write_bytes(text)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = json.loads(generate_model_sbom(folder))["@graph"]
    assert sorted(license_targets(graph, _KINDS[:1])) == declared
    assert license_targets(graph, _KINDS[1:]) == concluded
    warned = {
        getattr(r, "pitloom_code", None) for r in caplog.records if r.levelno > 20
    }
    assert warned - {"license-expression-invalid"} == ({said} if said else set())


def test_the_record_says_that_none_is_concluded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A file with the texts of two licences agrees; one more in its own words."""
    folder = _safetensors(tmp_path / "m")
    (folder / "LICENSE").write_bytes(MIT_TEXT + b"\n\n" + APACHE_TEXT)
    (folder / "LICENSE-ACME").write_bytes(_OWN)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = json.loads(generate_model_sbom(folder))["@graph"]
    assert not license_targets(graph, _KINDS[1:])
    assert [code for code, _ in coded(caplog)] == [_BLOCKED]
    said = [json.loads(e["statement"]) for e in graph if e["type"] == "Annotation"]
    (record,) = (one for one in said if one["kind"] == "conflict")
    assert record["no_conclusion"] == "statement-blocks"
    assert "rule" not in record
    assert {one.get("slot") for one in record["candidate"]} == {
        "license_declared",
        None,
    }


@pytest.mark.parametrize(
    ("own", "card"), [(None, "[mit, isc]"), ("MIT", "isc")], ids=["list", "differs"]
)
def test_beside_what_is_open_already_the_line_is_an_info(
    own: str | None, card: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = _safetensors(tmp_path / "m", own)
    (folder / "README.md").write_text(f"---\nlicense: {card}\n---\n", encoding="utf-8")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = json.loads(generate_model_sbom(folder, enrich=True))["@graph"]
    assert sorted(license_targets(graph, _KINDS[:1])) == ["ISC", "MIT"]
    assert not license_targets(graph, _KINDS[1:])
    (line,) = [r for r in caplog.records if getattr(r, "pitloom_code", "") == _BLOCKED]
    assert line.levelno == logging.INFO
    assert "and none concluded beside MIT" in line.getMessage()


def test_a_card_with_more_than_the_model_s_licence_differs(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = _safetensors(tmp_path / "m", "MIT")
    (folder / "README.md").write_text(f"---\nlicense: {_MORE}\n---\n", encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = json.loads(generate_model_sbom(folder, enrich=True))["@graph"]
    assert sorted(license_targets(graph, _KINDS[:1])) == ["MIT", _MORE]
    assert not license_targets(graph, _KINDS[1:])
    assert [code for code, _ in coded(caplog)] == [_DIFFERS]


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


_GNU = [
    ("GPL", "General Public License", "2"),
    ("GPL", "General Public License", "3"),
    ("LGPL", "Lesser General Public License", "2.1"),
    ("LGPL", "Lesser General Public License", "3"),
    ("AGPL", "Affero General Public License", "3"),
    ("GFDL", "Free Documentation License", "1.3"),
]


@pytest.mark.parametrize("ending", ["only", "or later", "or any later version"])
@pytest.mark.parametrize("is_long", [False, True], ids=["short", "long"])
@pytest.mark.parametrize(("short", "name", "version"), _GNU, ids=lambda one: one[:4])
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_gnu_licence_or_later_is_not_concluded_as_one_version_only(
    tmp_path: Path, short: str, name: str, version: str, is_long: bool, ending: str
) -> None:
    """By the text of the licence, which does not say which of the two it is."""
    stated = f"GNU {name if is_long else short}, version {version} {ending}"
    folder = _safetensors(tmp_path / "m", stated)
    listed = f"{short}-{version if '.' in version else version + '.0'}"
    text = ask_detector(lambda d: d.db.get_search_text(f"{listed}-only"))
    assert text
    (folder / "LICENSE").write_text(text, encoding="utf-8")
    graph = graph_of_sbom(generate_model_sbom(folder))
    found = license_targets(graph, ("hasConcludedLicense",))
    if ending == "only":
        assert found == [f"{listed}-only"]
    else:
        assert found == [f"{listed}-or-later"]


@pytest.mark.parametrize(
    ("ending", "concluded"),
    [
        ("v3 +", ["GPL-3.0-or-later"]),
        ("version 3 or a later version", ["GPL-3.0-or-later"]),
        (">= 3", ["GPL-3.0-or-later"]),
        ("v3 later", []),
        ("v3 or later, non-commercial use only", []),
    ],
)
def test_later_in_other_words(
    tmp_path: Path, ending: str, concluded: list[str]
) -> None:
    """Read by the rules of a project; where it is not, none is concluded."""
    folder = _safetensors(tmp_path / "m", f"GNU General Public License {ending}")
    text = ask_detector(lambda d: d.db.get_search_text("GPL-3.0-only"))
    assert text
    (folder / "LICENSE").write_text(text, encoding="utf-8")
    graph = graph_of_sbom(generate_model_sbom(folder))
    assert license_targets(graph, _KINDS[1:]) == concluded


@pytest.mark.parametrize("by_card", [False, True], ids=["file", "card"])
@pytest.mark.parametrize(
    "value", ["GNU GPL v3+ license", "GPL (v3)+", "any later version of the GPLv3"]
)
def test_a_value_with_the_later_versions_beside_one_version_only(
    tmp_path: Path, by_card: bool, value: str
) -> None:
    """The licence file, or the model file, states ``GPL-3.0-only``."""
    folder = _safetensors(tmp_path / "m", "GPL-3.0-only" if by_card else value)
    if by_card:
        (folder / "LICENSE").unlink()
        (folder / "README.md").write_text(f"---\nlicense: '{value}'\n---\n")
    else:
        (folder / "LICENSE").write_text("SPDX-License-Identifier: GPL-3.0-only\n")
    graph = graph_of_sbom(generate_model_sbom(folder, enrich=by_card))
    declared = license_targets(graph, _KINDS[:1])
    assert len(declared) == 2 and "GPL-3.0-only" in declared
    assert license_targets(graph, _KINDS[1:]) == []


_LATER_IN_WORDS = "GNU General Public License, version 3 or later"


@pytest.mark.parametrize("own", ["gpl-3.0", "GNU GPL v3", "GPL", "GPL-3.0-or-later"])
@pytest.mark.parametrize(
    "card",
    [
        f"license: '{_LATER_IN_WORDS}'",
        "license: GPL-3.0-or-later",
        "license: 'GPL v3 and up'",
        f"license: [other, gpl-3.0]\nlicense_name: '{_LATER_IN_WORDS}'",
        "license: [other, gpl-3.0]\nlicense_name: GPL-3.0-or-later",
    ],
    ids=["words", "id", "words-not-read", "name", "name-id"],
)
def test_a_card_that_allows_the_later_versions_is_not_left_out(
    tmp_path: Path, own: str, card: str
) -> None:
    """The model file's ``gpl-3.0`` alone would be that version only."""
    folder = _safetensors(tmp_path / "m", own)
    (folder / "LICENSE").unlink()
    (folder / "README.md").write_text(f"---\n{card}\n---\n")
    graph = graph_of_sbom(generate_model_sbom(folder, enrich=True))
    does_agree = own.endswith("later")
    if not does_agree:
        assert len(license_targets(graph, _KINDS[:1])) >= 2
    if "and up" not in card:
        found = license_targets(graph, _KINDS[1:])
        assert found == (["GPL-3.0-or-later"] if does_agree else [])


@pytest.mark.parametrize(
    ("own", "card"),
    [
        ("MIT", "GPL-3.0-or-later OR MIT"),
        ("MIT", "GPL-2.0-or-later AND MIT"),
        ("Apache-2.0", "Apache-2.0 OR GPL-2.0-or-later"),
    ],
)
def test_a_card_with_a_gnu_licence_beside_that_of_the_model(
    tmp_path: Path, own: str, card: str
) -> None:
    """The model file does not name the licence whose later versions are allowed."""
    folder = _safetensors(tmp_path / "m", own)
    (folder / "LICENSE").unlink()
    (folder / "README.md").write_text(f"---\nlicense: {card}\n---\n")
    graph = graph_of_sbom(generate_model_sbom(folder, enrich=True))
    assert license_targets(graph, _KINDS[1:]) == [own]


@pytest.mark.parametrize("by_card", [False, True], ids=["file", "card"])
def test_words_beside_a_link_to_a_licence_are_a_statement(
    tmp_path: Path, by_card: bool, caplog: pytest.LogCaptureFixture
) -> None:
    value = "Proprietary, see https://acme.example/LICENSE"
    folder = _safetensors(tmp_path / "m", None if by_card else value)
    (folder / "LICENSE").write_bytes(MIT_TEXT)
    (folder / "README.md").write_text(f"---\nlicense: '{value}'\n---\n")
    graph = graph_of_sbom(generate_model_sbom(folder, enrich=by_card))
    assert sorted(license_targets(graph, _KINDS[:1])) == ["MIT", value]
    assert license_targets(graph, _KINDS[1:]) == []
    said = [code for code, _ in coded(caplog)]
    assert said.count("license-conflict/license-file") == 1
